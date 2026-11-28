# Replay Lab: complete handoff report

**Purpose:** give any new AI agent (Claude, Codex, anything else) everything needed to continue this project as effectively as the original session. It covers the hackathon, every research pass, every decision and why it was made, the design as it stands, the build process, exactly where work stopped, and what comes next.

**Snapshot:** 2026-11-28. Branch `build/replay-lab`, last commit before this report `680d2aa`. Tasks 1–5 committed and reviewed, with 96 tests passing at `680d2aa`. Task 2b is partially done and uncommitted (see §9).

> **Read order for a new agent:**
> 1. This file, fully.
> 2. `docs/superpowers/specs/2026-11-28-replay-lab-amendment-1.md`: **binding**, it overrides the design, spec and plan where they conflict.
> 3. `docs/superpowers/specs/2026-11-28-replay-lab-design.md`: what and why.
> 4. `docs/superpowers/specs/2026-11-28-replay-lab-build-spec.md`: how.
> 5. `docs/superpowers/plans/2026-11-28-replay-lab.md`: 13 tasks.
> 6. `docs/handoff/build-log/progress-ledger.md`: the per-task log and every ruling.

---

## 0. Resume in five minutes

```bash
cd ~/Desktop/replay-lab          # or wherever the repo is cloned
git switch build/replay-lab
uv sync                          # Python 3.11 venv (uv fetches 3.11 if missing)
uv run pytest -q                 # expect 96 passed at 680d2aa; see §9 about the 2 partial test files
```

**Next actions, in order:**
1. **Finish Task 2b** (§9.2): the brief is at `docs/handoff/build-log/task-2b-brief.md`. Two test files already hold partial work. They are uncommitted on the original machine and were *not* pushed.
2. **Tasks 6 → 12** per the plan, each with the amendment pointers in §9.4.
3. **Task 13** (the live run) needs Yajat for the Flagsmith account, the dataset download approval, the PREREG review and tag, and the video.

**Ask Yajat first if blocked on:**
- Flagsmith credentials (`.env`);
- downloading the ~413 MB dataset;
- creating or pushing the `prereg` tag;
- making the repo public;
- anything irreversible or outward-facing.

---

## 1. People, goal and working rules

- **Builder:** Yajat Gupta (GitHub `YajatGupta07`), team **BitX** (solo, registered as team leader).
- **Goal:** **win Track 01 ($2,000)** of the hackathon *while learning*. Quality and depth over speed.

**Rules Yajat set during the session. Follow them.**
1. **He must understand and be able to explain every line of code.** This is a hackathon rule ("understand the code you submit and be able to explain it") and his own requirement. Keep modules small, give every module a docstring stating its purpose and formulas, and explain changes.
2. **Don't raise timeline or deadline concerns.** He said: "That's not your issue. I'll look into that."
3. **No promotion of any kind.** He won't share links in WhatsApp groups or anywhere else. This is why live-user designs were dropped.
4. **The repo stays private for now** (decided 2026-11-28). It must become public for submission, after scrubbing personal details: the research notes mention his college, GSoC work and Discord organiser names.
5. **Secrets only in `.env`** (gitignored). Never print keys, never paste them in chat, never commit them.
6. **Downloads** of dataset files need his explicit OK at the time.
7. **Messages:** he types fast with typos and some Hinglish. Read for intent and reply in clean English. He prefers thorough answers at an intermediate level, explaining the *why*.

**Tooling installed on his machine during the session** (Claude Code, user scope):
- the **Ponytail** plugin (minimal-code "lazy senior dev" mode, currently at level `full`);
- the **caveman** plugin (terse output voice).

Both push toward brevity. For reviews and reports in this project, prefer full sentences: correctness explanations matter more than token savings. He declined adding Ponytail to Codex.

---

## 2. The hackathon: "Toggle Wars", the Flagsmith Experimentation Hackathon (WeMakeDevs)

**Links:**
- Overview: https://www.wemakedevs.org/hackathons/flagsmith (plus `/rules`, `/schedule`, `/resources`)
- Docs: https://docs.flagsmith.com/experimentation
- Repo: https://github.com/Flagsmith/flagsmith
- Flagsmith Discord: https://discord.gg/hFhxNtXzgm (guild 517647859495993347; Yajat is a member)

**Format and dates:**
- Online and free. Teams of 1–4; one team, one project; every member must register.
- **Hacking:** Nov 26, 2026, 08:00 IST to **Nov 29, 2026, 20:00 IST**. Late submissions are not accepted. A webinar ran Nov 23.
- **Submission:** a **public GitHub repo**, a **README** (setup and how Flagsmith is used) and a **short demo video**. As of day 1 there was no submission portal and the video spec was "coming soon".

**Judging** (same scorecard for every track; no weights published):
- **Use of Flagsmith**
- **Impact**
- **Creativity**
- **Demo video.** The organisers' "How to Win" post calls it "a quarter of the scorecard".

**Tracks:**

| Track | Prize | Checklist |
|---|---|---|
| **01 Test Something Real** ← *ours* | $2,000 | One experiment done well; clear hypothesis; versions behind a flag; a metric from real events; results you can explain |
| 02 AI Agents & Feature Flags | $1,000 | CLI/API/MCP; saves real time; human approves changes; clear output |
| 03 Build on Open Source Flagsmith | PS5 + GTA 6 | Self-hosted; integrations or plugins; reusable |
| 04 Flagsmith Agent Skills | $500 + merge into the official skills repo | Completes the whole job; token efficiency (measured); creative CLI use; production safety |

**Bonus:** one random person who stars Flagsmith on GitHub wins AirPods. Only Yajat can do this.

**Organiser clarifications from Discord** (read-only research through Chrome):
- Simulated traffic is OK, and scripted identities count.
- Experimentation is included on the free plan.
- One project may be filed under multiple tracks but can win only one. Rule 05 on the site says "enter one track", so get this confirmed in writing before relying on it.
- Only one project per team.
- A staff member said experiments can be created via MCP, but the official docs say the MCP server can't *start* them.

