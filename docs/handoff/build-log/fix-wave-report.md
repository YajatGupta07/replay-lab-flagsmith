# Fix wave report (19 items, groups A–E)

Base `34ed95f`, branch `build/replay-lab`. Every behavioural change was written test-first (tests seen failing, then passing). One commit per group.

| Group | Commit | Subject |
|---|---|---|
| A | `3ce8a25` | fix(A): poll final results after Complete; reconcile gate before decision; serialise aa arms |
| B | `64dbb2d` | fix(B): verified Flagsmith flag-write route, CLI v2 --json shapes, eval mismatch instead of crash |
| C | `eb0cce7` | fix(C): read PREREG from the tag, record a code fingerprint, store timing evidence |
| D | `7fabd72` | fix(D): canonical dry-run params, fresh-document check, UTC started_at, D9, gitignore |
| E | `ae92aa9` | docs(E): accurate wording, runbook sandbox rehearsal, gpgsign off in all-dry |

## Group A: critical bugs (`3ce8a25`)

1. **C1 (script 40).** New `analysis.wait_for_final()` polls `GET results` (no refresh POST) until `is_final`, with a timeout counted from requested sleeps. Script 40 uses it after Complete and saves `flagsmith_results_{run}_final.json`. A run whose `_final.json` already exists is skipped. If results are already final, the file is saved without waiting. Completed runs are never completed again (as before). On timeout it exits non-zero with "rerun later (safe)".
   Tests (`tests/test_ship.py`): the `FakeAPI` now raises `FlagsmithAPIError(400)` on refresh once an experiment is completed, with per-experiment state.
   - `test_script40_completes_and_saves_final_without_refresh`: 0 refreshes, sleeps happen, all three final files are written.
   - `test_script40_rerun_is_noop`: no Complete, no refresh, no poll, no wait.
   - `test_script40_already_final_saves_without_waiting`
   - `test_script40_times_out_when_never_final`
2. **C3 (`31 aa`).** `"arms": [dataclasses.asdict(a) for a in arms] if arms else None`.
   Test: `tests/test_scripts.py::test_script_31_aa_writes_valid_json`.
3. **C2 (R18).** `31_analyse.py main` now calls `reconciled_results()` first:
   - It reads the newest results file and reconciles it with the mirror.
   - If the counts don't match, it refreshes via `refresh_and_wait`, at most `RECONCILE_ATTEMPTS = 12` times, `REFRESH_GAP_S = 300` apart (429s are handled inside). Only counts are printed.
   - On timeout it exits non-zero and writes no decision. The PREREG rule text is printed only after reconciliation (it contains "lift").
   - It then applies `decide()` once. `decision.json` gains `reconciled: true`, `results_file` and `as_of`.
   - Script 40 refuses unless `decision.get("reconciled") is True`.
   - PREREG template §5: "The read is the first Flagsmith result whose per-arm n and sum reconcile with the local mirror within 0.5% …; earlier results … discarded unread … rule applied exactly once …; no decision written if it never reconciles."

   Tests:
   - `test_script_31_main_refreshes_until_reconciled`: a partial file, then one refresh; the decision comes from the full result.
   - `test_script_31_main_times_out_without_decision`: non-zero exit, no `decision.json`, no "lift"/"ci_low" in the output.
   - `test_script40_refuses_unreconciled_decision[missing|false]`

## Group B: live-Flagsmith correctness (`64dbb2d`)

4. **`set_feature_value`** now sends `PATCH {base with /api/__future__/}environments/{client_key}/features/{feature_id}/` with body `{"environment_default": {"enabled": true, "value": {"type": "string", "value": <str>}}}`. It raises `RuntimeError("…did not take…")` unless `response.environment_default.value.value == value`. `_send` accepts an absolute URL for this route. The old featurestates route was removed because nothing else used it.
   Tests (`tests/test_flagsmith_api.py`):
   - `test_set_feature_value_patches_future_flag_endpoint`
   - `test_set_feature_value_rejects_response_without_the_value[2 cases]`
   - `test_set_feature_value_raises_on_http_error` (409 `change_requests_enabled`)
