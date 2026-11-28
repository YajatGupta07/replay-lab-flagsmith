"""Smoke tests: scripts 02, 03, 04 run end-to-end on the planted fixture with paths in tmp."""
import importlib.util
import json
from pathlib import Path

import pytest

from replay_lab import config
from replay_lab.artifacts import ranker_params_sha256, sha256_file

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def workdir(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "ARTIFACTS_DIR", tmp_path / "artifacts")
    monkeypatch.setattr(config, "DERIVED_DIR", tmp_path / "derived")
    monkeypatch.setattr("replay_lab.guards.prereg_tagged", lambda *_: False)  # replay clicks locked
    return tmp_path


def test_scripts_02_03_04_run_on_fixture(planted, workdir):
    out2 = _load("02_day0_checks").main()
    day0_json = json.loads((config.ARTIFACTS_DIR / "day0.json").read_text())
    assert [c["id"] for c in day0_json["checks"]] == [f"D{i}" for i in range(1, 10)]
    assert set(day0_json["recommendations"]) == {"use_affinity", "bucket_hours"}
    assert out2["recommendations"] == day0_json["recommendations"]

    _load("03_fit_smart").main([])
    smart = json.loads((config.ARTIFACTS_DIR / "smart_ranker.json").read_text())
    assert set(smart) == {"all"} and len(smart["all"]["scores"]) == 8
    meta = json.loads((config.ARTIFACTS_DIR / "bts_replica_meta.json").read_text())
    assert meta["bucket_hours"] == day0_json["recommendations"]["bucket_hours"]
    assert (config.DERIVED_DIR / "bts_hourly_dist.parquet").exists()
    oos = json.loads((config.ARTIFACTS_DIR / "oos_lift.json").read_text())
    assert set(oos) == {"by_campaign", "pooled", "weights"}

    prereg = workdir / "PREREG.md"
    template = Path(__file__).resolve().parent.parent / "PREREG.template.md"
    power = _load("04_power_and_prereg").main(["--template", str(template), "--out", str(prereg)])
    assert {"expected_n_per_arm", "p_c", "mde_raw", "mde_inflated", "oos_lift_estimate",
            "oos_lift_ci", "prob_decisive", "prob_decisive_reference"} <= set(power)
    assert power["alpha"] == 0.025 and power["variance_inflation"] is None
    text = prereg.read_text()
    from replay_lab import guards
    assert guards.prereg_code_sha(text) == guards.code_sha256(config.ROOT) and "code_sha256" in text
    assert ("the 10k-row public samples and a ~790-row prefix of the full random/all and bts/all "
            "files were inspected during design (schema and propensities only, plus their sample "
            "CTRs).") in text
    assert ranker_params_sha256(json.loads((config.ARTIFACTS_DIR / "smart_ranker.json").read_text())) in text
    assert "PENDING (squared SD" in text and "ci_low > 0" in text and "alpha 0.025" in text
    assert "(power at that lift)" in text and "{{" not in text and sha256_file(config.ARTIFACTS_DIR / "smart_ranker.json") in text
    assert json.loads((config.ARTIFACTS_DIR / "power.json").read_text())["mde_raw"] == power["mde_raw"]
    # a second run must not clobber the (possibly hand-edited) PREREG.md
    with pytest.raises(SystemExit):
        _load("04_power_and_prereg").main(["--template", str(template), "--out", str(prereg)])


def test_script_03_requires_day0_or_flags(planted, workdir):
    with pytest.raises(SystemExit):
        _load("03_fit_smart").main([])
    _load("03_fit_smart").main(["--no-use-affinity", "--bucket-hours", "2"])
    assert json.loads((config.ARTIFACTS_DIR / "bts_replica_meta.json").read_text())["bucket_hours"] == 2


def test_fill_template_rejects_mismatch():
    mod = _load("04_power_and_prereg")
    assert mod.fill_template("a {{x}} b", {"x": "1"}) == "a 1 b"
    with pytest.raises(KeyError):
        mod.fill_template("a {{x}} {{y}}", {"x": "1"})
    with pytest.raises(KeyError):
        mod.fill_template("a {{x}}", {"x": "1", "z": "2"})


