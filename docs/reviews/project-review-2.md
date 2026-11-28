# Replay Lab: independent whole-system review, round 2

Reviewed on 2026-11-28 on branch `build/replay-lab` at `f941de6` (Tasks 1–11 committed; the Task 11 per-task review was never finished). `uv run pytest -q` gives **249 passed** (48 s). The review was read-only: no tracked files changed, no git state changed, no network calls. Line numbers refer to `f941de6`.

Scope: all of `replay_lab/`, `scripts/`, `app/` and `tests/`, read as one system against amendment 1 (binding), the handoff and its status update, the previous review (`docs/reviews/project-review.md`), the progress ledger and `docs/demo/DEMO-SOURCE.md`. I also read the installed Flagsmith SDK (6.7.0) where the code relies on its behaviour.

---

## Executive summary

1. **The core science is in good shape.** Amendment 1 is implemented faithfully: the click-free offline acceptance check, the gross-only live guard, sign-flip SRM, the single A/A definition, SHA-locked remote-config parameters, F4 flush-then-advance, UTC-pinned DuckDB and `CAST … AS TIMESTAMPTZ`. Most findings from the previous review are resolved (see the table at the end). The replay engine matches the SDK's real behaviour: `flush_events()` blocks, `_refused` is set on 401/403, exposure dedup is per identifier, and the `"control"` key is returned for control.
2. **Two stages will most likely fail on first contact with live Flagsmith.**
   - **Script 40 crashes after Complete.** After completing, it calls `refresh_and_wait`, which POSTs `results/refresh/`. The repo's own research says that endpoint returns **400 once results are final** (`docs/research/flagsmith_sdk_api_cli.md:226`), and `refresh_results` raises on anything except 202 and 429. So the final results are never saved, and a rerun hits the same path.
   - **Script `31_analyse.py aa` crashes** with `TypeError: ArmStats is not JSON serializable`. I verified this. No test covers it.
3. **The decision can be made on incomplete data.** `decide()` does not require the mirror to reconcile with Flagsmith. Script 31 prints a warning but still writes `decision.json`, and script 40 ships from it. Ingestion lag can therefore cause one of two things:
   - an irreversible Complete on partial counts; or
   - a second "read", which breaks the PREREG's "read once" rule.

   Fix this, and the PREREG wording, **before the tag**.
4. **Several live-only code paths have never run against Flagsmith**, and the first time they run is on the real main experiment: `set_feature_value`, Complete, the `flagsmith eval` JSON shape, refresh after Complete, and the CLI list/create syntax. `_adopt` swallows CLI list failures and falls through to *create*, which can produce duplicate projects or environments. A sandbox rehearsal of the whole tail (30 → 41 → 40 → 41) is missing.
5. **Pre-registration integrity is good but weaker than the demo claims.**
   - The tag-before-start check compares the tagged *commit's* time, which the author controls.
   - The rule text and the params SHA are read from the *working-copy* `PREREG.md`, not from `prereg:PREREG.md`.
   - Nothing records whether the analysis code changed after the tag.
   - The strongest real evidence is the PREREG commit SHA in the Flagsmith experiment `hypothesis`, which Flagsmith timestamps on the server. It needs a screenshot.
6. **Schedule and submission risk outweigh the code risk.**
   - The live run has not started.
   - Warehouses can take hours to become usable.
   - `README.md` is one line, and Task 12 (README, LIMITATIONS, CITATION) is not done.
   - The deadline is 2026-11-29 20:00 IST.
   - Run the full Flagsmith setup **now**. Before the tag it already creates all three environments, warehouses, metrics and the aa/validation/sandbox experiments, and safely refuses `main`.

---

## Critical (fix before the live run)

### C1. Script 40 cannot save final results after Complete
- **Where:** `scripts/40_complete_and_ship.py:42-48`, which calls `analysis.refresh_and_wait` (`replay_lab/analysis.py:79`). That calls `FlagsmithAPI.refresh_results` (`replay_lab/flagsmith_api.py:106-110`), which raises `FlagsmithAPIError` on 400.
- **Why it fails:** Complete triggers the final computation by itself. Refresh returns 400 "before start or once final" (research note, L226). The tests' `FakeAPI` always answers 202, so the failure is invisible. On a rerun, Complete is skipped (good), but the code hits the same refresh path again. The ledger's "900 s hang" note understates this: it is a hard crash.
- **Fix:** after Complete, never POST a refresh. Poll `get_results` until `is_final` (or `as_of` changes) with a timeout, then save `_final.json`. Treat a 400 from refresh as "already final, just GET". Add a test whose fake returns 400 after Complete.

