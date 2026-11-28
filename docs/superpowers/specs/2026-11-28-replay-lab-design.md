# Replay Lab: design document

**Hackathon:** WeMakeDevs × Flagsmith "Toggle Wars", **Track 01: Test Something Real** ($2,000)
**Builder:** Yajat Gupta (team BitX, solo)
**Version:** v2, 2026-11-28. Replaces the v1 draft after an independent review and three research passes.
**Companion:** `2026-11-28-replay-lab-build-spec.md` (how to build it, step by step)
**Research sources:** `research_notes/Replay Lab build research/` (Flagsmith SDK/API/CLI, Open Bandit Dataset, replay methodology) and `reports/Flagsmith hackathon winning ideas.md`

---

## 1. Summary

Replay Lab runs a real **Flagsmith Experimentation** A/B test whose users are **recorded real shoppers**, not live visitors and not scripted bots.

The users come from the public **Open Bandit Dataset (OBD)**. For one week in Nov 2019, the fashion app ZOZOTOWN showed recommendations **uniformly at random** to real users and logged every click (2.69M random-policy rows across three shop sections). In the same week, as a concurrent randomised split, it also ran a smart algorithm, **Bernoulli Thompson Sampling (BTS)**, live, and logged that too.

Using the replay method of Li et al. (2011), we stream the random log through Flagsmith:
1. Flagsmith assigns each recorded shopper a variant.
2. The variant's recommender picks an item.
3. **Only when it matches the item that was really shown** do we send Flagsmith an exposure, plus a click event if the real person clicked.

The result is an unbiased estimate, from real human clicks, of how each variant would have performed live.

The project answers one pre-registered question with Flagsmith: **does a simple learned ranker beat random recommendations?** It then shows that the method can be trusted. Replaying a copy of BTS through the same pipeline should reproduce **BTS's actually observed live result** within the accuracy the OBD paper reports (about 5–10%).

**Pitch:** *"Most teams fake their users. I ran my Flagsmith experiment on real shoppers' recorded clicks, and showed the method reproduces what really happened when the algorithm went live."*

## 2. Why this project

### 2.1 The builder's goal
Yajat's goal is to **win Track 01 while learning**. He will not promote the project anywhere, so live traffic is not an option. He must understand and explain every line (a hackathon rule and his own requirement).

### 2.2 What the competition looks like (research, day 1)
- About 160 Flagsmith repos appeared within a day. Track 01 is the most crowded track.
- Entries cluster on the organisers' example ideas (3- vs 6-field signup forms, headlines, prompt-as-flag-value, payment nudges, AI personas).
- Nearly all use **scripted traffic**. The script's built-in probabilities decide the winner, so the experiment discovers nothing.
- Credibility basics (pre-registration, guardrails, real-vs-simulated disclosure) are already table stakes among the stronger entries.
- **No Flagsmith project using bandit or replay data** was found on GitHub.

### 2.3 What judges reward
- **General scorecard:** Use of Flagsmith, Impact, Creativity, Demo video. The organisers say the video is about a quarter of the score.
- **Track 01 checklist:** one experiment done well, a clear hypothesis, versions behind a flag, a metric from real events, results you can explain.
- **Organiser guidance:**
  - "Delete Flagsmith from your submission, and if it behaves identically you have not scored."
  - A small tool that solves one problem completely beats a big one done halfway.
  - Their own reference result (84% chance to win, so keep running) shows they value honest uncertainty.
- **Past WeMakeDevs winners:** a narrow named pain, the sponsor doing load-bearing work, verification before acting, and one deterministic "proof" moment.