**Organiser guidance worth obeying:**
- "Delete Flagsmith from your submission, and if it behaves identically you have not scored."
- A small tool solved completely beats a big one done halfway.
- The COO's reference A/B write-up (502 scripted visitors, 84% chance to win, "keep running") shows they value honest uncertainty.

**Patterns of past WeMakeDevs winners:**
- a narrow, named pain;
- the sponsor doing load-bearing work;
- approval or verification before acting;
- one deterministic "proof" moment;
- a README saying what the project is *not*;
- a one-command demo.

**Competition (day-1 sweep: ~160 Flagsmith repos, ~6,860 site registrants):**
- Example ideas are saturated in every track.
- Track 01 crowds around 3- vs 6-field signup tests, prompt-as-flag-value, payment nudges and AI personas.
- Pre-registration, A/A runs, SRM checks and real-vs-simulated disclosure are now **table stakes**.
- **No competitor uses bandit data, Open Bandit or logged propensities.** The nearest, `Delta17920/intent`, replays relevance labels rather than behaviour and has no live validation, but it ships a public no-login dashboard. Match that packaging.

Full detail is in `docs/research/hackathon/`.

---

## 3. Decision history (chronological; *why* we are where we are)

1. **Explaining Flagsmith.** Feature flags are "remote switches": turn features on or off and change their values without redeploying. Experimentation runs A/B tests: a multivariate flag, exposures and conversions, a stats engine, then roll out the winner.
2. **Deep research across all four tracks** (five parallel researchers plus a report writer). Report: `docs/research/hackathon/00-hackathon-winning-ideas-report.md`. Top picks:
   - **RideSplit IITJ:** a campus cab-pool app with an opt-out vs opt-in default experiment on real students.
   - runner-up `drilling-kill-switches`, a Track 04 Agent Skill.
3. **Yajat worried a campus-only app was "small".** It was reframed as "IITJ = deployment #1 of an open-source, any-community app, plus a generalisable insight and a reusable experiment kit".
4. **Yajat chose Track 01 only ("the $2,000 pool").**
5. **Yajat said: no promotion at all.** That removed RideSplit's edge (real campus users), so it was **dropped**.
6. **New idea: Replay Lab.** Get real human behaviour without recruiting anyone by **replaying recorded real shoppers** from the public **Open Bandit Dataset** through a Flagsmith experiment, using the Li et al. (2011) replay method. Feasibility check: the dataset is downloadable, the method is proven in the literature, and no Flagsmith+bandit repos exist. **Yajat confirmed it.**
7. **Design v1:** popular vs personal, train on half the random log. An **independent builder review** found it **badly underpowered** (~15 clicks per arm), with a validation that couldn't discriminate.
8. **Three research passes for the build:** Flagsmith SDK, API and CLI source reading; Open Bandit Dataset facts; replay statistics. These produced **design v2 plus a build spec** (approved by Yajat), then the **implementation plan** (13 TDD tasks).
9. **Yajat chose subagent-driven execution** (fresh implementer plus fresh reviewer per task).
10. **Mid-build, at Yajat's request, two parallel agents** produced a whole-project review and research on possible additions (`docs/reviews/`). Critical findings:
    - the MDE was understated (+66–79%, not +50%);
    - validation check V1 couldn't fail;
    - the A/A test was defined inconsistently;
    - clustered acceptance invalidated the SRM check and the 5σ abort;
    - plus several technical bugs.
11. **Yajat's decisions (via AskUserQuestion):**
    - **(a)** Power fix: **train `smart` on the BTS log and replay the full random week, all three campaigns.**
    - **(b)** Add **ranker parameters served from a Flagsmith remote-config flag**.
    - **(c)** He would create the Flagsmith account and Organisation API key.

    These, plus the reviewer's technical fixes, are written up as **Amendment 1** (binding).
12. Task 5 was reworked to Amendment 1 and fixed after review. Task 2b (the Amendment F fixes) started.
13. **Yajat said "stop everything"**, so the Task 2b implementer was stopped mid-work. He chose to **keep** its partial test edits for later.
14. **Yajat asked for this handoff report** and a private GitHub repo.

---

## 4. What Replay Lab is (current design = design v2 + Amendment 1)

### 4.1 One-paragraph pitch
*"Most teams fake their users. I ran my Flagsmith experiment on real shoppers' recorded clicks, and showed the method reproduces what really happened when the algorithm went live."*

For one week in Nov 2019, the fashion app ZOZOTOWN showed recommendations **uniformly at random** to real users and logged every click: the **Open Bandit Dataset (OBD)**, about 2.69M random-policy rows across three shop sections. Concurrently, randomised per impression, it ran **Bernoulli Thompson Sampling (BTS)** live. We stream the random log through Flagsmith:
1. Flagsmith assigns each recorded impression a variant.
2. That variant's recommender picks an item.
3. **Only if it matches the item really shown** do we send an exposure, plus a `rec_click` conversion if the real person clicked.

Under uniform logging this gives an unbiased estimate of each variant's live CTR.

### 4.2 The main experiment (pre-registered)
- **Flag:** `rec_strategy` (multivariate). Control value `"control"` maps to the **random** recommender; variant key `smart` maps to the **smart ranker**.
- **Smart ranker, trained on the BTS log only (all three campaigns, full week):**
  - Item score = empirical-Bayes-shrunk CTR (Beta prior by weighted method of moments; position-adjusted effective impressions).
  - Position multipliers are estimated **within item** from BTS: `pos_mult[p] = Σ_i clicks_ip / Σ_i imps_ip·ctr_i`, normalised to an impression-weighted mean of 1.
  - Optional **affinity boost** `m` (CTR ratio when the shown item has user-item affinity > 0, shrunk with pseudo-count 2000), dropped if the D6 leakage check fires.
  - Slate = top-3 by final score.
