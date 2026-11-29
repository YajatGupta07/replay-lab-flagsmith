"""Ship/proof tests: fake CLI, fake API, tmp paths. No network."""
import csv
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

from replay_lab import config, ship

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_ship_payload():
    assert _load("40_complete_and_ship").ship_payload({"ship": True}, 33) == ("variant", 33)
    assert ship.ship_payload({"ship": False}, 33) == ("control", None)


def _write_ids(path, n=60):
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["identifier", "identity_sha", "variant"])
        for i in range(n):
            w.writerow([f"main-all-{i}", f"sha{i}", "smart" if i % 2 else "control"])


def test_pick_is_deterministic_balanced_and_checks_size(tmp_path):
    p = tmp_path / "ids.csv"
    _write_ids(p)
    a = ship.pick_proof_identities(p, 25, seed=1)
    assert a == ship.pick_proof_identities(p, 25, seed=1)
    assert [r["variant"] for r in a].count("smart") == 25 and len(a) == 50
    with pytest.raises(ValueError):
        ship.pick_proof_identities(p, 31)


def fake_cli(variants):
    calls = []

    def cli(args, key):
        calls.append((args, key))
        return {"name": args[1], "enabled": True, "variant": variants(args[3]), "value": "x"}  # CLI v2.0.0 shape
    cli.calls = calls
    return cli


def test_run_proof_before_matches_mirror_and_flags_mismatch(tmp_path):
    p = tmp_path / "ids.csv"
    _write_ids(p)
    ids = ship.pick_proof_identities(p)
    truth = {r["identifier"]: r["variant"] for r in ids}
    rows, ok, text = ship.run_proof("before", ids, fake_cli(truth.get), "rec_strategy", "KEY")
    assert ok and text.rstrip().endswith("RESULT: PASS") and "50/50 matched the mirror variant" in text
    bad = dict(truth)
    bad[ids[0]["identifier"]] = "other"
    _, ok, text = ship.run_proof("before", ids, fake_cli(bad.get), "rec_strategy", "KEY")
    assert not ok and "MISMATCH" in text and text.rstrip().endswith("RESULT: FAIL")


def test_run_proof_after_and_arg_rules(tmp_path):
    p = tmp_path / "ids.csv"
    _write_ids(p)
    ids = ship.pick_proof_identities(p)
    cli = fake_cli(lambda _: "smart")
    _, ok, text = ship.run_proof("after", ids, cli, "rec_strategy", "KEY", "smart")
    assert ok and "50/50 returned smart" in text
    assert all("--persist" not in a for a, _ in cli.calls)
    _, ok, _ = ship.run_proof("after", ids, cli, "rec_strategy", "KEY", "control")
    assert not ok
    with pytest.raises(ValueError):
        ship.run_proof("after", ids, cli, "rec_strategy", "KEY")
    with pytest.raises(ValueError):
        ship.run_proof("before", ids, cli, "rec_strategy", "KEY", "smart")


@pytest.mark.parametrize("out", [{"flags": {}}, {"flags": {"rec_strategy": {"name": "rec_strategy", "enabled": True}}},
                                 {"$schema": "x"}, {"name": "other_flag", "variant": "smart", "value": "smart"},
                                 {"name": "rec_strategy", "enabled": True}])
def test_eval_identity_missing_feature_or_value_is_a_mismatch(tmp_path, out):
    """CLI output without the feature, or with neither variant nor value, is a MISMATCH row, not a crash."""
    p = tmp_path / "ids.csv"
    _write_ids(p)
    ids = ship.pick_proof_identities(p)
    rows, ok, text = ship.run_proof("before", ids, lambda args, key: out, "rec_strategy", "KEY")
    assert not ok and all(not r["match"] for r in rows) and "MISMATCH" in text and "<missing>" in text


def test_flagsmith_eval_cli_hides_key(monkeypatch):
    monkeypatch.setattr(ship.subprocess, "run", lambda *a, **k: NS(returncode=1, stdout="", stderr="bad env SECRETKEY"))
    with pytest.raises(RuntimeError) as e:
        ship.flagsmith_eval_cli(["eval", "f"], "SECRETKEY")
    assert "SECRETKEY" not in str(e.value)


