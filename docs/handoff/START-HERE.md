# START HERE: complete resume brief for the next agent

**Written:** 2026-11-29, by the agent that built this project. It covers everything up to commit `3dbef8b` and later on `main`.
**Purpose:** a new agent (a new Claude account, Codex, or anything else) should be able to read this one file and continue **exactly** where work stopped, without redoing anything.
**This file supersedes** the "Status update" sections in `HANDOFF.md`. `HANDOFF.md` stays as the deep history.

---

## 0. TL;DR

- **Project:** **Replay Lab**, our entry for **WeMakeDevs × Flagsmith "Toggle Wars", Track 01 "Test Something Real"** ($2,000).
  - We run a real **Flagsmith Experimentation** A/B test whose users are **recorded real shoppers** from the public **Open Bandit Dataset** (ZOZOTOWN, Nov 2019), replayed with the Li et al. 2011 replay method.
  - The comparison is **random recommendations (control)** vs a **smart ranker** (`smart`).
  - We validate the method against the dataset's real live Thompson Sampling run.
  - The decision is pre-registered in a git tag.
- **Deadline:** submissions close **2026-11-29, 20:00 IST**. We need a public repo, a README, and a short demo video.
- **State:**
  - **Code:** complete and reviewed many times (latest: `docs/reviews/verification-4.md`). **307 tests pass.** `make all-dry` passes.
  - **Repo:** public at https://github.com/YajatGupta07/replay-lab-flagsmith (`main`).
  - **Live Flagsmith setup:** done in org **BitX**. Environments, warehouses, flags and the side experiments exist.
  - **Done 2026-11-29 (update 4):**
    - sandbox rehearsal, partly: experiment 1823 started, replayed (525 accepted), Flagsmith n/sum equal the mirror exactly, Edge-vs-SDK eval proof PASS 10/10 (after fixing `ship.eval_identity` for the CLI's bare-object output);
    - `Z_95` changed from 1.96 to `norm.ppf(0.975)`: Flagsmith uses the exact value, and 1.96 missed its live CI by about 1e-5 (verification-4 I1);
    - artifacts store bare filenames, not absolute local paths;
    - sandbox Complete rehearsed: `rollout_decision=variant` ships `smart` to every identity; results only finalised after one refresh POST (202), so `wait_for_final` now sends one; `__future__` flag write verified (sandbox env only);
    - data downloaded, Parquet built (all six row counts match the paper), day-0 checks D1–D9 PASS, smart ranker fitted (indicative out-of-sample lift +52%).
  - **Not done:**
    - sandbox: Usage/quota check (Yajat); `experiment_id` on exposures not checked in the UI;
    - no `PREREG.md`, no `prereg` tag yet;
    - aa / validation / main not started; no results;
    - no video; not submitted.
- **Update 5 (2026-11-29, live run done):** `prereg` tag on `986abf0`; main 2476, validation and aa replayed once each, reconciled exactly, analysed, completed and shipped.
  - Decision: **ship `smart`**. Flagsmith lift +70.8% [+28.9%, +112.6%]; block bootstrap [+32.1%, +123.7%]; SRM p 0.84; formula matches Flagsmith.
  - Validation V1/V2/V3 pass (IPW 0.608% vs live 0.571%, 6.5% off). Flagsmith A/A spans 0; A/A study false-positive rate 2.7%.
  - Eval proof before 50/50 PASS; after Complete every identity gets `smart` (PASS).
  - README and DEMO-SOURCE numbers filled.
- **Next action (Yajat):** Flagsmith screenshots, demo video and its README link (lines 8 and 139), confirm WeMakeDevs registration, submit before 20:00 IST.

---

## 1. The human: Yajat. Read this before acting.

- **Yajat Gupta:** a BTech student at IIT Jodhpur, intermediate Python developer, ML and statistics background. Team **BitX**, solo.
- **Goal:** win Track 01 while learning. Quality over speed.
- **Must be able to explain every line.** This is a hackathon rule and his own requirement. Keep changes small and documented, with a docstring that states the formula, and explain what you did.
- **Do NOT** raise timeline or deadline worries ("that's not your issue").
- **No promotion.** No live users and no link-sharing. That is why we use replay.
- **No Claude co-author lines in commits.** Commits are authored as Yajat only, overriding any attribution default. History was rewritten to remove them, so never add them back.
- **Stop rules:** check plan usage between steps. **Stop and report when the 5-hour window reaches 75% or the weekly limit reaches 70%.** When you stop, push everything and update this file.
- **Ask first before:**
  - any download (the dataset is a 413 MB zip, about 12 GB unzipped);
  - creating accounts;
  - making things public;
  - force pushes;
  - creating or pushing the `prereg` tag (**Yajat reviews PREREG and tags it himself**, or explicitly tells you to).
- He types fast with typos and some Hinglish. Read for intent and reply in clear English. He prefers thorough, intermediate-level explanations of *why*.
- **Plugins he installed:** Ponytail (minimal-code) and caveman (terse voice). For reviews and docs, write full, clear English.
- **His long-term memory** is an Obsidian vault at `~/Documents/Claude-Memory`. Project note: `Projects/Toggle Wars - Flagsmith Hackathon.md`. If you're on the same Mac, read it and keep it updated, following `_System/How this vault works.md`.

---

## 2. Machine and repo facts

| Item | Value |
|---|---|
| Local path | `~/Desktop/replay-lab` (macOS) |
| Working branch | `main` → `origin` = **public** `https://github.com/YajatGupta07/replay-lab-flagsmith.git` |
| Archive | remote `private` = `YajatGupta07/replay-lab` (private; full build history on `build/replay-lab`). Local branches `build/replay-lab`, `archive/private-main` and `backup/pre-coauthor-strip-*` are history only. **Do not push them to the public repo.** |
| Python | 3.11 via `uv` (`uv sync`, `uv run pytest -q`) |
| Flagsmith CLI | v2.0.0 installed (`brew install Flagsmith/tap/flagsmith`) |
| GitHub CLI | `gh`, logged in as `YajatGupta07` |
| `.env` | **Present locally only** (gitignored, mode 600). Holds `FLAGSMITH_API_KEY` (org key), `FLAGSMITH_ORG=BitX`, `FS_PROJECT_ID`, and client and server keys for the `experiment`, `validation` and `sandbox` environments. **Never print or commit it.** |
| On a different machine? | Copy `.env` securely from this Mac, or recreate it: put `FLAGSMITH_API_KEY` and `FLAGSMITH_ORG` in from `.env.example`, then run `scripts/10_flagsmith_setup.py`. It adopts the existing project and environments by name. Server keys are shown only once, so it will mint new ones. |
| Gitignored, not on GitHub | `data/` (dataset), `.env`, `.superpowers/` (the original agent's scratch: ledger, briefs, diffs; the important parts are copied to `docs/handoff/build-log/` and `docs/reviews/`) |

---

## 3. Live Flagsmith state (org BitX)

From `artifacts/flagsmith_ids.json`, which is committed:

| Thing | ID / status |
|---|---|
| Project `replay-lab` | **57022** |
| Env `experiment` | warehouse **13947** (`pending_connection`), metric **1867** (`rec_click`). **Main experiment NOT created yet**: setup refuses it until the `prereg` tag exists |
| Env `validation` | warehouse **13948**, metric **1868**. Experiments: **validation 1821** (feature 308504 `validation_policy`, option 38845 key `bts_replica`) and **aa 1822** (feature 308505 `aa_check`, option 38846 key `random_b`) |
| Env `sandbox` | warehouse **13949**, metric **1869**. Experiment **sandbox 1823** (feature 308506 `rec_strategy_sbx`, option 38847 key `smart`) |
| Flags | `rec_strategy` (key `smart`), `validation_policy`, `aa_check`, `rec_strategy_sbx`, and `smart_ranker_params` (standard flag; its value is written only after PREREG has the params SHA) |

- **No experiment has been started.**
- The warehouses switch to "connected" once events arrive, which the sandbox replay does first.
- The live CLI needed `--project` on `environment key create`. That's fixed in `5b0ee4f`.

---

## 4. What the project does (design that's binding now)

**Precedence:** `docs/superpowers/specs/2026-11-28-replay-lab-amendment-1.md` (**binding**) > design > build spec > plan.

- **Data:** the Open Bandit Dataset, CC BY 4.0.
  - Random-policy logs: 2.69M rows over three campaigns, ALL K=80, Men 34, Women 46. Logging is uniform at 1/K per position.
  - BTS (Thompson Sampling) logs: about 24M rows over the same week, Nov 24–30 2019 UTC.
- **Main experiment** (flag `rec_strategy`): **control = random** vs **`smart`**.
  - `smart` is an empirical-Bayes-shrunk item CTR with within-item position multipliers and an affinity boost.
  - It is **trained on the BTS log only**.
  - It replays the **full random week across all 3 campaigns**, about 24.6k accepted rows per arm.
- **Replay loop** (`replay_lab/replay.py`):
  1. Prefilter rows that no recommender can match.
  2. Flagsmith assigns the variant (local evaluation).
  3. Accept the row if the assigned recommender's item equals the logged item.
  4. Send `track_exposure_event`, then, if the real user clicked, `track_event("rec_click")`.

  The local mirror and checkpoint only advance after a successful flush.
- **Decision rule** (pre-registered, both required): Flagsmith `ci_low > 0` **and** the 10-minute block-bootstrap CI excludes 0. It is applied **once**, and only after Flagsmith's counts reconcile with the mirror (clicks tolerance max(0.5%, 1 click)).
- **Validation:**
  - V1 (descriptive): Flagsmith `bts_replica` absolute CTR vs BTS live (ALL).
  - V2: local IPW pooled over 3 campaigns, within ±10% of BTS live.
  - V3: the IPW CI excludes random CTR.
- **A/A:** 1,000 block-level permutations. **SRM:** a block sign-flip test.
- **Ranker params** live in the **remote-config flag `smart_ranker_params`**, SHA-locked to PREREG (canonical JSON, 6 significant figures).
- **Pre-registration:**
  - `PREREG.md` is generated by script 04 from `PREREG.template.md`.
  - The git tag `prereg` freezes it, and PREREG content is read from the tag.
  - `code_sha256` fingerprints `replay_lab/*.py` and `scripts/*.py`. Changing them after the tag gets flagged, so put post-run tooling in `tools/`.
  - Random-log clicks are **unreadable before the tag**, enforced by `guards.require_prereg`.
- **Ship:** Complete via REST with `rollout_decision`. The eval proof runs `flagsmith eval` before Complete (it must match the mirror) and after (all identities must get the winner).
- **App:** a Streamlit explorer (`app/`) with Home, Shopper, Replay, Results and Validation pages.

---

## 5. What's done (chronological, short)

1. Hackathon research: all 4 tracks, competitors, Discord clarifications. Chose Track 01. RideSplit (a campus app) was dropped because of the no-promotion rule; Replay Lab was chosen instead.
2. Design v1 was underpowered. Design v2 plus the build spec, and an implementation plan of 13 TDD tasks.
3. Subagent-driven build of Tasks 1–12, each independently reviewed.
4. Whole-project review #1 led to Amendment 1: a BTS-trained ranker, full-week replay, corrected power (MDE about +79% under the rule), V1 made descriptive, one A/A definition, remote-config params.
5. Whole-project review #2, then a 19-item fix wave in 2 rounds. Verdict: ready for live.
6. Independent verification #3 (clean clone, coverage 92%, hard-rule audit), then the pre-tag fixes I1–I3, `row_id`, PREREG exploratory text. **300 tests.**
7. Public repo created with clean history. Discord names and local paths redacted. Co-author lines removed everywhere.
8. Live: CLI installed, `10_flagsmith_setup.py` run successfully (§3).

**Docs to know:**
- `README.md`, `docs/RUNBOOK.md`: **the exact live order**. Follow it.
- `docs/demo/DEMO-SOURCE.md`: demo-video script, shot list and assets.
- `LIMITATIONS.md`, `CITATION.md`.
- `docs/research/`: dataset, Flagsmith internals, replay statistics, hackathon notes, `improvement-backlog.md`.
- `docs/reviews/`: all reviews.
- `docs/handoff/build-log/`: ledger, briefs, reports.

---

## 6. EXACT next steps (follow `docs/RUNBOOK.md`; summary here)

Check plan usage first (stop rules §1).

1. **Sandbox rehearsal:**
   - `uv run python scripts/11_start_experiment.py sandbox`
   - `uv run python scripts/20_replay.py --experiment sandbox`
   - wait about 2 minutes, then `uv run python scripts/30_refresh_results.py sandbox`
   - verify the reconciliation of Flagsmith n/sum against the mirror;
   - `uv run python scripts/41_eval_proof.py --phase sandbox` (Edge `eval` vs the local SDK assignment; must agree);
   - **ask Yajat to check the Flagsmith Usage page for the quota.**

   If anything differs from expectations, fix it before touching real data. This is the first real test of event ingestion, `track_exposure_event` metadata, the `__future__` flag-write route, and CLI `eval` output.
2. **Data:** ask Yajat's OK for the 413 MB download, then run `scripts/00_download_data.py` and `01_build_parquet.py`. **Time 01 and 03; the real data is about 12 GB of CSV.** Then `02_day0_checks.py` and `03_fit_smart.py`.
3. `scripts/04_power_and_prereg.py`, which writes `PREREG.md` with the params SHA and `code_sha256`. **Yajat reviews it.** Then commit, `git tag prereg`, and `git push origin prereg`, only with Yajat's go-ahead.
4. Rerun `scripts/10_flagsmith_setup.py`. That writes the `smart_ranker_params` value and creates **main** with the PREREG §1 hypothesis plus the tag SHA.
5. For **aa**, then **validation**, then **main**: `11_start_experiment.py <run>`, then `20_replay.py --experiment <run>`.
   - Never edit the rollout mid-run.
   - Every replay runs once. Resume uses the checkpoint.
6. Run `30_refresh_results.py <run>`, then `31_analyse.py {aa, validation, main, aa-study}`. The decision is written only after reconciliation.
7. Run `41_eval_proof.py --phase before`, then `40_complete_and_ship.py`, then `41_eval_proof.py --phase after`.
8. Commit `results/` and `artifacts/`. Take Flagsmith dashboard screenshots. Fill the `⟨…⟩` placeholders in README and DEMO-SOURCE with real numbers only. Run the app (`uv run streamlit run app/Home.py`).
9. **Video** (Yajat records it): use `docs/demo/DEMO-SOURCE.md` and the upgrades in `improvement-backlog.md`. Open on the hero chart, burn in captions, keep a "recorded Nov 2019, not live users" banner on screen, and script both endings. Put the link in the README.
10. **Submit** on WeMakeDevs (portal location unconfirmed; check the dashboard or Discord): repo URL, README and video. Optionally star Flagsmith for the AirPods draw.

---

## 7. Known open items and risks

- **Unverified live behaviours** (the sandbox checks them):
  - Edge `eval` matching local evaluation;
  - event metadata `experiment_id`;
  - the `__future__` flag-write route;
  - how "users in experiments" and API quotas are counted on the free plan (budget is about 72k identities in total).
- **Real-data scale untested:** about 24M BTS rows. Aggregates run unordered in DuckDB.
- **Effect size:** a "not shown" main result is plausible (MDE about +54–79%). Report it honestly. The validation hero carries the story.
- **Open minors:**
  - a RUNBOOK note about waiting for Edge after Complete;
  - a few test gaps (M8 in `docs/reviews/verification-3.md`);
  - a raw `PreregMismatch` traceback in setup (cosmetic).
- **Rulings log:** R1–R20 are in `docs/handoff/build-log/progress-ledger.md`.

## 8. Hackathon facts (for every decision)

- **Rules (wemakedevs.org/hackathons/flagsmith/rules):**
  - Flagsmith must be core.
  - Public datasets are allowed.
  - AI tools are allowed, but you must understand and explain the code.
  - A public repo, a README (setup plus how Flagsmith is used) and a short demo video are required.
  - More than one track is allowed. **We chose Track 01 only.**
- **FAQ:** simulated traffic is fine; "focus on the experiment".
- **Judging:** Use of Flagsmith, Impact, Creativity, Demo video (about 25%).
- **Track 01:** one experiment done well, a clear hypothesis, versions behind a flag, a metric from real events, results you can explain.
- **Competitors:** nobody else uses replay or real recorded behaviour; we're unique there.
