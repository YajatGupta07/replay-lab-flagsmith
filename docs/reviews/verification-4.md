# Replay Lab: independent verification 4

**Date:** 2026-11-29. **Tree verified:** `main` at `eb05368` plus the uncommitted working-tree changes (`replay_lab/ship.py`, `tests/test_ship.py`, `artifacts/flagsmith_ids.json`, untracked `results/` from the sandbox rehearsal).
**Scope:** read-only review of `replay_lab/`, `scripts/`, `app/`, `tests/`, `Makefile`, README and docs, committed `artifacts/` and the sandbox `results/`. No edits apart from this file, no commits or tags, no live Flagsmith API or CLI calls, `.env` never opened.

## Verdict

No critical problems. The sandbox rehearsal results reconcile exactly, the CLI `eval` fix is correct, and every hard rule still holds.

There is one real correctness bug, and the live sandbox data proves it. Our cross-check uses z = 1.96, but Flagsmith uses z = 1.959964 (`norm.ppf(0.975)`). So `formula_matches_flagsmith` will be `False` on every real result (I1). It does not change the decision, but it breaks a headline claim, and the fix touches `stats.py`. Make that fix **before** script 04 and the `prereg` tag.

Several live-only paths still run for the first time only after the tag: the remote-config write, Complete, the post-Complete eval, and the request quota (I2). Rehearse them on the sandbox now, while a fix is still free.

## Checks run

| Check | Result |
|---|---|
| `uv run pytest -q` | **303 passed** (49.8 s) |
| `make all-dry` | **OK**: sandbox, aa, validation and main dry runs pass, and no tag is left in the repo |
| Module docstrings (AST, `replay_lab/`, `scripts/`, `app/`, `tests/`) | all present |
| Secret scan of tracked and untracked files (`ser.` keys, `Api-Key` strings, GitHub/OpenAI/AWS-style tokens) | nothing found. `.env` is mode 600 and ignored, and so is `.env.tmp` |
| Reconcile `results/mirror_sandbox.csv` against `results/flagsmith_results_sandbox_*.json` | exact: control 274/52, smart 251/78 |
| Our formula vs Flagsmith's sandbox inference | lift and chance_to_win identical. **ci_low and ci_high off by 9.23e-6** (above the 1e-6 tolerance). With z = `norm.ppf(0.975)` the difference is exactly 0 |
| Flagsmith SDK 6.7 `flush_events()` semantics | synchronous ("return once each of them has been delivered, dropped, or kept"), so the checkpoint-after-flush design holds |

## Findings

### Critical

None.

### Important

**I1. The local formula uses z = 1.96, but Flagsmith uses z = 1.959964. As a result, `formula_matches_flagsmith` will be `False` on the real run.**
- **Where:**
  - `replay_lab/stats.py:45` (`Z_95 = 1.96`), used in `flagsmith_inference` (stats.py:86-87);
  - `replay_lab/analysis.py:57` (`FORMULA_TOL = 1e-6`) and `analysis.py:282-284`;
  - also `analysis.py:226` (A/A `share_ci_low_gt0`) and `analysis.py:303` (Wilson z).
- **What is wrong:** the live sandbox result shows Flagsmith's interval half-width is `norm.ppf(0.975) * SE`. Back-solving from the live numbers gives z = 1.9599639845400532, which equals `norm.ppf(0.975)` to 15 digits. Our CI therefore differs by (1.96 - 1.959964) * SE ≈ 3.6e-5 * SE.
- **Concrete failure:**
  - The real `main` run has about 86 clicks per arm, so SE is about 0.15 and the CI difference is about 5e-6. That is above the 1e-6 tolerance, so `decision.json` records `formula_matches_flagsmith: false`.
  - The same `False` appears in script 31's printout and on the Results page.
  - README line 53 ("Our local code reproduces its formula") and DEMO-SOURCE line 87 would then be contradicted on camera.
  - The decision itself is unaffected, because rule 1 uses Flagsmith's own `ci_low`.
- **Why it slipped through:** the tests build their "Flagsmith" fixture with our own formula (`tests/test_analysis.py` `results_for`), so the tests are circular.
- **Fix (do it before script 04, because `stats.py` is inside `code_sha256`):**
  1. `Z_95 = float(norm.ppf(0.975))  # Flagsmith's multiplier (verified on live sandbox results)`.
  2. Change the docstring at stats.py:14 to say `1.959964 (= Phi^-1(0.975))`.
  3. Update `tests/test_stats.py:22,34,35,45` to use `norm.ppf(0.975)`.
  4. Add one regression test with the live sandbox numbers: control (274, 52, 52), smart (251, 78, 78). Expected values: ci_low 0.13500595903086443, ci_high 1.1398944393755102, chance_to_win 0.9935515412901674. All must match within 1e-9.
  5. Fix the docs that say "lift ± 1.96·SE": `docs/handoff/HANDOFF.md:271`, `docs/superpowers/specs/2026-11-28-replay-lab-design.md:127`, `docs/superpowers/specs/2026-11-28-replay-lab-build-spec.md:423`, `docs/research/replay_methodology.md:17,231`.
