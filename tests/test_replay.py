"""Replay engine tests (Task 8). All Flagsmith interaction is faked; no network, no .env."""
import inspect
import json
import logging
from types import SimpleNamespace as NS

import numpy as np
import pandas as pd
import pytest

from replay_lab import config, data, replay as rp
from replay_lab.artifacts import ranker_params_sha256
from replay_lab.flagsmith_setup import ranker_params_flag_value
from replay_lab.policies import RandomPolicy, RowContext, SmartRanker
from replay_lab.replay import (Checkpoint, FlagsmithAssigner, FlagsmithSink, HashAssigner, MirrorWriter,
                               NullSink, RecordingSink, ReplayAborted, ReplayRow, RunSpec, replay)
from tests.fixtures.make_obd_fixture import make_obd_fixture

K = 10
KS = {"syn": K}
T0 = pd.Timestamp("2019-11-24", tz="UTC")
SPEC = RunSpec("t", "rec_strategy", "smart", "t-", ["syn"], "2019-11-24", "2019-12-01", "test")


def synth_rows(n=50_000, k=K, seed=0, ctr=0.1, campaign="syn"):
    """Uniform-random logging: item uniform over k, position uniform over 1..3."""
    rng = np.random.default_rng(seed)
    items, pos = rng.integers(0, k, n), rng.integers(1, 4, n)
    clicks = (rng.random(n) < ctr).astype(int)
    return [ReplayRow(campaign, i, T0 + pd.Timedelta(seconds=i), int(items[i]), int(pos[i]), int(clicks[i]), None)
            for i in range(n)]


ROWS = synth_rows()


class OutOfRange:
    """Indexing bug stand-in: proposes items that do not exist, so nothing is ever accepted."""
    name = "broken"

    def slate(self, row):
        return (K, K + 1, K + 2)


def run(tmp_path, rows=ROWS, sink=None, control=None, treatment=None, tag="r", **kw):
    sink = sink or RecordingSink()
    stats = replay(rows, SPEC, control or RandomPolicy(K, "A"), treatment or RandomPolicy(K, "B"),
                   HashAssigner("s", "smart"), sink, MirrorWriter(tmp_path / f"mirror_{tag}.csv"),
                   Checkpoint(tmp_path / f"ckpt_{tag}.json"), identifiers_path=tmp_path / f"ids_{tag}.csv",
                   k_by_campaign=KS, **kw)
    return stats, sink


def mirror_df(tmp_path, tag="r"):
    return pd.read_csv(tmp_path / f"mirror_{tag}.csv")


# ---------------------------------------------------------------- core algorithm
def test_exposure_before_conversion_and_only_on_accept(tmp_path):
    stats, sink = run(tmp_path)
    for i, (kind, ident, _) in enumerate(sink.calls):
        if kind == "conversion":
            assert sink.calls[i - 1][:2] == ("exposure", ident)
    exposures = [c for c in sink.calls if c[0] == "exposure"]
    assert stats.accepted == len(exposures) == len({c[1] for c in exposures})
    assert all(c[2] in ("control", "smart") for c in exposures)          # value = variant
    m = mirror_df(tmp_path)
    assert len(m) == stats.accepted and m["click"].sum() == sum(1 for c in sink.calls if c[0] == "conversion")
    assert stats.accepted_by_variant == m["variant"].value_counts().to_dict()
    assert stats.clicks_by_variant == m.groupby("variant")["click"].sum().to_dict()
    assert list(m.columns) == ["identity_sha", "campaign", "row_id", "ts_logged", "position", "item_id", "variant",
                               "click", "sent_at"]
    ids = pd.read_csv(tmp_path / "ids_r.csv")
    assert list(ids.columns) == ["identifier", "identity_sha", "variant"]
    assert (ids["identifier"].str.rsplit("-", n=1).str[1].astype(int) == m["row_id"]).all()   # row_id traces to the log row
    assert (ids["identity_sha"] == m["identity_sha"]).all() and ids["identifier"].str.startswith("t-").all()
    assert Checkpoint(tmp_path / "ckpt_r.json").load()["completed"] is True
    assert sink.closed