# ---------------- scripts ----------------
class FakeAPI:
    """Fake management API with per-experiment state. Like real Flagsmith, refresh answers 400 once an
    experiment is completed; results become final `final_after` polls after Complete."""

    def __init__(self, status="running", final_after=1, refresh_400=False):
        self.default, self.final_after, self.refresh_400 = status, final_after, refresh_400
        self.status_of, self.polls_of = {}, {}
        self.completed, self.refreshes, self.polls = [], 0, 0

    def get_experiment(self, key, eid):
        return {"status": self.status_of.get(eid, self.default)}

    def complete_experiment(self, key, eid, decision, option_id=None):
        self.completed.append((eid, decision, option_id))
        self.status_of[eid] = "completed"

    def refresh_results(self, key, eid):
        self.refreshes += 1
        if self.refresh_400 and self.get_experiment(key, eid)["status"] == "completed":
            from replay_lab.flagsmith_api import FlagsmithAPIError
            raise FlagsmithAPIError(400, "results are final")
        return 202

    def get_results(self, key, eid):
        self.polls += 1
        self.polls_of[eid] = self.polls_of.get(eid, 0) + 1
        done = self.get_experiment(key, eid)["status"] == "completed"
        return {"as_of": f"t{self.polls}", "is_final": done and self.polls_of[eid] >= self.final_after}


@pytest.fixture
def env(tmp_path, monkeypatch):
    for attr in ("ARTIFACTS_DIR", "RESULTS_DIR", "DERIVED_DIR"):
        monkeypatch.setattr(config, attr, tmp_path / attr.lower())
    for d in (config.DERIVED_DIR, config.ARTIFACTS_DIR, config.RESULTS_DIR):
        d.mkdir(parents=True, exist_ok=True)
    _write_ids(config.DERIVED_DIR / "identifiers_main.csv")
    ids = {"environments": {"experiment": {"experiments": {"main": {"id": 1, "option_id": 33, "variant_key": "smart"}}},
                            "validation": {"experiments": {"validation": {"id": 2}, "aa": {"id": 3}}}}}
    (config.ARTIFACTS_DIR / "flagsmith_ids.json").write_text(json.dumps(ids))
    (config.RESULTS_DIR / "decision.json").write_text(json.dumps({"ship": True, "reconciled": True}))
    (config.RESULTS_DIR / "checkpoint_main.json").write_text(json.dumps({"completed": True}))
    monkeypatch.setattr(config, "load_settings", lambda **k: NS(
        flagsmith_api_key="API", fs_experiment_client_key="EXPKEY", fs_validation_client_key="VALKEY"))
    return tmp_path


def _truth_cli():
    truth = {r["identifier"]: r["variant"] for r in csv.DictReader(open(config.DERIVED_DIR / "identifiers_main.csv"))}
    return fake_cli(truth.get)


def test_script41_phases(env):
    s41 = _load("41_eval_proof")
    s41.main(["--phase", "before"], api=FakeAPI("running"), cli=_truth_cli())
    assert (config.RESULTS_DIR / "eval_proof_before.txt").read_text().rstrip().endswith("RESULT: PASS")
    with pytest.raises(SystemExit):  # wrong status for 'after'
        s41.main(["--phase", "after"], api=FakeAPI("running"), cli=fake_cli(lambda _: "smart"))
    s41.main(["--phase", "after"], api=FakeAPI("completed"), cli=fake_cli(lambda _: "smart"))
    with pytest.raises(SystemExit) as e:  # shipped smart but control returned
        s41.main(["--phase", "after"], api=FakeAPI("completed"), cli=fake_cli(lambda _: "control"))
    assert e.value.code == 1
    assert (config.RESULTS_DIR / "eval_proof_after.txt").read_text().rstrip().endswith("RESULT: FAIL")


def test_script40_refuses_without_passing_before_proof(env):
    s40, api = _load("40_complete_and_ship"), FakeAPI()
    with pytest.raises(SystemExit):
        s40.main(api=api)
    (config.RESULTS_DIR / "eval_proof_before.txt").write_text("x\nRESULT: FAIL\n")
    with pytest.raises(SystemExit):
        s40.main(api=api)
    assert api.completed == []


@pytest.mark.parametrize("refresh_400", [False, True])
def test_script40_completes_refreshes_once_and_saves_final(env, refresh_400):
    """Live: after Complete, results finalise only after one refresh POST (202); a 400 is tolerated."""
    (config.RESULTS_DIR / "eval_proof_before.txt").write_text("x\nRESULT: PASS\n")
    s40, api = _load("40_complete_and_ship"), FakeAPI(final_after=3, refresh_400=refresh_400)
    seen = []
    s40.main(api=api, sleep=seen.append)
    assert api.completed == [(1, "variant", 33), (2, "control", None), (3, "control", None)]
    assert api.refreshes == 3 and seen  # one refresh per run, then polled with sleeps
    for run in ("main", "validation", "aa"):
        assert json.loads((config.RESULTS_DIR / f"flagsmith_results_{run}_final.json").read_text())["is_final"]


def test_script40_rerun_is_noop(env):
    (config.RESULTS_DIR / "eval_proof_before.txt").write_text("x\nRESULT: PASS\n")
    s40 = _load("40_complete_and_ship")
    s40.main(api=FakeAPI(), sleep=lambda s: None)
    api = FakeAPI("completed")
    s40.main(api=api, sleep=lambda s: pytest.fail("a re-run must not wait"))
    assert api.completed == [] and api.refreshes == 0 and api.polls == 0


