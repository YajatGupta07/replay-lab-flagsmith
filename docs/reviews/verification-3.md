# Replay Lab: independent verification 3

**Date:** 2026-11-29. **Commit verified:** `b4e2c51` on `build/replay-lab` (fresh clone into scratch space).
**Scope:** read-only. No edits to the repo, no tags, no pushes, no Flagsmith calls, `.env` never opened, no dataset download.
The only file written in the repo is this report (in the gitignored `.superpowers/`).

## Verdict

**Ready for the live run, with three fixes recommended first** (all small; none of them is a test failure).
The code does what the docs say it does. All 289 tests pass on a clean checkout, also with every non-loopback socket blocked. `make all-dry` passes, and every hard rule holds.
The remaining risks sit in the parts that tests cannot reach:
- **I1:** the "before" eval proof compares remote (Edge) evaluation with local evaluation, and nothing checks this in the sandbox first;
- **I2:** if the remote-config value never reaches the SDK document, the run gets stuck, and only after `main` has started;
- **I3:** a decision can be locked in on a partial replay.

## 1. Clean-checkout results

| Check | Result | Time |
|---|---|---|
| `git clone` + `git switch build/replay-lab` | HEAD `b4e2c51`, clean | - |
| `uv sync` | OK (flagsmith 6.7.0, duckdb 2.0.1, pandas 3.1.1, numpy 2.4.6, streamlit 1.67.0) | 0.3 s (warm cache) |
| `uv run pytest -q` | **289 passed**, 0 failed, 0 warnings shown | 59.7 s (71 s wall) |
| pytest with a socket/DNS-blocking plugin (non-loopback `connect` and `getaddrinfo` raise) | **289 passed**, so no test touches the network | 50.5 s |
| `make all-dry` | **OK**: sandbox, aa, validation and main dry replays all pass the offline acceptance check; no `prereg` tag is left in the clone | 85.5 s (README says about 80 s) |
| Extra (not covered by all-dry): script 04 + `31_analyse.py main / validation / aa-study` on the all-dry synthetic repo, with a hand-made Flagsmith results JSON and no network | All four ran. PREREG.md was filled with no `{{` left. `decision.json` was written, `formula_matches_flagsmith=True`. A second `31 main` refuses to overwrite. V1/V2/V3 computed. A/A study took about 1 s for 1,000 permutations | about 2 s each |

## 2. Coverage (`--cov=replay_lab --cov=app --cov=scripts`, 92% total)

| Module | Cover | Riskiest uncovered lines |
|---|---|---|
| replay_lab/replay.py | 98% | 204 (keyless variant raise), 355 (params size cap), 398 (`prereg_tag_time` git call, never run in tests), 566 (sink unhealthy on close, so the run is not marked completed) |
| replay_lab/flagsmith_setup.py | 99% | 72 (flag value too large), 157 (`_pick` non-dict), 288 (the params write is skipped when PREREG has no SHA) |
| replay_lab/flagsmith_api.py | 98% | 51-52 (HTTP-date `Retry-After`) |
| replay_lab/analysis.py | 98% | 176 (fewer than 2 blocks), 247-248 (`_git_out` OSError/timeout), 290 (`rule_2`-failed reason branch) |
| replay_lab/guards.py | 98% | 66 (tag exists but holds no PREREG.md) |
| replay_lab/replay_io.py | 85% | 37-40 `rows()`, 54-56 (missing file while the checkpoint vouches for rows, i.e. the data-loss guard), 60 (short file guard) |
| replay_lab/stats.py | 96% | 82, 145, 204, 227 (input-validation branches) |
| replay_lab/fitting.py | 96% | 91 (no BTS clicks), 153/159 (D6 drop branches), 202 |
| replay_lab/data.py, day0.py, policies.py, ship.py, artifacts.py, config.py, probe.py | 95-100% | none of note |
| scripts/20_replay.py | 86% | **85-93: the live `main` branch (`verified_ranker_params` plus the `final_check` closure)**. I read it and the signatures match, but no test runs it |
| scripts/31_analyse.py | 88% | **128-140 `do_validation`** (I ran it by hand on synthetic data: OK), 152 |
| scripts/10, 11, 30, 00, 01 | 0% | thin CLI wrappers; their libraries are covered |
| app/pages/1_Shopper.py | 85% | live-Flagsmith lookup branch (64-65, 74-76) |
| **TOTAL** | **92%** | |

The decision gate (`analysis.decide`, `reconcile`), the replay loop, the checkpoint and resume logic, and the prereg guards are all covered. The gaps that matter are the live-only wiring (script 20 lines 85-93, script 11, script 30), which only the sandbox rehearsal can exercise.

## 3. Hard-rule audit

