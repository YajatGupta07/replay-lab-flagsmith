# Task 8 report: replay engine

**Status:** DONE (commit `7f0723e` on `build/replay-lab`)
**Tests:** `tests/test_replay.py` 54 passed; full suite 200 passed (35.8 s).

## What was implemented

Files (new):
- `replay_lab/replay.py`: the algorithm and the Flagsmith wiring.
- `replay_lab/replay_io.py`: durable outputs (`CsvAppender`, `MirrorWriter`, `Checkpoint`, `identity_sha`). I split these out (the brief allows it) so `replay.py` stays about the algorithm.
- `scripts/20_replay.py`: the CLI, `--experiment {sandbox,aa,validation,main} [--dry-run]`.
- `tests/test_replay.py`

### Data streaming
- `iter_rows(con, campaigns, start, end, with_affinity, allow_replay_clicks, with_click=True, batch_size=100_000)`:
  - opens one DuckDB cursor per campaign and streams it with `to_arrow_reader(100k)`;
  - merges the streams with `heapq.merge` on `(ts, campaign, row_id)`, so a whole file is never held in memory;
  - reads clicks through `data.load_window`, so the prereg guard applies;
  - with `with_click=False`, no click is read (click = -1). Only the offline check uses this, and `replay()` refuses such rows.
- Each cursor runs `SET TimeZone='UTC'` itself. I verified that DuckDB cursors do **not** inherit the parent connection's setting: a new cursor reported `Asia/Kolkata` (F5).

### Run specs, assigners and sinks
- `RUN_SPECS` follows amendment G and ruling:
  - sandbox: `sbx-`, `rec_strategy_sbx`, env sandbox;
  - aa: ALL, Nov 24–25, `aa-all-`, `aa_check` / `random_b`;
  - validation: ALL, full week, `val-all-`, `bts_replica`;
  - main: all/men/women, full week, `main-{campaign}-`, `smart`, env experiment.
- `RunSpec` has an extra last field, `env`.
- `FlagsmithAssigner(fs, feature, experiment_id=None)`:
  - raises `RuntimeError("experiment not live ...")` if `flag.experiment` is missing or `in_experiment` is false;
  - also raises if the experiment id doesn't match the one in `flagsmith_ids.json`, or if the variant is None.
- `HashAssigner(salt, variant_key)`.
- `FlagsmithSink(fs, feature, event, experiment_id)`:
  - exposures are sent with `value=variant` and `metadata={"experiment_id": id}`;
  - conversions use `track_event(event, identifier=...)`;
  - `flush()` calls `flush_events()`, and `close()` calls `close(timeout_seconds=30)`.
- `NullSink`, and `RecordingSink` for tests. `RecordingSink` models the SDK buffer: events count as delivered only on flush. `fail_after_exposures` makes it behave like a 401 (it drops its buffer and stays unhealthy).
- `make_fs_client(server_key)` uses exactly the global-constraints config.

### Replay loop (`replay()`)
- **Per row:**
  - prefilter;
  - assign;
  - check the variant is control or the run's variant key, otherwise `ReplayAborted`;
  - exposure, then conversion;
  - buffer the mirror row and identifier row.
- **F4:**
  - every `flush_every` (1,000) accepted rows, `sink.flush()` runs, then `sink.healthy()`;
  - only after a healthy flush are the buffered mirror and identifier rows appended and the checkpoint saved (atomic temp file + `os.replace`);
  - on any abort, nothing unflushed is written and the checkpoint stays at the last flushed row.
- **Resume:**
  - rows with key ≤ the checkpoint's `(ts, campaign, row_id)` are skipped;
  - the counters are restored;
  - the mirror and identifier CSVs are truncated to the row counts the checkpoint vouches for. This covers a crash between the CSV write and the checkpoint write.
