"""Statistics library for Replay Lab (spec section 10.3, power spec section 7.1).

Everything here is pure numpy/pandas/scipy and is a *cross-check* of what
Flagsmith reports (Flagsmith results are the source of truth).

Formulas implemented
--------------------
Flagsmith inference (delta method on the ratio of means), per arm
    m   = sum / n
    s2  = (sum_squares - sum^2 / n) / (n - 1)           (sample variance)
and for control c and treatment t
    Var  = s2_t / (n_t * m_c^2)  +  m_t^2 * s2_c / (n_c * m_c^4)
    lift = (m_t - m_c) / m_c
    CI   = lift +/- z * sqrt(Var),  z = Phi^-1(0.975) = 1.959964  (not the rounded 1.96)
    chance_to_win = Phi(lift / sqrt(Var))               (Phi = standard normal CDF)

SRM: chi-squared goodness of fit of (n_c, n_t) against the expected split, df=1.

Block bootstrap: rows are grouped into time blocks of `block_minutes`
(floor of the timestamp); whole blocks are resampled with replacement so that
within-block correlation (bursty traffic, shared outcomes) is preserved.

IPW (inverse propensity weighting) value of a target policy pi under logging
policy mu:  V = mean_i( click_i * pi_i / mu_i ).

Power (one-sided alpha, ratio r = p_t / p_c):
    n = (z_{1-alpha} + z_{1-beta})^2 * r (1 + r) / (p_c (r - 1)^2)
    power(n) = Phi( sqrt(n p_c (r-1)^2 / (r (1+r))) - z_{1-alpha} )   (inverse of the above)
MDE is the smallest relative lift r-1 with power >= target, found by bisection.

Power report (spec 7.1): expected accepted rows per arm, raw MDE, MDE with the required n
inflated by a variance factor f (the same as having n/f rows), and the power at the
out-of-sample lift estimate (`prob_decisive`).

Beta-Binomial cross-check: P(p_t > p_c) with Beta(1,1) priors by Monte Carlo.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.stats import chi2, norm

Z_95 = float(norm.ppf(0.975))  # Flagsmith's exact multiplier; 1.96 misses its live CI by ~1e-5


@dataclass(frozen=True)
class ArmStats:
    """Sufficient statistics of one arm: count, sum and sum of squares of the metric."""
    n: int
    sum: float
    sum_squares: float

    @property
    def mean(self) -> float:
        return self.sum / self.n

    @property
    def variance(self) -> float:
        """Sample variance s2 = (sum_squares - sum^2/n) / (n-1)."""
        return (self.sum_squares - self.sum**2 / self.n) / (self.n - 1)


def flagsmith_inference(control: ArmStats, treatment: ArmStats) -> dict[str, float]:
    """Reproduce Flagsmith's lift, 95% CI and chance-to-win (see module docstring).

    Raises ValueError for inputs where the formula is undefined: fewer than 2
    observations in an arm (s2 divides by n-1) or a zero control mean (lift divides by m_c).
    """
    if control.n < 2 or treatment.n < 2:
        raise ValueError(
            f"degenerate input: each arm needs at least 2 observations "
            f"(control n={control.n}, treatment n={treatment.n})")
    m_c, m_t = control.mean, treatment.mean
    if m_c == 0:
        raise ValueError("degenerate input: control mean is 0, relative lift is undefined")
    var = (treatment.variance / (treatment.n * m_c**2)
           + m_t**2 * control.variance / (control.n * m_c**4))
    lift = (m_t - m_c) / m_c
    if var <= 0:
        raise ValueError("degenerate input: zero variance, standard error is undefined")
    se = var**0.5
    return {
        "lift": lift,
        "ci_low": lift - Z_95 * se,
        "ci_high": lift + Z_95 * se,
        "chance_to_win": float(norm.cdf(lift / se)),
    }


def srm_pvalue(n_c: int, n_t: int, expected_share: float = 0.5) -> float:
    """Sample-ratio-mismatch p-value: chi2 = sum (obs-exp)^2/exp, df=1.

    `expected_share` is the expected share of the control arm.
    """
    total = n_c + n_t
    exp_c, exp_t = total * expected_share, total * (1 - expected_share)
    stat = (n_c - exp_c) ** 2 / exp_c + (n_t - exp_t) ** 2 / exp_t
    return float(chi2.sf(stat, df=1))


def block_ids(ts: pd.Series, block_minutes: int = 10) -> np.ndarray:
    """Integer block id = floor(epoch time / block length); equal ids share a block.

    Ids are consecutive for consecutive blocks (id difference = number of blocks apart).
    """
    t = pd.to_datetime(ts, utc=True)
    ns = t.astype("datetime64[ns, UTC]").astype("int64").to_numpy()
    return ns // (block_minutes * 60 * 1_000_000_000)


def _block_sums(ids: np.ndarray, *cols: np.ndarray) -> list[np.ndarray]:
    """Per-block sums of each column (blocks ordered by unique id)."""
    _, inv = np.unique(ids, return_inverse=True)
    k = inv.max() + 1
    return [np.bincount(inv, weights=c.astype(float), minlength=k) for c in cols]


def block_bootstrap_lift_detail(df: pd.DataFrame, block_minutes: int, B: int, seed: int,
                                *, control: str = "control", treatment: str) -> dict:
    """Block bootstrap of relative lift; returns percentiles and draw accounting.

    `df` has columns ts_logged, variant, click. Whole blocks are resampled with
    replacement (all rows of a block move together). A draw whose resample has zero
    control conversions (lift undefined) or an empty arm is skipped and counted.
    """
    d = df[df["variant"].isin([control, treatment])]
    ids = block_ids(d["ts_logged"], block_minutes)
    is_c = (d["variant"] == control).to_numpy()
    is_t = ~is_c
    clk = d["click"].to_numpy(dtype=float)
    n_c, n_t, k_c, k_t = _block_sums(ids, is_c, is_t, clk * is_c, clk * is_t)
    n_blocks = len(n_c)
    rng = np.random.default_rng(seed)
    lifts, skipped = [], 0
    for _ in range(B):
        pick = rng.integers(0, n_blocks, n_blocks)
        nc, nt, kc, kt = n_c[pick].sum(), n_t[pick].sum(), k_c[pick].sum(), k_t[pick].sum()
        if kc == 0 or nc == 0 or nt == 0:
            skipped += 1
            continue
        lifts.append((kt / nt) / (kc / nc) - 1)
    if not lifts:
        raise ValueError("block bootstrap: every draw had zero control conversions")
    lo, hi = np.percentile(lifts, [2.5, 97.5])
    return {"ci_low": float(lo), "ci_high": float(hi),
            "draws_used": len(lifts), "draws_skipped": skipped, "n_blocks": int(n_blocks)}


def block_bootstrap_lift(df: pd.DataFrame, block_minutes: int, B: int, seed: int,
                         *, control: str = "control", treatment: str) -> tuple[float, float]:
    """2.5/97.5 percentiles of block-bootstrapped relative lift (treatment keyword-only)."""
    r = block_bootstrap_lift_detail(df, block_minutes, B, seed,
                                    control=control, treatment=treatment)
    return r["ci_low"], r["ci_high"]


def ipw_value(clicks: np.ndarray, target_probs: np.ndarray,
              logging_prob: float | np.ndarray) -> float:
    """IPW estimate of a target policy's CTR: mean(click * pi / mu)."""
    clicks = np.asarray(clicks, dtype=float)
    return float(np.mean(clicks * np.asarray(target_probs, dtype=float) / logging_prob))


