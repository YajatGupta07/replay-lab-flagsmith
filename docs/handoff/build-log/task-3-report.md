# Task 3 report: Statistics library

## Implemented
`replay_lab/stats.py`: ArmStats (+mean, variance), flagsmith_inference, srm_pvalue, block_ids, block_bootstrap_lift (+ block_bootstrap_lift_detail returning draws_used / draws_skipped / n_blocks), ipw_value, block_bootstrap_mean, required_n_per_arm, power_at, mde, beta_binomial_prob. Only numpy/pandas/scipy. Module docstring states every formula.

Decisions
- `treatment` is keyword-only: `(df, block_minutes, B, seed, *, control="control", treatment)`.
- flagsmith_inference raises ValueError for n<2 in either arm, m_c == 0, or zero variance (message contains "degenerate").
- Bootstrap skips draws with zero control conversions (or empty arm) and counts them; if all draws skip it raises. Rows whose variant is neither control nor treatment are ignored.
- power_at is the closed-form inverse of required_n_per_arm; mde bisects r in (1,100] (200 iterations), raises if even r=100 lacks power.
- Commit trailer: used "Claude Opus 5.5" per global-constraints (earlier commits used "Sonnet 5.5"; the harness reminder says Sonnet). Flag for controller.

## TDD
RED: `uv run pytest tests/test_stats.py -q` -> `ModuleNotFoundError: No module named 'replay_lab.stats'` (collection error).
GREEN: first run 19 passed / 1 failed. The failure was a bug in my test (alternating values gave exactly 5 ones per block, so zero variance); fixed the test data to whole-block 0/1 blocks. Then full suite: `39 passed`.

## Tests (20 in tests/test_stats.py)
Hand-calc lift/CI/chance, independent Var re-derivation, non-binary metric, 4 degenerate cases, SRM balanced/skewed and exact chi2=4 -> p=0.0455, IPW (uniform and weighted by hand), block_ids, power round trip, required-n constant, clustered block bootstrap CI > 3x row-level bootstrap CI, determinism and skip counting, ignoring other variants, block_bootstrap_mean, beta-binomial.

## Files
replay_lab/stats.py, tests/test_stats.py (commit "feat: stats library reproducing Flagsmith inference plus cross-checks").

## Self-review / concerns
- Dependencies are limited to numpy/pandas/scipy; no unused imports left.
- Bootstrap loops over B in Python on per-block sums; fast (B=2000 over thousands of blocks is fine).
- Flagsmith's own handling of degenerate inputs is unknown; we raise instead of mimicking it. Not verified against live Flagsmith numbers (not available).
- mde returns hi-1 from bisection to ~1e-60 precision; fine.