- **Note:** "ci_low > 0 means chance_to_win ≥ 0.975" (PREREG template line 66, analysis.py:9) stays exactly true with the corrected z.

**I2. Four live-only paths still run for the first time only after the `prereg` tag.**

The RUNBOOK sandbox checklist items at lines 34, 38 and 39 have no recorded result. Each path below would need a code fix after the tag, and every such fix is a disclosed deviation.

1. **Remote-config write.** `FlagsmithAPI.set_feature_value` (flagsmith_api.py:138-153, the `__future__` PATCH) has never been called live.
   - **Failure:** at RUNBOOK step 9 (after the tag), setup raises on a 4xx or on "response lacks the new value". `smart_ranker_params` cannot be written, so `11_start_experiment.py main` refuses to start (that refusal is correct and safe). Either way the fix lands in `replay_lab/` after the tag.
   - **Fix now:** create a throwaway standard flag in the `sandbox` environment, or reuse one, and call `set_feature_value` with the sandbox client key. Then confirm that an SDK client on the sandbox server key sees the value after `update_environment()`.
2. **Complete and final results.** `complete_experiment` (flagsmith_api.py:117-127, body `rollout_decision` / `rollout_variant`) and `analysis.wait_for_final` have never run live. Script 40 supports only main, validation and aa, so the sandbox cannot be completed with the existing scripts.
   - **Failure:** script 40 fails at the very end, after the decision. That is recoverable, but it needs a code change.
   - **Fix now (ask Yajat first: Complete cannot be undone for experiment 1823):** from a REPL or a small `tools/` script, call `FlagsmithAPI(key).complete_experiment(<sandbox client key>, 1823, "variant", 38847)`. Then run `wait_for_final` and save the final JSON.
3. **The "after" eval proof.** After Complete, nobody knows yet what `flagsmith eval` returns: the winner in `value` with `variant` null, or something else. `ship.eval_identity` takes `variant or value`, which should work, but it is unverified.
   - **Fix now:** after step 2, run `flagsmith eval rec_strategy_sbx --identity <sbx id> --json -e <sandbox client key>` for a few sandbox identifiers. All should return `smart`. Wait about a minute first (see M5). Keep the raw output.
4. **Quota.** The free plan allows 50k requests per month and 100k users in experiments. The remaining runs send about 72k exposures plus a few hundred conversions.
   - **Failure:** if Flagsmith counts events individually as requests, the main replay is refused part-way. The sink becomes unhealthy and the replay aborts safely, but the run is stuck.
   - **Fix now:** check Organisation → Usage after the sandbox's 525 exposures plus 130 conversions, as START-HERE step 1 already asks.

**I3. Commit the sandbox state and the eval fix before running script 04.**
- **Where:** `git status` shows `replay_lab/ship.py`, `tests/test_ship.py` and `artifacts/flagsmith_ids.json` as modified, and `results/` as untracked.
- **Failure 1:** script 04 fingerprints the *working tree* (`guards.code_sha256`). If the tag is placed on a commit that lacks the `ship.py` fix, anyone who checks out the tag and recomputes `code_sha256` gets a different value from the one recorded in PREREG.md.
- **Failure 2:** the sandbox `started_at` in `flagsmith_ids.json` and the sandbox evidence files (`mirror_sandbox.csv`, `eval_proof_sandbox.txt`, the results JSON) would be lost on a fresh clone.
- **Fix:** commit these files now, authored as Yajat with no co-author line, together with the I1 fix. Run script 04 only after that.

### Minor

**M1. The docs still describe the old `flagsmith eval` output shape.**
- **Where:** `docs/RUNBOOK.md:37` says eval "returns `flags.rec_strategy_sbx`", and `docs/research/flagsmith_sdk_api_cli.md:261` gives the wrapped `{"$schema", "flags": {...}}` shape.
- **What the live CLI v2.0.0 prints:** the bare flag object `{"name","enabled","value","reason","variant"}` when a feature argument is given.
- **Fix:** update both lines. Leave the historical review files alone.

**I searched for any other code that assumes the wrong CLI output shape and found none.**
- `ship.eval_identity` is the only parser of `eval` output.
- Setup parses only these outputs, all of which ran successfully live:
  - list output (a bare array, `_adopt`);
  - `project create` → `id`;
  - `environment create` → `api_key`;
  - `environment key create` → `key`.
- `feature create` and `feature variant add` output is ignored. Features are read back through REST (`get_feature`).
- The app uses the SDK, not the CLI.