### C2. The decision and the ship do not depend on reconciliation (risk of partial data and a second read)
- **Where:** `analysis.py:217-251` (`decide` has no reconcile input); `scripts/31_analyse.py:53-69` (writes `decision.json` even when `n_match` or `clicks_match` is False); `scripts/40_complete_and_ship.py:30-38` (ships whatever `decision.json` says).
- **Why it matters:** `refresh_and_wait` returns as soon as `as_of` changes, not when ingestion has caught up. Kafka → ClickHouse latency, plus a warehouse that is not yet connected, can produce a first result with too few identities. The PREREG says "read once, after the replay is exhausted". You would then either ship on partial counts or re-read, which looks like peeking.
- **Fix:**
  1. PREREG §5 (before the tag): "the read is the first Flagsmith result whose per-arm `n` and `sum` reconcile with the local mirror within 0.5%. Earlier results are discarded unread, as an ingestion-completeness condition."
  2. Script 31 `main` exits non-zero and writes no `decision.json` unless `reconcile` passes. It records `results_file` and `as_of` in the decision.
  3. Script 40 refuses unless `decision["reconcile"]["n_match"] and ["clicks_match"]`.

  To avoid printing the numbers on a failed reconcile, show only counts and `n`, never lift or CI.

### C3. `31_analyse.py aa` crashes
- **Where:** `scripts/31_analyse.py:92`: `out = {"inference": inf, "arms": analysis.extract_arms(...)}`. This is a tuple of the `ArmStats` dataclass, and `artifacts._clean` does not convert dataclasses. Verified: `json.dumps(_clean({'arms': (ArmStats(...),)}))` raises `TypeError`.
- **Fix:** `"arms": [dataclasses.asdict(a) for a in arms] if arms else None`. Add one test calling `main(["aa"])` on a synthetic results file.

### C4. Submission package: the README is empty and Task 12 is not done
- **Where:** `README.md:1` is just `# Replay Lab`. LIMITATIONS, CITATION and the Makefile `all-dry` do not exist. `DEMO-SOURCE.md` still says 245 tests (it is 249).
- **Why it matters:** judges can't open the private Flagsmith project. The README, the committed screenshots and the raw results JSON *are* the evidence for "Use of Flagsmith" and "results you can explain".
- **Fix:** write the README after the run, but draft its skeleton now: pitch, how it works, Flagsmith usage list, honest limits, results with placeholders, how to reproduce. Block 2–3 hours for it.

---

## Important

### I1. `_adopt` swallows CLI failures and then creates duplicates (ledger: "FIX BEFORE LIVE")
- **Where:** `replay_lab/flagsmith_setup.py:107-115`, used at `:187-188` (project) and `:197-198` (environment).
- **Why it matters:** CLI v2 isn't installed and its `list` syntax and `--json` shape are unverified. If `project list --organisation` errors, `_adopt` returns None, and the code then runs `project create` again on every rerun.
- **Fix:** catch only "parsed fine, nothing matched". Re-raise when the list command fails, with a "verify CLI syntax" message.

### I2. Live-only paths are never rehearsed before the real main run
- **Untested live:**
  - `FlagsmithAPI.set_feature_value` (`flagsmith_api.py:138-149`, marked [VERIFY]; runs only for `main`);
  - `complete_experiment` and post-Complete results (C1);
  - `ship.eval_identity`'s `out["flags"][feature]` shape (`ship.py:56-59`), where a `KeyError` crashes;
  - CLI `-e <client key>`, `environment key create <env> --name`, and `feature variant add … --key`.
- **Why it matters:** Complete is irreversible. A schema surprise in the `main` environment costs hours on the deadline day.
- **Fix:**
  - Add `--run {main,sandbox}` to scripts 40 and 41, so the sandbox experiment rehearses 30 → 41 before → 40 → 41 after.
  - Exercise `set_feature_value` once on a throwaway standard flag in the sandbox environment.
  - Make `eval_identity` return `"<missing>"` (a mismatch row) instead of raising.

### I3. The dry-run ranker is not the live ranker (ledger: "FIX BEFORE LIVE")
- **Where:** `scripts/20_replay.py:77-78` uses `params = artifact` (unrounded). Live uses the flag body, with scores at 6 significant digits. `app/pages/1_Shopper.py:54` has the same gap.
- **Fix:** one line, `params = json.loads(canonical_ranker_params(artifact))["campaigns"]`, in both places. Then the dry-run offline check and the counts are exactly the live ones.

