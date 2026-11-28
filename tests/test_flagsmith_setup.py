"""Setup/start library tests: fake CLI, fake API, tmp paths. No network, no real .env."""
import json
import stat
import subprocess
from types import SimpleNamespace as NS

import pytest

from replay_lab import flagsmith_setup as fsu
from replay_lab.artifacts import canonical_ranker_params, ranker_params_sha256, write_json
from replay_lab.flagsmith_api import FlagsmithAPIError

SECTION1 = "## 1. Question\n- **H1:** smart beats random.\n- **H0:** no difference.\n\n## 2. Data\n"
ART = {"all": {"scores": [0.123456789, 0.2], "m": 1.5, "use_affinity": True}}


# ---- write_env_keys ----
def test_write_env_keys_creates_replaces_and_chmods(tmp_path):
    env = tmp_path / ".env"
    fsu.write_env_keys(env, {"FS_A": "one"})
    assert env.read_text() == "FS_A=one\n" and stat.S_IMODE(env.stat().st_mode) == 0o600
    env.write_text("# c\nKEEP=1\nFS_A=old\n")
    env.chmod(0o644)
    fsu.write_env_keys(env, {"FS_A": "new", "FS_B": "two"})
    assert env.read_text() == "# c\nKEEP=1\nFS_A=new\nFS_B=two\n"
    assert stat.S_IMODE(env.stat().st_mode) == 0o600


# ---- flag value ----
def test_ranker_params_flag_value_is_canonical_plus_sha():
    v = json.loads(fsu.ranker_params_flag_value(ART))
    sha = v.pop("sha256")
    assert sha == ranker_params_sha256(ART)
    assert json.dumps(v, sort_keys=True, separators=(",", ":")) == canonical_ranker_params(ART)
    assert len(fsu.ranker_params_flag_value(ART).encode()) <= 20_000


def test_ranker_params_flag_value_too_big():
    big = {"all": {"scores": [0.123456] * 3000, "m": 1.0, "use_affinity": False}}
    with pytest.raises(ValueError):
        fsu.ranker_params_flag_value(big)


# ---- git / PREREG ----
def _git(repo, *a):
    subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path):
    r = tmp_path / "repo"
    r.mkdir()
    _git(r, "init", "-q")
    _git(r, "config", "user.email", "t@t")
    _git(r, "config", "user.name", "t")
    return r


def test_prereg_commit_sha_comes_from_the_tag_only(repo):
    """(iv): no fallback to the last PREREG.md commit; the hypothesis SHA is the tagged commit."""
    assert fsu.prereg_commit_sha(repo) is None
    (repo / "PREREG.md").write_text("a")
    _git(repo, "add", "."); _git(repo, "commit", "-qm", "p")
    assert fsu.prereg_commit_sha(repo) is None                 # committed but not tagged
    first = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    (repo / "x").write_text("b")
    _git(repo, "add", "."); _git(repo, "commit", "-qm", "q")
    _git(repo, "tag", "prereg")
    (repo / "PREREG.md").write_text("c")
    _git(repo, "add", "."); _git(repo, "commit", "-qm", "r")
    assert fsu.prereg_commit_sha(repo) != first      # tag commit (q) wins over PREREG.md log (r)
    assert fsu.prereg_commit_sha(repo) == subprocess.run(
        ["git", "-C", str(repo), "rev-list", "-n1", "prereg"], capture_output=True, text=True).stdout.strip()


def test_prereg_params_sha_parse(tmp_path):
    p = tmp_path / "PREREG.md"
    assert fsu.prereg_params_sha(p) is None
    sha = "a" * 64
    p.write_text(f"- **Artifact:** SHA-256 `{'b'*64}`.\n- **`smart_ranker_params` (Flagsmith remote config) "
                 f"SHA-256:** `{sha}` (over the canonical\n")
    assert fsu.prereg_params_sha(p) == sha


