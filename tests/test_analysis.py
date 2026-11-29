"""Tests for replay_lab.analysis: all offline, with fakes and synthetic mirrors / logs."""
import itertools
import json
import time

import numpy as np
import pandas as pd
import pytest

from replay_lab import analysis, config
from replay_lab.policies import BTSReplica
from replay_lab.stats import ArmStats, flagsmith_inference


def results_for(c: ArmStats, t: ArmStats, key="smart", as_of="2026-11-29T10:00:00Z", inference=True):
    inf = flagsmith_inference(c, t) if inference else None
    return {"as_of": as_of, "is_final": False, "payload": {"srm_p_value": None, "metrics": [{
        "metric_id": 1,
        "variants": {"control": {"n": c.n, "sum": c.sum, "sum_squares": c.sum_squares},
                     key: {"n": t.n, "sum": t.sum, "sum_squares": t.sum_squares}},
        "inference": {key: inf}}], "exposures_timeseries": None}}


def block_mirror(n_blocks=20, per_arm=100, c_rate=0.1, t_rates=None, key="smart"):
    """Deterministic mirror: each 10-minute block has `per_arm` rows per arm with exact click counts."""
    t_rates = t_rates or [c_rate] * n_blocks
    start, rows = pd.Timestamp("2019-11-24", tz="UTC"), []
    for b in range(n_blocks):
        for variant, rate in (("control", c_rate), (key, t_rates[b])):
            for i in range(per_arm):
                rows.append({"identity_sha": f"{variant}-{b}-{i}", "campaign": "all", "row_id": len(rows),
                             "ts_logged": (start + pd.Timedelta(minutes=10 * b, seconds=i)).isoformat(),
                             "position": 1, "item_id": 0, "variant": variant,
                             "click": int(i < round(rate * per_arm)), "sent_at": ""})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- refresh
class FakeAPI:
    def __init__(self, statuses, results):
        self.statuses, self.results, self.refreshes = list(statuses), list(results), 0

    def refresh_results(self, env, exp):
        self.refreshes += 1
        return self.statuses.pop(0)

    def get_results(self, env, exp):
        return self.results.pop(0) if len(self.results) > 1 else self.results[0]


@pytest.fixture
def results_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RESULTS_DIR", tmp_path / "results")
    return tmp_path / "results"


def test_refresh_waits_on_429(results_dir):
    old = {"as_of": "t0", "payload": {"metrics": []}}
    new = {"as_of": "2026-11-29T10:00:00Z", "payload": {"metrics": []}}
    api = FakeAPI([429, 429, 202], [old, old, new])
    sleeps = []
    out = analysis.refresh_and_wait(api, "env", 1, sleep=sleeps.append, run="main")
    assert out["payload"] and api.refreshes == 3
    assert sleeps[:2] == [60, 60] and sleeps[2:] == [30]
    saved = list(results_dir.glob("flagsmith_results_main_*.json"))
    assert len(saved) == 1 and json.loads(saved[0].read_text())["as_of"] == new["as_of"]


def test_refresh_times_out(results_dir):
    stale = {"as_of": "t0", "payload": {}}
    with pytest.raises(TimeoutError):
        analysis.refresh_and_wait(FakeAPI([202], [stale]), "env", 1, timeout_s=90, sleep=lambda s: None)


def test_refresh_handles_null_previous_results(results_dir):
    new = {"as_of": "t1", "payload": {"metrics": []}}
    out = analysis.refresh_and_wait(FakeAPI([202], [None, None, new]), "env", 1, sleep=lambda s: None)
    assert out["as_of"] == "t1"


# ---------------------------------------------------------------- extraction
def test_extract_arms_null_results():
    assert analysis.extract_arms(None, "smart") is None
    assert analysis.extract_arms({"payload": {"metrics": []}}, "smart") is None
    assert analysis.extract_arms({"payload": None}, "smart") is None
    assert analysis.extract_inference(None, "smart") is None


def test_extract_arms_and_inference():
    c, t = ArmStats(1000, 100, 100), ArmStats(1000, 130, 130)
    res = results_for(c, t)
    assert analysis.extract_arms(res, "smart") == (c, t)
    assert analysis.extract_inference(res, "smart")["lift"] == pytest.approx(0.3)
    assert analysis.extract_inference(results_for(c, t, inference=False), "smart") is None