def test_prefilter_equivalent_to_no_prefilter(tmp_path):
    a, _ = run(tmp_path, tag="a", prefilter=True)
    b, _ = run(tmp_path, tag="b", prefilter=False)
    cols = ["identity_sha", "campaign", "row_id", "ts_logged", "position", "item_id", "variant", "click"]
    pd.testing.assert_frame_equal(mirror_df(tmp_path, "a")[cols], mirror_df(tmp_path, "b")[cols])
    assert a.accepted == b.accepted and a.evaluated < b.evaluated == b.scanned
    assert a.rejected_prefilter + a.evaluated == a.scanned and b.rejected_prefilter == 0


def test_acceptance_rate_close_to_one_over_k(tmp_path):
    stats, _ = run(tmp_path)
    assert stats.scanned == len(ROWS)
    assert abs(stats.accepted / stats.scanned - 1 / K) < 0.01
    assert abs(stats.evaluated / stats.scanned - (2 / K - 1 / K**2)) < 0.01   # prefilter keeps ~2/K


def test_unknown_variant_aborts(tmp_path):
    class Weird:
        def variant(self, ident):
            return "bts_replica"
    with pytest.raises(ReplayAborted, match="unexpected variant"):
        replay(ROWS[:500], SPEC, RandomPolicy(K, "A"), RandomPolicy(K, "B"), Weird(), RecordingSink(),
               MirrorWriter(tmp_path / "m.csv"), Checkpoint(tmp_path / "c.json"), k_by_campaign=KS)


def test_rows_out_of_order_raise(tmp_path):
    with pytest.raises(ValueError, match="order"):
        run(tmp_path, rows=[ROWS[1], ROWS[0]])


def test_rows_without_clicks_are_refused(tmp_path):
    r = ROWS[0]
    with pytest.raises(ValueError, match="click"):
        run(tmp_path, rows=[ReplayRow(r.campaign, r.row_id, r.ts, r.item_id, r.position, -1, None)])


# ---------------------------------------------------------------- F4: abort, checkpoint, resume
def test_replay_aborts_when_sink_disabled(tmp_path):
    sink = RecordingSink(fail_after_exposures=300)
    with pytest.raises(ReplayAborted, match="unhealthy"):
        run(tmp_path, sink=sink, flush_every=100)
    ck = Checkpoint(tmp_path / "ckpt_r.json").load()
    assert ck["completed"] is False
    m = mirror_df(tmp_path)
    delivered = [c for c in sink.calls if c[0] == "exposure"]
    # only rows whose flush succeeded are mirrored; the checkpoint points at the last of them
    assert len(m) == len(delivered) == ck["counters"]["accepted"] == ck["mirror_rows"] == 300
    assert len(pd.read_csv(tmp_path / "ids_r.csv")) == 300


def test_resume_skips_processed_rows(tmp_path):
    first = RecordingSink(fail_after_exposures=300)
    with pytest.raises(ReplayAborted):
        run(tmp_path, sink=first, flush_every=100)
    second = RecordingSink()
    stats, _ = run(tmp_path, sink=second, flush_every=100)
    sent = [c[1] for s in (first, second) for c in s.calls if c[0] == "exposure"]
    assert len(sent) == len(set(sent))                          # no identifier exposed twice
    full, _ = run(tmp_path, tag="full")
    pd.testing.assert_frame_equal(mirror_df(tmp_path).drop(columns="sent_at"),
                                  mirror_df(tmp_path, "full").drop(columns="sent_at"))
    assert stats.accepted == full.accepted and stats.scanned == full.scanned


def test_resume_truncates_rows_written_after_checkpoint(tmp_path):
    with pytest.raises(ReplayAborted):
        run(tmp_path, sink=RecordingSink(fail_after_exposures=300), flush_every=100)
    with open(tmp_path / "mirror_r.csv", "a") as f:             # simulate a crash between mirror and checkpoint
        f.write("deadbeefdeadbeef,syn,x,1,1,smart,0,x\n")
    run(tmp_path, flush_every=100)
    full, _ = run(tmp_path, tag="full")
    assert len(mirror_df(tmp_path)) == full.accepted


def test_completed_run_refuses(tmp_path):
    run(tmp_path, rows=ROWS[:2000])
    with pytest.raises(ReplayAborted, match="already completed"):
        run(tmp_path, rows=ROWS[:2000])


def test_existing_mirror_without_checkpoint_refuses(tmp_path):
    (tmp_path / "mirror_r.csv").write_text("x\n")
    with pytest.raises(ReplayAborted, match="without a checkpoint"):
        run(tmp_path, rows=ROWS[:100])