5. **CLI v2 shapes.**
   - `_adopt` expects a bare array (a wrapped dict raises "did not print an array").
   - On a list failure it retries once, then raises "failed twice; refusing to create a duplicate (verify CLI syntax)". The exception is an error containing "unknown command/subcommand", which returns None, so create runs.
   - Every path logs a `WARNING`.
   - The client key is read only from `api_key`; the server key only from `key` (`environment key create --json`).
   - `_pick` rejects non-objects and names fields, never values.
   - Fakes now emit the real shapes: projects `{id,name,organisation}`, environments `{id,name,api_key,project}`, key create `{id,key,name,active,created_at,expires_at}`.

   Tests (`tests/test_flagsmith_setup.py`):
   - `test_adopt_retries_once_then_raises_without_creating`, which also checks that setup makes no `create` call.
   - `test_adopt_retry_succeeds_and_adopts`
   - `test_adopt_unknown_subcommand_falls_through_with_warning`
   - `test_adopt_rejects_wrapped_list_shape`
   - `test_existing_environment_client_key_read_from_api_key`
   - the existing full-flow and idempotency tests, run against the new fakes.
6. **`eval_identity`.** It reads `out.get("flags", {}).get(feature)`. If the feature is missing, or has neither `variant` nor `value`, it returns `"<missing>"`, which shows up as a MISMATCH row.
   Test: `tests/test_ship.py::test_eval_identity_missing_feature_or_value_is_a_mismatch[3 cases]`.

## Group C: pre-registration integrity (`eb0cce7`)

