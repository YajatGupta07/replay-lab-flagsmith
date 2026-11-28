### Task 3: Statistics library

**Files:**
- Create: `replay_lab/stats.py`, `tests/test_stats.py`

**Interfaces:**
- Produces:
  - `@dataclass(frozen=True) ArmStats(n: int, sum: float, sum_squares: float)` with the property `mean`.
  - `flagsmith_inference(control: ArmStats, treatment: ArmStats) -> dict[str, float]`: keys `lift, ci_low, ci_high, chance_to_win`. Formula per spec §10.3, using `s² = (sum_squares − sum²/n)/(n−1)` and `Var = s_t²/(n_t m_c²) + m_t² s_c²/(n_c m_c⁴)`.
  - `srm_pvalue(n_c: int, n_t: int, expected_share: float = 0.5) -> float` (chi-squared, df=1).
  - `block_ids(ts: pd.Series, block_minutes: int = 10) -> np.ndarray`.
  - `block_bootstrap_lift(df: pd.DataFrame, block_minutes: int, B: int, seed: int, control: str = "control", treatment: str) -> tuple[float, float]`: `df` has `ts_logged`, `variant`, `click`; returns the 2.5/97.5 percentiles of relative lift with whole blocks resampled.
  - `ipw_value(clicks: np.ndarray, target_probs: np.ndarray, logging_prob: float | np.ndarray) -> float`, computing mean(click·π/μ).
  - `block_bootstrap_mean(values: np.ndarray, ts: pd.Series, block_minutes: int, B: int, seed: int) -> tuple[float, float]`.
  - `required_n_per_arm(p_c: float, r: float, alpha: float = 0.05, power: float = 0.8) -> float`, computing `(z_{1−α}+z_{1−β})²·r(1+r)/(p_c(r−1)²)`.
  - `power_at(n_per_arm: float, p_c: float, r: float, alpha: float = 0.05) -> float`.
  - `mde(n_per_arm: float, p_c: float, alpha: float = 0.05, power: float = 0.8) -> float`: the relative lift r−1, by bisection on `power_at`.
  - `beta_binomial_prob(control: ArmStats, treatment: ArmStats, draws: int = 100_000, seed: int = 0) -> float`.

- [ ] **Step 1: Write the failing tests** with hand-computed values.
```python
def test_flagsmith_inference_matches_hand_calc():
    c, t = ArmStats(512, 61, 61), ArmStats(498, 80, 80)      # occurrence: sum_squares == sum
    out = flagsmith_inference(c, t)
    assert out["lift"] == pytest.approx((80/498 - 61/512) / (61/512), rel=1e-9)
    se = (out["ci_high"] - out["lift"]) / 1.96
    assert out["chance_to_win"] == pytest.approx(norm.cdf(out["lift"] / se), rel=1e-9)

def test_srm_balanced_and_skewed():
    assert srm_pvalue(10_000, 10_050) > 0.5
    assert srm_pvalue(10_000, 11_000) < 1e-3

def test_ipw_uniform_equals_mean():
    clicks = np.array([0, 1, 0, 0, 1]); assert ipw_value(clicks, np.full(5, 1/80), 1/80) == pytest.approx(0.4)

def test_power_round_trip():
    n = required_n_per_arm(0.0043, 1.5)
    assert power_at(n, 0.0043, 1.5) == pytest.approx(0.8, abs=0.01)
    assert mde(n, 0.0043) == pytest.approx(0.5, abs=0.01)

def test_block_bootstrap_wider_than_row_level_on_clustered_data(): ...  # synthetic: clicks clustered within 10-min blocks → CI width ≥ row-level CI width
```
- [ ] **Step 2: Run `uv run pytest tests/test_stats.py -v`.** Expected: FAIL.
- [ ] **Step 3: Implement `stats.py`** with `scipy.stats.norm` and `chi2`. The bootstrap uses `np.random.default_rng(seed)` over unique block ids.
- [ ] **Step 4: Run the tests.** Expected: PASS.
- [ ] **Step 5: Commit** (`feat: stats library reproducing Flagsmith inference plus cross-checks`).