def test_acceptance_drift_aborts(tmp_path):
    """Amendment D gross guard: accepted/scanned outside [0.5/K, 1.5/K] after `guard_after` rows aborts."""
    sink = RecordingSink()
    with pytest.raises(ReplayAborted, match="acceptance"):
        run(tmp_path, sink=sink, control=OutOfRange(), treatment=OutOfRange(), guard_after=10_000)
    assert Checkpoint(tmp_path / "ckpt_r.json").load()["completed"] is False


def test_live_guard_quiet_before_threshold_and_on_healthy_runs(tmp_path):
    stats, _ = run(tmp_path, tag="ok", guard_after=10_000)       # healthy run passes the guard
    assert stats.accepted > 0
    stats, _ = run(tmp_path, tag="bad", rows=ROWS[:5000], control=OutOfRange(), treatment=OutOfRange(),
                   guard_after=10_000)                              # under the threshold: no abort
    assert stats.accepted == 0


def test_final_check_failure_leaves_run_incomplete(tmp_path):
    def bad():
        raise ReplayAborted("params changed")
    with pytest.raises(ReplayAborted, match="params changed"):
        run(tmp_path, rows=ROWS[:2000], final_check=bad)
    assert Checkpoint(tmp_path / "ckpt_r.json").load()["completed"] is False


# ---------------------------------------------------------------- amendment D offline check
def test_offline_acceptance_check_passes_for_uniform_logs():
    out = rp.offline_acceptance_check(lambda: iter(ROWS), RandomPolicy(K, "A"), RandomPolicy(K, "B"), SPEC,
                                      k_by_campaign=KS)
    assert out["ok"] and out["by_campaign"]["syn"]["rows"] == len(ROWS)
    assert abs(out["by_campaign"]["syn"]["control"] - 0.1) < 0.01


def test_offline_acceptance_check_refuses_broken_policy():
    with pytest.raises(ReplayAborted, match="acceptance"):
        rp.offline_acceptance_check(lambda: iter(ROWS), RandomPolicy(K, "A"), OutOfRange(), SPEC, k_by_campaign=KS)


def test_offline_acceptance_check_does_not_need_clicks():
    rows = [ReplayRow(r.campaign, r.row_id, r.ts, r.item_id, r.position, -1, None) for r in ROWS]
    assert rp.offline_acceptance_check(lambda: iter(rows), RandomPolicy(K, "A"), RandomPolicy(K, "B"), SPEC,
                                       k_by_campaign=KS)["ok"]


# ---------------------------------------------------------------- assigners
def _flag(variant="smart", in_exp=True, exp_id=7, experiment=True):
    return NS(variant=variant, experiment=NS(id=exp_id, in_experiment=in_exp) if experiment else None)


class FakeFS:
    def __init__(self, flag=None, env_flag=None):
        self.flag, self.env_flag, self.calls = flag, env_flag, []
        self._event_processor = NS(_refused=False)

    def get_identity_flags(self, ident):
        self.calls.append(("eval", ident))
        return NS(get_flag=lambda f: self.flag)

    def get_environment_flags(self):
        return NS(get_flag=lambda f: self.env_flag)

    def track_exposure_event(self, feature_name, identifier=None, value=None, metadata=None):
        self.calls.append(("exposure", feature_name, identifier, value, metadata))

    def track_event(self, event, identifier=None):
        self.calls.append(("event", event, identifier))

    def flush_events(self):
        self.calls.append(("flush",))

    def close(self, timeout_seconds=None):
        self.calls.append(("close", timeout_seconds))


@pytest.fixture
def fake_fs_not_live():
    return FakeFS(_flag(in_exp=False))


def test_flagsmith_assigner_raises_when_not_live(fake_fs_not_live):
    with pytest.raises(RuntimeError, match="not live"):
        FlagsmithAssigner(fake_fs_not_live, "rec_strategy").variant("x")
    with pytest.raises(RuntimeError, match="not live"):
        FlagsmithAssigner(FakeFS(_flag(experiment=False)), "rec_strategy").variant("x")


def test_flagsmith_assigner_returns_variant_and_checks_experiment_id():
    fs = FakeFS(_flag("smart", exp_id=7))
    assert FlagsmithAssigner(fs, "rec_strategy", experiment_id=7).variant("main-all-1") == "smart"
    assert fs.calls == [("eval", "main-all-1")]
    with pytest.raises(RuntimeError, match="experiment id"):
        FlagsmithAssigner(fs, "rec_strategy", experiment_id=8).variant("x")