# ---------------------------------------------------------------- reconcile
def test_reconcile_matches_and_flags_mismatch():
    mirror = block_mirror(n_blocks=4, per_arm=100, c_rate=0.1)        # 400 identities per arm, 40 clicks
    good = results_for(ArmStats(400, 40, 40), ArmStats(400, 40, 40))
    r = analysis.reconcile(good, mirror, "smart")
    assert r["n_match"] and r["clicks_match"] and r["mirror"]["smart"] == {"n": 400, "sum": 40}
    bad = results_for(ArmStats(400, 40, 40), ArmStats(300, 40, 40))
    assert analysis.reconcile(bad, mirror, "smart")["n_match"] is False
    bad2 = results_for(ArmStats(400, 40, 40), ArmStats(400, 50, 50))
    r2 = analysis.reconcile(bad2, mirror, "smart")
    assert r2["n_match"] and r2["clicks_match"] is False
    assert analysis.reconcile(None, mirror, "smart")["n_match"] is False


def test_reconcile_clicks_tolerance_is_max_of_half_percent_and_one_click():
    """Ruling R20: per arm, |mirror - flagsmith| clicks <= max(0.5% relative, 1 click)."""
    mirror = block_mirror(n_blocks=4, per_arm=100, c_rate=0.1)        # 40 clicks per arm
    one_off = results_for(ArmStats(400, 40, 40), ArmStats(400, 41, 41))     # 2.4% but 1 click: OK
    assert analysis.reconcile(one_off, mirror, "smart")["clicks_match"] is True
    two_off = results_for(ArmStats(400, 40, 40), ArmStats(400, 42, 42))     # 2 clicks > max(0.21, 1)
    assert analysis.reconcile(two_off, mirror, "smart")["clicks_match"] is False
    big = block_mirror(n_blocks=40, per_arm=100, c_rate=0.1)          # 400 clicks per arm: 0.5% = 2.01
    assert analysis.reconcile(results_for(ArmStats(4000, 400, 400), ArmStats(4000, 402, 402)), big,
                              "smart")["clicks_match"] is True
    assert analysis.reconcile(results_for(ArmStats(4000, 400, 400), ArmStats(4000, 403, 403)), big,
                              "smart")["clicks_match"] is False
    # identities tolerance unchanged: 0.5% relative only (402 vs 400 = 0.498% ok, 403 = 0.74% not)
    assert analysis.reconcile(results_for(ArmStats(400, 40, 40), ArmStats(402, 40, 40)), mirror, "smart")["n_match"]
    assert not analysis.reconcile(results_for(ArmStats(400, 40, 40), ArmStats(403, 40, 40)), mirror,
                                  "smart")["n_match"]


# ---------------------------------------------------------------- decide
def test_decide_requires_both_rules():
    # Flagsmith is strongly positive, but the lift is carried by a single block, so the
    # block bootstrap interval includes 0.
    t_rates = [0.8] + [0.08] * 19
    mirror = block_mirror(t_rates=t_rates)
    res = results_for(ArmStats(20000, 2000, 2000), ArmStats(20000, 2400, 2400))
    d = analysis.decide(res, mirror, "smart", 10, 200, 0)
    assert d["rule_1"] is True and d["rule_2"] is False and d["ship"] is False
    assert d["formula_matches_flagsmith"] is True
    assert set(d["srm_p"]) == {"naive_chi_squared", "block_permutation"}
    assert 0 <= d["beta_binomial"] <= 1 and "prereg_sha" in d
    assert d["reason"].startswith("rule_2 failed: bootstrap CI [")


def test_decide_ships_when_both_hold():
    mirror = block_mirror(t_rates=[0.2] * 20)                         # homogeneous: lift +100%
    res = results_for(ArmStats(2000, 200, 200), ArmStats(2000, 400, 400))
    d = analysis.decide(res, mirror, "smart", 10, 200, 0)
    assert d["rule_1"] and d["rule_2"] and d["ship"] is True and d["reason"] == "both rules passed"


def test_decide_formula_mismatch_detected():
    res = results_for(ArmStats(2000, 200, 200), ArmStats(2000, 400, 400))
    res["payload"]["metrics"][0]["inference"]["smart"]["ci_low"] += 0.01
    d = analysis.decide(res, block_mirror(t_rates=[0.2] * 20), "smart", 10, 100, 0)
    assert d["formula_matches_flagsmith"] is False


def test_decide_null_results_does_not_crash():
    d = analysis.decide(None, block_mirror(), "smart", 10, 100, 0)
    assert d["ship"] is False and d["rule_1"] is False and d["flagsmith"] is None
    assert d["reason"] == "no Flagsmith results"
    d2 = analysis.decide(results_for(ArmStats(100, 5, 5), ArmStats(100, 6, 6), inference=False),
                         block_mirror(), "smart", 10, 100, 0)
    assert d2["ship"] is False and d2["formula_matches_flagsmith"] is False
    assert d2["reason"].startswith("Flagsmith inference null")


