# Task 7 report: Flagsmith setup and start scripts

Status: DONE_WITH_CONCERNS. Commit 7ba4a2a. Full suite: 140 passed.

## Implemented
- replay_lab/probe.py: check_experiment_live (200 probe ids, never sent as events; ok = all in_experiment and non-control share in [0.38, 0.62]).
- replay_lab/flagsmith_api.py: list_experiments(env_key), set_feature_value(env_key, feature_id, value) (GET featurestates?feature=id, PATCH the env-default state with raw string value, enabled).
- replay_lab/flagsmith_setup.py (library, so it is testable): write_env_keys (create/replace/keep, chmod 600), ranker_params_flag_value (canonical + sha256, <= 20,000 B asserted), prereg_commit_sha (tag `prereg` else last PREREG.md commit), prereg_params_sha (parsed from PREREG.md), run_cli (flagsmith ... --json; errors never include args after the first flag), run_setup, start_run.
- scripts/10_flagsmith_setup.py (--only), scripts/11_start_experiment.py <run>.
- Setup: reads ids file and .env first; FS_PROJECT_ID and all client/server keys written to .env, logs only "wrote FS_..._KEY to .env"; features via CLI (variant add --key, weight 0), asserts non-empty option keys; warehouses (list, create, test), metric, experiments for main/validation/aa/sandbox; 409 recovered via list_experiments; main refused with a clear message when no prereg tag/PREREG commit (hypothesis carries the commit SHA); smart_ranker_params written only if smart_ranker.json exists and its SHA equals PREREG.md's, else "skip" log; ends with the wait >= 5 minutes message.
- Start: skips start if status already running; update_environment() every 15 s up to 5 min; started_at saved in ids.

## Tests
tests/test_probe.py (4), tests/test_flagsmith_api.py (+3), tests/test_flagsmith_setup.py (13: env writer, flag value, git/PREREG parsing with a real tmp repo, CLI mocked via subprocess.run, full setup, idempotency + 409 recovery, no-prereg refusal, SHA mismatch skip, empty-key assert, start polling/timeout). No network, no real .env.
TDD: RED seen for the API additions (3 failed) and setup tests (collection error). The probe tests were written alongside the implementation, so I did not observe a separate RED for them.

## [VERIFY] items
- CLI --json field names: environment create (client key: tries api_key, client_api_key, key), environment key create (key, api_key), project create (id). Failure message lists field names only.
- featurestates REST endpoint shape and raw-string PATCH value (CLI fallback not implemented).
- Whether `-p replay-lab -e <experiment client key>` is accepted for feature create/variant add.
- warehouse POST payload (already marked in the API client).

## Self-review / concerns
- Experiment hypothesis for main is "Pre-registered in PREREG.md at commit <sha>." plus a pointer; it does NOT copy PREREG section 1 verbatim as spec 8.5 says (not in the rulings). Easy follow-up.
- Metrics have no list endpoint in the client, so if the ids file is lost AND a metric exists, a duplicate metric is created (harmless, noted).
- The setup-probe test event (spec 8.3 step 4) is not sent by the setup script; it needs a post-5-minute SDK client.
- Commit trailer follows global-constraints ("Claude Opus 5.5"); earlier commits on this branch use "Claude Sonnet 5.5", and the session attribution reminder says Sonnet. Controller should pick one.
- Replay (Task 8) must read flag value `smart_ranker_params` and verify the sha256 field; the value is exactly json.dumps(canonical object + sha256, sort_keys, compact).

## Fix round 1 (review I1-I3 + minors)
- I1 start_run: started_at now comes from the server's get_experiment() after start; falls back to the existing value, local time only on first-ever record; never overwritten. Test: re-run on running experiment keeps existing/server value.
- I2a: project/environment are adopted by name via `project list` / `environment list` (CLI --json, [VERIFY] output shape: list or {"results": [...]}) before creating. I2b: ids saved after project, warehouse, metric and each experiment. Tests: failure after env create then re-run does not recreate; ids persisted after partial failure; metric not duplicated.
- I3: hypothesis = verbatim PREREG.md section 1 + " (PREREG commit <sha>)"; main refused if section 1 is missing/empty/contains `{{`. Tests for both.
- m4 atomic 0600 temp + os.replace, handles `export KEY=`; m6 409 recovery ignores completed experiments; m7 test_warehouse when existing status is "created"; m8 skip smart_ranker_params if main has started_at; m9 warehouse_created_at per env. Setup-probe event deliberately not added (ruling).
- Commands: `uv run pytest tests/test_flagsmith_setup.py tests/test_probe.py tests/test_flagsmith_api.py -q` -> 43 passed; full `uv run pytest -q` -> 146 passed. Commit: see git log (fix: setup recovery...).
