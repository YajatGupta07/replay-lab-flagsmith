# Pre-tag fixes report

Final state: 300 tests pass, `make all-dry` OK, `git tag` empty, nothing pushed.

1. I2 (12cf954): scripts/11_start_experiment.py, for `main`, calls fs.update_environment() then replay.verified_ranker_params(...) before start_run; failure exits with a clear message and nothing is started. main() now takes api/fs for injection. Test: test_script_11_main_refuses_to_start_when_sdk_lacks_params (bad flag refuses, good flag starts, other runs skip the check).
2. I3 (12cf954): replay_io.replay_completed/incomplete_replay_message; scripts 31 (main, aa-study) and 40 refuse unless results/checkpoint_main.json has completed: true. Scripts 31/40 have no dry-run mode, so no _dryrun variant applies. Tests: test_script_31_refuses_partial_replay (main, aa-study; missing/incomplete), test_script40_refuses_partial_or_missing_replay; fixtures updated.
3. I1 (80eafe0): ship.sandbox_parity + `scripts/41_eval_proof.py --phase sandbox` (10 ids from identifiers_sandbox.csv, remote eval vs recorded variant, writes results/eval_proof_sandbox.txt, exit 1 on mismatch). RUNBOOK step added with "stop and report before main". Test: test_sandbox_parity_phase. Also M2: RUNBOOK script 30 description fixed.
4. row_id (fa69f9a): MIRROR_COLUMNS gets row_id after campaign; writer in replay.py updated; readers use column names so analysis/app/ship unchanged. Tests/fixtures updated; new assertion that row_id matches the identifier suffix.
5. PREREG.template.md (26752ff): covariate-balance table and A/A peeking illustration declared EXPLORATORY, not decision inputs; section 6 untouched.
6. Minors (449bd46): DEMO-SOURCE test count (300) and no "proved" before results (conditional wording); CLAUDE.md layout current; README says the raw dataset is not redistributed and describes the derived mirror; all_dry skips `.env*` (test added); M4 stray checkpoint fixed by reading the first row before the first checkpoint save (test added).

Not done: M6 (runbook note about Edge cache after Complete), M8 test gaps, I4/I5.
Note: the mirror column order change means any mirror files already committed in results/ (if any) have the old header; none were touched.