### 2.4 How Replay Lab answers that
| Judging line | How Replay Lab scores |
|---|---|
| Use of Flagsmith | Flagsmith assigns every variant (local evaluation of the experiment's rollout segment), receives every exposure and conversion, computes the result, and ships the winner. Remove it and nothing works. |
| Impact | It shows a technique any team can use to **pre-test a variant on recorded users before risking live ones**, packaged as a reusable replay engine for Flagsmith. |
| Creativity | Real recorded humans instead of fake traffic, and validation against a real live deployment. Unique in the field. |
| Demo video | One hero moment: "my replay predicted the live result" on one chart, then the winner shipped and proven with `flagsmith eval`. |
| Track 01 checklist | One experiment, one pre-registered hypothesis, two variants behind a flag, real click events, results explained with intervals and power. |

## 3. Goals, non-goals, anti-goals

### Goals
1. **One Flagsmith experiment done well:** pre-registered, adequately powered for its stated minimum detectable effect, read once at the planned size.
2. **Flagsmith is load-bearing** at every step: assignment, exposure, conversion, inference, rollout.
3. **Validation that the method works:** it reproduces BTS's observed live performance within the paper's benchmark accuracy.
4. **Reproducible and honest:** anyone can re-run every number from the repo. Replayed users are never presented as live users.
5. **Explainable by Yajat:** simple models, plain-language README, no black boxes.

### Non-goals
- A real shop people can buy from. The UI is an explorer and dashboard.
- State-of-the-art recommendation. A simple, transparent ranker is a feature here.
- Live traffic, or any promotion.
- Packaging for third parties beyond a clean, documented replay engine.

### Anti-goals (failure even if it "works")
- Blurring "replayed recorded users" with "live users" anywhere.
- **Leakage:** using replay-period outcomes to build or tune either variant.
- Changing the hypothesis, metric, data window or decision rule after outcomes are seen (the `prereg` tag guards this).
- Peeking and stopping early on Flagsmith's chance-to-win. Its engine is a fixed-sample z-test (§7.3).
- Flagsmith being decorative, or parallel numbers silently replacing Flagsmith's.
- Invented product names or images for anonymised items.

## 4. Key facts the design rests on (verified in research)

### 4.1 Open Bandit Dataset
- **Size per campaign** (paper Table 1):

  | Campaign | Random rows | Random CTR | BTS rows | BTS CTR | Items |
  |---|---|---|---|---|---|
  | ALL | 1,374,327 | 0.35% | ~12.2M | 0.50% | 80 |
  | Men | 452,949 | 0.51% | 4.08M | 0.67% | 34 |
  | Women | 864,585 | 0.48% | 7.77M | 0.64% | 46 |

  BTS/Random ratios: ALL 1.43×, Men 1.31×, Women 1.33×.
- **Layout and dates:** 3 positions per slate. 2019-11-24 to 2019-11-30 (UTC). Random and BTS ran **concurrently, randomised per impression**.
- **Row format:** one row per (impression, position). Columns: `timestamp`, `item_id`, `position`, `click`, `propensity_score`, `user_feature_0..3` (hashed), `user-item_affinity_0..K-1` (past click counts).
- **Random-log propensity** is exactly 1/K per position (1/80, 1/34, 1/46).
- **License:** CC BY 4.0 per the paper and the official HF card. A public, non-commercial hackathon project with attribution is fine; we cite the paper.
- **Download:** the full zip is about 413 MB, or the official Hugging Face mirror `zozonext/open-bandit` serves single CSVs.
- **Caveats:**
  - The "random" slates were cached for about 10–200 s, so rows are correlated in time and row-level intervals are too narrow by about 1.3–1.5×.
  - BTS propensities drifted heavily during the week.
  - One user-feature hash differs between the random and BTS files.
  - Only about 4.5% of rows have any non-zero affinity.

### 4.2 Replay method
- **Rule** (Li et al. 2011, Thm 1–2): under uniform logging, keep a row only if the target policy's action equals the logged action. The kept rows are distributed as if the policy had run live.
  - It is consistent for fixed policies, with error O(√(K/L)).
  - Every policy keeps exactly 1/K of rows, whatever it does, so sample-ratio checks stay meaningful.
- **Positions:** evaluating each (impression, position) row independently is valid under the **item-position click model**. The OBD authors assume this model too, and OBP's own `ReplayMethod` works this way. Replaying whole slates is infeasible (about 0.9 slates accepted in the ALL log).
- **Stochastic policies:** "sample an item, accept on match" is equivalent to accepting with probability π(a|x).
- **Note on `obp`:** its `ReplayMethod` silently returns 0 for stochastic policies. We do not depend on `obp` (§6.1).

### 4.3 Flagsmith Experimentation (read from source, 2026-11-28)
- **How a running experiment splits users:**
  - It creates a system segment `experiment-<id>-rollout`: a percentage split on the identity key at the rollout percentage.
  - That segment gets an override carrying the variant weights.
  - The environment document flags it `in_experiment` while running, so **local evaluation honours the split**. Python SDK ≥ 6.5.0 sends exposures under local evaluation; ≥ 6.6.0 adds flush-on-close and retries.
- **Events:**
  - Exposures and conversions are sent to `events.api.flagsmith.com`, and only for environments with a warehouse connection (otherwise 403).
  - On 401/403 the SDK stops sending events for the rest of the client's life.
  - A conversion counts only if it is timestamped at or after the identity's first exposure.
  - The SDK stamps events with the current time.
  - Batches are capped at 2 MiB.
  - Delivery is at least once, but Occurrence metrics are duplicate-safe.
- **Results:** `experiments/{id}/results/` returns per-variant `n`, `sum`, `sum_squares` (so **absolute CTR is available from Flagsmith**) plus `lift`, `ci_low`, `ci_high`, `chance_to_win`.
  - Inference stays `null` until each arm has ≥ 50 identities and ≥ 5 conversions.
  - Refresh is limited to once every 5 minutes.
- **The engine** (`api/experimentation/stats.py`): delta-method SE on relative lift, CI = lift ± 1.96·SE, chance_to_win = Φ(lift/SE). So "chance_to_win ≥ 95%" is a one-sided z-test at α = 0.05, valid **only at a fixed, pre-planned sample size**.
- **Known bugs:**
  - `srm_p_value` is null today (#9128), so we compute SRM ourselves.
  - The winner banner ignores the 95% rule (#9133), so we read `chance_to_win` ourselves.
  - The API allows editing variants mid-experiment (#8766), so we never touch variants while running.
  - #9120 is fixed since 2.295.2: Complete takes a `rollout_decision` and removes the override.
- **Limits:**
  - At most one created/running/paused experiment per (feature, environment).
  - Experiments, metrics and warehouses are per environment.
  - Free plan: Experimentation included, "up to 100k users in experiments", 50k API requests/month.
  - Local evaluation costs one environment-document fetch per refresh, not per identity.

## 5. Approaches considered

| Approach | Trade-off | Verdict |
|---|---|---|
| **RideSplit IITJ:** live campus app with real students | The strongest evidence possible, but it needs campus promotion | Dropped: no promotion |
| **Scripted simulated traffic** | Allowed and easy, but the script decides the winner and dozens of entries look the same | Rejected |
| **LLM personas / prompt-as-flag** | Easy demo; crowded, and not real behaviour | Rejected |
| **Replay Lab v1:** popular vs personalised on half the random log | Real behaviour, but ~15 clicks per arm, underpowered; validation couldn't discriminate | Superseded |
| **Replay Lab v2 (this design):** random vs smart ranker, time-split, three campaigns pooled, validation with IPW cross-check | Adequate power for a large, plausible effect; validation measured against a published benchmark; no leakage | **Chosen** |

## 6. The system

### 6.1 Components
1. **Data layer:** downloads the six OBD CSVs plus item context, validates schema and row counts, writes Parquet, and builds time windows.
2. **Policies:** `random` (uniform, seeded per row), `smart` (learned ranker, §7.2) and `bts_replica` (§8.1). Pure functions: (row context) → ordered list of 3 items.
3. **Replay engine:** streams rows in time order. For each row it computes each candidate policy's item at that position, asks Flagsmith (local evaluation) for the assigned variant, and accepts or rejects. On accept it sends `track_exposure_event` then, on click, `track_event("rec_click")`. It mirrors every accepted event to a local, anonymised CSV.
4. **Flagsmith setup:** scripted CLI and REST calls that create the project, environments, warehouses, flags with keyed variants, metrics and experiments, then start, refresh and complete them.
5. **Analysis:** reads Flagsmith's results JSON (the source of truth). Independent cross-checks: SRM chi-squared, time-block bootstrap CI, IPW estimates, A/A re-randomisation study, power report.
6. **Explorer app (Streamlit):** shopper view, replay view, results view, validation view.
7. **Docs:** README, `PREREG.md`, limitations and ethics, reproduction steps.

We do **not** depend on the unmaintained `obp` library (PyPI 0.5.7, inactive since 2022, imports torch). The ~50 lines we need (IPW, replay acceptance, BTS replica sampling) are written in the project, with tests.

### 6.2 Data windows (no leakage)

| Window | Dates (UTC) | Used for |
|---|---|---|
| **Train** | 2019-11-24 to 2019-11-26 (3 days) | Fitting `smart` (random + BTS logs, all campaigns); estimating the expected lift for the power analysis |
| **Replay** | 2019-11-27 to 2019-11-30 (4 days) | The main Flagsmith experiment only (random log, all three campaigns) |
| **Validation** | 2019-11-24 to 2019-11-30, ALL campaign | Validation experiment (random log, ALL) and ground truth (BTS log, ALL, same dates) |

- The main experiment never sees train-window outcomes, and `smart` never sees replay-window outcomes.
- Validation reuses random-log ALL rows that overlap the replay window. This is acceptable: it is a separate analysis with a separate identity namespace, and it answers a different question (method accuracy, not ranker quality).
- The exact cut-off is fixed in `PREREG.md` **before** any replay-window outcome is read. The Day-0 data checks look only at row counts and propensities in the replay window, never at clicks.

### 6.3 Flagsmith layout

| Environment | Flag | Variants (keys) | Experiment | Expected identities |
|---|---|---|---|---|
| `experiment` | `rec_strategy` | control = `"control"` → random; `smart` | Main (pre-registered) | ~28k |
| `validation` | `validation_policy` | control = `"control"` → random; `bts_replica` | Validation | ~17k |
| `validation` | `aa_check` | control = `"control"` → random; `random_b` → random | A/A sanity | ~7k |

- **Identifiers:** `{campaign}-{split}-{row_index}`, one per logged impression-position row, unique across experiments.
- **Budget:** about 52k identities in experiments, inside the free plan's 100k with margin.
- **Metric:** `rec_click`, aggregation `occurrence`, direction `up`, defined per environment.

## 7. Main experiment (pre-registered)

### 7.1 Question and hypothesis
- **Business framing:** a fashion shop's "Recommended for you" widget currently recommends blindly (uniformly at random). Should it switch to a simple learned ranker, and by how much would clicks improve?
- **H1:** the `smart` ranker raises click-through rate over `random` recommendations.
- **H0:** no difference.

### 7.2 Variants
- **`random` (control):** each position gets an item drawn uniformly from the campaign's items, with an RNG seeded by the row id (deterministic, reproducible).
- **`smart` (treatment):** one ranker per campaign, fitted on the train window only.
  - **Base score per item:** empirical-Bayes-shrunk CTR. Clicks and impressions pooled across positions (with a per-position multiplicative adjustment), from the train-window random and BTS logs.
    - BTS's choice of item ignores user features, so per-item click rates in the BTS log are not confounded by user features.
    - Prior: Beta(α, β) fitted to the item CTR distribution by method of moments.
  - **Personal boost:** if the row's `user-item_affinity_i > 0`, multiply item i's score by an affinity multiplier. The multiplier is estimated in the train window as CTR(affinity > 0) ÷ CTR(affinity = 0), shrunk toward 1.
    - Leakage check before use: the affinity rate must not trend upward across train-window days. If it does, drop the boost and say so.
  - **Output:** the top-3 items by final score, ordered. Position 1 gets the top item, 2 the second, 3 the third.
  - Deterministic, explainable, about 40 lines.

### 7.3 Metric, decision rule, power
- **Primary metric:** `rec_click`, Occurrence. Each identity has one accepted impression, so this equals CTR. Direction: up.
- **Sample:** every accepted row in the replay window across the three campaigns, 50/50 split, 100% rollout. Read **once**, after the replay window is exhausted (fixed-sample design; no early stopping).
- **Decision rule** (both conditions required, so the decision is conservative):
  1. Flagsmith `chance_to_win(smart) ≥ 0.95` and `ci_low > 0`.
  2. Our time-block bootstrap 95% CI for relative lift (10-minute blocks, which accounts for the cached random slates) also excludes 0.

  If both hold, ship `smart`. Otherwise keep `random` and report "not shown at this sample size", with the interval. **Every outcome is reported.**
- **Power (planning estimate, recomputed on Day 0 from real counts before the `prereg` tag):**
  - About 1.54M replay-window rows divided by K per campaign gives about 28k accepted rows, about 14k per arm. At a control CTR around 0.43%, that's about 60 control clicks.
  - Minimum detectable effect at 80% power, one-sided α = 0.05: about **+50% relative lift**.
  - Expected effect: BTS, an online learner, achieved +31–43% over random in the same week. A ranker fitted on 3 days of data, plus the affinity boost, is expected to reach roughly that or more.
  - Day 0 estimates the effect **out-of-sample inside the train window** (fit on Nov 24–25, IPW-evaluate on Nov 26) and records it in `PREREG.md` with the MDE. This tells judges in advance whether the test is likely to be decisive.
- **Guardrails / diagnostics** (reported, not part of the decision):
  - SRM chi-squared on arm sizes (flag at p < 0.001). We compute it because Flagsmith's is null (#9128).
  - Accepted fraction per arm ≈ 1/K.
  - Per-campaign breakdown, labelled exploratory.

### 7.4 Ship the winner
Complete the experiment through the REST API with `rollout_decision` (`variant` + the `smart` option id, or `control`). This removes the rollout override (fixed since 2.295.2).

Then prove it: `flagsmith eval rec_strategy --identity <id> --json` over 25 previously split identities should return the shipped value for all 25. This goes in the README and the video.

## 8. Validation: does replay reproduce reality?

### 8.1 Design
- **Ground truth:** BTS's observed CTR in the BTS log, ALL campaign, Nov 24–30, and its ratio to the random log's CTR over the same dates (paper: 0.50% / 0.35% ≈ 1.43×).
- **`bts_replica`:** a stochastic policy reproducing **what BTS actually showed, by hour**.
  - For each (hour, position), take the empirical distribution of `item_id` in the BTS log.
  - For a random-log row in that hour and position, sample one item from that distribution (seeded by row id).
  - Hourly bucketing keeps BTS's drift, which a week-long average would lose.
- **Two independent estimates of `bts_replica`'s value on the random log:**
  1. **Flagsmith replay** (validation experiment, `validation_policy`): Flagsmith's lift of `bts_replica` over `random`, and absolute CTRs from `sum/n`. About 8.5k accepted per arm. Wide interval (roughly ±21% relative), so it is visible but noisy.
  2. **Local IPW over every row:** V̂ = mean over rows of click × π_replica(item | hour, pos) ÷ (1/K). This uses all ~1.37M rows, roughly ±5% relative at 95% (time-block bootstrap). This is the precise check, consistent with the OBD paper's own estimator.

### 8.2 Pre-registered success criteria
- **V1:** BTS's live/random ratio (≈1.43) lies inside Flagsmith's 95% CI for `bts_replica` lift.
- **V2:** the local IPW estimate of BTS's CTR is within **±10%** of BTS's live CTR. This is the paper's benchmark: IPW relative error about 5% in-sample and 9% out-of-time for Random→BTS on ALL.
- **V3:** the IPW 95% interval excludes the random CTR, so the method can tell BTS from random. This closes the "trivially agrees" loophole the review found.

Whatever the outcome, it is reported. If V2 fails, the README says so and discusses BTS drift (a known open issue, zr-obp #208, shows about a 5–11% gap) rather than hiding it.

### 8.3 A/A sanity
- **In Flagsmith:** `aa_check`, random vs random, train window, ALL campaign, about 3.6k per arm. Expected: interval spans 0, chance_to_win far from 0.95.
- **Locally:** 500 re-randomisations of the replay assignment, scored with Flagsmith's exact formulas. Expected: chance_to_win roughly uniform, about 5% "wins" and 5% "losses". This shows the decision rule's real false-positive rate on this correlated data.

## 9. What the user sees

### Explorer app (Streamlit, 4 views)
1. **Shopper view:**
   - Pick a recorded impression.
   - Shows the campaign, time, hashed user features and affinity summary.
   - Shows the Flagsmith-assigned variant (live local evaluation), the 3 items each policy recommends, the item actually shown, whether it was clicked, and whether the row was accepted or rejected.
   - Items appear as `Item #23` with their anonymised features. No invented names or images.
2. **Replay view:** live counters while a replay runs (rows scanned, accepted, exposures and clicks sent per arm, events flushed) and an "accepted ≈ 1/K" gauge.
3. **Results view:**
   - Flagsmith's numbers pulled from the results endpoint: n, CTR, lift, CI, chance_to_win.
   - A link to the Flagsmith dashboard.
   - Our cross-checks: SRM, block-bootstrap CI, A/A summary.
   - The pre-registered decision, applied mechanically.
4. **Validation view:** the hero chart. Predicted (Flagsmith replay, IPW) vs actual live BTS CTR, with intervals and the random baseline.

### README
- What it is and why, with a one-diagram explanation of replay.
- An honesty box: "users are replayed recorded impressions".
- How Flagsmith is used at each step.
- Setup and reproduction (one command per stage).
- `PREREG.md` link, results, validation, limitations, ethics and licence/citation.

### Demo video (2–3 min)
1. **Problem** (15s): Track 01 needs users, and fake users decide their own result.
2. **Trick** (30s): random recommendation logs plus replay, in one animated diagram.
3. **Flagsmith in the loop** (45s): flag and variants, replay running, events arriving, results page.
4. **Hero** (20s): predicted vs live BTS.
5. **Decision** (20s): the pre-registered rule applied, ship via Complete, `eval` proof.
6. **Honesty** (10s): offline, impressions not people, position model, one week.

## 10. Risks and mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Main effect smaller than MDE | Inconclusive main result | Day-0 out-of-sample effect estimate recorded in `PREREG.md`. An honest null is still a strong Track 01 entry because the validation carries the story. Never re-run with tweaks. |
| Warehouse not ready / 403 on events | No data in Flagsmith | Enable warehouses first, send a test event, wait ~5 min, create a fresh SDK client. The engine aborts if the SDK disables events. |
| SDK buffer drops events | Undercounted conversions | `max_buffer_items` 1000–2000, periodic `flush_events()`, `close(timeout_seconds=30)`. Reconcile Flagsmith `n`/`sum` with the local mirror (must match within 0.5%). |
| Conversion recorded before exposure | Click not counted | Always send exposure first and conversion second, in sequence. |
| Identity quota (100k) | Experiments stop counting | Budget about 52k. Main first, then validation, then A/A. |
| BTS drift breaks the replica | V2 fails | Hourly replica. Report honestly with the zr-obp #208 context. |
| Affinity leakage | Inflated `smart` | Trend check in the train window; drop the boost if it trends; report with and without. |
| Correlated rows (cached slates, 3 rows per slate) | Intervals too narrow | Time-block bootstrap in the decision rule; A/A re-randomisation study. |
| Local evaluation too slow for ~3M rows | Long runs | Pre-filter: call Flagsmith only for rows where *some* candidate policy matches the logged item. Rows no policy matches are rejected under every variant (about 2/K of rows need evaluation). |
| Dataset terms questioned | Reputational | CC BY 4.0, attribution, citation, non-commercial project. |

## 11. Limitations (stated in README)
- Offline replay of impressions recorded in Nov 2019, not a live test. The population is ZOZOTOWN's users that week.
- The unit is an impression-position, not a person. One user can appear many times.
- The item-position click model is assumed; interactions between the three slots are ignored.
- Only 1 in K rows is kept, so the stated MDE is large (about +50%) and smaller effects can't be shown.
- Flagsmith's engine uses a normal approximation, so we read it once at a fixed size.
- `bts_replica` approximates BTS by hourly empirical frequencies.
- Results apply to this shop and week.

## 12. Decisions made in this design (for the builder to check)
1. **Headline comparison is `random` vs `smart`, not `popular` vs `personal`.** Reason: power. With 1/K acceptance, only effects around +50% are detectable, and popular vs personal is far smaller.
2. **Time split: train Nov 24–26, replay Nov 27–30.** Reason: a defensible "would have worked if deployed" claim with zero same-period information. It costs some power, which is accepted.
3. **Validation uses IPW over every row as the precise check, with Flagsmith replay as the visible check.** Reason: the 1-in-80 replay alone is too noisy to discriminate (review finding).
4. **No `obp` dependency.** Reason: unmaintained and heavy; we need about 50 lines of it.
5. **Decision rule needs both Flagsmith and the block-bootstrap CI.** Reason: Flagsmith's row-level CI is too narrow on this correlated data.
6. **Explorer UI in Streamlit** (Python end to end, one language to explain).

## 13. Left to the builder
- Exact empirical-Bayes prior fitting and position adjustment.
- Streamlit layout and styling; chart library.
- Video editing tools.
- Exact block length if 10 minutes proves unsuitable. It must be fixed before the `prereg` tag.