### I4. The final params check can pass on a stale document
- **Where:** `scripts/20_replay.py:82-84` calls `fs.update_environment()`. The SDK logs and **swallows** any fetch error and keeps the cached document (`flagsmith.py:493-498`), so `final_check` can verify the start-time document.
- **Fix:** record `fs._environment_updated_at` before the call and require it to be non-None and to parse. Better still, read the feature state over REST (`environments/{client}/featurestates/?feature=`) with the org key and verify the SHA on that.

### I5. Pre-registration evidence is weaker than claimed
- **Commit time is not tag time:** `replay.py:365-376` compares `git log -1 --format=%cI prereg` (committer time, set by the author) with `started_at`. Tagging an old commit after starting passes the check.
- **Working copy, not the tag:** `scripts/31_analyse.py:26-33` prints the rule from the working `PREREG.md`. `replay.py:357` checks the params SHA against the working `PREREG.md`. A post-tag edit of either is invisible.
- **No code-freeze record:** nothing records whether `replay_lab/analysis.py`, `stats.py` or `config.py` changed after the tag.
- **Fix (about 30 min):**
  - Read PREREG via `git show prereg:PREREG.md` in both places.
  - Add `"analysis_code_unchanged_since_prereg": git diff --quiet prereg HEAD -- replay_lab/analysis.py replay_lab/stats.py replay_lab/config.py` to `decision.json`.
  - Push the tag before `11 main` and save `git ls-remote origin refs/tags/prereg` into `results/`.
  - Screenshot the Flagsmith experiment page (hypothesis with the SHA, plus the created date).
  - Reword `DEMO-SOURCE.md` §6: "Proves the order of events" becomes "commit SHA anchored in Flagsmith's server-timestamped experiment record".

### I6. No pre-tag rehearsal on real rows
- **Where:** amendment A2 makes every aa, validation and main replay (dry runs too) read clicks through `load_window`, so before the tag only the sandbox and the click-free offline check run. Script 20 runs the offline check and then dies with `PreregRequired` after writing a stray checkpoint (`replay.py:479`).
- **Why it matters:** the first real run of the full loop on 2.69M real rows (identities, merge order, affinity path, mirror format, guard) happens after the plan is frozen. Any bug then forces a post-tag code change and a deviation entry.
- **Fix:** add `--check-only` to script 20, which runs the offline acceptance check and exits before `replay()`. Optionally add a `--click-free` dry run that streams `with_click=False`, treats click as 0, and writes only `_dryrun_noclick` outputs.

### I7. `.gitignore` gaps that can leak keys
- **Where:** `.gitignore:1-9`.
  - `write_env_keys` writes `.env.tmp` (`flagsmith_setup.py:58-62`). A crash between the write and `os.replace` leaves every key in a file that is **not ignored**.
  - DuckDB's spill directory `.tmp/` (the default for in-memory connections, relative to the CWD, which is the repo root while scripts run) is not ignored either.
- **Fix:** add `.env.*`, `!.env.example` and `.tmp/`.

### I8. API quota and identity counting are unverified, and the sandbox is the only place to learn them
- **Why it matters:** the free plan allows 50k requests/month. If events count per event rather than per batch (research marks this [UNVERIFIED], L135), main's ~50k exposures alone exhaust the quota. Flagsmith then "stops answering requests", which kills local-eval polling and the results API mid-run.
- **Fix (runbook):** after the sandbox replay, open Organisation → Usage. Check that ~500 events counted as a handful of requests and ~500 "users in experiments". Stop if they don't. Also don't leave Streamlit running: `app/pages/1_Shopper.py:59-66` builds a local-eval client that fetches the environment document every 60 s for as long as the app runs (about 1.4k requests a day).

### I9. The demo overclaims, and so does the hero moment
- **Hero is local:** `DEMO-SOURCE.md` §7 says "My pipeline predicted ⟨IPW⟩". The IPW is local. Flagsmith's `bts_replica` bar rests on about 8.6k identities and about 40 clicks, so its Wilson interval is roughly ±30% relative. That is honest only if the narration says the Flagsmith bar is "consistent with" the truth and the IPW is "the precise check".
- **Exactly-once:** §6 says "Exactly-once accounting". The design is at-least-once: a crash after flush and before checkpoint re-sends events. That is harmless, because occurrence counting ignores duplicates. Say that instead.
- **Contemporaneous training:** the ranker is trained on BTS traffic from the *same week*, so the main lift is not a deployable forecast; it includes contemporaneous popularity. The PREREG framing sentence covers this. The README and video must put the out-of-sample time-split lift (`oos_lift.json`) next to the headline as "what a deployable version would expect".

