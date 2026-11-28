# SDD ledger — plan: <repo>/docs/superpowers/plans/2026-11-28-replay-lab.md

Spec: docs/superpowers/specs/2026-11-28-replay-lab-build-spec.md (+ design doc). Research notes moved to docs/research/.
Branch: build/replay-lab (base main fbb880e, docs-only commit). Isolation: dedicated branch in a brand-new repo (no worktree needed).

## Pre-flight scan

| Rows | Produces → consumes / self-consistency | Finding |
|---|---|---|
| T1 self | creates repo/git/docs copy + config/guards | Repo, git, docs copy already done by controller → Ruling R1 |
| T1 self | Step 7 runs `/init` | Subagent can't run slash commands → Ruling R2 |
| T1→T2,T5,T8 | config constants, paths, guards.require_prereg | consistent |
| T2 self | tests reference tmp_out / obd_fixture / con_with_fixture | fixtures to be defined in tests/conftest.py by implementer; consistent |
| T2→T5,T8,T11 | load_window, connect, parquet_path, affinity_columns | consistent |
| T3 self | tests vs signatures | consistent; block_bootstrap test described not coded — implementer writes it |
| T3→T5,T9 | ArmStats, flagsmith_inference, srm, bootstrap, ipw, power fns | consistent |
| T4 self | tests vs signatures | consistent |
| T4→T5,T8,T9,T11 | RowContext, RandomPolicy, SmartRanker.from_artifact, BTSReplica.from_frame/prob, stable_seed | consistent; HashAssigner (T8) uses stable_seed |
| T5 self | fitting/day0 tests on planted fixture | needs fixture generator option for planted effects → implementer extends T2 fixture generator (allowed: test helper) |
| T6 self | uses custom Session stub (no requests_mock dep) | consistent |
| T6→T7,T9,T10 | FlagsmithAPI methods | consistent |
| T7→T8 | flagsmith_ids.json run names main/validation/aa/sandbox | consistent with RUN_SPECS |
| T7 self | shells out to CLI (not installed) | tests mock CLI; install happens in T13 → R5 |
| T8 self | FlagsmithSink health via log message matching | fragile: implementer must read installed flagsmith SDK source for exact log messages → R6 |
| T8→T9 | mirror CSV schema | consistent |
| T8→T10 | identifiers_{run}.csv via identifiers_path | consistent |
| T9→T11 | results/*.json names | consistent |
| T12 self | Makefile all-dry downloads GitHub sample + Step 1 "run make all-dry" | conflicts with Global "downloads need Yajat's OK" → R3 |
| T11 self | Step 4 "open each page" | subagent can't browse; → R7 |
| T13 | operational, needs Yajat (accounts, download approval, video) | → R4 |

## Rulings
- R1: Task 1 skips mkdir/git init/doc copy (already at fbb880e on main; work on build/replay-lab). — controller pre-created to move the session into the repo — cost if wrong: none.
- R2: Task 1 implementer writes a concise project CLAUDE.md by hand (project facts, commands, layout, prereg rule, no personal info) instead of `/init`. — subagents can't run slash commands — cost if wrong: minor doc rework.
- R3: Task 12 Makefile `all-dry` defaults to the synthetic fixture generator (tests/fixtures/make_obd_fixture.py); a `SAMPLE=github` option may download the GitHub 10k sample but is NOT run by the implementer. — spec: downloads need Yajat's OK — cost if wrong: judges' dry-run uses synthetic data unless they opt in.
- R4: Task 13 (live run) is executed by the controller interactively with Yajat after Tasks 1–12 and the final review; not dispatched. — needs accounts, approvals, video — cost if wrong: none.
- R5: Flagsmith CLI install (`brew install Flagsmith/tap/flagsmith`) deferred to Task 13; Task 7 tests mock subprocess. — cost if wrong: none.
- R6: Task 8 implementer reads the installed flagsmith SDK source (analytics/event processor) to match the exact warning/disable log messages or, preferably, a public/attribute flag that signals disabled events; pin with tests. — robustness — cost if wrong: a disabled sink goes unnoticed (Review Focus #1).
- R7: Task 11 Step 4 smoke-tests pages with streamlit.testing.v1.AppTest (headless) instead of opening a browser. — cost if wrong: visual issues caught later in Task 13.
- R8: Research notes path in plan (`research_notes/Replay Lab build research/`) → `docs/research/`. — files moved — cost: none.

## Progress
- Task 1: dispatched implementer (sonnet), BASE fbb880e, agent a2b6904f91a8c0ac8
- Task 1: implementer DONE_WITH_CONCERNS fa88d58; reviewer dispatched (sonnet) a51e643bb21ce5c9b
- Ruling R9: commit trailer "Co-Authored-By: Claude Sonnet 5.5" from sonnet subagents accepted (accurate authorship of that model) — cost: cosmetic.
- Ruling R10: untracked reports/ and research_notes/ were copied in by the app when the session moved; leave untracked (duplicates of docs/research + hackathon report) — decide at finish.
- Task 1: complete (commits fbb880e..fa88d58, review clean; minors noted: obd_dir CWD-relative (config.py:41) — later tasks should use ROOT-anchored DATA_DIR/RAW_DIR, not OBD_DIR)
- Task 2: dispatched implementer (sonnet), BASE fa88d58, agent ab798aa66368c6df3
- Task 2: implementer DONE d713c52
- Task 2: complete (commits fa88d58..d713c52, review clean). Parked minor P1: data.py:203 strict '%f' timestamp format may abort on real rows without microseconds — re-check at Task 13 build; fix with COALESCE(try_strptime(...)) if it fires. Other minors (glob chars, dup zip keys, atomic manifest, boundary/tie tests) → final review batch.
- Task 3: dispatched implementer (sonnet), BASE d713c52, agent a9568e97c56736809. (Ponytail plugin installed at user scope per Yajat mid-run; its SubagentStart hook may inject minimal-code rules into later subagents — briefs/plan remain binding.)
- Task 3: implementer DONE 5b0c1c4 (review pending; paused while Yajat installed plugins)
- Task 3: build resumed per Yajat; reviewer dispatched (sonnet) a3f8d3092f159b389. Ruling R11: commit trailer — standardize on whatever each subagent's harness reminder says (Opus/Sonnet both accepted) — cosmetic.
- Task 3: complete (commits d713c52..5b0c1c4, review clean; minors → final review batch: input validation in srm/ipw/power, zero-variance test)
- Task 4: dispatched implementer (sonnet), BASE 5b0c1c4, agent af3992b335b126999. Yajat asked for 2 parallel read-only agents (whole-project review; additions research) → outputs in .superpowers/reviews/
- Task 4: implementer DONE 9dcd618.
- Ruling R12: plan's SmartRanker test used m=3 which cannot reorder given scores (0.001*3 < 0.010); implementer's m=20 keeps the binding formula — plan defect, cost: none.
- Note for Task 5: shrinkage toy claim depends on fitted prior strength; Task 5 test must use the fitted prior or a stated strong prior.
- Task 4: complete (commits 5b0c1c4..9dcd618, review clean; minors: empty-freq StopIteration, prob() bounds, from_frame dup rows overwrite → Task 5 must aggregate before from_frame)
- Task 5: dispatched implementer (sonnet), BASE 9dcd618, agent a2b2944c303bd661d
- Parallel reviews back (.superpowers/reviews/project-review.md, additions-research.md). Critical: MDE understated (+66–79% not +50%); V1 can't fail; A/A ill-defined; clustered acceptance breaks SRM/5σ abort. Bugs to fold in: data.py:181 %f parsing (use CAST TIMESTAMPTZ), Settings repr leaks secrets, load_settings requires keys before setup, setup must not print keys, guard gaps (bts replay clicks, raw parquet reads), checkpoint must advance only after flush, DuckDB connections must pin UTC (IST default here), eval proof before+after Complete. Design decisions put to Yajat.
- Yajat decisions (AskUserQuestion): power fix = train smart on BTS log, replay full week; additions = ranker params via Flagsmith flag only; Yajat creating Flagsmith account + org API key now (into .env).
- Amendment 1 written: docs/superpowers/specs/2026-11-28-replay-lab-amendment-1.md (binding). global-constraints.md updated.
- Plan of record: when Task 5 returns → resume it with amendment A1–A4 (+F1 if touching data.py? no — separate fix task). Then "Task 2b fix wave": F1 (data.py CAST), F2 (config), F5 (UTC/TZ test) via one implementer. Later briefs (6–11) get amendment pointers: T7 ← E,F3,F8; T8 ← D,E,F4; T9 ← B,C,D; T10 ← F7; T11 ← F6.
- Task 5: implementer DONE_WITH_CONCERNS 50d0a2d; amendment committed c0a8d61; resuming Task 5 implementer for amendment A1–A4
- Task 5: rework DONE d6e5c63. Ruling R13: p_c from published random CTRs weighted by replay share (random clicks locked pre-prereg) — standard practice — cost: MDE slightly off if real CTR differs; recomputed post-run for reporting.
- Task 5: review (opus) Needs fixes — I1 load_window forced ORDER BY on aggregates (real-scale sort of ~12M×90 cols); I2 smart_ranker_params SHA PENDING in PREREG (must be computed pre-tag).
- Task 5: minor (deferred): PREREG wording vs A2 disclosure; day0.py:173 fillna→inf false leak; fitting.py:67 dead code; script 04 bare FileNotFoundError; redundant m bootstrap in _oos_eval. (Wording + NaN-day folded into round 1 as cheap.)
- Ruling R14: I2 — compute canonical params SHA now in artifacts.py (rounded 6 sig digits, sorted-key compact JSON) and fill it in script 04 before tag; setup script later writes the flag from the same canonical JSON. — amendment E intent — cost: none.
- Task 5: fix round 1/5 (4 addressed, 0 open — I1 unordered aggregates, I2 params SHA, m1, m2; commits d6e5c63..680d2aa)
- Task 5: complete (commits 9dcd618..680d2aa, review clean after 1 round). Deferred minors: artifacts allow_nan=False; oos bincount float order; Task 7 must publish exactly canonical_ranker_params + sha field.
- Task 2b: dispatched implementer (sonnet), BASE 680d2aa, agent a13db44efa3851298
- STOPPED by Yajat: Task 2b implementer killed mid-work (BASE 680d2aa); any uncommitted changes in tree are partial Task 2b work. Resume from Task 2b.
- Yajat: keep partial Task 2b test edits (tests/test_config.py, tests/test_data.py) uncommitted for later; build stopped, awaiting instruction.
- RESUMED by Yajat at Task 2b (BASE e013175); partial test edits from stopped run present in tests/test_config.py, tests/test_data.py. Remote: origin = github YajatGupta07/replay-lab (private, default branch build/replay-lab).
- Task 2b: re-dispatched implementer (sonnet), BASE e013175, agent adf397b589360bc58 (told to reuse partial test edits)
- Task 2b: implementer DONE fcd7cf3
- Task 2b: review Needs fixes — I1 load_settings(required) doesn't validate key names/str input. Minors folded: mask short values fully; narrow pytest.raises to duckdb.ConversionException.
- Task 2b: fix round 1/5 (3 addressed, 0 open; commits fcd7cf3..c9bd08b)
- Task 2b: complete (commits e013175..c9bd08b). minor (deferred): load_settings docstring should list TypeError/ValueError.
- Task 6: dispatched implementer (sonnet), BASE c9bd08b, agent a43f37732c50157c5
- Task 6: implementer DONE 0e7eb2c
- Task 6: complete (commits c9bd08b..0e7eb2c, review clean). minor (deferred): ConnectionError not wrapped/retried (doc it); clamp Retry-After; non-JSON 2xx; weak key-leak test. Carry to Task 7: no list_experiments → add it so setup can recover after 409 and stay idempotent.
- Task 7: dispatched implementer (sonnet), BASE 0e7eb2c, agent a5fb78863bf2f67f5 (amendment E, F3, F8 + list_experiments)
- Task 7: implementer DONE_WITH_CONCERNS 7ba4a2a (self-reported gaps: hypothesis not verbatim PREREG §1; no setup-probe test event; 3 [VERIFY] CLI/endpoint items)
- Task 7: review (opus) Needs fixes — I1 started_at overwritten on re-run (use server started_at); I2 partial-failure recovery (persist ids incrementally; adopt existing project/env by name); I3 hypothesis must include verbatim PREREG §1 + commit SHA.
- Ruling R15: spec §8.3 step-4 setup-probe event not added to setup — the sandbox replay (Task 8/13) sends the first identified events and starts the warehouse; avoids building an events-enabled client early (403 trap) — cost: warehouse "connected" status appears only after sandbox run.
- Task 7: minors folded into round 1: atomic 0600 .env write + `export` lines; 409 recovery filter status!=completed; re-test warehouse when status created; skip params write once main started; record warehouse_created_at. minor (deferred): redact flag values in CLI stderr.
- Carry to Task 8: params verification contract = parse flag JSON, pop "sha256", json.dumps(sort_keys=True, separators=(",",":")) → sha256 must equal both the popped value and PREREG SHA.
- Task 7: fix round 1/5 (8 addressed, 0 open; commits 7ba4a2a..a79eca3). started_at persisted by scripts/11 (checked).
- Task 7: complete (commits 0e7eb2c..a79eca3). minor (deferred): _adopt fallback-to-create on list failure should warn/retry (verify real CLI list syntax before live run — Task 13 checklist); stale .env.tmp mode; export prefix dropped; warehouse_created_at may be None; hypothesis length limit unverified; 409 recovery bare StopIteration; redact flag values in CLI stderr.
- Task 8: dispatched implementer (opus — core integration task), BASE a79eca3, agent a32614c87db615168 (amendment A1, D, E, F4, G; R6)
- RULE (Yajat, 2026-11-28): check plan usage (get_usage) after each task step; when Weekly·all-models ≥ 70%, stop dispatching and write a full end-to-end report (update docs/handoff/HANDOFF.md style), commit and push. At set: weekly 17%, 5-hour 43% (resets 16:40Z).
- Task 8: implementer DONE 7f0723e (200 tests). Ruling R16: sandbox = 1,000 synthetic rows (~500 accepted) accepted. Note: aa/validation dry runs also need prereg tag (A2) — Task 13 order: prereg tag before any random-log replay incl. aa.
- Task 8: complete (commits a79eca3..7f0723e, review clean, opus). minor (deferred, FIX BEFORE LIVE in final wave): dry-run ranker should use canonical rounded params (scripts/20_replay.py:76-80; test hides gap); final params check may read stale env doc (check _environment_updated_at changed or use REST); tz-naive started_at → TypeError (replay.py:375); stray checkpoint before PreregRequired; unclosed duckdb conns; sticky health failure (document); runbook: don't edit rollout before resuming.
- Task 9: dispatched implementer (sonnet), BASE 7f0723e, agent a01a94e793c4f6462 (amendment A4, B, C, D). Usage at dispatch: weekly 19%, 5h 56%.
- Task 9: implementer DONE_WITH_CONCERNS 626fe5a (219 tests; no separate RED; per-campaign replicas built in script 31; peeking illustration omitted — optional)
- Task 9: review (opus) Needs fixes — I1 block-permutation SRM tests wrong null (volume-driven); replace with per-block sign-flip on observed imbalance. Minors folded into round 1: decision reason field; guard inside _block_counts/_ipw_numerator; pooled multi-campaign IPW test; wording (A/A inflation = upper bound; pooling-weight note).
- Task 9: fix round 1 DONE 59d7728 (221 tests); re-review dispatched (sonnet). Usage: weekly 21%, 5h 69%.
- Task 9: fix round 1/5 (5 addressed, 0 open; commits 626fe5a..59d7728)
- Task 9: complete (commits 7f0723e..59d7728). minor (deferred): peeking illustration not implemented (optional); notes not asserted.
- Task 10: dispatched implementer (sonnet), BASE 59d7728, agent a8c55d509465b0339 (F7 before/after proof). Usage: weekly 21%, 5h 69%.
- Task 10: implementer DONE 2aab8d8 (229 tests)
- Task 10: complete (commits 59d7728..2aab8d8, review clean). minor (deferred, fix in final wave): script 40 rerun on already-final experiment can block 900s in refresh_and_wait (check is_final first); stale before-proof file; missing tests (already-completed path, variant None fallback, after-phase ship=false); eval_identity KeyError → record mismatch.
- Task 11: dispatched implementer (sonnet), BASE 2aab8d8, agent a75af9437d24088b9 (F6, R7). Usage: weekly 22%, 5h 78%.
- STOPPED by Yajat during Task 11 (BASE 2aab8d8); implementer killed; any uncommitted app/ or tests changes are partial Task 11 work.
- 2026-11-28 site re-check: rule 05 now officially allows entering more than one track (judged in each); rule 06 public datasets allowed; FAQ: simulated traffic fine, focus on one experiment; 7,574 registered; no public submission portal visible (logged out). Strategy unchanged (Track 01 primary); optional Track 04 skill as 2nd entry put to Yajat.
- Yajat: Track 01 only for now; build Track 01 fully, second entry (Track 04) only if time remains. RESUMED at Task 11 (BASE 664a761); partial untracked app/, tests/test_app_loaders.py, tests/test_app_pages.py from stopped run.
- Task 11: re-dispatched implementer (sonnet), BASE 664a761, agent ac7c7e81537cc71f5 (reuse partial files). Usage: weekly 23%, 5h 88%.
- Task 11: implementer DONE 931a250 (245 tests)
- STOPPED by Yajat: Task 11 committed 931a250 (245 tests) but its task review was stopped before completing — re-run Task 11 review on resume (diff review-664a761..931a250.diff).
- 2026-11-28: Yajat added .env. Org API key verified (HTTP 200, org BitX, 0 projects). .env chmod 600. Note: FS_EXPERIMENT_CLIENT/SERVER and FS_SANDBOX_CLIENT were pre-filled by Yajat with unknown values (no projects exist) — setup will overwrite them.
- Yajat: finish code before any live Flagsmith setup; paused now (no agents running). Resume order: Task 11 review → Task 12 → final review + fix wave → then CLI install + setup (Task 13).
- RESUMED by Yajat. Dispatched: Task 11 review (sonnet) a632b0dabbb66958a; parallel whole-project review round 2 (opus) afd88f0ba05982d7d → .superpowers/reviews/project-review-2.md; improvements research (sonnet) a7eeb1dc95e1b89c0 → .superpowers/reviews/improvements-research.md. Usage: weekly 26%, 5h 2%.
- Task 11: review Needs fixes — I1 Shopper page silently labels None variant as control. Minors folded: Replay page .get hardening, NaN item label, CTR column on Results page.
- Task 11: fix round 1/5 (4 addressed, 0 open; commits 931a250..7b317e5)
- Task 11: complete (commits 664a761..7b317e5). minor (deferred): Results page fs[...] direct index; read_mirror on mid-write CSV; no page-level tests for I1/CTR.
- Task 12: dispatched implementer (sonnet), BASE 7b317e5, agent a9ad98c0cf5981c49. RULE (Yajat): also stop when the 5-hour ('daily') limit reaches 75% (in addition to weekly 70%). Usage now: 5h 21%, weekly 28%.
- Improvements research back (.superpowers/reviews/improvements-research.md). FOR FIX WAVE (before live): (a) set_feature_value → PATCH /api/__future__/environments/{client_key}/features/{feature_id}/ {"environment_default":{"enabled":true,"value":{"type":"string","value":...}}}, assert response (classic featurestates fails on v2-versioned envs); (b) CLI --json: list cmds return bare arrays; project {id,name,organisation}; env {id,name,api_key,project}; `environment key create --json` → {id,key,name,active,created_at,expires_at}; (c) eval variant may be absent — current fallback OK, verify in sandbox; (e) warehouse POST verified, 409 = exists; (f) hypothesis TextField unbounded, keep <1500 chars. Packaging recs: public repo + scorecard README, GitHub Pages judge page, committed raw JSON/screens, `make reproduce`, video cold open. Optional pre-tag: negative-control policy + candidate table (needs Yajat decision).
- Task 12: implementer DONE 34ed95f (make all-dry ~80s; 249 tests; no real prereg tag)
- Whole-project review round 2 (opus) back: .superpowers/reviews/project-review-2.md. Critical: C1 script 40 refresh after Complete → 400 → crash; C2 decision not gated on reconciliation; C3 `31 aa` JSON-serialises ArmStats → TypeError. Important: _adopt duplicates; prereg reads working-copy PREREG (should read tagged version), no code-SHA at tag, DEMO overclaims; .gitignore missing .env.tmp and DuckDB .tmp/; quota unverified; dry-run unrounded params; stale final params check; no row_id uniqueness check.
- Ruling R17: project-review-2 (opus, whole-system) serves as the final whole-branch review; one consolidated fix wave follows (after Task 12 review), combining review-2 must-fixes + improvements-research Flagsmith fixes + ledger FIX-BEFORE-LIVE minors. — cost: a scoped final re-review of the fix wave instead of a second full review.
- Ruling R18 (C2): script 31 main refuses to write decision.json until reconcile passes; it may refresh results (counts only) until reconciled or timeout; the pre-registered rule is applied exactly once to the reconciled final results. PREREG template §5 wording updated accordingly (pre-tag, allowed).
- Task 12: review Needs fixes — I1 LIMITATIONS.md:70 cites retired +50% MDE. Ruling R19: Task 12 findings folded into the consolidated fix wave (same docs touched there anyway). Minors: "on average 1 in K", "about 50/50", gpgsign=false in all_dry, RUNBOOK wording.
- Fix wave: dispatched implementer (opus), BASE 34ed95f, agent a8486695e88b0679b (19 items, groups A–E). Usage: 5h 38%, weekly 31%.
- Fix wave: DONE 3ce8a25 64dbb2d eb0cce7 7fabd72 ae92aa9 (284 tests; all-dry OK; no tag). Open (pre-tag): shopper unrounded params; SRM wording I11; setup SHA mismatch only logs I12; main pre-tag commit fallback I13. Item 11 ruling by implementer: watch _local_evaluation object replacement instead of _environment_updated_at — accepted pending re-review.
- Fix wave re-review (opus): items 1–19 ADDRESSED; item 11 sound (verified SDK 6.7.0). Must-fix before tag: (ii) SRM wording → "block sign-flip"; (iii) setup must raise on params-SHA mismatch when main requested + replay JSON parse → ReplayAborted; (iv) main hypothesis SHA requires the prereg tag (no fallback); Imp#1 `31 main` refuses to overwrite a reconciled decision without --force (logged deviation).
- Ruling R20 (Imp#2): reconcile clicks tolerance = max(0.5%, 1 click) per arm; identities tolerance unchanged; stated in PREREG §5. (Imp#3): reconcile print shows only match flags + absolute gaps, not per-arm n/sum; docstring/§5 wording softened.
- Fix round 2 includes (i) Shopper rounded params and minors: 40 missing decision.json clean message; refresh_environment one retry; PreregMismatch → ReplayAborted; DEMO overclaims softened.
- Fix wave round 2 DONE f2b7c97 9e63bed (289 tests, all-dry OK, no tag). (iii) raises only when PREREG records a SHA that differs — OK since main requires the tag (iv). JSON key srm_p.block_permutation kept (label-only) — accepted.
- Fix wave round 2 re-review: all ADDRESSED, verdict READY FOR LIVE RUN. minor (deferred): raw PreregMismatch traceback in setup; corrupt decision.json message.
- CODE COMPLETE (Tasks 1–12 + fix wave) at 9e63bed, 289 tests. Next: Task 13 live run with Yajat (RUNBOOK).
- 2026-11-29: Yajat asked for status + independent re-check + research before live run. Dispatched verification-3 (opus, clean-checkout tests/coverage/hard-rule audit) a4e0b3d8e1546cda5 → .superpowers/reviews/verification-3.md; research (sonnet) abe56e29d9e130b9c → docs/research/improvement-backlog.md. Usage: 5h 21%, weekly 43%.
- Research backlog back: docs/research/improvement-backlog.md (19 items). Pre-tag picks: PREREG exploratory text (balance table, peeking) zero-code; add row_id to mirror (replay_io MIRROR_COLUMNS) before 04. Rejected pre-tag: negative control, 2nd metric, BYO adapter. Post-run tooling must live outside replay_lab/ and scripts/ (code fingerprint). Track 04: no. Pages from repo root only.
- Verification-3 (opus): READY. Clean clone 289 passed (also with network blocked); all-dry 85.5s; coverage 92%; 6 hard rules pass. Important: I1 rehearsal must compare CLI eval (Edge/remote) vs local-eval sandbox assignments; I2 script 11 must verify smart_ranker_params via SDK before starting main; I3 31 main/aa-study/40 must require completed checkpoint; I4 personal details in git history — decide fresh public repo vs squash BEFORE tag (history rewrite changes tagged SHA); I5 time scripts 01/03 at scale. Minors: DEMO "245 tests"/"proved"; RUNBOOK script 30 output text; CLAUDE.md layout stale; stray checkpoint pre-tag; README "not redistributed" vs committed mirror; all-dry skip .env.tmp.
- Pending pre-tag fix round (proposed): I1 runbook step, I2, I3, row_id in mirror, PREREG exploratory text (balance table, peeking), minors. Awaiting Yajat decision on I4.
- RULE: no Claude co-author lines in commits (Yajat 2026-11-29); history rewritten via filter-branch, force-pushed main + build/replay-lab; backups: backup/pre-coauthor-strip-{build,main} (local only).
- 2026-11-29: Discord names + local paths redacted. NEW PUBLIC REPO YajatGupta07/replay-lab-flagsmith (single clean commit 9c2cef7, branch main). Local: origin=public (main), private=old repo (build/replay-lab, archive/private-main). Work continues on main → origin.
- Live: CLI v2.0.0 installed. Setup run OK after fix (key create needs --project; stale pre-filled .env keys FS_EXPERIMENT_SERVER_KEY/FS_SANDBOX_CLIENT_KEY cleared). Project 57022; envs experiment/validation/sandbox; warehouses 13947/13948/13949 pending_connection; experiments sandbox 1823, aa 1822, validation 1821; features keyed OK. Main refused (no tag) as designed.
- Pre-tag fix round dispatched (sonnet) a4f0a26e3cd36d91c: I1 runbook eval-vs-local, I2 script 11 params check, I3 completed-checkpoint gate, row_id in mirror, PREREG exploratory text, minors. Sandbox rehearsal waits for it (touches replay_io/script 11).
- 2026-11-29 resume: pre-tag agent stopped at session end after committing 12cf954 (I2, I3); I1 partial uncommitted (RUNBOOK, ship.py, 41, test_ship). Resuming it. Usage 5h 71% (stop at 75), weekly 50%.
- Pre-tag fixes DONE: 12cf954 80eafe0 fa69f9a 26752ff 449bd46 (300 tests, all-dry OK); pushed to public main. Not done: M6 runbook Edge-wait note, M8 test gaps, I5 scale timing (happens in live run).