def test_hash_assigner_deterministic_and_balanced():
    a = HashAssigner("salt", "smart")
    vs = [a.variant(f"id-{i}") for i in range(20_000)]
    assert vs == [HashAssigner("salt", "smart").variant(f"id-{i}") for i in range(20_000)]
    assert set(vs) == {"control", "smart"} and abs(vs.count("smart") / len(vs) - 0.5) < 0.02


# ---------------------------------------------------------------- Flagsmith sink
def test_flagsmith_sink_calls_sdk_with_variant_value_and_experiment_id():
    fs = FakeFS()
    sink = FlagsmithSink(fs, "rec_strategy", "rec_click", experiment_id=7)
    sink.exposure("main-all-1", "smart")
    sink.conversion("main-all-1")
    sink.flush()
    sink.close()
    assert fs.calls == [("exposure", "rec_strategy", "main-all-1", "smart", {"experiment_id": 7}),
                        ("event", "rec_click", "main-all-1"), ("flush",), ("close", 30)]
    assert sink.healthy()


def test_flagsmith_sink_unhealthy_on_refused_attribute():
    fs = FakeFS()
    sink = FlagsmithSink(fs, "f", "e", experiment_id=1)
    fs._event_processor._refused = True
    assert not sink.healthy()
    sink.close()


def test_flagsmith_sink_requires_events_enabled():
    fs = FakeFS()
    fs._event_processor = None
    with pytest.raises(RuntimeError, match="events"):
        FlagsmithSink(fs, "f", "e", experiment_id=1)


# R6: the SDK has no public "events disabled" signal, so the sink listens to the SDK's own log records.
# These are the exact format strings in flagsmith/analytics.py (6.x); pin them so an SDK upgrade that
# rewords them fails here instead of silently disabling the guard.
PINNED_FAILURES = [
    "Event buffer was full: dropped the %d oldest events",
    "Events API refused the environment key with %d, stopping event tracking",
    "Dropping %d events: failed to send",
    "Dropping %d events: %s",
    "Dropping %d events the events API failed with 500",
    "Events API rejected %d events with %d, dropping them",
    "Keeping %d events for the next send",
    "Not sending %d events: the client is closed",
    "Gave up sending events after %s seconds while closing",
]


def test_pinned_sdk_messages_exist_in_installed_sdk():
    import ast
    import flagsmith.analytics as an
    # ast merges implicit concatenation ("a," " b") into one constant, exactly what the logger receives
    consts = {n.value for n in ast.walk(ast.parse(inspect.getsource(an)))
              if isinstance(n, ast.Constant) and isinstance(n.value, str)}
    for msg in PINNED_FAILURES + [rp.SDK_RETRY_MESSAGE]:
        assert msg in consts, msg


@pytest.mark.parametrize("msg", PINNED_FAILURES)
def test_flagsmith_sink_unhealthy_on_each_pinned_sdk_message(msg):
    sink = FlagsmithSink(FakeFS(), "f", "e", experiment_id=1)
    assert sink.healthy()
    logging.getLogger("flagsmith.analytics").warning(msg, *([1] * msg.count("%")))
    assert not sink.healthy()
    sink.close()


def test_flagsmith_sink_ignores_retry_warnings_and_other_loggers():
    sink = FlagsmithSink(FakeFS(), "f", "e", experiment_id=1)
    logging.getLogger("flagsmith.analytics").warning(rp.SDK_RETRY_MESSAGE, 5, 1, 3, "status 503")
    logging.getLogger("flagsmith.flagsmith").error("Error retrieving environment document from API")
    assert sink.healthy()
    sink.close()


def test_flagsmith_sink_detects_real_sdk_401_path():
    """Drive the SDK's own status handler (no network): a 401 must flip the sink unhealthy."""
    from flagsmith.analytics import EventProcessor
    sink = FlagsmithSink(FakeFS(), "f", "e", experiment_id=1)
    EventProcessor._outcome_of(401, 3)
    assert not sink.healthy()
    sink.close()


def test_closed_sink_detaches_handler():
    sink = FlagsmithSink(FakeFS(), "f", "e", experiment_id=1)
    sink.close()
    logging.getLogger("flagsmith.analytics").warning(PINNED_FAILURES[0], 1)
    later = FlagsmithSink(FakeFS(), "f", "e", experiment_id=1)
    assert later.healthy()
    later.close()


