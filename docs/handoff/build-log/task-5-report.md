# Task 5 report: Day-0 checks, fitting, power and PREREG

Status: DONE_WITH_CONCERNS. Commit: 50d0a2d (branch build/replay-lab).
Tests: full suite 83 passed (53 before this task; 30 new across test_fitting, test_day0, test_scripts, test_stats additions).

## Implemented
- `replay_lab/fitting.py`: `position_multipliers`, `item_position_counts`, `fit_beta_prior` (weighted MoM, `prior_fallback`), `shrunk_scores`, `shrink_m` (pseudo-count 2000), `affinity_counts`, `bootstrap_m` (row bootstrap, implemented as multinomial over the 4 affinity x click cells, B=2000), `fit_smart`, `fit_bts_replica` (one aggregated row per (bucket, position, item); epoch-aligned floor identical to the policy's), `smart_top3_matrix` (vectorised, tested equal to `SmartRanker.slate` incl. ties), `oos_lift`, `oos_lift_all` (per-campaign + pooled block bootstrap, resampling the same blocks across campaigns). Docstring states every formula.
- `replay_lab/day0.py`: D1-D8 as `check_d1..check_d8`, `run_day0`, `recommendations`, `replay_row_counts`, `train_ctr`. Module constants `EXPECTED_ROWS`, `MIN_BUCKET_ROWS` etc. are overridable. Never reads replay-window clicks; missing files are reported in D1 and skipped elsewhere (no raise).
- `replay_lab/stats.py::power_report` (spec 7.1 fields; `mde_inflated` null until A/A factor given).
- `replay_lab/artifacts.py` (deterministic JSON writer, NaN->null, sha256). Small additions: `data.available_campaigns`, `config.BOOTSTRAP_B/SEED` (2000, 20261128), fixture `aff_density` param, `tests/fixtures/planted.py` (hand-built parquet logs), shared `planted` fixture in conftest.
- Scripts 02, 03, 04 (all `main(argv)`-importable). 03 writes `smart_ranker.json`, `bts_replica_meta.json`, `bts_hourly_dist.parquet`, `oos_lift.json`; 04 writes `power.json` and PREREG.md, refuses to overwrite PREREG.md without `--force`, does NOT tag.
- All aggregation in DuckDB SQL; only per-item/position/block summaries and 100k-row eval chunks (Nov 26 random rows only) reach pandas.

## Evidence
- RED: `uv run pytest tests/test_fitting.py` -> `ModuleNotFoundError: No module named 'replay_lab.fitting'` (collection error). test_stats power_report tests failed with ImportError before implementation. test_day0.py was written before day0.py but I did not run a separate RED capture for it (it would be the same missing-module error).
- GREEN: `tests/test_fitting.py` 14 passed; `tests/test_day0.py` 11 passed; `tests/test_scripts.py` 3 passed; full 83 passed.
- Independent checks in tests: scores recomputed from fixture frames; BTS table vs pandas groupby (1h and 2h); OOS v_smart recomputed per row via `SmartRanker` and fixture frames; position multipliers exact on hand-built counts (1.5/0.5/1.0).
- Shrinkage test uses the actual fitted prior (`shrunk_scores`) on constructed counts (30 items 50/10000, one 100/10000, one 1/10): raw 1/10 beats 100/10k, shrunk score reverses. No hand-picked alpha/beta.

## Deviations / decisions to flag
1. PREREG template is `PREREG.template.md` (committed, `{{placeholders}}`), output is `PREREG.md` (generated, not committed). Reason: filling a file in place would destroy the template and any hand edits. Brief listed `PREREG.md (template)`.
2. `oos_lift.json` is a separate artifact (not inside smart_ranker.json) so the hashed ranker file contains only fit outputs. Pooled OOS (weights = replay rows / K) feeds power.json since spec has one `oos_lift_estimate`.
3. D6 `use_affinity` is global: False if ANY campaign shows leakage. D8 cells = (hour, position) over the full 168 x 3 grid (empty cells count as 0 rows).
4. Thresholds I chose where spec was silent: D3 slack 1 hour at each end; D7 within factor 2 of paper CTRs; D2 relative tolerance 1e-6; D5 pass iff share >= 2% (informational).
5. With use_affinity False, artifact has m=1.0, m_ci=[1,1].

## Concerns
- Not run on real data (no downloads). Real-scale performance untested: D5 uses `greatest()` over 80 columns; `load_window` adds ORDER BY ts to 12M-row bts scans.
- Fixture/duckdb 2.0: relations have no `fetchone`; used `fetchall()[0]` and `to_arrow_reader`.
- Prior variance includes binomial noise (spec method), so prior may be weaker than true item spread; documented.
- On real data the pooled OOS CI has only ~144 blocks (one day).

---
# Fix report: rework for spec amendment 1 (commit after c0a8d61)

Full suite: 91 passed. Covering tests re-run: test_config, test_data, test_stats, test_fitting (20), test_day0 (13), test_scripts (3).

- config: TRAIN = REPLAY = [2019-11-24, 2019-12-01), FIT_INNER_END = 2019-11-30. test_config and test_data updated; test_data now proves ANY random-policy click read (e.g. Nov 24-27 or Nov 30-Dec 1) raises PreregRequired before the tag, and BTS clicks are allowed. No guard code change was needed.
- Day-0: no random-log click is read (a spy test asserts no load_window call with policy random and click). D5/D6/D7 on BTS. D6 has two daily series over 7 days (aff_shown>0 rate; CTR given affinity), each with Spearman rho>0.8 and >20% rise; either leaking in any campaign sets use_affinity False. D7 compares BTS CTR to 0.50/0.67/0.64% (factor 2).
- fit_smart: BTS only. Within-item position multipliers (A3.1), normalised to impression-weighted mean 1; tested with exact hand counts and a planted item-selection confound (naive per-position CTR gives the wrong order, within-item gives the right one). Affinity m from BTS with n_aff = BTS rows with shown affinity > 0, pseudo-count 2000 (exact test). Test deletes the random parquet and fit still works.
- oos_lift: fit BTS [Nov 24, Nov 30), evaluate BTS Nov 30 by self-normalised IPW, propensity clipped below at 1e-4 (clipping tested), smart pi in {0,1}, random pi=1/K; result flagged `indicative: True`. Verified against an independent per-row SmartRanker computation, with and without affinity. oos_lift_all pools campaigns with a joint block bootstrap.
- Power: `stats.power_report` default alpha 0.025; adds `alpha`, `variance_inflation` null with status "pending: squared SD ratio from the A/A study", `mde_inflated` null, `prob_decisive` at the oos lift, and `prob_decisive_reference` at lifts 0.31 and 0.43. Expected n per arm = sum rows_c/K_c/2 from random-log counts only. p_c: random-log clicks are locked, so p_c uses the published random CTRs (0.35/0.51/0.48%) weighted by replay share; this is stated in power.json (`p_c_source`) and in PREREG. FLAG: this is a judgement call the coordinator may want to confirm.
- PREREG.template.md rewritten: A2 disclosure sentence verbatim, A4 decision rule (ci_low>0 AND block-bootstrap CI excludes 0; chance_to_win reported only), V1-V3 per section B, A/A per section C, `smart_ranker_params` SHA field filled as PENDING, identity budget per G, inflation factor stated as pending/null, honest framing sentence. PREREG.template.md / PREREG.md split and --force behaviour kept; script still does not tag.

---
# Fix round 1 (review: I1, I2, m1, m2)

- I1: `data.load_window(..., ordered=True)` new param; `ordered=False` omits ORDER BY. All 10 aggregate callers in fitting.py and day0.py (item_position_counts, affinity_counts, window_row_count, fit_bts_replica, oos eval, replay_row_counts, D5, D6, train_ctr, D8) now pass `ordered=False`. Test `test_load_window_ordered_false_has_no_order_by` checks `sql_query()` contains ORDER BY by default and not with False, and the row counts match.
- I2: `artifacts.canonical_ranker_params` / `ranker_params_sha256` (version 1, campaigns -> scores and m at 6 significant digits, use_affinity; sorted keys, compact separators; ValueError if text + 100 bytes for the sha field exceeds 20,000). Script 04 fills the SHA into PREREG.md (no more PENDING for it); the test asserts the SHA is in the generated file. tests/test_artifacts.py: exact canonical text, determinism, no change below rounding, change beyond rounding / m / use_affinity, size limit.
- m1: template now says "No random-log click has been read beyond the samples disclosed above."
- m2: D6 drops days with undefined CTR-given-affinity instead of fillna(0); test with a zero-affinity day (6 values, no leakage, rise 0).
- Commands: `uv run pytest tests/test_data.py tests/test_fitting.py tests/test_day0.py tests/test_scripts.py tests/test_artifacts.py -q` -> 55 passed; full `uv run pytest -q` -> all passed (see commit).