- **Refusals:**
  - a completed checkpoint → `ReplayAborted("already completed")`;
  - an existing mirror or identifier file with no checkpoint → refuse (protects a real run's files if someone deletes its checkpoint);
  - rows out of order → `ValueError`.
- **Gross live guard (amendment D):** once scanned ≥ 200k, the run aborts if accepted / Σ_c(scanned_c/K_c) is outside [0.5, 1.5]. That is the same as accepted/scanned outside [0.5/K̄, 1.5/K̄]. There is no binomial 5σ test.
- **End of run:**
  - final flush and commit;
  - `final_check()` (main: `fs.update_environment()`, then re-verify the params SHA);
  - `sink.close()`, followed by a health check;
  - only then is the checkpoint saved with `completed=True`.
- `offline_acceptance_check(rows_iter_factory, control, treatment, spec, k_by_campaign=None, tol=0.10)`:
  - runs click-free over all rows;
  - computes each policy's acceptance per campaign and requires it to be within 1/K ± 10% relative;
  - raises `ReplayAborted` if any campaign fails, otherwise returns the numbers.
  - It needs `spec`, because policies are seeded by the identifier.
- `verified_ranker_params(fs, artifact, prereg_path)` (amendment E):
  - reads `smart_ranker_params` with `fs.get_environment_flags().get_flag(...)` and requires it to be enabled, a string, and ≤ 20,000 bytes;
  - pops `sha256` and recomputes it over `json.dumps(sort_keys, compact)`;
  - requires it to equal the claimed value, `ranker_params_sha256(artifact)` and the PREREG.md SHA;
  - returns the per-campaign params, which are used to build the SmartRankers.
- `check_tag_before_start(tag_time, started_at)` and `prereg_tag_time()` (`git log -1 --format=%cI prereg`).

### Script
- **`main` (live):**
  1. `require_prereg()` runs first, before any client exists.
  2. Tag commit time < `started_at` from `artifacts/flagsmith_ids.json`.
  3. Params are read from Flagsmith and SHA-verified, with a final re-check.
- **Other runs:** the offline acceptance check runs first for every run, then the replay with tqdm.
- **Dry run:**
  - uses `HashAssigner` + `NullSink` and builds no SDK client (a test asserts this);
  - main dry-run uses the local artifact;
  - outputs get a `_dryrun` suffix, so a dry run can never write `checkpoint_main.json` and block the real run.
- **Outputs:** `results/mirror_{tag}.csv`, `results/checkpoint_{tag}.json`, `data/derived/identifiers_{tag}.csv`.

## TDD
- **RED:** `tests/test_replay.py` was written first. Collection failed with `ImportError: cannot import name 'replay'`.
- **GREEN:** after the implementation, 48/49 passed. The one failure was a wrong assumption in my own test (fixture timestamps differ across campaigns because K changes the RNG draws). I fixed the test and kept the sortedness and interleaving checks. Result: 49/49.
- Script tests were added afterwards (5 tests), including a live-path test with a fake SDK client and fake settings (no `.env` read). Final: 54/54, full suite 200/200.

**Review-focus tests:**
- `test_replay_aborts_when_sink_disabled`: unhealthy after 300 exposures. The checkpoint is not completed, and mirror = identifiers = checkpoint counter = delivered = 300.
- `test_resume_skips_processed_rows`: across the aborted run and the resumed run, no identifier is exposed twice. The merged mirror equals an uninterrupted run's mirror, row for row (excluding `sent_at`).
- `test_resume_truncates_rows_written_after_checkpoint`
- `test_completed_run_refuses`
- `test_acceptance_drift_aborts`: adapted to the gross guard. An out-of-range policy (indexing-bug stand-in) aborts after `guard_after`. A healthy run, and a broken run below the threshold, do not abort.
- `test_flagsmith_assigner_raises_when_not_live`
- `test_prefilter_equivalent_to_no_prefilter`
- `test_acceptance_rate_close_to_one_over_k`
- `test_exposure_before_conversion_and_only_on_accept`

**Brief step 6:** `test_script_aa_dry_run_on_fixture` runs `--experiment aa --dry-run` on the planted fixture (K=8, 12,000 rows over Nov 24–25). Accepted/scanned ≈ 1/8. It is 1/80 only on real data; the fixture uses K=8 because 1/80 ± 10% is not testable on a small fixture. No real data exists locally, so the real-data run was not done.

**Performance:** a synthetic benchmark (RandomPolicy vs SmartRanker with affinity, NullSink, real CSV writes) ran at about 105k rows/s, so about 26 s for 2.7M rows. The offline check is another pass of similar cost. `SmartRanker.slate` takes 1.9 µs per row, so I did not add the affinity cache.

## SDK facts verified (flagsmith 6.x in `.venv`, `flagsmith/`)
- `track_exposure_event(feature_name, identifier=None, value=None, traits=None, metadata=None)`: `flagsmith.py:431`. It does **not** add `experiment_id`. `get_experiment_flag` adds `metadata={"experiment_id": flag.experiment.id}` (`flagsmith.py:354-406`), so the sink passes it explicitly. This resolves most of the spec 9.3 [VERIFY]; the server-side effect still needs the sandbox run.
- `track_event`: `flagsmith.py:408`. `flush_events()`: `flagsmith.py:457` (returns once events are delivered, dropped or kept). `close(timeout_seconds)`: `flagsmith.py:468`. `get_identity_flags`: `flagsmith.py:291`. `get_environment_flags`: `flagsmith.py:279` (under local eval it reads the document). `update_environment`: `flagsmith.py:492`. Note that `update_environment` logs on failure rather than raising.
- `Flag.variant` and `Flag.experiment: ExperimentMetadata(id, name, in_experiment)`: `models.py:79-118`. `Flags.get_flag(...).value` reads a standard flag's value: `models.py:264-300`.
- **401/403:** `EventProcessor._outcome_of` logs ERROR "Events API refused the environment key with %d, stopping event tracking" and returns REFUSED (`analytics.py:444-455`). `_run` then sets the private `self._refused = True` and clears the buffer (`analytics.py:369-372`). There is **no public signal** (ruling R6). So the sink:
  - installs a handler on the `flagsmith.analytics` logger and treats any WARNING or ERROR from it as a failure, except the retry message "Failed to send %d events, attempt %d of %d: %s";
  - also reads `fs._event_processor._refused`.
- **Pinned messages:** every relevant message is pinned in the tests. The tests check that each one exists in the installed SDK source (via `ast`, so implicit string concatenation is handled) and that each one flips `healthy()`. The pinned messages are dropped-oldest, refused, dropping (x3), rejected, keeping, not-sending, and gave-up. One test also drives the real `EventProcessor._outcome_of(401, 3)`.

## [VERIFY] items (need the live sandbox run)
1. Do exposures sent with explicit `metadata.experiment_id` through `track_exposure_event` show up in results exactly like `get_experiment_flag`'s?
2. Do Flagsmith's sandbox `n` and `sum` match `results/mirror_sandbox.csv`?
3. That `flush_events()` really blocks until delivery under load (source says yes).

## Self-review and deviations from the brief (please check)
- **Sandbox size:** the sandbox replays **1,000** synthetic rows, not 500. A row is accepted by exactly one arm (control shows item 0, the variant item 1, K=2), so about 500 are accepted. That matches spec 8.7's "500 synthetic identities" and the 0.5k identity budget in amendment G, and it gives a known 20% vs 30% CTR. The cost is that the ruling's "500 synthetic rows" is read as 500 identities.
- **Signature changes:**
  - `RunSpec.env` added as the last field;
  - `drift_check_after` replaced by `guard_after=200_000`;
  - `replay()` gained `k_by_campaign` and `final_check`;
  - `offline_acceptance_check` takes `spec` (it needs the identifier seeding);
  - `FlagsmithSink` needs `experiment_id`;
  - `ReplayStats` gained `scanned_by_campaign`;
  - `Checkpoint.save` stores `mirror_rows` / `identifier_rows`;
  - `iter_rows` gained `with_click` and `batch_size`, and always reads the random log.
- **"Keeping N events for the next send" counts as unhealthy.** The run aborts after a sustained events-API outage (3 failed attempts) rather than advancing the checkpoint over undelivered events. This is strict but safe, and resume handles it.

## Concerns
1. **SDK buffer after an abort:**
   - **What happens:** on an abort that is not a 401 (gross guard, final check, assigner error), up to 999 accepted rows' events are already in the SDK buffer. The SDK's 5 s timer or the script's `fs.close()` may still send them. Resume then re-sends them, because they were never mirrored or checkpointed.
   - **Why it's mostly harmless:** the server dedupes exposures (same identity, same value), and an occurrence metric is not inflated by a duplicate conversion. The mirror stays exactly-once.
   - **Why it can't be avoided:** the SDK has no public way to discard its buffer.
2. **aa and validation also need the `prereg` tag.** Under amendment A2 the guard covers the whole random log (`load_window` treats Nov 24–Dec 1 as the replay window), so those runs, and their dry runs, are refused before the tag. Only sandbox can run before the tag. The run order still works, but the tag must exist before aa.
3. **The final params check uses `update_environment()`, which only logs on network failure.** If that fetch fails, the check compares the document cached up to 60 s earlier. That is acceptable, but it is weaker than a hard fetch.
4. **No real data locally**, so the real-data dry runs (aa ≈ 1/80, validation, main) have not been executed.