# ---------------------------------------------------------------- A/A study
def synthetic_mirror(n_rows, n_blocks, block_effect=0.0, seed=0):
    rng = np.random.default_rng(seed)
    blk = rng.integers(0, n_blocks, n_rows)
    p = 0.05 * np.exp(block_effect * rng.standard_normal(n_blocks))[blk]
    ts = pd.Timestamp("2019-11-24", tz="UTC") + pd.to_timedelta(blk * 600 + rng.integers(0, 600, n_rows), unit="s")
    return pd.DataFrame({"ts_logged": ts.map(lambda t: t.isoformat()), "click": (rng.random(n_rows) < p).astype(int),
                         "variant": np.where(rng.random(n_rows) < 0.5, "control", "smart")})


def test_aa_study_fast_and_calibrated_for_iid_blocks():
    m = synthetic_mirror(50_000, 1000)
    t0 = time.perf_counter()
    out = analysis.aa_study(m, runs=1000, seed=1)
    assert time.perf_counter() - t0 < 10
    assert out["valid_runs"] == 1000 and sum(out["chance_hist"]) == 1000
    assert out["share_ci_low_gt0"] < 0.06                    # about 2.5% one-sided
    assert 0.8 < out["sd_ratio"] < 1.5                       # no block effect: roughly 1 (block sizes vary a bit)
    assert out["inflation"] == pytest.approx(out["sd_ratio"] ** 2)


def test_aa_study_detects_block_clustering():
    m = synthetic_mirror(50_000, 300, block_effect=0.8)
    out = analysis.aa_study(m, runs=1000, seed=1)
    assert out["sd_ratio"] > 2 and out["share_ci_low_gt0"] > 0.1


def test_aa_study_writes_json(tmp_path):
    analysis.aa_study(synthetic_mirror(5000, 50), runs=50, seed=0, path=tmp_path / "aa.json")
    assert "share_ci_low_gt0" in json.loads((tmp_path / "aa.json").read_text())


def volume_mirror(share_control, seed=0, n_blocks=300):
    """Blocks whose traffic varies ~10x; each row is control with probability `share_control`."""
    rng = np.random.default_rng(seed)
    vol = rng.integers(20, 200, n_blocks)
    blk = np.repeat(np.arange(n_blocks), vol)
    ts = pd.Timestamp("2019-11-24", tz="UTC") + pd.to_timedelta(blk * 600, unit="s")
    return pd.DataFrame({"ts_logged": ts.map(lambda t: t.isoformat()), "click": 0,
                         "variant": np.where(rng.random(len(blk)) < share_control, "control", "smart")})


def test_srm_sign_flip_flags_real_skew_not_volume_swings():
    assert analysis.srm_block_permutation_p(volume_mirror(0.5), "smart", 10, runs=1000) > 0.01
    assert analysis.srm_block_permutation_p(volume_mirror(0.53), "smart", 10, runs=1000) < 0.01


# ---------------------------------------------------------------- validation
def replica_for(K, probs):
    """BTSReplica with the same item distribution in every hour bucket / position of the window."""
    hours = pd.date_range("2019-11-24", "2019-12-01", freq="1h", tz="UTC")
    df = pd.DataFrame([{"bucket": h, "position": p, "item_id": i, "freq": probs[i]}
                       for h, p, i in itertools.product(hours, (1, 2, 3), range(K))])
    return BTSReplica.from_frame(df, K, 1)


@pytest.fixture
def prereg_ok(monkeypatch):
    monkeypatch.setattr(analysis.guards, "require_prereg", lambda: None)


def test_validation_v3_fails_when_ipw_ci_includes_random(planted, prereg_ok, tmp_path):
    con, fx = planted
    uniform = replica_for(8, np.full(8, 1 / 8))                       # IPW of a uniform policy == random CTR
    fs = results_for(ArmStats(5000, 150, 150), ArmStats(5000, 160, 160), key="bts_replica")
    rep = analysis.validation_report(con, fs, uniform, 200, 0, out_dir=tmp_path)
    assert rep["V3"]["passed"] is False
    assert rep["ipw_bts"]["est"] == pytest.approx(rep["ctr_random_pooled"]["est"])
    assert rep["V1"]["label"] == "descriptive" and rep["V1"]["passed"] in (True, False)
    assert rep["flagsmith_bts_ctr"]["est"] == pytest.approx(0.032)
    assert (tmp_path / "validation.json").exists() and (tmp_path / "validation_chart.png").stat().st_size > 1000


