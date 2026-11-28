"""Tests for replay_lab.stats, checked against hand-computed values."""
import numpy as np
import pandas as pd
import pytest
from scipy.stats import norm

from replay_lab.stats import (
    Z_95, ArmStats, beta_binomial_prob, block_bootstrap_lift, block_bootstrap_mean,
    block_ids, flagsmith_inference, ipw_value, mde, power_at,
    required_n_per_arm, srm_pvalue,
)


def test_armstats_mean():
    assert ArmStats(4, 2, 2).mean == 0.5


def test_flagsmith_inference_matches_hand_calc():
    c, t = ArmStats(512, 61, 61), ArmStats(498, 80, 80)
    out = flagsmith_inference(c, t)
    assert out["lift"] == pytest.approx((80 / 498 - 61 / 512) / (61 / 512), rel=1e-9)
    se = (out["ci_high"] - out["lift"]) / Z_95
    assert out["chance_to_win"] == pytest.approx(norm.cdf(out["lift"] / se), rel=1e-9)


def test_flagsmith_inference_variance_by_hand():
    # Independent re-derivation of Var for the occurrence case (sum_squares == sum).
    c, t = ArmStats(512, 61, 61), ArmStats(498, 80, 80)
    mc, mt = 61 / 512, 80 / 498
    s2c = (61 - 61**2 / 512) / 511
    s2t = (80 - 80**2 / 498) / 497
    var = s2t / (498 * mc**2) + mt**2 * s2c / (512 * mc**4)
    out = flagsmith_inference(c, t)
    assert out["ci_high"] - out["lift"] == pytest.approx(Z_95 * var**0.5, rel=1e-9)
    assert out["lift"] - out["ci_low"] == pytest.approx(Z_95 * var**0.5, rel=1e-9)


def test_flagsmith_inference_nonbinary_values():
    # Generic revenue-like metric: values [1,2,3] control, [2,4,6] treatment.
    c, t = ArmStats(3, 6, 14), ArmStats(3, 12, 56)
    out = flagsmith_inference(c, t)
    assert out["lift"] == pytest.approx(1.0)
    # s_c^2 = (14-12)/2 = 1 ; s_t^2 = (56-48)/2 = 4 ; mc=2, mt=4
    var = 4 / (3 * 4) + 16 * 1 / (3 * 16)
    assert out["ci_high"] - out["lift"] == pytest.approx(Z_95 * var**0.5)


@pytest.mark.parametrize("c,t", [
    (ArmStats(100, 0, 0), ArmStats(100, 5, 5)),   # m_c == 0
    (ArmStats(1, 1, 1), ArmStats(100, 5, 5)),     # n_c < 2
    (ArmStats(100, 5, 5), ArmStats(1, 1, 1)),     # n_t < 2
    (ArmStats(0, 0, 0), ArmStats(0, 0, 0)),
])
def test_flagsmith_inference_degenerate_raises(c, t):
    with pytest.raises(ValueError, match="degenerate|undefined|at least 2"):
        flagsmith_inference(c, t)


def test_srm_balanced_and_skewed():
    assert srm_pvalue(10_000, 10_050) > 0.5
    assert srm_pvalue(10_000, 11_000) < 1e-3


def test_srm_exact_value():
    # chi2 = (40-50)^2/50 + (60-50)^2/50 = 4 on 1 df -> p = 0.0455
    assert srm_pvalue(40, 60) == pytest.approx(0.04550026, abs=1e-7)


def test_ipw_uniform_equals_mean():
    clicks = np.array([0, 1, 0, 0, 1])
    assert ipw_value(clicks, np.full(5, 1 / 80), 1 / 80) == pytest.approx(0.4)


def test_ipw_weights_by_hand():
    clicks = np.array([1, 1, 0])
    pi = np.array([0.5, 0.1, 0.9])
    mu = np.array([0.25, 0.5, 0.5])
    assert ipw_value(clicks, pi, mu) == pytest.approx((2.0 + 0.2) / 3)