def test_make_fs_client_config(monkeypatch):
    seen = {}
    monkeypatch.setattr(rp, "Flagsmith", lambda **kw: seen.update(kw) or "client")
    assert rp.make_fs_client("ser.x") == "client"
    epc = seen.pop("event_processor_config")
    assert epc.max_buffer_items == 2000 and epc.flush_interval_seconds == 5.0
    assert seen == {"environment_key": "ser.x", "enable_local_evaluation": True,
                    "environment_refresh_interval_seconds": 60, "enable_events": True}


# ---------------------------------------------------------------- amendment E: params from Flagsmith
ART = {"all": {"scores": [0.03, 0.01, 0.02, 0.05], "m": 2.5, "use_affinity": True},
       "men": {"scores": [0.02, 0.04, 0.01], "m": 1.0, "use_affinity": False}}


def _prereg(tmp_path, sha):
    p = tmp_path / "PREREG.md"
    p.write_text(f"- **`smart_ranker_params` SHA-256:** `{sha}`\n")
    return p


def _env_flag(value, enabled=True):
    return NS(enabled=enabled, value=value)


def test_verified_ranker_params_ok(tmp_path):
    fs = FakeFS(env_flag=_env_flag(ranker_params_flag_value(ART)))
    params = rp.verified_ranker_params(fs, ART, _prereg(tmp_path, ranker_params_sha256(ART)))
    assert set(params) == {"all", "men"}
    r = SmartRanker.from_artifact(params["all"])
    assert list(r.scores) == ART["all"]["scores"] and r.m == 2.5 and r.use_affinity


@pytest.mark.parametrize("case", ["tampered", "artifact", "prereg", "no_prereg", "disabled", "no_sha"])
def test_verified_ranker_params_mismatch_aborts(tmp_path, case):
    value = ranker_params_flag_value(ART)
    art, sha = ART, ranker_params_sha256(ART)
    if case == "tampered":
        value = value.replace("2.5", "3.5")
    elif case == "artifact":
        art = {**ART, "all": {**ART["all"], "m": 9.0}}
    elif case == "prereg":
        sha = "0" * 64
    elif case == "no_sha":
        body = json.loads(value)
        body.pop("sha256")
        value = json.dumps(body)
    prereg = tmp_path / "missing.md" if case == "no_prereg" else _prereg(tmp_path, sha)
    fs = FakeFS(env_flag=_env_flag(value, enabled=case != "disabled"))
    with pytest.raises(ReplayAborted):
        rp.verified_ranker_params(fs, art, prereg)


def test_verified_ranker_params_reads_sha_from_the_tag(tmp_path):
    """Group C: after the tag, a post-tag edit of the PREREG params SHA aborts instead of being used."""
    import subprocess

    from replay_lab.guards import PreregMismatch

    def git(*a):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=tmp_path, check=True,
                       capture_output=True)
    git("init", "-q")
    p = _prereg(tmp_path, ranker_params_sha256(ART))
    git("add", "."); git("commit", "-qm", "p"); git("tag", "prereg")
    fs = FakeFS(env_flag=_env_flag(ranker_params_flag_value(ART)))
    assert rp.verified_ranker_params(fs, ART, p)
    p.write_text(f"- **`smart_ranker_params` SHA-256:** `{'0' * 64}`\n")
    with pytest.raises(ReplayAborted, match="differs") as e:       # (iii): converted to a clean abort
        rp.verified_ranker_params(fs, ART, p)
    assert isinstance(e.value.__cause__, PreregMismatch)


def test_verified_ranker_params_non_json_flag_aborts_cleanly(tmp_path):
    fs = FakeFS(env_flag=_env_flag("pending"))
    with pytest.raises(ReplayAborted, match="not JSON"):
        rp.verified_ranker_params(fs, ART, _prereg(tmp_path, ranker_params_sha256(ART)))


def test_naive_started_at_is_utc():
    """Item 12: a timezone-naive started_at is read as UTC instead of raising TypeError."""
    rp.check_tag_before_start("2026-11-28T10:00:00+05:30", "2026-11-28T05:00:00")      # 04:30Z < 05:00Z
    with pytest.raises(ReplayAborted, match="prereg"):
        rp.check_tag_before_start("2026-11-28T10:00:00+05:30", "2026-11-28T04:00:00")