| Rule | Result | Evidence |
|---|---|---|
| (a) No random-log `click` read before the `prereg` tag | **PASS** | There is one gate: `data.load_window` (data.py:239) calls `guards.require_prereg()` when policy is random, `click` is requested, the window overlaps the replay window, and `allow_replay_clicks` is False. Every call site that reads clicks: `replay._campaign_rows` (replay.py:85), reached from `scripts/20_replay.py:100` and `app/pages/1_Shopper.py:45/47`, always with `allow_replay_clicks=False`; `analysis._block_counts` (:327-328) and `analysis._ipw_numerator` (:338-341) call `require_prereg()` first and then pass True; `validation_report` (:375) also calls `require_prereg()`. The fitting.py and day0.py click reads are BTS only (fitting.py:76,138,235; day0.py:169,189). The direct `read_parquet` calls in day0.py (75, 90, 110, 239) select counts, propensity, ts and row_id only. The mirror CSV reads (31_analyse, app pages) read files that only exist after a guarded replay. Script 04 uses published CTRs. Script 20 `main` also calls `require_prereg()` up front. |
| (b) No secrets in tracked files or git history | **PASS** | `.env` / `.env.tmp` have never been tracked (`git log --all -- .env .env.tmp` is empty). A `git log --all -p` scan for `ser.`, `Api-Key <20+>`, `gh[opusr]_`, `sk-`, `AKIA` and `FLAGSMITH_API_KEY=`/`FS_*KEY=` values found only test placeholders (`ser.SERVER-sandbox`, `CLIENT-experiment`, ...). A generic high-entropy scan of added lines found no tokens. `.env` is mode 600. **Privacy (not a secret):** history and HEAD contain personal details: college name and GSoC in `docs/research/hackathon/*`, `docs/handoff/build-log/*`, `HANDOFF.md`, and a local `/Users/<name>/...` scratch path. See I4. |
| (c) Flagsmith is load-bearing | **PASS** | Assignment: `FlagsmithAssigner` (replay.py:190), local evaluation, refuses unless `in_experiment` and the experiment id match. Exposures and conversions: `FlagsmithSink` (replay.py:248), exposure before conversion. Inference: Flagsmith results are the source of truth (`analysis.extract_inference`, `decide` rule_1). Remote config: `verified_ranker_params` reads `smart_ranker_params` from the SDK document, with a 3-way SHA check at start and end. Rollout: `complete_experiment` (flagsmith_api.py:117) via script 40. CLI eval proof: ship.py and script 41. Setup as code: flagsmith_setup.py (project, environments, keys, features, keyed variants, warehouse, metric, experiments). If Flagsmith is removed, there is no assignment, no inference and no decision. |
| (d) No live Flagsmith calls in tests | **PASS** | The full suite passes with non-loopback sockets and DNS blocked. The REST tests use a fake session, the SDK tests use stub clients, and the CLI is injected. |
| (e) Every module has a docstring | **PASS** | An AST check over replay_lab/, scripts/, app/ (recursive) and tests/ found no missing module docstrings (empty `__init__.py` files excepted). |
| (f) .gitignore covers .env, .env.tmp, data/, DuckDB spill | **PASS** | `git check-ignore` reports these as ignored: `.env`, `.env.tmp`, `.env.local.tmp`, `data/x`, `.tmp/x` (DuckDB's default in-memory spill dir), `*.tmp/`, `.superpowers/`. `results/`, `artifacts/` and `PREREG.md` are trackable, as intended. |

## 4. Runbook walk (docs/RUNBOOK.md)

| Step | Command and args exist? | Preconditions enforced in code | Gap a human could hit |
|---|---|---|---|
| 1 Env | `.env.example` has every key | `load_settings(required=...)` per script | none |
| 2 `10_flagsmith_setup.py` early, plus sandbox rehearsal | yes (`--only` optional) | main is refused without tag and filled §1 (flagsmith_setup.py:257) | The rehearsal checks the `__future__` PATCH echo but **not that the SDK document shows the value** (I2). The eval check looks only at the output shape, **not whether the variant matches the mirror** (I1). Line 3 says "`30_refresh_results.py sandbox` shows n about 250/250", but script 30 prints only `as_of`/`is_final`, so the JSON must be opened (M2) |
| 3 `00`, `01` | yes | 00 asks `[y/N]` | none |
| 4 `02` (D9) | yes | D9 row_id uniqueness | none |
| 5 `03` | yes | none | none |
| 6 `04` | yes | refuses to overwrite PREREG.md without `--force` | Code edits between 04 and the tag only **warn** (by design, disclosed) |
| 7 Review and commit PREREG.md (+ artifacts/) | manual | if the artifact is not committed, the setup/replay SHA checks still catch any change | none material |
| 8 `git tag prereg` + push | manual | guards read the plan from the tag; a differing working copy aborts | The tag must be on a commit that contains PREREG.md (otherwise PreregMismatch, raw traceback, but it blocks) |
| 9 `10` again | yes | main needs tag + §1; params SHA mismatch raises | **Param write is not verified through the SDK** (I2) |
| 10 Wait 5 min | not enforced | an early 403 makes the sink unhealthy, so it aborts before the checkpoint advances (self-healing) | none (the warehouse is made at step 2, hours earlier) |
| 11-13 `11_start_experiment.py <run>`, `20_replay.py --experiment <run>` | yes | 20 before 11: the assigner raises "experiment not live" before any event. aa/validation before the tag: `PreregRequired` on the first row read, no events (it leaves a stray checkpoint with a misleading `started_at`, M4). main: tag + tag-before-`started_at` + params SHA | none blocking |
| 14 `30_refresh_results.py <run>` | yes | 429 throttle handled | none |
| 15 `31_analyse.py main / validation / aa / aa-study` | yes | reconcile-before-decide; no overwrite without `--force` | **No check that `checkpoint_main.json` is `completed`** (I3) |
| 16 `41 --phase before` | yes | needs status `running` | I1 |
| 17 `40` | yes | needs the before proof PASS + `reconciled: true` | inherits I3 (a decision on partial data passes) |
| 18 `41 --phase after` | yes | needs status `completed` | Edge propagation delay could need a rerun (M6) |
| 19 streamlit | yes | events disabled in the app | none |
| 20 Fill README | manual | none | none |

## 5. Findings

### Critical
None found.

### Important

**I1. The "before" eval proof compares Edge (remote) evaluation with local evaluation, and the rehearsal never checks that they agree.**
- **Where:** `ship.flagsmith_eval_cli` (ship.py:47) runs `flagsmith eval ... -e <client key>`. The CLI's `--sdk-api-url` defaults to edge.api.flagsmith.com, so this is remote evaluation. The mirror's variants come from SDK local evaluation (`FlagsmithAssigner`).
- **Why it matters:** `docs/research/flagsmith_sdk_api_cli.md:123-124` marks the parity of the Edge hash key (the override's feature-state id) as **[UNVERIFIED]**. If Edge buckets differently, `41 --phase before` fails, and `40` refuses to Complete. This shows up only at the end of the run.
- **Fix:** add a rehearsal step. After the sandbox replay, run `flagsmith eval rec_strategy_sbx -i <id> --json -e <sandbox client key>` for about 10 identifiers from `data/derived/identifiers_sandbox.csv`, and compare each result with that row's `variant`. If they differ, switch the "before" proof to SDK local evaluation (same client as the replay) and keep the CLI for "after".

**I2. If the `smart_ranker_params` value does not reach the SDK environment document, the run gets stuck after `main` has started.**
- **Where:** `set_feature_value` (flagsmith_api.py:138-153) checks only the PATCH response. `start_run` (flagsmith_setup.py:301) does not check the params at all. The first SDK read is in `20_replay.py` (`verified_ranker_params`), after `11 main` has recorded `started_at`.
- **Why it matters:** once `started_at` exists, setup refuses to rewrite the flag (flagsmith_setup.py:281-282). A v2-versioning or publish surprise would therefore leave `main` started and unreplayable, with no code path to recover.
- **Fix (about 5 lines):** in `scripts/11_start_experiment.py`, when `run == "main"`, call `fs.update_environment()` and then `rp.verified_ranker_params(fs, read_json(ARTIFACTS_DIR/"smart_ranker.json"), ROOT/"PREREG.md")` **before** `start_run`. The client there already uses the server key. Also add "SDK `get_environment_flags()` shows the value" to rehearsal line 2.

**I3. The decision (and Complete) can be made on a partial replay.**
- **Where:** `scripts/31_analyse.py:98-114` (`do_main`) and `do_aa_study` read `results/mirror_main.csv` without checking `results/checkpoint_main.json["completed"]`. `40_complete_and_ship.py` checks only `reconciled`.
- **Why it matters:** after a crash mid-replay, a "let's see where we are" run of `31 main` reconciles the partial mirror with Flagsmith's partial counts and writes an irrevocable `decision.json`. That breaks the fixed-sample pre-registration, and undoing it needs `--force` plus a logged deviation. The rule "Read once, at exhaustion" is only enforced by process.
- **Fix:** at the top of `do_main` and `do_aa_study`, `sys.exit` unless `Checkpoint(RESULTS_DIR/"checkpoint_main.json").load()` exists with `completed is True`. Optionally apply the same check in script 40 for each run.

**I4. Making the repo public will expose personal details in git history.** (Submission requirement; does not affect the live run.)
- **Where:** HEAD and history hold the college name, GSoC and organiser names in `docs/research/hackathon/*`, `docs/handoff/build-log/{global-constraints,progress-ledger}.md`, `docs/handoff/HANDOFF.md` and `docs/research/*`, plus a local home-directory scratch path. Scrubbing HEAD leaves all of it in history.
- **Fix:** publish a fresh public repo (or an orphan branch with squashed history) containing only the scrubbed tree, **and** push the `prereg` tag there before the main run, so its timestamp stays public. Decide this **before** tagging, because a rewritten history changes the tagged commit SHA that goes into the experiment hypothesis.

**I5. Real-data scale is still untested.**
- **What:** all-dry uses 630k synthetic rows. The real run converts about 12 GB of CSV, fits on about 24M BTS rows and replays 2.69M rows.
- **Evidence:** throughput is about 78k rows/s for the main dry run and about 30k rows/s for validation (BTS replica, Python per-row). So the offline check plus replay takes about 1-2 minutes per run before network time. Parquet conversion and fitting at full scale have never been timed (HANDOFF §11).
- **Fix:** none needed in code. Time `01` and `03` first and watch memory.

### Minor

- **M1.** `docs/demo/DEMO-SOURCE.md` is stale and claims results that do not exist yet:
  - line 7: "245 tests", "Tasks 1–11" (now 289, Tasks 1–12);
  - line 17: "proved the method predicts";
  - line 109: "Proves the method predicts reality";
  - line 87: "reproduces Flagsmith's formula to 1e-6, proving...", which `formula_matches_flagsmith` can only confirm after the live read (and which fails if Flagsmith rounds its output);
  - line 132: "you can trust it".

  Make each of these conditional on the result, or fill it in after the run.
- **M2.** RUNBOOK sandbox line 3 says script 30 "shows n about 250/250 and sum about 50/75". Script 30 prints only `as_of`/`is_final`. Either print the per-arm `n`/`sum` for `sandbox` only, or say "open `results/flagsmith_results_sandbox_*.json`". The expected values from the dry run are about 268/242 identities and about 53/70 clicks.
- **M3.** `CLAUDE.md` Layout is stale. It says `flagsmith_api.py, probe.py, replay.py, analysis.py (Tasks 6–9, not yet written)` and leaves out `flagsmith_setup.py`, `replay_io.py` and `ship.py`. `HANDOFF.md` §0/§6/§9 are also stale (superseded by the status updates, but §0 still says "expect 96 passed").
- **M4.** A pre-tag live `20_replay.py --experiment aa|validation` writes `results/checkpoint_<run>.json` (`replay.py:512` `save(False)`) before `PreregRequired` is raised on the first row. The later real run resumes from it with the old local `started_at`. This is harmless, because the proofs use Flagsmith's `started_at`, but it is confusing in committed results. Delete the stray checkpoint, or move `save(False)` after the first row.
- **M5.** README says the dataset is "not redistributed here", but committed `results/mirror_*.csv` files will hold about 70k derived rows (ts, item, position, click). CC BY 4.0 allows this with attribution. Reword to "only a derived per-accepted-row mirror is included".
- **M6.** The `41 --phase after` run straight after Complete may see the Edge cache from before Complete and print a FAIL. Add a note to the runbook: wait about a minute, then rerun (it is safe).
- **M7.** `scripts/all_dry.py:21` SKIP excludes `.env` but not `.env.tmp`, so a leftover key file would be copied into the temp dir (it is deleted afterwards). Add `".env*"`, keeping `.env.example` irrelevant.
- **M8.** Test gaps on live-only wiring: script 20 lines 85-93, script 11, script 30, and `replay.py:566` (sink unhealthy on close). These are low risk because the underlying functions are tested, but a 20-line test that drives `scripts/20_replay.main(["--experiment","main"])` with a stub `make_fs_client` would cover the live main branch.
- **M9.** An untracked `docs/research/improvement-backlog.md` appeared in the working tree during this check (not created by me). Decide whether to commit it.

## 6. What is most likely to fail on the first live run

1. The eval-proof variant mismatch (I1). It is checkable in 2 minutes during the sandbox rehearsal.
2. The remote-config value not visible to the SDK (I2). It is checkable during the sandbox rehearsal or with the pre-start check.
3. CLI flag syntax on the first `10_flagsmith_setup.py`: `project list --organisation`, `environment key create <env> --name`, `feature create ... -e <client key>`. These are verified from CLI source but not yet run (the CLI is not installed: `which flagsmith` finds nothing). Failures are loud and setup is idempotent, so a rerun is safe.
4. Ingestion lag stretching the reconcile loop (`31 main` gives up after 12 refreshes, about 1 hour) and the warehouse first-connect delay. Both fail safe: no decision is written.

## Not checked

- Anything that needs the live Flagsmith API, the real dataset or the CLI binary.
- The behaviour of the Streamlit pages in a real browser (covered only by AppTest).
- The statistical correctness of the formulas beyond what the tests assert (earlier reviews covered this).