def test_block_ids_ten_minute_blocks():
    ts = pd.Series(pd.to_datetime([
        "2019-11-27 00:00:00", "2019-11-27 00:09:59", "2019-11-27 00:10:00",
        "2019-11-27 00:25:00",
    ], utc=True))
    ids = block_ids(ts, 10)
    assert ids[0] == ids[1] != ids[2] != ids[3]
    assert ids[2] - ids[0] == 1 and ids[3] - ids[0] == 2


def test_power_round_trip():
    n = required_n_per_arm(0.0043, 1.5)
    assert power_at(n, 0.0043, 1.5) == pytest.approx(0.8, abs=0.01)
    assert mde(n, 0.0043) == pytest.approx(0.5, abs=0.01)


def test_required_n_constant():
    # (z_.95 + z_.8)^2 = (1.6449 + 0.8416)^2 = 6.1826 ; r=1.5 -> 1.5*2.5/(p*0.25)
    expected = 6.1826 * 1.5 * 2.5 / (0.01 * 0.25)
    assert required_n_per_arm(0.01, 1.5) == pytest.approx(expected, rel=1e-3)


def _clustered_df(n_blocks=200, rows_per_block=50, seed=1):
    """Within each 10-min block all rows of an arm share one click outcome."""
    rng = np.random.default_rng(seed)
    start = pd.Timestamp("2019-11-27", tz="UTC")
    rows = []
    for b in range(n_blocks):
        base = start + pd.Timedelta(minutes=10 * b)
        shared = {"control": int(rng.random() < 0.3), "treatment": int(rng.random() < 0.35)}
        for i in range(rows_per_block):
            for v in ("control", "treatment"):
                rows.append((base + pd.Timedelta(seconds=i), v, shared[v]))
    return pd.DataFrame(rows, columns=["ts_logged", "variant", "click"])


def test_block_bootstrap_wider_than_row_level_on_clustered_data():
    df = _clustered_df()
    lo_b, hi_b = block_bootstrap_lift(df, 10, 500, 7, treatment="treatment")
    # Row-level bootstrap: every row is its own block (block of 1 second-ish).
    rng = np.random.default_rng(7)
    c = df.loc[df.variant == "control", "click"].to_numpy()
    t = df.loc[df.variant == "treatment", "click"].to_numpy()
    lifts = []
    for _ in range(500):
        mc = rng.choice(c, len(c)).mean()
        mt = rng.choice(t, len(t)).mean()
        if mc > 0:
            lifts.append(mt / mc - 1)
    lo_r, hi_r = np.percentile(lifts, [2.5, 97.5])
    assert (hi_b - lo_b) > 3 * (hi_r - lo_r)
    assert lo_b < hi_b


def test_block_bootstrap_deterministic_and_skips_zero_control():
    df = _clustered_df(n_blocks=20)
    assert block_bootstrap_lift(df, 10, 100, 3, treatment="treatment") == \
        block_bootstrap_lift(df, 10, 100, 3, treatment="treatment")
    from replay_lab.stats import block_bootstrap_lift_detail
    # Control clicks only in one block out of 20: many draws have zero control clicks.
    df2 = df.copy()
    df2.loc[df2.variant == "control", "click"] = 0
    first_block = df2.ts_logged.min()
    mask = (df2.variant == "control") & (df2.ts_logged < first_block + pd.Timedelta(minutes=10))
    df2.loc[mask, "click"] = 1
    d = block_bootstrap_lift_detail(df2, 10, 200, 5, treatment="treatment")
    assert d["draws_skipped"] > 0
    assert d["draws_used"] + d["draws_skipped"] == 200


def test_block_bootstrap_lift_ignores_other_variants():
    df = _clustered_df(n_blocks=10)
    extra = df.copy(); extra["variant"] = "other"
    both = pd.concat([df, extra])
    assert block_bootstrap_lift(both, 10, 50, 1, treatment="treatment") == \
        block_bootstrap_lift(df, 10, 50, 1, treatment="treatment")