def test_script40_already_final_saves_without_waiting(env):
    (config.RESULTS_DIR / "eval_proof_before.txt").write_text("x\nRESULT: PASS\n")
    api = FakeAPI("completed", final_after=0)
    _load("40_complete_and_ship").main(api=api, sleep=lambda s: pytest.fail("already final: no wait"))
    assert api.completed == [] and api.refreshes == 0
    assert (config.RESULTS_DIR / "flagsmith_results_aa_final.json").exists()


def test_script40_times_out_when_never_final(env):
    (config.RESULTS_DIR / "eval_proof_before.txt").write_text("x\nRESULT: PASS\n")
    api = FakeAPI("completed", final_after=10**9)
    with pytest.raises(SystemExit) as e:
        _load("40_complete_and_ship").main(api=api, sleep=lambda s: None)
    assert "not final" in str(e.value.code)
    assert not (config.RESULTS_DIR / "flagsmith_results_main_final.json").exists()


def test_script40_clean_message_without_decision(env):
    (config.RESULTS_DIR / "eval_proof_before.txt").write_text("x\nRESULT: PASS\n")
    (config.RESULTS_DIR / "decision.json").unlink()
    with pytest.raises(SystemExit) as e:
        _load("40_complete_and_ship").main(api=FakeAPI(), sleep=lambda s: None)
    assert "decision.json" in str(e.value.code) and "31_analyse" in str(e.value.code)


@pytest.mark.parametrize("decision", [{"ship": True}, {"ship": True, "reconciled": False}])
def test_script40_refuses_unreconciled_decision(env, decision):
    """C2 / R18: never Complete on a decision that was not made on reconciled counts."""
    (config.RESULTS_DIR / "eval_proof_before.txt").write_text("x\nRESULT: PASS\n")
    (config.RESULTS_DIR / "decision.json").write_text(json.dumps(decision))
    api = FakeAPI()
    with pytest.raises(SystemExit) as e:
        _load("40_complete_and_ship").main(api=api, sleep=lambda s: None)
    assert "reconcil" in str(e.value.code) and api.completed == []


@pytest.mark.parametrize("checkpoint", [None, {"completed": False}, {}])
def test_script40_refuses_partial_or_missing_replay(env, checkpoint):
    """I3: never Complete before the main replay has finished (checkpoint_main.json completed: true)."""
    (config.RESULTS_DIR / "eval_proof_before.txt").write_text("x\nRESULT: PASS\n")
    ckpt = config.RESULTS_DIR / "checkpoint_main.json"
    ckpt.unlink()
    if checkpoint is not None:
        ckpt.write_text(json.dumps(checkpoint))
    api = FakeAPI()
    with pytest.raises(SystemExit) as e:
        _load("40_complete_and_ship").main(api=api, sleep=lambda s: None)
    assert "checkpoint_main.json" in str(e.value.code) and api.completed == []


def test_sandbox_parity_phase(env, monkeypatch):
    """I1: 10 sandbox identifiers, remote eval vs recorded variant; a disagreement stops the rehearsal."""
    monkeypatch.setattr(config, "load_settings", lambda **k: NS(fs_sandbox_client_key="SBXKEY"))
    _write_ids(config.DERIVED_DIR / "identifiers_sandbox.csv")
    truth = {r["identifier"]: r["variant"] for r in csv.DictReader(open(config.DERIVED_DIR / "identifiers_sandbox.csv"))}
    s41, cli = _load("41_eval_proof"), fake_cli(truth.get)
    rows = s41.main(["--phase", "sandbox"], cli=cli)
    assert len(rows) == 10 and {r["variant"] for r in rows} == {"control", "smart"}
    assert all(c[0][1] == "rec_strategy_sbx" and c[1] == "SBXKEY" for c in cli.calls)
    assert (config.RESULTS_DIR / "eval_proof_sandbox.txt").read_text().rstrip().endswith("RESULT: PASS")
    with pytest.raises(SystemExit) as e:                       # Edge buckets differently
        s41.main(["--phase", "sandbox"], cli=fake_cli(lambda _: "control"))
    assert "stop and report" in str(e.value.code)
    assert (config.RESULTS_DIR / "eval_proof_sandbox.txt").read_text().rstrip().endswith("RESULT: FAIL")


def test_eval_identity_accepts_wrapped_shape():
    out = {"flags": {"rec_strategy": {"name": "rec_strategy", "variant": "smart", "value": "smart"}}}
    assert ship.eval_identity(lambda args, key: out, "rec_strategy", "id-1", "KEY") == "smart"