def test_script_31_main_and_aa_study_on_synthetic_mirror(tmp_path, monkeypatch, capsys):
    """Script 31 reads results/mirror + results JSON and writes decision.json / aa_study.json."""
    from tests.test_analysis import ArmStats, block_mirror, results_for
    monkeypatch.setattr(config, "RESULTS_DIR", tmp_path)
    monkeypatch.setattr(config, "ARTIFACTS_DIR", tmp_path / "artifacts")
    monkeypatch.setattr(config, "ROOT", tmp_path)            # no PREREG.md: rule text falls back
    block_mirror(t_rates=[0.2] * 20).to_csv(tmp_path / "mirror_main.csv", index=False)
    (tmp_path / "checkpoint_main.json").write_text(json.dumps({"completed": True}))
    (tmp_path / "flagsmith_results_main_x.json").write_text(
        json.dumps(results_for(ArmStats(2000, 200, 200), ArmStats(2000, 400, 400))))
    mod = _load("31_analyse")
    d = mod.main(["main"])
    assert d["ship"] is True and (tmp_path / "decision.json").exists()
    assert "Ship `smart` only if BOTH" in capsys.readouterr().out
    assert d["code_changed_since_prereg"] is None and d["prereg_remote_sha"] is None   # nothing recorded
    assert "share_ci_low_gt0" in mod.main(["aa-study"]) and (tmp_path / "aa_study.json").exists()


def test_script_31_aa_writes_valid_json(tmp_path, monkeypatch):
    """C3: ArmStats dataclasses must be serialised (this used to raise TypeError)."""
    from tests.test_analysis import ArmStats, results_for
    monkeypatch.setattr(config, "RESULTS_DIR", tmp_path)
    (tmp_path / "flagsmith_results_aa_x.json").write_text(
        json.dumps(results_for(ArmStats(2000, 200, 200), ArmStats(2000, 210, 210), key="random_b")))
    _load("31_analyse").main(["aa"])
    out = json.loads((tmp_path / "aa_flagsmith.json").read_text())
    assert out["arms"][0] == {"n": 2000, "sum": 200.0, "sum_squares": 200.0} and out["inference"]["lift"]


class _RefreshAPI:
    """Fake API for script 31: each refresh makes the next GET return the next queued result."""

    def __init__(self, queue):
        self.queue, self.current, self.refreshes = list(queue), {"as_of": "old"}, 0

    def get_results(self, key, eid):
        return self.current

    def refresh_results(self, key, eid):
        self.refreshes += 1
        self.current = self.queue.pop(0) if self.queue else self.current
        return 202


@pytest.fixture
def s31_env(tmp_path, monkeypatch):
    from types import SimpleNamespace as NS

    from tests.test_analysis import block_mirror
    monkeypatch.setattr(config, "RESULTS_DIR", tmp_path / "results")
    monkeypatch.setattr(config, "ARTIFACTS_DIR", tmp_path / "artifacts")
    monkeypatch.setattr(config, "ROOT", tmp_path)
    for d in (config.RESULTS_DIR, config.ARTIFACTS_DIR):
        d.mkdir()
    (config.ARTIFACTS_DIR / "flagsmith_ids.json").write_text(json.dumps(
        {"environments": {"experiment": {"experiments": {"main": {"id": 1}}}}}))
    monkeypatch.setattr(config, "load_settings", lambda **k: NS(flagsmith_api_key="API", fs_experiment_client_key="EXPKEY"))
    block_mirror(t_rates=[0.2] * 20).to_csv(config.RESULTS_DIR / "mirror_main.csv", index=False)
    (config.RESULTS_DIR / "checkpoint_main.json").write_text(json.dumps({"completed": True}))
    return config.RESULTS_DIR


def test_script_31_main_refreshes_until_reconciled(s31_env, capsys):
    """C2 / R18: partial results are not used; the rule is applied once, to the reconciled result."""
    from tests.test_analysis import ArmStats, results_for
    partial = results_for(ArmStats(1500, 150, 150), ArmStats(1500, 300, 300), as_of="2026-11-29T09:00:00Z")
    full = results_for(ArmStats(2000, 200, 200), ArmStats(2000, 400, 400), as_of="2026-11-29T10:00:00Z")
    (s31_env / "flagsmith_results_main_2026-11-29T09-00-00Z.json").write_text(json.dumps(partial))
    api = _RefreshAPI([full])
    d = _load("31_analyse").main(["main"], api=api, sleep=lambda s: None)
    assert api.refreshes == 1 and d["reconciled"] is True and d["ship"] is True
    assert d["as_of"] == "2026-11-29T10:00:00Z" and d["results_file"].endswith("10-00-00Z.json")
    assert json.loads((s31_env / "decision.json").read_text())["reconciled"] is True