class _DocFS:
    """Fake SDK: update_environment installs a new LocalEvaluation only when the fetch succeeds."""

    def __init__(self, results):
        self.results, self._local_evaluation, self.calls = list(results), object(), 0

    def update_environment(self):
        self.calls += 1
        if self.results.pop(0):
            self._local_evaluation = object()


def test_refresh_environment_aborts_on_stale_document():
    """Item 11: the SDK swallows fetch errors and keeps the cached document; detect that and abort."""
    rp.refresh_environment(_DocFS([True]), sleep=pytest.fail)
    fs = _DocFS([False, True])                                # one transient failure is retried
    rp.refresh_environment(fs, sleep=lambda s: None)
    assert fs.calls == 2
    with pytest.raises(ReplayAborted, match="fresh environment document"):
        rp.refresh_environment(_DocFS([False, False]), sleep=lambda s: None)


def test_dry_run_uses_canonical_rounded_params():
    """Item 10: dry run builds SmartRanker from the same rounded params the live flag carries."""
    full = {c: {"scores": [0.0123456789 * (i + 1) + 1e-9 * i for i in range(k)], "m": 1.23456789,
                "use_affinity": c != "men"} for c, k in config.CAMPAIGNS.items()}
    script = _script()
    dry = script.dry_run_params(full)
    flag = json.loads(ranker_params_flag_value(full))["campaigns"]
    assert dry == flag and dry["all"]["scores"] != full["all"]["scores"]      # really rounded
    _, t_dry = script.build_policies("main", config.CAMPAIGNS, dry)
    _, t_flag = script.build_policies("main", config.CAMPAIGNS, flag)
    rng = np.random.default_rng(0)
    for i in range(200):
        c = ["all", "men", "women"][i % 3]
        aff = rng.random(config.CAMPAIGNS[c]) * (rng.random(config.CAMPAIGNS[c]) < 0.1)
        ctx = RowContext(c, f"main-{c}-{i}", T0, 1 + i % 3, aff)
        assert t_dry.slate(ctx) == t_flag.slate(ctx)


def test_tag_must_precede_experiment_start():
    rp.check_tag_before_start("2026-11-28T10:00:00+05:30", "2026-11-28T05:00:00+00:00")
    with pytest.raises(ReplayAborted, match="prereg"):
        rp.check_tag_before_start("2026-11-28T12:00:00+05:30", "2026-11-28T05:00:00+00:00")
    with pytest.raises(ReplayAborted, match="started_at"):
        rp.check_tag_before_start("2026-11-28T10:00:00+05:30", None)


# ---------------------------------------------------------------- data streaming
@pytest.fixture
def two_campaigns(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "PARQUET_DIR", tmp_path / "parquet")
    fx = make_obd_fixture(tmp_path / "obd", campaigns=("all", "men"))    # same seed -> identical ts
    for c in ("all", "men"):
        data.csv_to_parquet(fx.csv("random", c), data.parquet_path("random", c), "random", c)
    return fx


def test_iter_rows_merges_campaigns_in_order(two_campaigns, monkeypatch):
    monkeypatch.setattr("replay_lab.guards.prereg_tagged", lambda *_: True)
    rows = list(rp.iter_rows(data.connect(), ["all", "men"], "2019-11-24", "2019-12-01", with_affinity=True,
                             allow_replay_clicks=False, batch_size=7))
    assert len(rows) == 2 * two_campaigns.rows
    keys = [(r.ts, r.campaign, r.row_id) for r in rows]
    assert keys == sorted(keys) and {r.campaign for r in rows} == {"all", "men"}
    assert rows[0].ts.tzinfo is not None and str(rows[0].ts.tz) == "UTC"
    df = two_campaigns.frames[("random", "men")]
    men = [r for r in rows if r.campaign == "men"]
    alls = [r for r in rows if r.campaign == "all"]
    assert alls[0].affinity.shape == (80,) and men[0].affinity.shape == (34,)
    # the two campaign streams really interleave (merge, not concatenation)
    assert sum(a.campaign != b.campaign for a, b in zip(rows, rows[1:])) > 2
    assert [r.item_id for r in men] == df["item_id"].tolist()
    assert [r.click for r in men] == df["click"].tolist()
    assert np.allclose(men[5].affinity, df.loc[5, [f"user-item_affinity_{i}" for i in range(34)]].to_numpy(float))


