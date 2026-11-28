# Task 9 report: results, analysis, decision, validation

## Implemented
- `replay_lab/analysis.py`: refresh_and_wait (429 -> sleep 60 + retry; poll until as_of changes; virtual-time timeout so injected sleep works; saves results/flagsmith_results_{run}_{as_of}.json), extract_arms / extract_inference (None-safe), reconcile (distinct identities and clicked identities vs Flagsmith n/sum, 0.5%), decide (A4: rule_1 Flagsmith ci_low>0, rule_2 block-bootstrap CI excludes 0, ship = both; formula_matches_flagsmith at 1e-6; srm_p = {naive_chi_squared, block_permutation}; beta_binomial; prereg_sha via git rev-list -n1 prereg; null results give ship False), aa_study (amendment C; block-label permutation, vectorised via matrix products; reports share_ci_low_gt0, share_win_95, naive SRM share, chance_hist, sd_ratio, inflation=sd_ratio^2), srm_block_permutation_p, validation_report (V1 descriptive with Wilson CI, V2 IPW pooled +-10%, V3 IPW CI excludes random pooled CTR; absolute CTRs; json + png chart via altair/vl-convert).
- `scripts/30_refresh_results.py <run>`, `scripts/31_analyse.py {main,validation,aa,aa-study}` (prints PREREG section 6 verbatim above numbers; ignores winner banner).
- `fitting.fit_bts_replica` gained `campaign="all"` kwarg (backward compatible) so the script can build men/women replicas for pooled V2.
- `vl-convert-python` added with `uv add` (pyproject.toml, uv.lock).

## Tests
tests/test_analysis.py (18) + one script test; full suite 219 passed. aa_study on 50k rows x 1000 permutations runs well under the 10 s bound (about 0.3 s measured inside the test). Calibration tests: iid blocks give sd_ratio ~1 and false positives < 6%; block-clustered data gives sd_ratio > 2.

## TDD note
Honest disclosure: I wrote implementation and tests in one pass and ran the tests after, so there was no separate observed RED run (the module did not exist beforehand, so the import itself would have failed). All tests passed on the first run.

## Design decisions / concerns
- validation_report accepts a single BTSReplica (ALL) or a dict {campaign: replica}. The replay's bts_replica table covers ALL only, so for the pooled V2 the script builds men/women replicas from the BTS log with the same hourly method. Pooled values cover the campaigns that have a replica.
- V1 compares BTS live ALL CTR with the Wilson interval of Flagsmith bts_replica sum/n. V2/V3 use pooled values. ratio_live and lift_live are ALL-only.
- Block-permutation SRM p-value is conservative (block-level labels vary more than the row-level hash assignment); labelled accordingly.
- Peeking illustration (optional) not implemented.
- aa_study assigns whole blocks to arms (random half of blocks control); the sd_ratio compares the SD of permuted lifts with the mean Flagsmith-formula SE.
- Scripts 30/31 were only exercised via the script-31 test on a synthetic mirror; 30 and the validation/aa branches of 31 were not run against real data or the live API.

## Fix report (review round 1)
- Important: `srm_block_permutation_p` now uses the observed per-block imbalance d_b = n_t,b - n_c,b with a sign-flip permutation (random +-1 per block, 1,000 runs, one matrix product), p = (1 + #{|sum(+-d)| >= |sum d|}) / (1 + R). Docstring updated. New test `test_srm_sign_flip_flags_real_skew_not_volume_swings`: block volumes vary ~10x; a fair split gives p > 0.01, a 53/47 skew gives p < 0.01.
- m1: `decide()` returns `reason` (no results / inference null / rule_1 failed with ci_low / rule_2 failed with bootstrap CI / both passed); script 31 prints it; asserted in the decide tests.
- m2: `guards.require_prereg()` is called inside `_block_counts` and `_ipw_numerator` (test with the tag absent).
- m4: two-campaign (all K=80, men K=34) pooled-IPW test with uniform replicas; pooled IPW and pooled random CTR must both equal clicks/rows computed from the fixture frames.
- m3/m5: aa_study docstring and output `note` say the inflation and false-positive share are conservative upper bounds for row-level hashed assignment; validation.json has `pooling_note` (IPW uses the random-log campaign mix, BTS live pooled uses the BTS-log mix).
- Commands: `uv run pytest tests/test_analysis.py tests/test_scripts.py -q` -> 24 passed; `uv run pytest -q` -> full suite passed (see commit).