**M2. The README conflates the Flagsmith validation replay with the IPW check.**
- **Where:** `README.md:33` ("We replay a copy of BTS through the same pipeline and check that the prediction lands within 10%") and `README.md:86` ("BTS replayed through Flagsmith vs BTS's real live CTR: predicted ⟨IPW CTR⟩").
- **What is wrong:** amendment 1 §B says the ±10% check (V2) is the local IPW pooled over three campaigns. The Flagsmith replay (V1) is descriptive only.
- **Failure:** a judge reads the IPW number as the Flagsmith replay's result.
- **Fix:** say "We replay a BTS copy through Flagsmith (descriptive check, V1), and an inverse-propensity estimate over every random-log row must land within 10% of BTS's real CTR (V2)". Label the line 86 number "IPW".

**M3. The handoff docs are stale after the rehearsal.**
- `docs/handoff/START-HERE.md` still says "300 tests" (now 303), "Next action: the sandbox rehearsal" (it has run), and "No experiment has been started" (sandbox 1823 is running).
- `docs/demo/DEMO-SOURCE.md:7,178,271` say 300 tests.
- **Fix:** add a short "rehearsal results" note: 525/1000 accepted, exact reconcile, eval parity 10/10, the CLI shape fix, and the I1 z finding.

**M4. It is unverified whether Flagsmith allows two running experiments in one environment.** (Uncertain.)
- **Where:** RUNBOOK steps 11-12 start `aa` and then `validation` in the same `validation` environment. `aa` is never completed in between: script 40 completes both only at the end.
- **Failure:** if Flagsmith allows only one running experiment per environment, `11_start_experiment.py validation` fails with a 4xx. This is loud and safe, but it needs a plan change.
- **Fix:** none needed unless it happens. If it does, complete `aa` with control before starting validation. Script 40 already skips experiments that are completed.

**M5. A verification-3 item is still open: RUNBOOK step 18 has no "wait for Edge" note.**
- **Failure:** `41_eval_proof.py --phase after` run straight after Complete can see Edge's cached document and print `RESULT: FAIL`.
- **Fix:** add "wait about 1-2 minutes; if it FAILs, rerun (safe)".

**M6. The disk check covers only the download, not the build.** (Uncertain about the size.)
- **Where:** `data.download_zip` (data.py:52) checks for 20 GB free, but only before downloading.
- **What then fills the disk:** script 01 keeps the 413 MB zip, writes about 12 GB of CSV to `data/raw/csv`, writes Parquet, and sorts `bts/all` (about 12M rows × about 95 columns), which DuckDB spills to `./.tmp`.
- **Fix:** check `df -h` for at least 25 GB free before script 01. After the Parquet files and `data_manifest.json` row counts look right, `data/raw/csv/` can be deleted. Time script 01 and watch memory, as the RUNBOOK already says.

## Checked and found correct (no action)

- **The CLI eval fix** (`ship.py:57-70`):
  - It accepts the live bare object only when `name == feature`, still accepts the wrapped shape, and returns `<missing>` instead of crashing.
  - The new tests cover a different-feature object, a no-value object and the wrapped shape.
  - The sandbox proof passed 10/10, so Edge evaluation matches SDK local evaluation (this closes verification-3 I1).
- **The prereg guard:**
  - The only gate is `data.load_window`.
  - `allow_replay_clicks=True` appears only in `analysis._block_counts` and `analysis._ipw_numerator`, and both call `require_prereg()` first.
  - The replay and the app always pass False.
  - `replay()` now reads the first row before any file is written, which closes verification-3 M4.
- **The decision gate:**
  - Scripts 31 (`main`, `aa-study`) and 40 refuse unless `checkpoint_main.json` has `completed: true` (closes verification-3 I3).
  - Script 11 `main` checks the remote-config value through the SDK before starting (closes verification-3 I2).
- **Statistics, which match their docstrings:**
  - the delta-method variance;
  - the power formula (it equals the delta-method SE under the alternative);
  - the block bootstrap, which resamples whole blocks;
  - the sign-flip SRM;
  - the vectorised block-permutation A/A;
  - the IPW with μ = 1/K;
  - the Wilson interval.
- **Resume after an abort.** Script 20's `finally: fs.close()` flushes events that the mirror never recorded, and a resume resends those same deterministic rows. This is safe: Flagsmith counts each identity once for exposures, and the `occurrence` metric is 0/1 per identity.
- **Secrets:**
  - no keys in tracked or untracked files;
  - the setup CLI gets the API key through an environment variable;
  - eval errors mask the client key.
- **Hackathon rules:**
  - Flagsmith is load-bearing (assignment, events, inference, remote config, rollout);
  - the repo is public;
  - the README has setup instructions and a Flagsmith-usage table.

  The demo video and the submission are still to do.

## Not checked

- Anything that needs the live API, the CLI binary or the real dataset.
- Whether the tests are fully offline with sockets blocked (verification 3 checked this; it was not repeated here).
- The Streamlit pages in a real browser.