def test_iter_rows_is_guarded_and_click_free_mode_is_not(two_campaigns, monkeypatch):
    from replay_lab.guards import PreregRequired
    monkeypatch.setattr("replay_lab.guards.prereg_tagged", lambda *_: False)
    with pytest.raises(PreregRequired):
        next(rp.iter_rows(data.connect(), ["all"], "2019-11-24", "2019-11-25", False, False))
    rows = list(rp.iter_rows(data.connect(), ["all"], "2019-11-24", "2019-11-25", False, False, with_click=False))
    assert rows and all(r.click == -1 and r.affinity is None for r in rows)


def test_sandbox_rows_give_known_pattern_and_full_budget(tmp_path):
    spec = rp.RUN_SPECS["sandbox"]
    rows = list(rp.sandbox_rows())
    control, treatment = rp.sandbox_policies()
    stats = replay(rows, spec, control, treatment, HashAssigner("x", spec.variant_key), NullSink(),
                   MirrorWriter(tmp_path / "m.csv"), Checkpoint(tmp_path / "c.json"),
                   k_by_campaign=rp.SANDBOX_K)
    assert 450 <= stats.accepted <= 550
    m = pd.read_csv(tmp_path / "m.csv")
    ctr = m.groupby("variant")["click"].mean()
    assert abs(ctr["control"] - 0.2) < 0.06 and abs(ctr["smart"] - 0.3) < 0.06


def test_run_specs_match_amendment_g():
    s = rp.RUN_SPECS
    assert set(s) == {"sandbox", "aa", "validation", "main"}
    assert (s["aa"].feature, s["aa"].variant_key, s["aa"].identifier_prefix, s["aa"].campaigns,
            s["aa"].start, s["aa"].end, s["aa"].env) == ("aa_check", "random_b", "aa-all-", ["all"],
                                                         "2019-11-24", "2019-11-26", "validation")
    assert (s["validation"].feature, s["validation"].variant_key, s["validation"].identifier_prefix,
            s["validation"].start, s["validation"].end) == ("validation_policy", "bts_replica", "val-all-",
                                                            "2019-11-24", "2019-12-01")
    assert (s["main"].feature, s["main"].variant_key, s["main"].identifier_prefix, s["main"].campaigns,
            s["main"].start, s["main"].end, s["main"].env) == ("rec_strategy", "smart", "main-{campaign}-",
                                                               ["all", "men", "women"], "2019-11-24",
                                                               "2019-12-01", "experiment")
    assert (s["sandbox"].env, s["sandbox"].feature) == ("sandbox", "rec_strategy_sbx")
    assert rp.identifier(s["main"], ReplayRow("men", 7, T0, 0, 1, 0, None)) == "main-men-7"