def block_bootstrap_mean(values: np.ndarray, ts: pd.Series, block_minutes: int,
                         B: int, seed: int) -> tuple[float, float]:
    """2.5/97.5 percentiles of the mean of `values`, resampling whole time blocks.

    Each draw's mean is (sum of block sums) / (sum of block counts).
    """
    values = np.asarray(values, dtype=float)
    ids = block_ids(ts, block_minutes)
    sums, counts = _block_sums(ids, values, np.ones_like(values))
    rng = np.random.default_rng(seed)
    k = len(sums)
    means = np.empty(B)
    for i in range(B):
        pick = rng.integers(0, k, k)
        means[i] = sums[pick].sum() / counts[pick].sum()
    lo, hi = np.percentile(means, [2.5, 97.5])
    return float(lo), float(hi)


def required_n_per_arm(p_c: float, r: float, alpha: float = 0.05, power: float = 0.8) -> float:
    """n = (z_{1-a} + z_{1-b})^2 * r(1+r) / (p_c (r-1)^2)."""
    z = norm.ppf(1 - alpha) + norm.ppf(power)
    return float(z**2 * r * (1 + r) / (p_c * (r - 1) ** 2))


def power_at(n_per_arm: float, p_c: float, r: float, alpha: float = 0.05) -> float:
    """Power at n per arm: Phi( sqrt(n p_c (r-1)^2 / (r(1+r))) - z_{1-alpha} )."""
    z_beta = np.sqrt(n_per_arm * p_c * (r - 1) ** 2 / (r * (1 + r))) - norm.ppf(1 - alpha)
    return float(norm.cdf(z_beta))