### I10. Day-0 never checks `row_id` uniqueness (or duplicate rows)
- **Why it matters:** identities are `main-{campaign}-{row_id}`. A repeated `row_id` with a different `ts` merges two impressions into one Flagsmith identity, giving a silent `n` mismatch and a quarantine risk. Nothing checks for this; `replay()` only catches exact duplicate sort keys. The bts/all count anomaly (+1.5–2.2% over the paper) also suggests checking for duplicate full rows, because they would bias BTS live CTR, the V2 target.
- **Fix:** add `count(*) - count(DISTINCT row_id)` per file, and duplicate full rows for bts/all, to D1 or a new D9. That is about 10 lines and click-free.

### I11. Wording mismatch: SRM is "block permutation" in PREREG and the app, but sign-flip in code
- **Where:** `PREREG.template.md` §9 ("block-level permutation p-value"), `analysis.py:250` (key `block_permutation`), `app/pages/3_Results.py:46`.
- **Fix:** before the tag, rename it to "block sign-flip p-value" in the template, the app and the key. Otherwise it is a deviation to log.

### I12. Setup failures that only log, followed by a confusing replay crash
- **Where:** `flagsmith_setup.py:264-266`. A SHA mismatch only logs "skip", and the flag keeps its `"pending"` value. `replay.py:353` then runs `json.loads("pending")`, which raises `JSONDecodeError`, not a clear `ReplayAborted`.
- **Fix:** for `main`, exit non-zero on a SHA mismatch. In `verified_ranker_params`, wrap `json.loads` and raise `ReplayAborted("smart_ranker_params is not JSON (setup did not write it?)")`.

### I13. The main experiment can be created before the tag
- **Where:** `flagsmith_setup.py:81-84,235`. `prereg_commit_sha` falls back to "last commit touching PREREG.md", so the hypothesis SHA can differ from the commit that is later tagged.
- **Fix:** require the tag for `main` (drop the fallback in this call).

### I14. The Shopper page loses variants after Complete
- **Where:** `app/pages/1_Shopper.py:69-75`. Once the experiment is completed, local evaluation returns `in_experiment=False`, so every row shows "experiment not live" and the code never falls back to the mirror. Demo clips recorded after shipping would show this.
- **Fix:** when `variant is None`, fall through to the mirror lookup. Label `mirror_main_dryrun.csv` hits as "dry run (hash assignment)".

---

## Minor