def test_block_bootstrap_mean_centered_and_clustered():
    ts = pd.Series(pd.date_range("2019-11-27", periods=1000, freq="1min", tz="UTC"))
    vals = (np.arange(1000) // 10 % 2) * 1.0   # whole blocks are all-0 or all-1
    lo, hi = block_bootstrap_mean(vals, ts, 10, 500, 0)
    assert lo < 0.5 < hi
    assert hi - lo > 0.1   # clustered: wide interval (row-level would be ~0.06)
    # Constant values -> degenerate zero-width CI at the value.
    lo, hi = block_bootstrap_mean(np.full(1000, 0.2), ts, 10, 100, 0)
    assert lo == pytest.approx(0.2) and hi == pytest.approx(0.2)


def test_beta_binomial_prob():
    # Clearly better treatment -> ~1 ; identical arms -> ~0.5
    hi = beta_binomial_prob(ArmStats(1000, 100, 100), ArmStats(1000, 200, 200), 20_000, 0)
    assert hi > 0.999
    mid = beta_binomial_prob(ArmStats(1000, 100, 100), ArmStats(1000, 100, 100), 50_000, 0)
    assert mid == pytest.approx(0.5, abs=0.01)


# ------------------------------------------------------------------ power_report (A4)
def test_power_report_fields_and_values():
    from replay_lab.stats import mde, power_at, power_report
    rep = power_report(expected_n_per_arm=14_000, p_c=0.0043, oos_lift=0.5,
                       oos_lift_ci=(0.1, 0.9))
    assert {"expected_n_per_arm", "p_c", "mde_raw", "mde_inflated", "variance_inflation",
            "oos_lift_estimate", "oos_lift_ci", "prob_decisive", "alpha",
            "prob_decisive_reference"} <= set(rep)
    assert rep["alpha"] == 0.025                                   # decision rule = two-sided 95%
    assert rep["mde_raw"] == pytest.approx(mde(14_000, 0.0043, alpha=0.025))
    assert rep["mde_raw"] > mde(14_000, 0.0043, alpha=0.05)
    assert rep["prob_decisive"] == pytest.approx(power_at(14_000, 0.0043, 1.5, alpha=0.025))
    assert rep["mde_inflated"] is None and rep["variance_inflation"] is None
    assert "pending" in rep["variance_inflation_status"]
    assert rep["oos_lift_ci"] == [0.1, 0.9]
    assert set(rep["prob_decisive_reference"]) == {"0.31", "0.43"}
    assert rep["prob_decisive_reference"]["0.43"] == pytest.approx(
        power_at(14_000, 0.0043, 1.43, alpha=0.025))
    infl = power_report(14_000, 0.0043, 0.5, (0.1, 0.9), variance_inflation=2.0)
    assert infl["mde_inflated"] == pytest.approx(mde(7_000, 0.0043, alpha=0.025))
    assert infl["mde_inflated"] > rep["mde_raw"]


def test_power_report_nonpositive_lift_gives_low_power():
    from replay_lab.stats import power_report
    assert power_report(14_000, 0.0043, 0.0, (-0.1, 0.1))["prob_decisive"] == pytest.approx(0.025)
    assert power_report(14_000, 0.0043, -0.3, (-0.5, -0.1))["prob_decisive"] < 0.025


def test_flagsmith_inference_matches_live_sandbox_results():
    """Regression: live Flagsmith sandbox results (2026-11-28, experiment 1823), copied verbatim."""
    out = flagsmith_inference(ArmStats(274, 52.0, 52.0), ArmStats(251, 78.0, 78.0))
    live = {"lift": 0.6374501992031874, "ci_low": 0.13500595903086443,
            "ci_high": 1.1398944393755102, "chance_to_win": 0.9935515412901674}
    for k, v in live.items():
        assert out[k] == pytest.approx(v, abs=1e-9), k