def mde(n_per_arm: float, p_c: float, alpha: float = 0.05, power: float = 0.8) -> float:
    """Minimum detectable relative lift r-1: smallest r in (1, 100] with power_at >= power.

    Power is increasing in r, so bisect.
    """
    lo, hi = 1.0, 100.0
    if power_at(n_per_arm, p_c, hi, alpha) < power:
        raise ValueError("MDE exceeds 99x lift; sample too small")
    for _ in range(200):
        mid = (lo + hi) / 2
        if power_at(n_per_arm, p_c, mid, alpha) >= power:
            hi = mid
        else:
            lo = mid
    return hi - 1


def beta_binomial_prob(control: ArmStats, treatment: ArmStats,
                       draws: int = 100_000, seed: int = 0) -> float:
    """P(p_t > p_c) under Beta(1,1) priors; posterior Beta(1+clicks, 1+n-clicks)."""
    rng = np.random.default_rng(seed)
    p_c = rng.beta(1 + control.sum, 1 + control.n - control.sum, draws)
    p_t = rng.beta(1 + treatment.sum, 1 + treatment.n - treatment.sum, draws)
    return float(np.mean(p_t > p_c))


def _signed_power(n: float, p_c: float, lift: float, alpha: float) -> float:
    """Power at relative lift `lift` (may be <= 0): Phi( sign * sqrt(n p_c (r-1)^2 / (r (1+r))) - z )."""
    r = 1.0 + lift
    if r <= 0:
        return 0.0
    if r >= 1:
        return power_at(n, p_c, r, alpha)
    z = np.sqrt(n * p_c * (r - 1) ** 2 / (r * (1 + r)))
    return float(norm.cdf(-z - norm.ppf(1 - alpha)))


def power_report(expected_n_per_arm: float, p_c: float, oos_lift: float,
                 oos_lift_ci: tuple[float, float], variance_inflation: float | None = None,
                 alpha: float = 0.025, power: float = 0.8,
                 reference_lifts: tuple[float, ...] = (0.31, 0.43)) -> dict:
    """Fields of artifacts/power.json (spec 7.1 as amended, A4).

    alpha = 0.025 one-sided: the decision rule needs Flagsmith's two-sided 95% ci_low > 0,
    i.e. z > 1.96. `variance_inflation` is the SQUARED SD ratio from the local A/A study;
    `mde_inflated` = mde(n / variance_inflation) and stays None (pending) until it is known.
    `prob_decisive` is the signed-effect power at r = 1 + oos_lift (alpha at r = 1, below alpha
    for a negative lift; power_at alone squares r-1 so is only valid for r >= 1).
    `prob_decisive_reference` gives the power at the published BTS/random reference lifts
    (ratios 1.31-1.43).
    """
    return {
        "expected_n_per_arm": float(expected_n_per_arm), "p_c": float(p_c), "alpha": alpha,
        "power_target": power,
        "mde_raw": mde(expected_n_per_arm, p_c, alpha, power),
        "mde_inflated": (None if variance_inflation is None
                         else mde(expected_n_per_arm / variance_inflation, p_c, alpha, power)),
        "variance_inflation": variance_inflation,
        "variance_inflation_status": ("pending: squared SD ratio from the A/A study"
                                      if variance_inflation is None else "measured"),
        "oos_lift_estimate": float(oos_lift),
        "oos_lift_ci": [float(oos_lift_ci[0]), float(oos_lift_ci[1])],
        "prob_decisive": _signed_power(expected_n_per_arm, p_c, oos_lift, alpha),
        "reference_lifts": [float(x) for x in reference_lifts],
        "prob_decisive_reference": {f"{x:g}": _signed_power(expected_n_per_arm, p_c, x, alpha)
                                    for x in reference_lifts},
    }