def test_script_31_main_times_out_without_decision(s31_env, capsys):
    from tests.test_analysis import ArmStats, results_for
    partial = results_for(ArmStats(1500, 150, 150), ArmStats(1500, 300, 300), as_of="2026-11-29T09:00:00Z")
    (s31_env / "flagsmith_results_main_2026-11-29T09-00-00Z.json").write_text(json.dumps(partial))
    mod = _load("31_analyse")
    with pytest.raises(SystemExit) as e:
        mod.main(["main"], api=_RefreshAPI([]), sleep=lambda s: None)
    assert e.value.code not in (0, None) and "reconcile" in str(e.value.code)
    assert not (s31_env / "decision.json").exists()
    out = capsys.readouterr().out
    assert "lift" not in out.lower() and "ci_low" not in out  # never the effect
    assert "1500" not in out and "2000" not in out and "150" not in out.replace("1500", "")   # no per-arm n/sum
    assert "gap" in out and "500" in out                       # absolute per-arm gaps only (Imp#3)


def test_script_31_main_uses_tagged_prereg_and_records_evidence(s31_env, capsys):
    """Group C items 7-9: rule text from `git show prereg:PREREG.md`; decision.json records the code
    fingerprint check, the tag commit time, Flagsmith's started_at and the remote tag evidence."""
    import subprocess

    from tests.test_analysis import ArmStats, results_for
    root = config.ROOT

    def git(*a):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=root, check=True,
                       capture_output=True)
    (root / "PREREG.md").write_text("## 6. Decision rule\nTAGGED RULE TEXT\n## 7. Power\n"
                                    "- **Code fingerprint (`code_sha256`):** `" + "a" * 64 + "`\n")
    git("init", "-q"); git("add", "PREREG.md"); git("commit", "-qm", "p"); git("tag", "prereg")
    (root / "PREREG.md").unlink()                             # only the tag holds the plan now
    ids = json.loads((config.ARTIFACTS_DIR / "flagsmith_ids.json").read_text())
    ids["environments"]["experiment"]["experiments"]["main"]["started_at"] = "2026-11-29T01:00:00Z"
    (config.ARTIFACTS_DIR / "flagsmith_ids.json").write_text(json.dumps(ids))
    (s31_env / "flagsmith_results_main_x.json").write_text(
        json.dumps(results_for(ArmStats(2000, 200, 200), ArmStats(2000, 400, 400))))
    d = _load("31_analyse").main(["main"])
    assert "TAGGED RULE TEXT" in capsys.readouterr().out
    assert d["code_changed_since_prereg"] is True               # recorded fingerprint differs
    assert d["prereg_tag_commit_time"] and d["experiment_started_at"] == "2026-11-29T01:00:00Z"
    assert d["prereg_remote_sha"] is None                       # no remote in this repo


def test_all_dry_disables_gpg_signing_on_throwaway_commit_and_tag(monkeypatch, tmp_path):
    """Item 18: a user-level commit.gpgsign/tag.gpgsign must not block the throwaway repo."""
    mod = _load("all_dry")
    calls = []

    class Stop(Exception):
        pass

    def fake_run(cmd, **kw):
        calls.append(cmd)
        if "tag" in cmd:
            raise Stop
    monkeypatch.setattr(mod.subprocess, "run", fake_run)
    monkeypatch.setattr(mod.shutil, "copytree", lambda src, dst, ignore=None: Path(dst).mkdir(parents=True))
    with pytest.raises(Stop):
        mod.main([])
    commit = next(c for c in calls if "commit" in c)
    for c in (commit, calls[-1]):
        assert "commit.gpgsign=false" in c and "tag.gpgsign=false" in c