- `replay.py:375`: a naive `started_at` raises `TypeError` against a timezone-aware tag time. Fix with `pd.Timestamp(x, tz="UTC")` when it is naive.
- `replay.py:479`: a checkpoint is saved before the first row is pulled, leaving a stray checkpoint behind if `PreregRequired` fires. Harmless on resume, but it misleads the Replay page.
- `scripts/20_replay.py:90`: a new `data.connect()` on every `rows()` call is never closed.
- `data.py:192`: `ORDER BY ts, row_id` over 12.4M rows × 90 columns is unnecessary, because the source files are sorted and `load_window` re-sorts what replay needs. Dropping it saves minutes and spill space.
- `data.py:58`: a bare `KeyError` when `Content-Length` is missing. `data.py:39`: the manifest write is not atomic.
- `flagsmith_setup.py:131` and `ship.py:50`: CLI stderr is not redacted for the org key or `ser.` tokens. Fix with `re.sub(r"ser\.[A-Za-z0-9]+", "ser.***", …)` plus `.replace(api_key, "***")`.
- `flagsmith_setup.py:248`: 409 recovery raises a bare `StopIteration`. `:222`: `warehouse_created_at` may be None. The hypothesis length limit is unverified (about 800 characters of PREREG §1).
- `analysis.py:212` and `flagsmith_setup.py:81`: two `prereg_commit_sha` functions with different fallbacks.
- `analysis.py:359`: V3 compares the IPW CI with the random CTR *point* estimate. Both come from the same random log. A paired block-bootstrap of (IPW − random CTR) on the same blocks is the right test. Either change it before the tag or note it as conservative or optimistic.
- V2 is a point-estimate rule. Pre-register the "within ±10% but the CI crosses the band" case (previous review, methodology §6).
- `day0.py:159`: `rise = inf` when the first day's CTR-given-affinity is 0, which can trigger a false leakage flag (and so `use_affinity=False`). Low probability.
- `replay_io.py:17`: the mirror has no `row_id`. Committing `campaign, row_id` would let judges re-join every accepted row to the public dataset (previous review, M3).
- `bts_replica_meta.json` records no hash of `bts_hourly_dist.parquet` (which is gitignored), so the validation replica isn't frozen by the tag. Add a hash of the sorted table values.
- Docs: `design.md:7` and `build-spec.md:5` still cite the untracked `research_notes/` (M1). `design.md:31` ("goal is to win"), the hackathon strategy docs, personal details and the usage-budget lines in the handoff and ledger should be scrubbed or moved before the repo goes public (M2).
- The ledger's deferred items not listed above (`stats.py` input validation, the `policies.py` empty-freq `StopIteration`, `allow_nan`, `window_row_count` dead code, bincount order, glob characters in data paths, duplicate zip keys) can wait.
- The optional peeking illustration (amendment C, Flagsmith #9135) isn't implemented. See Top 10, item 10.

---

## Pipeline walk-through

| Stage | Reads | Writes | Status |
|---|---|---|---|
| 00 download | URL | `data/raw/open_bandit_dataset.zip`, manifest `zip` | OK. Prompts y/N; resumable. `KeyError` if no Content-Length (minor). |
| 01 parquet | zip | `data/raw/csv/**`, `data/parquet/{policy}_{c}.parquet`, `item_context_*`, manifest `parquet` | OK functionally. `CAST` handles both timestamp forms. The `ORDER BY` costs time and spills to `./.tmp` (not ignored, I7). |
| 02 day0 | parquet (no random clicks) | `artifacts/day0.json` → `recommendations{use_affinity, bucket_hours}` | OK. Missing `row_id` uniqueness check (I10). |
| 03 fit | `day0.json`, BTS parquet, random `ts` counts | `artifacts/smart_ranker.json`, `oos_lift.json`, `bts_replica_meta.json`, `data/derived/bts_hourly_dist.parquet` | OK. Keys match readers (scripts 04, 10, 20, 31). |
| 04 prereg | `oos_lift.json`, `smart_ranker.json`, `bts_replica_meta.json`, BTS parquet | `artifacts/power.json`, `PREREG.md` | OK. Template wording: SRM (I11) and reconcile gate (C2) must change first. |
| tag | `PREREG.md` (+ `artifacts/`) | `prereg` tag | Runbook: commit `artifacts/` with PREREG and push the tag (I5). |
| 10 setup | `.env` (org key, org), `flagsmith_ids.json`, `PREREG.md`, `smart_ranker.json` | `.env` keys (0600), `artifacts/flagsmith_ids.json` `{project_id, environments{env:{warehouse_id, metric_id, experiments{run:{id, feature_id, option_id, variant_key}}}}}`, flag value | Risky. `_adopt` (I1), unverified CLI syntax, `set_feature_value` [VERIFY] (I2), SHA mismatch only logged (I12), main allowed before tag (I13). |
| 11 start | `flagsmith_ids.json`, env keys | `experiments[run].started_at` | OK. Uses the server's `started_at`. |
| 20 sandbox | synthetic rows, ids | `results/mirror_sandbox.csv`, `checkpoint_sandbox.json`, `data/derived/identifiers_sandbox.csv` | OK. One commit at the end (500 rows < 1,000). Events 403 → clean abort; resume after 5 min. |
| 20 aa / validation | random parquet (clicks need the tag), `bts_hourly_dist.parquet`, `bts_replica_meta.json` | `mirror_{run}.csv`, checkpoint, identifiers | OK after the tag. Before the tag: offline check, then `PreregRequired` with a stray checkpoint (I6). |
| 20 main | as above + flag `smart_ranker_params`, `PREREG.md`, `smart_ranker.json`, tag time | `mirror_main.csv` `[identity_sha, campaign, ts_logged, position, item_id, variant, click, sent_at]`, checkpoint, `identifiers_main.csv` | OK. Dry run uses unrounded params (I3); final check can be stale (I4). Dry-run outputs get the `_dryrun` suffix, and no downstream script reads them except the Shopper page. |
| 30 refresh | ids, client key | `results/flagsmith_results_{run}_{as_of}.json` | Works before Complete. Returns on any `as_of` change, so results can be partial (C2). |
| 31 main | newest `flagsmith_results_main_*.json` (lexical sort; `_final` sorts last), `mirror_main.csv` (columns `identity_sha`, `variant`, `click`, `ts_logged` match), working `PREREG.md` §6 | `results/decision.json` | Ships even if reconcile fails (C2). Rule text comes from the working copy (I5). |
| 31 aa-study | `mirror_main.csv` | `results/aa_study.json` | OK. |
| 31 validation | `bts_replica_meta.json`, `bts_hourly_dist.parquet` (ALL), refit men/women, newest validation results | `results/validation.json`, `validation_chart.png` | OK. V3 point-vs-CI (minor). |
| 31 aa | newest aa results | `results/aa_flagsmith.json` | **Broken** (C3). |
| 41 before | ids (`variant_key`), `data/derived/identifiers_main.csv`, CLI | `results/eval_proof_before.txt` | Unverified CLI JSON shape; `KeyError` → crash (I2). |
| 40 complete | `eval_proof_before.txt` (PASS line), `decision.json`, ids (`option_id`) | Complete calls, `flagsmith_results_{run}_final.json` | **Broken after Complete** (C1); no reconcile gate (C2). |
| 41 after | `decision.json`, `identifiers_main.csv` | `results/eval_proof_after.txt` | OK once the shape is verified. |
| app | `results/*.json`, `checkpoint_*.json`, `mirror_*.csv`, `artifacts/smart_ranker.json`, random parquet via `iter_rows` | — | Keys match `decision.json`, `validation.json` and `aa_study.json`. After Complete the Shopper page loses variants (I14); ranker unrounded (I3); environment-document polling (I8). |

---

## Must fix before the live run

1. C1: script 40 polls `GET results` after Complete (no refresh POST).
2. C2: reconcile gate in scripts 31 and 40, plus the PREREG §5 wording, **before the tag**.
3. C3: `31 aa` serialisation.
4. I1: `_adopt` re-raises on list failure.
5. I3: dry run and Shopper use the canonical rounded params.
6. I4: final params check proves the document was refreshed.
7. I7: `.gitignore` gets `.env.*`, `!.env.example`, `.tmp/`.
8. I11: SRM wording, and I5's PREREG read via `git show prereg:` plus the code-unchanged flag, **before the tag** where the wording is involved.
9. I12 and I13: setup fails loudly on a SHA mismatch and requires the tag for `main`.
10. I2: at minimum, make `eval_identity` record a mismatch instead of crashing, and verify the CLI JSON shapes with `--help` and one sandbox call.

Deferred ledger items that **can wait**: stray checkpoint, unclosed DuckDB connections, tz-naive `started_at` (the server returns timezone-aware values; still a two-line fix), `.env.tmp` mode (covered by I7), `warehouse_created_at` None, stats/policies input validation, `allow_nan`, dead code, bincount order, glob characters, duplicate zip keys, the 409 `StopIteration`, CLI stderr redaction (cheap; do it if you touch the file).

---

## Runbook gaps (add to the Task 13 checklist)

1. **Now, before data or the tag:**
   - `brew install Flagsmith/tap/flagsmith`.
   - Check every subcommand used in `flagsmith_setup.py` with `--help`: `project list/create --organisation`, `environment list/create --project`, `environment key create <env> --name`, `feature create … -p -e`, `feature variant add --key --weight`, and `eval --json -e`.
   - Run `scripts/10_flagsmith_setup.py` with **no** `--only`. Before the tag it creates all three environments, warehouses and metrics, plus the aa, validation and sandbox experiments. It refuses `main` and skips the params flag. That starts every warehouse clock.
2. **Sandbox plumbing:**
   - Wait 5 minutes or more, run `11 sandbox`, then `20 --experiment sandbox`, then `30 sandbox`.
   - Check `n ≈ 250/250` and `sum ≈ 50/75` against the known answer.
   - Check the Usage page (request count and "users in experiments") (I8).
   - Rehearse 41 → 40 → 41 on the sandbox (I2).
   - Test `set_feature_value` on a throwaway flag.
3. **Data:**
   - Run 00 (with Yajat's OK), 01 (expect minutes of DuckDB spill), 02 and 03.
   - Run `20 --check-only` for aa, validation and main (I6).
   - Run 04, then review PREREG. Confirm the wording fixes (C2, I11) and the `bucket_hours` and `use_affinity` decisions.
4. **Freeze:**
   - `git add PREREG.md artifacts/`, commit, `git tag prereg`, push the tag.
   - Save `git ls-remote origin refs/tags/prereg` to `results/prereg_remote.txt`.
   - Decide public or private: a private remote proves nothing to judges.
5. **Rerun setup** (creates `main` and writes the params flag), then take a screenshot of the main experiment's hypothesis (SHA) and created date.
6. **Order per run:** `11 <run>` immediately before `20 --experiment <run>` (each results window starts at `started_at`). Do aa, then validation, then main. Never edit the rollout or variants of a running experiment: the hash depends on the override's feature-state id. On abort, read the message, fix only infrastructure, and resume the same run.
7. **Ingestion wait:** run `30 <run>` repeatedly, 5 minutes apart, until counts reconcile with the mirror (the C2 gate). Only then run `31 main`.
8. **Screenshots before Complete:** flags, variants, the params JSON, each experiment's results page, the warehouse status. After Complete the experiment UI changes.
9. **Ship:** `41 --phase before`, then `40`, then `41 --phase after`. Commit `results/` (mirror, decision, validation and chart, raw JSON, proofs) and the screenshots.
10. **Housekeeping:** stop Streamlit when not recording (I8). Search the shell history and `git status` for keys before recording.
11. **Fallbacks and scope cuts if time runs short:** drop the Flagsmith aa run first (keep the local A/A study), then the Flagsmith validation replay (keep the local V2/V3). Never cut the main run, PREREG or README.

---

## Statistical and methodological soundness (amendment 1, as implemented)

- **Correct:**
  - The power formula matches Flagsmith's delta-method variance on the lift scale.
  - Replay acceptance is 1/K for every policy (offline check).
  - Pooling has fixed campaign weights, so there is no Simpson's paradox.
  - The bootstrap resamples whole 10-minute blocks.
  - The A/A study's block permutation is a valid null on the pooled accepted rows, and its inflation is a stated upper bound.
  - Sign-flip SRM is robust to volume.
  - The V2 IPW numerator and denominator are unbiased under uniform logging, with π summing to 1.
  - Validation pooling weights (random mix vs BTS mix) are nearly identical (ALL ≈ 51% in both) and disclosed.
- **Still overclaimed or underspecified:**
  - The main lift comes from a ranker trained on same-week BTS traffic (I9).
  - The Flagsmith V1 bar is not discriminating (I9).
  - V3 is not paired (minor).
  - V2 has no CI-crosses-band rule (minor).
  - The item-position model (other slots random) should be stated next to the main number, not only in LIMITATIONS.
- **Power:** at about 24.6k identities per arm and p_c ≈ 0.43% (about 106 control clicks), the raw MDE at α = 0.025 one-sided is about +54% relative. The +31–43% reference effects have well under 80% power, so script both video endings (already in DEMO-SOURCE §7 and §9).

## Security, pre-registration and reproducibility

- **Keys:**
  - `.env` is never printed, the `Settings` repr is masked, the CLI receives the key through the environment, and REST errors exclude the key.
  - Gaps: `.env.tmp` and `.tmp/` are not ignored (I7), and CLI stderr is not redacted (minor).
  - `results/` and `artifacts/` hold ids only, never keys.
- **Prereg guard:**
  - `allow_replay_clicks=True` appears only in `analysis.py:280,293`, after `require_prereg()`. Every random-click path goes through `load_window`, including the app.
  - No code bypass found. The integrity gaps are evidential (I5), not code paths.
- **Reproducibility:**
  - `uv.lock`, fixed seeds and stable blake2b seeding make it deterministic.
  - The committed mirror makes the decision recomputable without Flagsmith.
  - Flagsmith assignment itself can't be reproduced offline (it hashes the server's feature-state id), which is fine because the mirror records it.
  - Add `row_id` to the mirror for a public re-join (minor).

## Hackathon scoring gaps

| Criterion | State | Gap | Cheap lift |
|---|---|---|---|
| Use of Flagsmith | Strong: assignment via local eval, exposures and conversions, inference reproduced to 1e-6, remote-config ranker with SHA, environments, warehouse, Complete with rollout, CLI eval before and after | Judges can't see the private project; the hero is local | Committed screenshots and raw JSON. Make the Flagsmith results page the main frame and show the formula-match line. |
| Impact | "Pre-test on recorded users" | No adoption path for teams without uniformly random logs; the engine is OBD-specific | README section "how to adopt": log an ε-random slice with propensities. A generic CSV contract `ts, unit_id, item, position, propensity, reward`. |
| Creativity | Strong (replay, real users, validation against a live run) | — | Peeking illustration on existing permutations (#9135): "Flagsmith's chance-to-win under peeking gives X% false winners". |
| Demo video (~25%) | Shot list ready; numbers pending | Recording squeezed by the deadline; risk of post-Complete clips (I14) | Record the Flagsmith UI as each run finishes. Script both outcomes. Fix the I9 wording. |
| Track 01 checklist | Hypothesis, flag versions, real events, explainable results | README empty (C4) | README mapped one to one to the checklist. |

---

## Top 10 improvements, by impact per effort

| # | Improvement | Effort | Impact |
|---|---|---|---|
| 1 | Install the CLI, verify syntax, and run the full setup **now** (warehouse clocks) | 20 min + waiting | Removes the biggest schedule risk |
| 2 | `.gitignore`: `.env.*`, `!.env.example`, `.tmp/` (I7) | 2 min | Prevents a key leak |
| 3 | Fix `31 aa` serialisation (C3) | 5 min | Unblocks A/A reporting |
| 4 | Script 40: GET-poll for `is_final` after Complete, no refresh POST (C1) | 15 min | Unblocks the ship stage and the final JSON |
| 5 | Reconcile gate in scripts 31 and 40, plus PREREG §5 wording (C2), before the tag | 30 min | Prevents an irreversible ship on partial data or a "second read" |
| 6 | `_adopt` re-raises; setup fails loudly on SHA mismatch; tag required for main (I1, I12, I13) | 20 min | Prevents duplicate projects and confusing crashes |
| 7 | Canonical params in the dry run and app; real document-refresh proof in the final check (I3, I4) | 20 min | The dry run equals live; the SHA check is real at the end |
| 8 | PREREG from `git show prereg:`; `analysis_code_unchanged_since_prereg`; push the tag and save `ls-remote`; reword the demo claims (I5, I9, I11) | 40 min | Credible, verifiable pre-registration with no overclaims |
| 9 | Sandbox rehearsal of 30 → 41 → 40 → 41 and `set_feature_value`; `20 --check-only`; `row_id` uniqueness check (I2, I6, I10) | 1.5 h | Every live path runs once before the irreversible one |
| 10 | README (pitch, Flagsmith usage, results, limits, how to adopt, screenshots) plus the optional peeking illustration | 2–3 h (+45 min) | Biggest scoring lift for Use of Flagsmith, Impact and Creativity |

---

## Previous review: resolution status

| Finding | Status |
|---|---|
| C1 MDE and α mismatch | **Resolved.** `power_report` uses α = 0.025, SD² inflation and signed power. |
| C2 V1 can't discriminate | **Resolved as relabelled.** V1 is descriptive; V2 and V3 are local and pooled. The hero still rests on local numbers (I9). |
| C3 schedule | **Open, and more acute:** live run not started, README empty (C4). |
| I1 clustered acceptance, 5σ abort | **Resolved.** Offline check, gross guard, sign-flip SRM. |
| I2 A/A defined three ways | **Resolved.** Single block-permutation study, vectorised. |
| I3 timestamp parsing | **Resolved.** `CAST … AS TIMESTAMPTZ`. |
| I4 `load_settings` and repr | **Resolved.** |
| I5 setup prints secrets | **Resolved.** One residual: `.env.tmp` not ignored (I7). |
| I6 prereg-guard gaps | **Partly resolved.** Bypass removed and SHA in the hypothesis. Commit-time and working-copy weaknesses remain (I5). |
| I7 checkpoint and mirror drift | **Resolved** (F4). |
| I8 eval proof trivially true | **Resolved.** Before and after. |
| I9 hero carried by local numbers | **Open** (I9, wording). |
| I10 affinity leakage | **Mostly resolved.** D6 on both series, m CI. Minor `inf` edge case. |
| I11 time zones | **Resolved.** UTC pinned, TZ test. |
| M1 doc links, M2 optics | **Open.** |
| M3 mirror `row_id` | **Open.** |
| M4 `ORDER BY` and `.tmp` | **Open** (minor, I7). |
| M6 `data.py` gaps | **Open** (minor). |
| M7 `.gitignore` | **Open** (I7). |
| M10 `draws_skipped` | **Resolved.** Recorded in `decision.bootstrap_ci`. |
| Impact "how to adopt" / generic contract | **Open.** |

Not checked: whether the GitHub remote is public (that needs a network call); the real CLI syntax; real-data timings. The app was not launched.