# ---- CLI wrapper ----
def test_run_cli_parses_json_and_hides_args_on_error(monkeypatch):
    calls = []

    def fake_run(cmd, **kw):
        calls.append((cmd, kw))
        return NS(returncode=0, stdout='{"id": 3}', stderr="")
    monkeypatch.setattr(subprocess, "run", fake_run)
    assert fsu.run_cli(["project", "create", "p", "--json"], api_key="K") == {"id": 3}
    assert calls[0][0][0] == "flagsmith" and calls[0][1]["env"]["FLAGSMITH_API_KEY"] == "K"
    monkeypatch.setattr(subprocess, "run", lambda c, **k: NS(returncode=1, stdout="", stderr="boom"))
    with pytest.raises(RuntimeError) as e:
        fsu.run_cli(["environment", "key", "create", "e", "-e", "SECRETCLIENT"], api_key="K")
    assert "SECRETCLIENT" not in str(e.value) and "K" != str(e.value)


# ---- setup with fakes ----
class FakeCLI:
    """Fake `flagsmith` CLI v2 with the verified --json shapes: list commands print bare arrays;
    projects are {id, name, organisation}; environments {id, name, api_key (client key), project};
    `environment key create` prints {id, key, name, active, created_at, expires_at}."""

    def __init__(self, bad_env_create=False, list_failures=0, list_error="flagsmith project list failed (exit 1): 502"):
        self.calls = []
        self.n = 0
        self.projects, self.envs, self.bad_env_create = [], [], bad_env_create
        self.list_failures, self.list_error = list_failures, list_error

    def __call__(self, args):
        self.calls.append(list(args))
        self.n += 1
        if args[1:2] == ["list"] and self.list_failures:
            self.list_failures -= 1
            raise RuntimeError(self.list_error)
        if args[:2] == ["project", "list"]:
            return list(self.projects)
        if args[:2] == ["environment", "list"]:
            return list(self.envs)
        if args[:2] == ["project", "create"]:
            self.projects.append({"id": 11, "name": args[2], "organisation": 1})
            return dict(self.projects[-1])
        if args[:2] == ["environment", "create"]:
            env = {"id": 20 + len(self.envs), "name": args[2], "api_key": f"CLIENT-{args[2]}", "project": 11}
            self.envs.append(env)
            return {} if self.bad_env_create else dict(env)
        if args[:3] == ["environment", "key", "create"]:
            return {"id": 3, "key": f"ser.SERVER-{args[3]}", "name": "replay", "active": True,
                    "created_at": "2026-11-28T00:00:00Z", "expires_at": None}
        return {}


class FakeAPI:
    def __init__(self, conflict=False):
        self.features, self.exps, self.sets, self.conflict = {}, {}, [], conflict
        self.created = []

    def get_feature(self, project_id, name):
        if name not in self.features:
            raise LookupError(name)
        return self.features[name]

    def add_feature(self, name, variant=None):
        self.features[name] = {"id": 100 + len(self.features), "name": name, "multivariate_options": (
            [{"id": 500 + len(self.features), "key": variant}] if variant else [])}

    warehouses_existing = []
    fail_experiment = False
    metric_calls = 0
    tested = []

    def list_warehouses(self, env): return list(self.warehouses_existing)
    def create_flagsmith_warehouse(self, env): return {"id": 7}
    def test_warehouse(self, env, wid): self.tested.append(wid)

    def create_metric(self, env, name, event, description=""):
        self.metric_calls += 1
        return {"id": 9}

    def create_experiment(self, env, feature_id, name, hypothesis, metric_id, option_id, allocation=50.0):
        if self.fail_experiment:
            raise FlagsmithAPIError(500, "boom")
        if self.conflict:
            raise FlagsmithAPIError(409, "exists")
        self.created.append({"env": env, "feature_id": feature_id, "hypothesis": hypothesis})
        return {"id": 1000 + len(self.created)}

    def list_experiments(self, env):
        done = [{"id": 1, "status": "completed", "feature": {"id": f["id"]}} for f in self.features.values()]
        return done + [{"id": 4242, "status": "draft", "feature": {"id": f["id"]}} for f in self.features.values()]

    def set_feature_value(self, env, feature_id, value): self.sets.append((env, feature_id, value))