def test_validation_v3_passes_for_clearly_better_policy(planted, prereg_ok, tmp_path):
    con, fx = planted
    best = np.zeros(8)
    best[3] = 1.0                                                     # always shows the 5x-CTR item
    rep = analysis.validation_report(con, None, replica_for(8, best), 200, 0, out_dir=tmp_path)
    assert rep["V3"]["passed"] is True and rep["V2"]["passed"] is False
    assert rep["ipw_bts"]["est"] > 2 * rep["ctr_random_pooled"]["est"]
    assert rep["V1"]["passed"] is None and rep["flagsmith_bts_ctr"] is None


def test_validation_requires_prereg(planted, monkeypatch, tmp_path):
    from replay_lab.guards import PreregRequired
    def deny():
        raise PreregRequired("no tag")
    monkeypatch.setattr(analysis.guards, "require_prereg", deny)
    with pytest.raises(PreregRequired):
        analysis.validation_report(planted[0], None, replica_for(8, np.full(8, 1 / 8)), 10, 0, out_dir=tmp_path)


def test_wilson_interval():
    lo, hi = analysis.wilson_interval(50, 1000)
    assert lo == pytest.approx(0.0381, abs=2e-4) and hi == pytest.approx(0.0653, abs=2e-4)


def test_helpers_enforce_prereg_guard(planted, monkeypatch):
    from replay_lab.guards import PreregRequired
    monkeypatch.setattr("replay_lab.guards.prereg_tagged", lambda *_: False)
    with pytest.raises(PreregRequired):
        analysis._block_counts(planted[0], "random", ["all"], config.VAL_START, config.VAL_END)
    with pytest.raises(PreregRequired):
        analysis._ipw_numerator(planted[0], {}, config.VAL_START, config.VAL_END)


def test_pooled_ipw_two_campaigns_with_different_k(tmp_path, monkeypatch, prereg_ok):
    """Uniform replicas (pi = 1/K_c) make K_c * pi = 1, so pooled IPW must equal the pooled random CTR."""
    from replay_lab import data
    from tests.fixtures.make_obd_fixture import make_obd_fixture
    monkeypatch.setattr(config, "PARQUET_DIR", tmp_path / "parquet")
    fx = make_obd_fixture(tmp_path / "obd", rows_per_day=3000, ctr=0.1, campaigns=("all", "men"), seed=3)
    for pol, c in itertools.product(("random", "bts"), ("all", "men")):
        data.csv_to_parquet(fx.csv(pol, c), data.parquet_path(pol, c), pol, c)
    con = data.connect()
    reps = {c: replica_for(config.CAMPAIGNS[c], np.full(config.CAMPAIGNS[c], 1 / config.CAMPAIGNS[c]))
            for c in ("all", "men")}
    rep = analysis.validation_report(con, None, reps, 100, 0, out_dir=tmp_path)
    clicks = sum(fx.frames[("random", c)]["click"].sum() for c in reps)
    rows = sum(len(fx.frames[("random", c)]) for c in reps)
    assert rep["campaigns_pooled"] == ["all", "men"] and "pooling_note" in rep
    assert rep["ctr_random_pooled"]["est"] == pytest.approx(clicks / rows)
    assert rep["ipw_bts"]["est"] == pytest.approx(clicks / rows)


def test_wait_for_final_retries_refresh_after_429_then_stops():
    class API:
        def __init__(self):
            self.codes, self.refreshes, self.gets = [429, 202], 0, 0

        def refresh_results(self, env, exp):
            self.refreshes += 1
            return self.codes.pop(0)

        def get_results(self, env, exp):
            self.gets += 1
            return {"as_of": "t", "is_final": self.gets >= 4}
    api = API()
    assert analysis.wait_for_final(api, "env", 1, sleep=lambda s: None)["is_final"]
    assert api.refreshes == 2  # 429 retried once, then no more refreshes after the 202


def test_wait_for_final_reraises_unexpected_refresh_error():
    from replay_lab.flagsmith_api import FlagsmithAPIError

    class API:
        def get_results(self, env, exp):
            return {"is_final": False}

        def refresh_results(self, env, exp):
            raise FlagsmithAPIError(500, "boom")
    with pytest.raises(FlagsmithAPIError):
        analysis.wait_for_final(API(), "env", 1, sleep=lambda s: None)