def test_script_31_main_refuses_to_overwrite_reconciled_decision(s31_env, capsys):
    """Imp#1: the read happens once; a re-run needs --force and must be logged as a deviation."""
    from tests.test_analysis import ArmStats, results_for
    (s31_env / "flagsmith_results_main_x.json").write_text(
        json.dumps(results_for(ArmStats(2000, 200, 200), ArmStats(2000, 400, 400))))
    (s31_env / "decision.json").write_text(json.dumps({"ship": False, "reconciled": True}))
    mod = _load("31_analyse")
    with pytest.raises(SystemExit) as e:
        mod.main(["main"], api=_RefreshAPI([]), sleep=lambda s: None)
    assert "--force" in str(e.value.code)
    assert json.loads((s31_env / "decision.json").read_text())["ship"] is False
    d = mod.main(["main", "--force"], api=_RefreshAPI([]), sleep=lambda s: None)
    assert d["ship"] is True and "deviation" in capsys.readouterr().out.lower()


@pytest.mark.parametrize("what", ["main", "aa-study"])
@pytest.mark.parametrize("checkpoint", [None, {"completed": False}])
def test_script_31_refuses_partial_replay(s31_env, what, checkpoint):
    """I3: main and aa-study read the mirror only after the replay completed."""
    from tests.test_analysis import ArmStats, results_for
    (s31_env / "flagsmith_results_main_x.json").write_text(
        json.dumps(results_for(ArmStats(2000, 200, 200), ArmStats(2000, 400, 400))))
    ckpt = s31_env / "checkpoint_main.json"
    ckpt.unlink()
    if checkpoint:
        ckpt.write_text(json.dumps(checkpoint))
    with pytest.raises(SystemExit) as e:
        _load("31_analyse").main([what], api=_RefreshAPI([]), sleep=lambda s: None)
    assert "checkpoint_main.json" in str(e.value.code)
    assert not (s31_env / "decision.json").exists() and not (s31_env / "aa_study.json").exists()


def test_script_11_main_refuses_to_start_when_sdk_lacks_params(tmp_path, monkeypatch):
    """I2: main is not started unless the SDK reads correct smart_ranker_params; other runs skip the check."""
    from types import SimpleNamespace as NS

    from replay_lab import flagsmith_setup as fsu
    from replay_lab.artifacts import ranker_params_sha256
    from tests.test_replay import ART, FakeFS, _env_flag, _prereg
    from replay_lab.flagsmith_setup import ranker_params_flag_value
    monkeypatch.setattr(config, "ARTIFACTS_DIR", tmp_path / "artifacts")
    monkeypatch.setattr(config, "ROOT", tmp_path)
    config.ARTIFACTS_DIR.mkdir()
    (config.ARTIFACTS_DIR / "smart_ranker.json").write_text(json.dumps(ART))
    (config.ARTIFACTS_DIR / "flagsmith_ids.json").write_text(json.dumps({"environments": {}}))
    _prereg(tmp_path, ranker_params_sha256(ART))
    monkeypatch.setattr(config, "load_settings", lambda **k: NS(
        flagsmith_api_key="API", fs_experiment_client_key="C", fs_experiment_server_key="S",
        fs_validation_client_key="C", fs_validation_server_key="S"))
    started = []
    monkeypatch.setattr(fsu, "start_run", lambda run, *a: started.append(run) or {"started_at": "t", "probe": {}})

    class Closable(FakeFS):
        updates = 0

        def update_environment(self):
            self.updates += 1

        def close(self):
            pass

    mod = _load("11_start_experiment")
    bad = Closable(env_flag=_env_flag(None))                  # value never reached the SDK document
    with pytest.raises(SystemExit) as e:
        mod.main(["main"], api=object(), fs=bad)
    assert "smart_ranker_params" in str(e.value.code) and started == [] and bad.updates == 1
    ok = Closable(env_flag=_env_flag(ranker_params_flag_value(ART)))
    mod.main(["main"], api=object(), fs=ok)
    assert started == ["main"]
    mod.main(["validation"], api=object(), fs=Closable(env_flag=_env_flag(None)))   # no params check
    assert started == ["main", "validation"]


def test_all_dry_skips_env_files(tmp_path):
    """M7: .env and leftovers like .env.tmp must never be copied into the throwaway repo."""
    mod = _load("all_dry")
    src, dst = tmp_path / "src", tmp_path / "dst"
    src.mkdir()
    for n in (".env", ".env.tmp", "keep.py"):
        (src / n).write_text("x")
    import shutil
    shutil.copytree(src, dst, ignore=mod.SKIP)
    assert [p.name for p in dst.iterdir()] == ["keep.py"]