class CLIWithFeatures(FakeCLI):
    """Feature/variant CLI calls also register the feature in the fake API."""
    def __init__(self, api, **kw):
        super().__init__(**kw)
        self.api = api

    def __call__(self, args):
        out = super().__call__(args)
        if args[:2] == ["feature", "create"]:
            self.api.add_feature(args[2])
        if args[:3] == ["feature", "variant", "add"]:
            self.api.features[args[3]]["multivariate_options"].append(
                {"id": 900 + self.n, "key": args[args.index("--key") + 1]})
        return out


def _setup(tmp_path, api=None, repo=None, with_ranker=True, prereg_sha_in_file=True, cli=None, ids_extra=None):
    api = api or FakeAPI()
    cli = cli or CLIWithFeatures(api)
    arts = tmp_path / "artifacts"
    arts.mkdir(exist_ok=True)
    if with_ranker:
        (arts / "smart_ranker.json").write_text(json.dumps(ART))
        prereg = tmp_path / "PREREG.md"
        sha = ranker_params_sha256(ART) if prereg_sha_in_file else "0" * 64
        prereg.write_text(SECTION1 + f"- **`smart_ranker_params` (Flagsmith remote config) SHA-256:** `{sha}` x\n")
    if ids_extra:
        write_json(arts / "flagsmith_ids.json", ids_extra)
    env = tmp_path / ".env"
    logs = []
    ids = fsu.run_setup(api_key="APIK", org="org", env_path=env, ids_path=arts / "flagsmith_ids.json",
                        artifacts_dir=arts, prereg_path=tmp_path / "PREREG.md", api=api, cli=cli,
                        repo=repo, log=logs.append, only=None)
    return ids, api, cli, env, logs, arts


@pytest.fixture
def prereg_repo(repo):
    (repo / "PREREG.md").write_text("a")
    _git(repo, "add", "."); _git(repo, "commit", "-qm", "p"); _git(repo, "tag", "prereg")
    return repo