- **Replay data:** the **random log, full week, all three campaigns** (ALL K=80, Men K=34, Women K=46). Acceptance is 1/K per row. About **24.6k accepted rows per arm**.
- **Metric:** `rec_click`, aggregation **occurrence** (one accepted impression per identity, so occurrence = CTR), direction up.
- **Decision rule (both required):**
  1. Flagsmith `ci_low > 0` for `smart`. That is two-sided 95%; `chance_to_win` is reported only.
  2. Our **10-minute time-block bootstrap** 95% CI for relative lift excludes 0.

  Read **once**, at exhaustion (fixed sample, no peeking).
- **Power:** `mde(n, p_c, alpha=0.025, power=0.8)`. The variance inflation is the **squared** block/row SD ratio from the A/A study (pending). `p_c` uses the **published** random CTRs (0.35/0.51/0.48%) weighted by replay share, because random-log clicks are locked before the tag.
- **Framing for the README:** "a ranker trained on a separate concurrent traffic split (the BTS arm), evaluated on the randomised arm". This is like a live system with a holdout, not a time-split forecast.

### 4.3 Validation (the hero moment)
- `bts_replica` = sample items from **BTS's empirical per-(hour, position) item distribution** (hourly buckets keep BTS's drift).
- **V1 (descriptive only):** BTS's live absolute CTR (ALL) lies inside the 95% Wilson interval of Flagsmith's `bts_replica` absolute CTR (`sum/n`). Flagsmith validation replay runs on ALL only, to save identity quota.
- **V2:** the local **IPW** estimate of `bts_replica`'s CTR, pooled over three campaigns, is within **±10%** of BTS's live pooled CTR. This is the OBD paper's benchmark: IPW relative error ≈ 5% in-sample, 9% out-of-time.
- **V3:** the V2 IPW 95% CI **excludes** the random log's pooled CTR (so the method can actually discriminate).
- All outcomes are reported whatever happens. A V2 miss is discussed honestly (BTS drift; zr-obp issue #208 shows a 5–11% gap).

### 4.4 A/A (single definition)
- **Flagsmith A/A:** `aa_check`, random vs random, ALL campaign, Nov 24–25 (~4.9k accepted). Pipeline sanity: the interval should span 0.
- **Local A/A study (after the tag):**
  1. Take the main replay's accepted rows and permute variant labels at **10-minute-block level**, 1,000 times.
  2. Apply Flagsmith's formula to each permutation.
  3. Report the decision rule's real false-positive rate and the SD ratio (its square is the inflation factor).

  Must finish in under 1 minute (vectorised).
- **Optional peeking illustration:** relates to Flagsmith issue #9135 ("peeking is safe" disputed).

### 4.5 Remote-config ranker parameters (Amendment E)
- Feature `smart_ranker_params` (standard flag, environment `experiment`). Value = `canonical_ranker_params(artifact)` plus a sha field.
  - Canonical form: JSON `{"version":1,"campaigns":{c:{"scores":[6 significant digits],"m":…,"use_affinity":…}}}`, sorted keys, compact separators.
  - Size must be **≤ 20,000 bytes**.
- `PREREG.md` records the SHA (script 04 fills it, *before* the tag).
- The replay reads parameters **from Flagsmith** via local evaluation and verifies the SHA at start and end. Any mismatch aborts. Changing the value mid-experiment is forbidden.
- **Story:** "the experiment flag decides *who* gets the ranker; the remote-config flag decides *what* the ranker is."

### 4.6 Flagsmith layout and identity budget

| Env | Flag | Variants | Run | Accepted (≈) |
|---|---|---|---|---|
| `sandbox` | `rec_strategy_sbx` | control / `smart` | plumbing test | 0.5k |
| `validation` | `aa_check` | control / `random_b` | A/A | 4.9k |
| `validation` | `validation_policy` | control / `bts_replica` | validation | 17.2k |
| `experiment` | `rec_strategy` (+ `smart_ranker_params`) | control / `smart` | main | 49.3k |

The total is about **72k**, under the free plan's "100k users in experiments". How Flagsmith counts that limit is unverified.

**Identifiers:** `{prefix}{row_id}`, one identity per logged impression-position row. Prefixes are `aa-all-`, `val-all-` and `main-{campaign}-`.

### 4.7 Ship and proof
- Complete via REST with `rollout_decision` (`variant` + the option id, or `control`). Bug #9120 (an override left behind) is fixed since Flagsmith 2.295.2.
- **Eval proof:** run `flagsmith eval rec_strategy --identity …` on the same 25 identities per arm **before** Complete (the output must match the mirror's variants) and **after** Complete (all must return the shipped value). Show both in the video.

---

## 5. Research: key facts (details and sources in `docs/research/`)

### 5.1 Open Bandit Dataset (`docs/research/open_bandit_dataset.md`)
- **Source:** paper arXiv 2008.07146 (Saito et al., NeurIPS 2021 Datasets). **License CC BY 4.0** (the paper and the HF card; the ZOZO page frames it as research use). A public, non-commercial project with attribution is fine.
- **Download:**
  - `https://research.zozo.com/data_release/open_bandit_dataset.zip`, **412,931,917 bytes**, last modified 2020-08-20;
  - HF mirror `zozonext/open-bandit` (~11.75 GB uncompressed CSVs; random/ ≈ 1.18 GB; bts/all ≈ 6.32 GB).
- **Rows** (paper): random ALL 1,374,327 / Men 452,949 / Women 864,585; BTS ALL ≈ 12.17M (a third party says 12,357,200) / Men 4,077,727 / Women 7,765,497.
- **CTRs:** random 0.35/0.51/0.48%; BTS 0.50/0.67/0.64%. BTS/random = 1.43/1.31/1.33. Items: 80/34/46. 3 positions. Dates **2019-11-24 to 2019-11-30 UTC**.
- **Schema:** unnamed index, `timestamp` (UTC string with microseconds and `+00:00`), `item_id` (0-based), `position` (1–3), `click`, **`propensity_score`** (the README wrongly says `action_prob`), `user_feature_0..3` (32-hex hashes), `user-item_affinity_0..K-1` (sparse past click counts). Plus `item_context.csv`.
- **Random-log propensity** = exactly 1/K per position.
- **Gotchas:**
  - "random" slates were **cached ~10–200 s**, so rows are correlated in time; use a block bootstrap (SD ratio 1.3–1.5×).
  - BTS propensities drift heavily during the week.
  - One user-feature hash and the item-feature hashes differ between the random/ and bts/ folders, so join on `item_id` only.
  - Only ~4.5% of rows have any affinity.
  - Slate rows share user features but timestamps differ by ~1 ms.
- **`obp` library:** unmaintained (0.5.7, 2023), heavy (torch), and its `ReplayMethod` silently returns 0 for stochastic policies. **We don't depend on it.**

### 5.2 Flagsmith (source-read 2026-11-28; `docs/research/flagsmith_sdk_api_cli.md`)
- **Python SDK ≥ 6.6.0** (6.5.0 adds local-eval exposures; 6.6.0 adds flush-on-close and retries):
  - `Flagsmith(environment_key, enable_local_evaluation, environment_refresh_interval_seconds=60, enable_events, event_processor_config=EventProcessorConfig(events_api_url, max_buffer_items=1000, flush_interval_seconds=10))`
  - `get_identity_flags(id).get_flag(f)` returns a `Flag` with `variant` and `experiment{id, name, in_experiment}`.
  - `track_exposure_event(feature, identifier, value)`, `track_event(event, identifier)`, `flush_events()`, `close(timeout_seconds)`.
- **How a running experiment splits users:**
  - system segment `experiment-<id>-rollout` (a percentage split on `"{env_key}_{identifier}"`);
  - a segment override carrying the variant weights;
  - default weights reset to 0;
  - `in_experiment=True` only on that override while the experiment runs. **So local evaluation honours the split.**
  - Variant hashing uses the override's feature-state id, not the feature id.
- **Events:**
  - `POST events.api.flagsmith.com/v1/events`, accepted only for environments **with a warehouse connection** (else 403). **On 401/403 the SDK disables events for the client's lifetime**, and unknown keys are cached for 300 s, so enable the warehouse, wait 5 minutes, then build a new client.
  - **`max_buffer_items=1` drops events at volume.** Use ~2000 and flush regularly.
  - Batches are ≤ 2 MiB. The SDK stamps events "now".
  - A conversion counts only if timestamped at or after the identity's first exposure, so **send the exposure first**.
  - Identities seen with more than one variant are quarantined.
  - Delivery is at least once; occurrence metrics are duplicate-safe.
- **REST** (`/api/v1/environments/{client_key}/…`, header `Authorization: Api-Key <org key>`):
  - `experiment-metrics/`: always pass `aggregation`, which defaults to `mean`.
  - `experiments/`: body with `experiment_rollout{enabled, rollout_percentage, feature_state_value{type, value}, multivariate_feature_state_values[{multivariate_feature_option, percentage_allocation}]}`.
  - `…/start/`, `…/pause/`, `…/complete/` with `{"rollout_decision": "variant|control|disable", "rollout_variant": id}`.
  - `…/results/` and `…/results/refresh/`: refresh allowed every ≥ 5 min (429 otherwise); results never recompute on their own.
  - `warehouse-connections/` (managed `{"warehouse_type":"flagsmith"}` is unverified).
  - Rate limit: 500 requests/min.
- **Results payload:** `payload.metrics[0].variants[key].{n, sum, sum_squares}` (so absolute CTR is available) and `inference[key].{lift, ci_low, ci_high, chance_to_win}`. Inference stays null until ≥ 50 identities and ≥ 5 conversions per arm. `srm_p_value` is null today (#9128).
- **Engine** (`api/experimentation/stats.py`): delta-method SE on relative lift, CI = lift ± 1.96·SE, chance = Φ(lift/SE). This is a normal approximation, effectively a fixed-sample z-test.
- **Known bugs and constraints:**
  - #9154: creating a feature with `multivariate_options` drops keys, so add variants with `feature variant add --key`. A variant without a key gets no exposures.
  - #8766: don't edit variants mid-run.
  - #9133: the winner banner ignores the 95% rule.
  - One active experiment per (feature, environment).
  - Experiments, metrics and warehouses are per environment.
- **CLI v2** (Go; `brew install Flagsmith/tap/flagsmith`, **not yet installed**):
  - `project create`, `environment create`, `environment key create`, `feature create --value control --enabled`, `feature variant add --key --weight 0`, `api <path> [-X] [--input file]`, `eval <feature> --identity <id> --json` (transient by default).
  - Auth via the `FLAGSMITH_API_KEY` environment variable (org key).
- **Free plan:** Experimentation included; "100k users in experiments"; 50k API requests/month. The managed warehouse is available; the first event "can take hours" to show as Connected, though ingestion works once the connection exists.

### 5.3 Replay methodology (`docs/research/replay_methodology.md`)
- **Li et al. 2011** (arXiv 1003.5956), Thm 1–2: under uniform logging, keep a row iff the policy's action equals the logged action. The result is unbiased and consistent for fixed policies, and the acceptance probability is exactly 1/K for any policy.
- Slot-wise replay per (impression, position) is valid under the item-position click model, which the OBD authors and OBP also assume. Whole-slate replay is infeasible (~0.9 accepted slates).
- For stochastic policies, "sample, then accept on match" is equivalent to accepting with probability π.
- **Power:** n per arm ≈ (z_{1−α}+z_{1−β})²·r(1+r)/(p_c(r−1)²) (≈ 6.18 constant at one-sided 0.05, power 0.8).
- Reward models on OBD barely beat the mean (AUC ~0.55–0.65). Personalisation effects are small, which is why the headline comparison is random vs smart.
- OBD paper benchmark: IPW relative error for Random→BTS on ALL ≈ 5.1% in-sample, 9.2% out-of-time.

---

## 6. Architecture and code (what exists now)

**Stack:** Python 3.11 (uv), duckdb, pyarrow, pandas, numpy, scipy, requests, python-dotenv, flagsmith ≥ 6.6.0 < 7, streamlit, altair (+ vl-convert-python planned), tqdm, pytest.

**pytest config:** `pythonpath=["."]`, `[tool.uv] package=false`.

| Module | Responsibility | Key API |
|---|---|---|
| `replay_lab/config.py` | Paths (ROOT-anchored), constants, `.env` settings | `CAMPAIGNS`, `POSITIONS`, windows (all `[2019-11-24, 2019-12-01)`; `FIT_INNER_END="2019-11-30"`), `BLOCK_MINUTES=10`, `BOOTSTRAP_B=2000`, `BOOTSTRAP_SEED=20261128`, feature, metric and variant names, `Settings`, `load_settings(env_file)` |
| `replay_lab/guards.py` | Pre-registration guard | `PreregRequired`, `prereg_tagged(repo)`, `require_prereg()` |
| `replay_lab/data.py` | Download, extract, Parquet, guarded windows | `download_zip`, `extract_csvs` (pattern discovery), `csv_to_parquet`, `item_context_to_parquet`, `parquet_path`, `item_context_path`, `affinity_columns`, `connect()` (UTC-pinned), `load_window(con, policy, campaign, start, end, columns, allow_replay_clicks=False, ordered=True)`, `update_manifest` |
| `replay_lab/stats.py` | Flagsmith-formula inference and cross-checks | `ArmStats`, `flagsmith_inference`, `srm_pvalue`, `block_ids`, `block_bootstrap_lift(_detail)`, `ipw_value`, `block_bootstrap_mean`, `required_n_per_arm`, `power_at`, `mde`, `power_report`, `beta_binomial_prob` |
| `replay_lab/policies.py` | Recommenders | `RowContext`, `stable_seed` (blake2b), `RandomPolicy(n_items, salt)`, `SmartRanker(scores, m, use_affinity).from_artifact`, `BTSReplica.from_frame(df, n_items, bucket_hours)`, `.prob()` |
| `replay_lab/day0.py` | Day-0 checks D1–D8 (no random-log clicks) | `check_d1..d8`, `run_day0`, `recommendations`, `replay_row_counts`, `train_ctr` |
| `replay_lab/fitting.py` | Smart ranker, BTS replica, out-of-sample estimate | `item_position_counts`, `pos_mult_from_counts`, `fit_beta_prior`, `shrunk_scores`, `shrink_m`, `affinity_counts`, `bootstrap_m`, `fit_smart`, `fit_bts_replica`, `smart_top3_matrix`, `oos_lift`, `oos_lift_all` |
| `replay_lab/artifacts.py` | JSON I/O, hashing, canonical params | `write_json`, `read_json`, `sha256_file`, `canonical_ranker_params`, `ranker_params_sha256` |
| `scripts/00_download_data.py` | Confirm-then-download the zip | asks `Proceed? [y/N]` |
| `scripts/01_build_parquet.py` | Extract and convert to `data/parquet/` | writes the manifest |
| `scripts/02_day0_checks.py` | Writes `artifacts/day0.json` | |
| `scripts/03_fit_smart.py` | Writes `artifacts/smart_ranker.json`, `bts_replica_meta.json`, `oos_lift.json` | |
| `scripts/04_power_and_prereg.py` | Writes `artifacts/power.json`, fills `PREREG.md` from `PREREG.template.md` (refuses to overwrite without `--force`) | **does not create the tag** |

**Tests:** `tests/` (conftest fixtures `obd_fixture`, `con_with_fixture`; synthetic OBD generator `tests/fixtures/make_obd_fixture.py` with planted effects; `tests/fixtures/planted.py`). 96 pass at `680d2aa`.

**Not yet created** (Tasks 6–12): `flagsmith_api.py`, `probe.py`, `replay.py`, `analysis.py`, scripts 10/11/20/30/31/40/41, `app/`, README content, `LIMITATIONS.md`, `CITATION.md`, `Makefile`, and the `artifacts/` and `results/` folders.

---

## 7. The process we followed

### 7.1 Workflow (Superpowers skills)
1. Brainstorming
2. Design doc plus independent "builder check" review
3. Build spec
4. Implementation plan (`writing-plans`)
5. **Subagent-driven development** (`subagent-driven-development`):
   - a fresh implementer subagent per task (sonnet), with a **task brief** extracted from the plan, a shared **global-constraints** file and a report file;
   - then a fresh **task reviewer** (spec compliance + code quality), with sonnet for small tasks and opus for Task 5;
   - then a **fix loop** (resume the same implementer, scoped re-review; max 5 rounds);
   - then a ledger entry.

   A final whole-branch review comes after all tasks.

### 7.2 Artifacts of the process
Gitignored originals are in `.superpowers/sdd/2026-11-28-replay-lab/`; copies are committed under `docs/handoff/build-log/`:
- `progress-ledger.md`: the pre-flight scan table, rulings R1–R14, per-task status, deferred minors;
- `global-constraints.md`: the binding constraints given to every implementer and reviewer, including the Amendment 1 summary;
- `task-N-brief.md`, `task-N-report.md`: requirements and the implementer's TDD evidence and fix reports;
- `docs/reviews/project-review.md`, `docs/reviews/additions-research.md`: the two parallel reviews.

### 7.3 Rulings made by the controller (abridged; full text in the ledger)
- **R1:** the repo was pre-created by the controller.
- **R2:** a hand-written `CLAUDE.md` replaces `/init`.
- **R3:** `make all-dry` defaults to synthetic fixture data; no downloads.
- **R4:** Task 13 is run interactively with Yajat.
- **R5:** the Flagsmith CLI install is deferred to Task 13.
- **R6:** the replay sink must detect SDK event-disable by reading the SDK source.
- **R7:** app smoke tests use `streamlit.testing.v1.AppTest`.
- **R8:** research notes live in `docs/research/`.
- **R9/R11:** commit trailers ("Opus 5.5" vs "Sonnet 5.5") are both accepted.
- **R10:** the untracked app-copied `reports/` and `research_notes/` duplicates are kept out of git; their content is now in `docs/`.
- **R12:** the plan's SmartRanker test used m=3, which cannot reorder; m=20 was used instead.
- **R13:** `p_c` comes from published CTRs because random clicks are locked.
- **R14:** the params SHA is computed and filled in PREREG before the tag.

---

## 8. Commits on `build/replay-lab`
```
fbb880e docs: design, build spec, implementation plan and research notes
fa88d58 chore: scaffold replay-lab package, config and prereg guard              (Task 1)
d713c52 feat: OBD download, parquet conversion and prereg-guarded windows       (Task 2)
5b0c1c4 feat: stats library reproducing Flagsmith inference plus cross-checks   (Task 3)
9dcd618 feat: random, smart ranker and BTS replica policies                     (Task 4)
50d0a2d feat: day-0 checks, smart ranker and BTS replica fitting, power and prereg template (Task 5)
c0a8d61 docs: spec amendment 1
d6e5c63 feat: rework task 5 for amendment 1
680d2aa fix: unordered window scans for aggregates, canonical ranker params SHA in PREREG, D6 NaN days
(+ this handoff commit)
```
`main` holds only `fbb880e` (docs). Merge or PR `build/replay-lab` into `main` only when Yajat says so.

---

## 9. Status and what's next

### 9.1 Done (reviewed)
Tasks **1, 2, 3, 4, 5** (Task 5 includes the Amendment 1 rework and fix round 1).

### 9.2 In progress: Task 2b (Amendment F1, F2, F5), stopped mid-work
- **Brief:** `docs/handoff/build-log/task-2b-brief.md`.
  - **F1:** parse timestamps with `CAST(… AS TIMESTAMPTZ)`, so rows without fractional seconds work.
  - **F2:** `Settings` repr masks secrets; `load_settings(env_file, required=None)`.
  - **F5:** every DuckDB connection goes through `data.connect()` (UTC), with a `TZ=Asia/Kolkata` test.
- **Partial work:** uncommitted edits to `tests/test_config.py` (+28 lines) and `tests/test_data.py` (+44 lines) exist **only on the original machine's working tree**. They were deliberately not committed or pushed. On a fresh clone, start Task 2b from the brief. No implementation code for 2b was written.

### 9.3 Remaining tasks (plan numbering)
| Task | Content |
|---|---|
| 6 | Flagsmith REST client |
| 7 | Setup and start scripts plus the live probe |
| 8 | Replay engine (the core) |
| 9 | Results, reconciliation, decision, validation, A/A study |
| 10 | Complete, ship, eval proof |
| 11 | Streamlit explorer |
| 12 | README, limitations, citation, dry-run Makefile |
| 13 | Live run (interactive with Yajat) |

After Task 12, run the **final whole-branch review** (most capable model), then Task 13.

### 9.4 Amendment 1 pointers each remaining task must apply
| Task | Must apply |
|---|---|
| **7** | Section **E**: create `smart_ranker_params`, write exactly `canonical_ranker_params(artifact)` plus the sha field, assert ≤ 20,000 bytes. **F3**: write new environment keys straight into `.env` (mode 600) and never print them. **F8**: put the PREREG commit SHA in the experiment `hypothesis` field. `load_settings(required=["FLAGSMITH_API_KEY","FLAGSMITH_ORG"])`. |
| **8** | Section **D**: an offline, click-free pre-run acceptance check (each policy within 1/K ± 10%); a gross live guard only ([0.5/K̄, 1.5/K̄] after 200k rows); **no** binomial 5σ abort. Section **E**: read ranker params from Flagsmith and verify the SHA at start and end. **F4**: the checkpoint and mirror advance only after a successful `flush_events()`. Plus the plan's prefilter, exposure-before-conversion ordering, identifiers file, and the SDK-disable detection (R6). |
| **9** | Section **B**: V1 descriptive with absolute CTR and a Wilson interval; V2/V3 local IPW pooled over three campaigns. Section **C**: the single A/A definition (block-level permutation, 1,000 runs, < 1 minute). Section **D**: SRM via a block permutation p-value, plus the naive chi-squared labelled as such. Decision rule per A4. |
| **10** | **F7**: eval proof **before and after** Complete. |
| **11** | **F6**: read data only via `load_window`; no random-log clicks before the tag. |
| **12** | An honest framing sentence (§4.2); the README mapped to the scorecard; committed Flagsmith screenshots and raw results JSON, since judges can't open the private Flagsmith project; the identity-budget note. |

### 9.5 Deferred minor findings (feed into the final review)
- `data.py` glob characters in paths; duplicate zip keys (last one wins); a non-atomic manifest write; weak boundary and tie-break tests.
- `stats.py` input validation (srm with zero or extreme shares, ipw shape and μ>0, p_t ≤ 1); a zero-variance test.
- `policies.py`: StopIteration on an empty freq dict; `prob()` bounds; `from_frame` duplicate rows overwrite each other.
- `artifacts.py`: `allow_nan=False` on the canonical dumps.
- `fitting.py`: `window_row_count` is dead code; the out-of-sample estimate refits the m bootstrap redundantly; bincount float order isn't bit-exact.
- `scripts/04`: bare `FileNotFoundError` if bts/all is missing.
- `config.py`: `obd_dir` is CWD-relative (unused; prefer ROOT-anchored dirs).

---

## 10. Pending actions only Yajat can do
1. **Create a Flagsmith Cloud account** (Continue with Google), then an **Organisation API key**. Put `FLAGSMITH_API_KEY=…` and `FLAGSMITH_ORG=…` into `.env` in the repo root. **Never in chat.** The warehouse needs hours of lead time, so do this early.
2. **Approve the dataset download** (~413 MB zip, ~12 GB extracted; 808 GB free on his disk).
3. **Review `PREREG.md`**, then create the `prereg` git tag. The tag must come before the main experiment starts, and pushing it publicly makes its timing verifiable.
4. **Decide** on making the GitHub repo public for submission (scrub personal details first) and on merging `build/replay-lab` into `main`.
5. **Record the 2–3 minute demo video** (shot list in build spec §14).
6. Star `Flagsmith/flagsmith` for the AirPods draw (optional).
7. Confirm with the organisers, in writing, whether multi-track filing is allowed (optional).

## 11. Main risks
- **Real-data scale is untested** (bts/all ≈ 12.4M rows × ~90 columns). Aggregates now run unordered; timing is first measured in Task 13.
- **Flagsmith warehouse latency, quota counting, and local-eval exposure metadata** (`experiment_id`) are all unverified until the sandbox plumbing test.
- **The main effect may come in below the MDE:** an honest "not shown" is acceptable. The validation carries the story.
- **BTS drift** could make V2 miss. It gets reported honestly.
- **Packaging:** judges likely can't open the private Flagsmith project, so commit screenshots, raw JSON and possibly a static results page.

## 12. Commands cheat-sheet
```bash
uv sync && uv run pytest -q
uv run python scripts/00_download_data.py        # asks to confirm; needs Yajat's OK
uv run python scripts/01_build_parquet.py
uv run python scripts/02_day0_checks.py
uv run python scripts/03_fit_smart.py
uv run python scripts/04_power_and_prereg.py     # then Yajat reviews PREREG.md, commits, `git tag prereg`
# Planned (Tasks 7–10): 10_flagsmith_setup.py, 11_start_experiment.py <run>, 20_replay.py --experiment {sandbox,aa,validation,main} [--dry-run],
#                       30_refresh_results.py <run>, 31_analyse.py {main,validation,aa,aa-study}, 40_complete_and_ship.py, 41_eval_proof.py
```

## 13. Document map
| Path | What |
|---|---|
| `docs/handoff/HANDOFF.md` | **This report** |
| `docs/superpowers/specs/2026-11-28-replay-lab-amendment-1.md` | **Binding** amendment (power redesign, validation, A/A, acceptance, remote-config params, technical fixes, identity budget) |
| `docs/superpowers/specs/2026-11-28-replay-lab-design.md` | Design v2 (what and why) |
| `docs/superpowers/specs/2026-11-28-replay-lab-build-spec.md` | Build spec (how; numbered sections cited as "spec §N") |
| `docs/superpowers/plans/2026-11-28-replay-lab.md` | Implementation plan, 13 TDD tasks with interfaces |
| `docs/research/flagsmith_sdk_api_cli.md` | Flagsmith SDK, REST, CLI, warehouse, bugs (source-cited) |
| `docs/research/open_bandit_dataset.md` | OBD stats, schema, license, caveats |
| `docs/research/replay_methodology.md` | Replay validity, slates, validation, power, A/A, limitation wording |
| `docs/research/hackathon/00-hackathon-winning-ideas-report.md` | Track-by-track research report (the RideSplit and kill-switch recommendations; superseded by Replay Lab) |
| `docs/research/hackathon/*.md` | Raw research notes: rules and competition (incl. Discord clarifications), Tracks 01–04 |
| `docs/reviews/project-review.md` | Whole-project review (the source of Amendment 1) |
| `docs/reviews/additions-research.md` | Candidate additions, the "don't add" list, competitor snapshot |
| `docs/handoff/build-log/` | Ledger, global constraints, task briefs and implementer reports |
| `PREREG.template.md` | Pre-registration template (script 04 fills `PREREG.md`) |
| `CLAUDE.md`, `AGENTS.md` | Agent entry points (point here) |

## 14. Instructions for the next agent
- Treat **Amendment 1 as binding**. If plan text conflicts with it, follow the amendment and log the ruling.
- Keep the **pre-registration integrity**: no random-log `click` reads before the tag; never change the hypothesis, metric, windows or decision rule after it.
- Keep **Flagsmith as the source of truth** for results; local numbers are "cross-checks".
- **Never call the live Flagsmith API from tests.** Mock it.
- **Replay each experiment exactly once.** Respect the checkpoints.
- Explain changes so Yajat can defend every line. Prefer small, documented modules with tests (TDD).
- Use the ledger (`docs/handoff/build-log/progress-ledger.md`, or `.superpowers/sdd/...` locally) to track progress and rulings, so nothing is lost if context resets.
- Ask before: downloads, creating accounts, pushing, tagging, making the repo public, merging into `main`.

---

## Status update (2026-11-28, later in the session; supersedes §0, §8 and §9 where they differ)

- **Done and reviewed since the first handoff:**
  - **2b:** Amendment F1/F2/F5 (`c9bd08b`).
  - **6:** Flagsmith REST client (`0e7eb2c`).
  - **7:** setup and start scripts, plus the `smart_ranker_params` flag, `.env` key writing and recovery (`a79eca3`).
  - **8:** replay engine: `replay.py` and `replay_io.py`, about 105k rows/s (`7f0723e`).
  - **9:** results, decision, validation, A/A study and sign-flip SRM (`59d7728`).
  - **10:** complete, ship, and the before/after eval proof (`2aab8d8`).
- **Tests:** 229 pass at `2aab8d8`.
- **Stopped mid-Task 11 (Streamlit explorer)** at Yajat's request. The partial, unreviewed `app/`, `tests/test_app_loaders.py` and `tests/test_app_pages.py` exist only on the original machine and were **not committed**. Restart Task 11 from `docs/handoff/build-log/task-11-brief.md`.
- **Remaining:**
  1. Task 11.
  2. Task 12 (README, LIMITATIONS, CITATION, Makefile `all-dry`).
  3. The final whole-branch review, plus a fix wave for the deferred minors in `docs/handoff/build-log/progress-ledger.md`. Several are marked "FIX BEFORE LIVE":
     - the dry-run ranker should use the rounded canonical parameters;
     - the stale-environment-document final parameters check;
     - the script 40 rerun hang;
     - the `_adopt` fallback warning;
     - verify the CLI `list` syntax.
  4. Task 13 (live run, with Yajat).
- **Task 13 order note:** the `prereg` tag must exist before **any** random-log replay, including the aa and validation dry runs (amendment A2).
- **Yajat's rule:** check plan usage between steps, and stop plus write a full report when weekly usage reaches 70%.

---

## Status update 2 (2026-11-28 evening; supersedes the earlier updates)

**Code is complete and reviewed:** Tasks 1–12 plus the consolidated final fix wave (rounds 1–2), up to `9e63bed`, with **289 tests**. `make all-dry` passes. The final re-review verdict is **"Ready for live run"**.

**Reviews behind the fix wave:**
- `docs/reviews/project-review-2.md`: the second whole-system review (it served as the final branch review, ruling R17);
- `docs/reviews/improvements-research.md`: verified Flagsmith facts, the demo playbook and a competitor snapshot.

**Key changes in the fix wave:**
- **Ship and analysis:** script 40 polls for final results instead of refreshing, and the A/A output serialises correctly.
- **Decision safety:** the decision is written only after Flagsmith's counts reconcile with ours (click tolerance max(0.5%, 1 click)), and an existing decision can't be overwritten without `--force`.
- **Flagsmith calls:** the flag-value write uses the `__future__` route, the code expects the real CLI v2 `--json` shapes, and `_adopt` no longer duplicates projects.
- **Pre-registration:** PREREG content is read from the `prereg` tag, a `code_sha256` fingerprint is stored at tag time, the main experiment needs the tag, and setup and replay refuse a params-SHA mismatch.
- **Housekeeping:** dry runs use the rounded canonical params; `.gitignore` covers `.env.tmp`.
- **Docs:** wording made accurate (sign-flip SRM, "on average 1 in K", "the tag's commit time precedes the start").

**New docs:**
- `docs/demo/DEMO-SOURCE.md`: the demo-video source (story, features, shot list);
- `docs/RUNBOOK.md`: the exact live-run order, including the sandbox rehearsal and the quota check;
- `README.md`, `LIMITATIONS.md`, `CITATION.md`.

**Flagsmith:** org `BitX` and the Organisation API key are in `.env` (verified with HTTP 200). No project has been created yet. The CLI is not installed yet.

**Next: Task 13, the live run with Yajat.** Follow `docs/RUNBOOK.md` exactly:
1. Install the CLI.
2. Run `10` setup and wait.
3. Sandbox rehearsal and the quota check.
4. Data: `00`/`01` (download needs Yajat's OK), then `02`, `03`, `04`.
5. Yajat reviews PREREG, then `git tag prereg` and push.
6. Runs: aa, validation, main.
7. `30`, `31`, `41` before, `40`, `41` after.
8. Commit the results and screenshots, fill the README and demo-doc numbers.
9. Scrub personal details, make the repo public, record the video, submit.

**Yajat's stop rules:** stop and report when the 5-hour window reaches 75% or the weekly limit reaches 70%.

---

## Status update 3 (2026-11-29; supersedes earlier status sections)

- **Public repo:** https://github.com/YajatGupta07/replay-lab-flagsmith (branch `main`, clean history, no co-author lines). The old private repo `YajatGupta07/replay-lab` is kept as the `private` remote and holds the full build history. Local `origin` is the public repo.
- **Code:** all pre-tag fixes are done:
  - I2: script 11 verifies the ranker params through the SDK before starting `main`.
  - I3: analysis and Complete refuse to run on an incomplete replay.
  - I1: `41_eval_proof.py --phase sandbox` checks Edge `eval` against the local assignment.
  - `row_id` is added to the mirror.
  - The exploratory items in PREREG are declared.

  **300 tests pass**, and `make all-dry` is OK. Commits: `12cf954`..`449bd46`.
- **Flagsmith (live, in org BitX):**
  - project 57022;
  - environments `experiment`, `validation`, `sandbox`, with all keys in `.env`;
  - warehouses 13947/13948/13949, all `pending_connection`;
  - experiments: sandbox 1823, aa 1822, validation 1821 (created, not started);
  - flags keyed correctly.

  `main` is refused until the `prereg` tag exists, as designed. The live CLI needed `--project` on `environment key create`; that is fixed in `5b0ee4f`.
- **Next steps** (`docs/RUNBOOK.md`):
  1. Sandbox rehearsal: run `11 sandbox`, then `20 --experiment sandbox`, then `30 sandbox`, then reconcile, then `41 --phase sandbox`. Check the Flagsmith Usage page for the quota.
  2. Data download (~413 MB zip from research.zozo.com). **Needs Yajat's explicit OK.**
  3. Run `01`, then `02`, then `03`, then `04`.
  4. Yajat reviews PREREG, then creates and pushes the `prereg` tag.
  5. Rerun `10` so `main` gets created.
  6. aa, validation, main, then results, eval-before, Complete, eval-after.
  7. Results and screenshots, then the video, then submit.
- **Open minors:** RUNBOOK note about the Edge wait after Complete; a few test gaps (M8).
- **Stop rules:** stop and report when the 5-hour window reaches 75% or the weekly limit reaches 70%.