# ---------------------------------------------------------------- scripts/20_replay.py
def _script():
    import importlib.util
    from pathlib import Path
    path = Path(__file__).resolve().parent.parent / "scripts" / "20_replay.py"
    spec = importlib.util.spec_from_file_location("replay_script", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def outdirs(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RESULTS_DIR", tmp_path / "results")
    monkeypatch.setattr(config, "DERIVED_DIR", tmp_path / "derived")
    monkeypatch.setattr(config, "ARTIFACTS_DIR", tmp_path / "artifacts")
    return tmp_path


def test_script_aa_dry_run_on_fixture(planted, outdirs, monkeypatch):
    """Brief step 6 on the planted fixture (K=8, so accepted/scanned ~ 1/8; 1/80 on real data)."""
    monkeypatch.setattr("replay_lab.guards.prereg_tagged", lambda *_: True)
    monkeypatch.setattr(rp, "make_fs_client", lambda *_: pytest.fail("dry run must not build an SDK client"))
    stats = _script().main(["--experiment", "aa", "--dry-run"])
    assert stats.scanned == 2 * 6000                               # Nov 24-25 only
    assert abs(stats.accepted / stats.scanned - 1 / 8) < 0.02
    m = pd.read_csv(config.RESULTS_DIR / "mirror_aa_dryrun.csv")
    assert len(m) == stats.accepted and set(m["variant"]) == {"control", "random_b"}
    assert Checkpoint(config.RESULTS_DIR / "checkpoint_aa_dryrun.json").load()["completed"] is True
    assert (config.DERIVED_DIR / "identifiers_aa_dryrun.csv").exists()
    assert not (config.RESULTS_DIR / "checkpoint_aa.json").exists()   # dry run never touches the real run
    with pytest.raises(ReplayAborted, match="already completed"):
        _script().main(["--experiment", "aa", "--dry-run"])


def test_script_aa_dry_run_refused_before_prereg_tag(planted, outdirs, monkeypatch):
    from replay_lab.guards import PreregRequired
    monkeypatch.setattr("replay_lab.guards.prereg_tagged", lambda *_: False)
    with pytest.raises(PreregRequired):
        _script().main(["--experiment", "aa", "--dry-run"])
    assert not (config.RESULTS_DIR / "mirror_aa_dryrun.csv").exists()


def test_script_sandbox_dry_run(outdirs):
    stats = _script().main(["--experiment", "sandbox", "--dry-run"])
    assert stats.scanned == 1000 and 450 <= stats.accepted <= 550


def test_script_main_live_requires_prereg_first(outdirs, monkeypatch):
    from replay_lab.guards import PreregRequired
    monkeypatch.setattr("replay_lab.guards.prereg_tagged", lambda *_: False)
    monkeypatch.setattr(rp, "make_fs_client", lambda *_: pytest.fail("no client before the prereg check"))
    with pytest.raises(PreregRequired):
        _script().main(["--experiment", "main"])


def test_script_main_live_warns_when_code_changed_since_prereg(outdirs, monkeypatch, capsys):
    """Group C item 8: a code change after the tag is a loud warning, not an abort."""
    from replay_lab import guards
    from replay_lab.artifacts import write_json
    monkeypatch.setattr(guards, "require_prereg", lambda: None)
    monkeypatch.setattr(rp, "check_tag_before_start", lambda *a: None)
    monkeypatch.setattr(rp, "prereg_tag_time", lambda *a: "T")
    seen = []
    monkeypatch.setattr(guards, "code_changed_since_prereg", lambda *a: seen.append(1) or True)
    write_json(config.ARTIFACTS_DIR / "flagsmith_ids.json",
               {"environments": {"experiment": {"experiments": {"main": {"id": 1, "started_at": "S"}}}}})

    class Stop(Exception):
        pass
    monkeypatch.setattr(config, "load_settings", lambda **k: (_ for _ in ()).throw(Stop()))
    with pytest.raises(Stop):
        _script().main(["--experiment", "main"])
    assert seen == [1]


class HashFS(FakeFS):
    """Fake SDK client whose identity flags split 50/50 by hash, inside experiment 11."""

    def get_identity_flags(self, ident):
        v = HashAssigner("fs", "random_b").variant(ident)
        return NS(get_flag=lambda f: _flag(v, exp_id=11))


def test_script_aa_live_path_with_fake_client(planted, outdirs, monkeypatch):
    from replay_lab.artifacts import write_json
    monkeypatch.setattr("replay_lab.guards.prereg_tagged", lambda *_: True)
    write_json(config.ARTIFACTS_DIR / "flagsmith_ids.json",
               {"environments": {"validation": {"experiments": {"aa": {"id": 11}}}}})
    monkeypatch.setattr(config, "load_settings",
                        lambda required=None, **_: NS(**{k.lower(): "ser.fake" for k in required}))
    fs = HashFS()
    monkeypatch.setattr(rp, "make_fs_client", lambda key: fs if key == "ser.fake" else pytest.fail(key))
    stats = _script().main(["--experiment", "aa"])
    exposures = [c for c in fs.calls if c[0] == "exposure"]
    assert len(exposures) == stats.accepted and all(c[1] == "aa_check" and c[4] == {"experiment_id": 11}
                                                    for c in exposures)
    assert sum(c[0] == "event" for c in fs.calls) == sum(stats.clicks_by_variant.values())
    assert fs.calls[-1][0] == "close" and (config.RESULTS_DIR / "checkpoint_aa.json").exists()


def test_guard_failure_on_first_row_leaves_no_checkpoint(tmp_path):
    """M4: a guard that raises while the first row is read (PreregRequired) must not leave a stray checkpoint."""
    from replay_lab.guards import PreregRequired

    def rows():
        raise PreregRequired("no tag")
        yield
    with pytest.raises(PreregRequired):
        run(tmp_path, rows=rows())
    assert not (tmp_path / "ckpt_r.json").exists() and not (tmp_path / "mirror_r.csv").exists()