def test_setup_full_flow(tmp_path, prereg_repo):
    ids, api, cli, env, logs, arts = _setup(tmp_path, repo=prereg_repo)
    text = env.read_text()
    assert "FS_EXPERIMENT_CLIENT_KEY=CLIENT-experiment" in text and "FS_SANDBOX_SERVER_KEY=ser.SERVER-sandbox" in text
    assert "FS_PROJECT_ID=11" in text and stat.S_IMODE(env.stat().st_mode) == 0o600
    joined = "\n".join(logs) + json.dumps(ids)
    assert "CLIENT-" not in joined and "SERVER-" not in joined and "wrote FS_EXPERIMENT_CLIENT_KEY to .env" in joined
    assert ids["project_id"] == 11 and set(ids["environments"]) == {"experiment", "validation", "sandbox"}
    assert set(ids["environments"]["experiment"]["experiments"]) == {"main"}
    assert set(ids["environments"]["validation"]["experiments"]) == {"validation", "aa"}
    assert set(ids["environments"]["sandbox"]["experiments"]) == {"sandbox"}
    main = ids["environments"]["experiment"]["experiments"]["main"]
    assert main["variant_key"] == "smart" and main["option_id"] and main["feature_id"]
    sbx = ids["environments"]["sandbox"]["experiments"]["sandbox"]
    assert sbx["variant_key"] == "smart"
    assert ids["environments"]["experiment"]["warehouse_id"] == 7 and ids["environments"]["experiment"]["metric_id"] == 9
    sha = subprocess.run(["git", "-C", str(prereg_repo), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    hyp = next(c["hypothesis"] for c in api.created if c["env"] == "CLIENT-experiment")
    assert hyp == f"- **H1:** smart beats random.\n- **H0:** no difference. (PREREG commit {sha})"
    assert len(api.sets) == 1 and api.sets[0][0] == "CLIENT-experiment"
    assert json.loads(api.sets[0][2])["sha256"] == ranker_params_sha256(ART)
    assert any("wait" in l and "5 minutes" in l for l in logs)
    assert json.loads((arts / "flagsmith_ids.json").read_text()) == ids
    assert "rec_strategy_sbx" in api.features and "smart_ranker_params" in api.features


def test_setup_is_idempotent_and_recovers_409(tmp_path, prereg_repo):
    _setup(tmp_path, repo=prereg_repo)
    api2 = FakeAPI(conflict=True)
    for n, f in {"rec_strategy": "smart", "validation_policy": "bts_replica", "aa_check": "random_b",
                 "rec_strategy_sbx": "smart", "smart_ranker_params": None}.items():
        api2.add_feature(n, f)
    cli2 = CLIWithFeatures(api2)
    (tmp_path / "artifacts" / "flagsmith_ids.json").unlink()      # ids lost: must recover via list
    ids, *_ = _setup(tmp_path, api=api2, repo=prereg_repo, cli=cli2)
    assert ids["environments"]["experiment"]["experiments"]["main"]["id"] == 4242
    assert not any(c[:2] in (["project", "create"], ["environment", "create"]) or c[:2] == ["feature", "create"]
                   for c in cli2.calls)
    assert not any(c[:3] == ["feature", "variant", "add"] for c in cli2.calls)


def test_setup_refuses_main_without_prereg_but_others_work(tmp_path, repo):
    ids, api, *_ = _setup(tmp_path, repo=repo, with_ranker=False)
    assert "main" not in ids["environments"]["experiment"]["experiments"]
    assert set(ids["environments"]["sandbox"]["experiments"]) == {"sandbox"}
    assert api.sets == []


def test_setup_refuses_main_with_committed_but_untagged_prereg(tmp_path, repo):
    (repo / "PREREG.md").write_text("a")
    _git(repo, "add", "."); _git(repo, "commit", "-qm", "p")
    ids, api, _, _, logs, _ = _setup(tmp_path, repo=repo)
    assert "main" not in ids["environments"]["experiment"]["experiments"]
    assert any("refusing to create the main experiment" in l and "prereg" in l and "tag" in l for l in logs)


def test_setup_raises_on_params_sha_mismatch(tmp_path, prereg_repo):
    """(iii): a ranker artifact that does not match PREREG.md is a hard error, not a log line."""
    api = FakeAPI()
    with pytest.raises(RuntimeError, match="does not match"):
        _setup(tmp_path, api=api, repo=prereg_repo, prereg_sha_in_file=False)
    assert api.sets == []


def test_setup_asserts_nonempty_variant_key(tmp_path, prereg_repo):
    api = FakeAPI()

    class BadCLI(CLIWithFeatures):
        def __call__(self, args):
            out = super().__call__(args)
            if args[:3] == ["feature", "variant", "add"]:
                self.api.features[args[3]]["multivariate_options"][-1]["key"] = ""
            return out
    with pytest.raises(AssertionError):
        _setup(tmp_path, api=api, repo=prereg_repo, cli=BadCLI(api))


# ---- start ----
class StartAPI:
    def __init__(self, status="draft"):
        self.status, self.started = status, 0

    server_started_at = None

    def get_experiment(self, env, eid):
        return {"status": self.status, "started_at": self.server_started_at if self.started or self.status == "running" else None}

    def start_experiment(self, env, eid):
        self.started += 1
        return {}


def test_start_run_polls_until_probe_ok(monkeypatch):
    ids = {"environments": {"sandbox": {"experiments": {"sandbox": {"id": 1, "feature_id": 2,
           "option_id": 3, "variant_key": "smart"}}}}}
    probes = iter([{"ok": False}, {"ok": False}, {"ok": True}])
    monkeypatch.setattr(fsu, "check_experiment_live", lambda fs, feat: next(probes))
    updates, sleeps = [], []
    fs = NS(update_environment=lambda: updates.append(1), close=lambda **k: None)
    api = StartAPI()
    out = fsu.start_run("sandbox", ids, "CK", api, fs, sleep=sleeps.append, clock=iter(range(0, 1000, 5)).__next__)
    assert api.started == 1 and len(updates) == 3 and sleeps == [15, 15] and "started_at" in out
    assert ids["environments"]["sandbox"]["experiments"]["sandbox"]["started_at"] == out["started_at"]


def test_start_run_times_out_and_skips_restart_if_running(monkeypatch):
    ids = {"environments": {"sandbox": {"experiments": {"sandbox": {"id": 1}}}}}
    monkeypatch.setattr(fsu, "check_experiment_live", lambda fs, feat: {"ok": False})
    fs = NS(update_environment=lambda: None)
    api = StartAPI(status="running")
    t = iter(range(0, 10_000, 100))
    with pytest.raises(TimeoutError):
        fsu.start_run("sandbox", ids, "CK", api, fs, sleep=lambda s: None, clock=lambda: next(t))
    assert api.started == 0


# ---- review fixes (fix round 1) ----
def test_start_run_keeps_server_started_at_on_rerun(monkeypatch):
    ids = {"environments": {"sandbox": {"experiments": {"sandbox": {"id": 1, "started_at": "OLD"}}}}}
    monkeypatch.setattr(fsu, "check_experiment_live", lambda fs, feat: {"ok": True})
    fs = NS(update_environment=lambda: None)
    api = StartAPI(status="running")                       # server has no started_at: keep ours
    assert fsu.start_run("sandbox", ids, "CK", api, fs)["started_at"] == "OLD"
    api.server_started_at = "2026-11-29T01:00:00Z"        # server value wins, and is stable
    assert fsu.start_run("sandbox", ids, "CK", api, fs)["started_at"] == "2026-11-29T01:00:00Z"
    ids2 = {"environments": {"sandbox": {"experiments": {"sandbox": {"id": 1}}}}}
    assert fsu.start_run("sandbox", ids2, "CK", StartAPI(status="running"), fs)["started_at"]


def test_failure_after_env_create_then_rerun_adopts(tmp_path, prereg_repo):
    api = FakeAPI()
    cli = CLIWithFeatures(api, bad_env_create=True)
    with pytest.raises(RuntimeError):
        _setup(tmp_path, api=api, repo=prereg_repo, cli=cli)
    cli.bad_env_create = False
    _setup(tmp_path, api=api, repo=prereg_repo, cli=cli)
    assert sum(c[:2] == ["project", "create"] for c in cli.calls) == 1
    assert sum(c[:3] == ["environment", "create", "experiment"] for c in cli.calls) == 1
    assert "FS_EXPERIMENT_CLIENT_KEY=CLIENT-experiment" in (tmp_path / ".env").read_text()


def test_ids_persisted_after_partial_failure_and_metric_not_duplicated(tmp_path, prereg_repo):
    api = FakeAPI()
    api.fail_experiment = True
    with pytest.raises(FlagsmithAPIError):
        _setup(tmp_path, api=api, repo=prereg_repo)
    saved = json.loads((tmp_path / "artifacts" / "flagsmith_ids.json").read_text())
    first_env = next(iter(saved["environments"].values()))
    assert first_env["warehouse_id"] == 7 and first_env["metric_id"] == 9 and "warehouse_created_at" in first_env
    calls_before = api.metric_calls
    api.fail_experiment = False
    _setup(tmp_path, api=api, repo=prereg_repo)
    assert api.metric_calls == calls_before + 2            # only the two envs not yet reached


def test_main_refused_when_section1_missing_or_placeholder(tmp_path, prereg_repo):
    for body in ("## 1. Question\n\n## 2. Data\n", "## 1. Question\n- {{h1}}\n## 2. Data\n"):
        (tmp_path / "PREREG.md").write_text(body)
        assert fsu.prereg_section1(tmp_path / "PREREG.md") is None
    # PREREG.md present with a placeholder section 1 (written last in the loop): main must be refused
    ids, *_ = _setup(tmp_path, repo=prereg_repo, with_ranker=False)
    assert "main" not in ids["environments"]["experiment"]["experiments"]


def test_existing_created_warehouse_is_tested_and_params_skipped_when_started(tmp_path, prereg_repo):
    api = FakeAPI()
    api.warehouses_existing = [{"id": 3, "status": "created", "created_at": "2026-11-28T00:00:00Z"}]
    api.tested = []
    started = {"project_id": 11, "environments": {"experiment": {"experiments": {"main": {
        "id": 5, "feature_id": 100, "option_id": 500, "variant_key": "smart", "started_at": "T"}}}}}
    ids, _, _, _, logs, _ = _setup(tmp_path, api=api, repo=prereg_repo, ids_extra=started)
    assert 3 in api.tested and ids["environments"]["sandbox"]["warehouse_created_at"] == "2026-11-28T00:00:00Z"
    assert api.sets == [] and any("already started" in l for l in logs)


def test_write_env_keys_replaces_export_lines_atomically(tmp_path):
    env = tmp_path / ".env"
    env.write_text("export FS_A=old\nB=1\n")
    fsu.write_env_keys(env, {"FS_A": "new"})
    assert env.read_text() == "FS_A=new\nB=1\n" and not (tmp_path / ".env.tmp").exists()
    assert stat.S_IMODE(env.stat().st_mode) == 0o600


# ---- group B: CLI list failures never fall through to create ----
def test_adopt_retries_once_then_raises_without_creating(tmp_path, prereg_repo):
    api = FakeAPI()
    cli = CLIWithFeatures(api, list_failures=2)
    logs = []
    with pytest.raises(RuntimeError, match="verify CLI"):
        fsu._adopt(cli, ["project", "list", "--organisation", "org"], "replay-lab", log=logs.append)
    assert len(cli.calls) == 2 and logs and "warning" in logs[0].lower()
    cli2 = CLIWithFeatures(api, list_failures=2)
    with pytest.raises(RuntimeError):
        _setup(tmp_path, api=api, repo=prereg_repo, cli=cli2)
    assert not any(c[1:2] == ["create"] for c in cli2.calls)


def test_adopt_retry_succeeds_and_adopts(tmp_path):
    cli = FakeCLI(list_failures=1)
    cli.projects.append({"id": 11, "name": "replay-lab", "organisation": 1})
    logs = []
    assert fsu._adopt(cli, ["project", "list", "--organisation", "org"], "replay-lab", log=logs.append)["id"] == 11
    assert len(cli.calls) == 2 and any("warning" in l.lower() for l in logs)


def test_adopt_unknown_subcommand_falls_through_with_warning():
    cli = FakeCLI(list_failures=1, list_error='flagsmith project list failed (exit 1): unknown command "list"')
    logs = []
    assert fsu._adopt(cli, ["project", "list"], "replay-lab", log=logs.append) is None
    assert len(cli.calls) == 1 and any("warning" in l.lower() for l in logs)


def test_adopt_rejects_wrapped_list_shape():
    with pytest.raises(RuntimeError, match="array"):
        fsu._adopt(lambda args: {"results": []}, ["project", "list"], "replay-lab", log=lambda m: None)


def test_existing_environment_client_key_read_from_api_key(tmp_path, prereg_repo):
    api = FakeAPI()
    cli = CLIWithFeatures(api)
    cli.projects.append({"id": 11, "name": "replay-lab", "organisation": 1})
    cli.envs.append({"id": 21, "name": "experiment", "api_key": "CLIENT-adopted", "project": 11})
    _setup(tmp_path, api=api, repo=prereg_repo, cli=cli)
    assert "FS_EXPERIMENT_CLIENT_KEY=CLIENT-adopted" in (tmp_path / ".env").read_text()
    assert not any(c[:3] == ["environment", "create", "experiment"] for c in cli.calls)
    assert not any(c[:2] == ["project", "create"] for c in cli.calls)


# ---- group C: the main hypothesis comes from the tagged PREREG.md ----
def test_setup_aborts_when_working_prereg_differs_from_tag(tmp_path, repo):
    from replay_lab.guards import PreregMismatch
    prereg = repo / "PREREG.md"
    prereg.write_text(SECTION1 + f"- **`smart_ranker_params` (Flagsmith remote config) SHA-256:** "
                                 f"`{ranker_params_sha256(ART)}` x\n")
    _git(repo, "add", "."); _git(repo, "commit", "-qm", "p"); _git(repo, "tag", "prereg")
    prereg.write_text(prereg.read_text().replace("smart beats random", "smart beats random by 50%"))
    arts = tmp_path / "artifacts"
    arts.mkdir()
    (arts / "smart_ranker.json").write_text(json.dumps(ART))
    api = FakeAPI()
    with pytest.raises(PreregMismatch):
        fsu.run_setup(api_key="APIK", org="org", env_path=tmp_path / ".env", ids_path=arts / "flagsmith_ids.json",
                      artifacts_dir=arts, prereg_path=prereg, api=api, cli=CLIWithFeatures(api), repo=repo,
                      log=lambda m: None)
    assert not any("main" in json.dumps(c) for c in api.created if c["env"] == "CLIENT-experiment")