7. **`guards.prereg_text(path, repo=None)`** (repo defaults to the file's directory).
   - Before the tag it returns the working copy.
   - After the tag it returns `git show prereg:PREREG.md`.
   - It raises `PreregMismatch` if the tag holds no PREREG.md, or if the working copy's plan differs.
   - Used by: setup (`prereg_section1` for the main hypothesis, and `prereg_params_sha` for the flag-write check), replay (`verified_ranker_params` → `prereg_params_sha`) and analysis (`prereg_rule_text`).
   - `prereg_tagged` now returns False instead of raising when git fails, so clicks stay locked.

   **Interpretation:** the comparison ignores everything from `## 11. Deviations log` on, because the PREREG's own policy says deviations are logged there after the tag. A strict whole-file comparison would abort the first time a deviation is logged.

   Tests:
   - `tests/test_guards.py`: `test_prereg_text_uses_working_copy_before_tag`, `test_prereg_text_uses_tag_and_aborts_on_difference`, `test_prereg_text_allows_deviations_log_edits_after_tag`, `test_prereg_tagged_is_false_outside_a_repo`
   - `tests/test_flagsmith_setup.py::test_setup_aborts_when_working_prereg_differs_from_tag`
   - `tests/test_replay.py::test_verified_ranker_params_reads_sha_from_the_tag`
   - `tests/test_scripts.py::test_script_31_main_uses_tagged_prereg_and_records_evidence` (the working copy is deleted, so the rule must come from the tag)
8. **Code fingerprint.** `guards.code_sha256(root)` hashes `relpath\0bytes\0` per file, over sorted `replay_lab/*.py` and `scripts/*.py`.
   - Script 04 fills the new template field `{{code_sha256}}` (§3, line "Code fingerprint (`code_sha256`)").
   - `guards.code_changed_since_prereg()` reads it (from the tag), recomputes it and prints a loud WARNING if it differs. It returns None when no fingerprint is recorded.
   - Called by the live main replay (script 20, right after the tag-before-start check). In 31 main it is stored as `decision.json["code_changed_since_prereg"]`. It warns and never aborts.
   - Note: the value is recorded when script 04 runs, so the RUNBOOK says to run 04 right before tagging.

   Tests:
   - `test_code_sha256_covers_package_and_scripts_only`
   - `test_code_changed_since_prereg`
   - `tests/test_replay.py::test_script_main_live_warns_when_code_changed_since_prereg`
   - the fingerprint assertion in `test_scripts_02_03_04_run_on_fixture`
   - the 31 evidence test above.
9. **Timing evidence.** `analysis.prereg_evidence(started_at)` adds four fields to `decision.json`:
   - `prereg_tag_commit_time`
   - `experiment_started_at`: Flagsmith's server `started_at`, as stored in `flagsmith_ids.json` by script 11.
   - `prereg_remote_sha`: from `git ls-remote --tags origin refs/tags/prereg`, only if `origin` exists; 30 s timeout, `GIT_TERMINAL_PROMPT=0`.
   - `code_changed_since_prereg`

   The check itself is unchanged (it compares against the tag's commit time). README and DEMO-SOURCE now say "the tag's commit time precedes the experiment start". There is no proof-of-order claim.
   Tests: `test_script_31_main_uses_tagged_prereg_and_records_evidence`; and `test_script_31_main_and_aa_study_on_synthetic_mirror` (remote and code fields are None when nothing is recorded).

## Group D: FIX-BEFORE-LIVE items (`7fabd72`)

10. Script 20 has `dry_run_params(artifact) = json.loads(canonical_ranker_params(artifact))["campaigns"]`, used for the dry run.
    Test: `tests/test_replay.py::test_dry_run_uses_canonical_rounded_params`. It uses full-precision floats and checks that the dry params equal the flag's params and differ from the raw artifact, and that 200 slates are identical.
11. **Stale document.** I read the installed SDK (`.venv/.../flagsmith/flagsmith.py:492-510`). `_environment_updated_at` is the document's server-side `updated_at`, so it stays the same on a successful fetch when nothing changed. Using "abort if it didn't change" would abort every healthy run. The attribute that changes on every successful fetch is `_local_evaluation`: a new `LocalEvaluation` object is installed on success, and kept on swallowed fetch or parse errors. `rp.refresh_environment(fs)` aborts if that object is unchanged. The final check in script 20 uses it.
    Test: `test_refresh_environment_aborts_on_stale_document`.
12. `check_tag_before_start` reads naive timestamps as UTC (both arguments).
    Test: `test_naive_started_at_is_utc`.
13. Day-0 **D9**: `count(*) - count(DISTINCT row_id)` per (policy, campaign) file. It reads no clicks. Script 02 and the docstrings now say D1-D9. The `write_log` fixture accepts an optional `row_id`.
    Tests (`tests/test_day0.py`): `test_d9_row_id_unique_per_file` and `test_d9_reads_no_clicks`; the D-list assertions were updated in day0 and scripts.
14. `.gitignore` adds `.env.tmp`, `.env.*.tmp`, `*.tmp/`, `.tmp/`. `git status` is clean.
    Test: `tests/test_config.py::test_gitignore_covers_key_temp_files_and_duckdb_spill` (uses `git check-ignore`; `.env.example` stays unignored).

## Group E: docs (`ae92aa9`)

15. `LIMITATIONS.md` (the "+50%" was on line 7, not 70): now reads "see `artifacts/power.json`; amendment 1 estimates roughly +79% under the decision rule before real counts".
16. README: "on average 1 in K rows" and "about 50/50". The tag wording was done in group C.
17. DEMO-SOURCE:
    - the exactly-once wording was replaced as specified;
    - "Proves the order of events" became "Shows the tag's commit time precedes the experiment start" (group C);
    - "exactly 1 in K" became "on average 1 in K";
    - I also changed "50/50" to "about 50/50" there.
18. `all_dry.py` passes `-c commit.gpgsign=false -c tag.gpgsign=false` on the throwaway commit and tag.
    Test: `tests/test_scripts.py::test_all_dry_disables_gpg_signing_on_throwaway_commit_and_tag`. I confirmed it fails without the fix.
19. RUNBOOK changes:
    - a sandbox-rehearsal checklist: CLI list arrays, `__future__` flag write on a throwaway flag, exposure `experiment_id` plus n/sum, eval JSON, Complete then `is_final` without a refresh;
    - an Organisation → Usage quota step;
    - the `.env.tmp` warning;
    - "Prereg tag before ANY random-log replay (dry runs included)";
    - an updated order: setup early, 04 right before the tag, the 31 reconcile behaviour, the 40 refusals, and stopping Streamlit.

## Verification

- `uv run pytest -q`: **284 passed** (249 at base).
- `make all-dry`: **"all-dry OK: every stage ran on synthetic data"** (sandbox, aa, validation and main dry runs; main uses the canonical params).
- Secrets grep: `git grep -nE "ser\.[A-Za-z0-9]{12,}|Api-Key [A-Za-z0-9]{12,}"` and 40+ character alphanumeric tokens (excluding hex SHAs) over HEAD: **no hits**.
- `git tag`: **empty**. No push. No live Flagsmith call. `.env` was not opened. Nothing was downloaded.

## Notes and residual concerns

- `_local_evaluation` (item 11) is a private SDK attribute. It is safe under the pinned `flagsmith>=6.6,<7`; re-check it on any SDK bump.
- These review-2 items were outside the brief and are not done:
  - I3's second location, `app/pages/1_Shopper.py:54`, still uses unrounded params (demo only);
  - I11, the SRM "block permutation" wording in the PREREG template and app, which must be fixed before the tag or logged as a deviation;
  - I12, setup only logs on a params SHA mismatch;
  - I13, the main experiment can use the "last PREREG commit" fallback before the tag.
- `31 main` loads `.env` settings only when it has to refresh. The real run needs `FLAGSMITH_API_KEY` and `FS_EXPERIMENT_CLIENT_KEY` then.

---

# Fix round 2 (after re-review)

| Commit | Subject |
|---|---|
| `f2b7c97` | fix(round 2): tag-only hypothesis SHA, hard params mismatch, decision overwrite guard, R20 tolerance |
| `9e63bed` | docs(round 2): SRM sign-flip wording, R20 reconcile text, tag-only main, softened demo claims |

## Must-fix

- **(ii) SRM wording.**
  - `PREREG.template.md` §9 now reads "block sign-flip p-value on per-block arm imbalance (plus the naive chi-squared, labelled as such)".
  - The `app/pages/3_Results.py` label is now "block sign-flip p", and the script 31 print says "block sign-flip".
  - The A/A "block permutation" wording is unchanged.
  - The JSON key `srm_p.block_permutation` is kept. Renaming it would touch analysis, 31, the app and two test fixtures, which is not trivial enough.
- **(iii) Params SHA mismatch and bad flag values.**
  - `run_setup` with `main`: a PREREG SHA that differs from the artifact now raises `RuntimeError("…does not match…")`.
  - **Interpretation:** if PREREG.md records no SHA yet (pre-04, pre-tag setup), it still logs "skip" rather than raising, so the early setup run keeps working.
  - `verified_ranker_params`: a non-JSON flag value raises `ReplayAborted("smart_ranker_params is not JSON (setup did not write it?)")`, and a `PreregMismatch` is converted to `ReplayAborted`, keeping the original as its cause.
  - Tests:
    - `test_setup_raises_on_params_sha_mismatch`, which replaces the old skip test;
    - `test_verified_ranker_params_non_json_flag_aborts_cleanly`;
    - `test_verified_ranker_params_reads_sha_from_the_tag`, which now expects `ReplayAborted` caused by `PreregMismatch`.
- **(iv) Main hypothesis SHA from the tag only.**
  - `prereg_commit_sha` is now `rev-list -n1 prereg` only, with no PREREG.md-commit fallback.
  - The refusal message names the tag.
  - The `prereg_repo` fixture now tags the commit.
  - The RUNBOOK says main needs the tag and that its hypothesis carries the tagged SHA.
  - Tests: `test_prereg_commit_sha_comes_from_the_tag_only` and `test_setup_refuses_main_with_committed_but_untagged_prereg`.
- **Imp#1 (no silent re-read).** `31 main` exits if `decision.json` already has `reconciled: true`. With `--force` it overwrites and prints "FORCED re-run … log this as a deviation in PREREG section 11".
  - Test: `test_script_31_main_refuses_to_overwrite_reconciled_decision`.
- **R20 (clicks tolerance).** Per arm, `clicks_match` now allows `|a−b| <= max(0.5% · max(a,b), 1)`. The identities tolerance is unchanged. The `reconcile` docstring and PREREG §5 are updated.
  - Test: `test_reconcile_clicks_tolerance_is_max_of_half_percent_and_one_click`, which checks the boundaries at 40 clicks (±1 passes, ±2 fails), at 400 clicks (±2 passes, ±3 fails), and n at 0.498% (passes) and 0.74% (fails).
- **Imp#3 (reconcile print).** The progress line shows only `n_match`, `clicks_match` and `gaps={arm: {n_gap, sum_gap}}` (absolute values), never per-arm n or sum. The script 31 docstrings and PREREG §5 are softened to match.
  - Test: `test_script_31_main_times_out_without_decision` now also asserts that no per-arm n or sum appears and that the gaps are printed.

## Cheap items

- The Shopper page builds `smart` from `json.loads(canonical_ranker_params(artifact))["campaigns"][campaign]`. This one has no dedicated test; the app page tests still pass.
- Script 40 exits with a clean message when `decision.json` is missing. Test: `test_script40_clean_message_without_decision`.
- `refresh_environment` retries once after a 5 s sleep (the sleep is injectable). Test: `test_refresh_environment_aborts_on_stale_document`, which covers success, a failure followed by a successful retry, and two failures (abort).
- DEMO-SOURCE wording:
  - "Proves no events were lost" became "Checks Flagsmith's counts match our local record";
  - "mathematically proven, unbiased estimate" became "unbiased estimate … under the paper's assumptions (Li et al. 2011, Thm 1)".

## Verification (round 2)

- `uv run pytest -q`: **289 passed**.
- `make all-dry`: **OK**.
- Secrets grep (`ser.`/`Api-Key` tokens, and 40+ character non-hex tokens over HEAD): **no hits**.
- `git tag`: **empty**. `git status`: clean. No push, no live calls.
