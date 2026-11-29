# Replay Lab: demo-video source document

**Purpose:** the single source for scripting, storyboarding and recording the demo video, and for the README's top section. It covers what the project is, why it matters, every feature, how Flagsmith is used, the science explained simply, a ready-to-record shot list with draft narration, and the visuals to prepare.

**Judging weight:** the video is about **25% of the score** ("Demo video: does it clearly show the problem, what you built and how Flagsmith fits in?"). It also shapes how judges perceive the other three criteria: Use of Flagsmith, Impact and Creativity.

> **Status note (2026-11-28):** all code is built (Tasks 1–12, 307 tests). The live run on real data and Flagsmith hasn't happened yet, so every result number below is a **placeholder `⟨…⟩`**, to be filled after the run. Never put a number in the video that the run didn't produce.

---

## 1. The project in one breath

**Name:** Replay Lab
**Track:** Toggle Wars, Track 01 "Test Something Real" (WeMakeDevs × Flagsmith)

**One-liner:**
> *"Most teams fake their users. I ran a real Flagsmith experiment on real shoppers' recorded clicks, and checked whether the method predicts what actually happened when an algorithm went live. ⟨Say \"it predicted\" only if the validation passed; otherwise say what it showed.⟩"*

**Thirty-second version:**
- A/B tests need users. Hackathon teams don't have any, so almost everyone scripts fake visitors. But **the script decides the result**: if you code "version B converts at 40%", Flagsmith will happily tell you B wins.
- Replay Lab uses **2.7 million real shopping impressions** that a fashion app (ZOZOTOWN) recorded while showing recommendations **completely at random**. Because the recommendations were random, we can **replay** each real shopper through Flagsmith:
  1. Flagsmith picks the version.
  2. That version's recommender picks an item.
  3. If it's the item the person really saw, their **real click** counts.
- That gives an unbiased A/B test on real human behaviour.
- Then comes the proof. The same dataset contains a week where the shop ran a smart algorithm **live**. We replay a copy of it through the same pipeline and check that our prediction matches what really happened.

---

## 2. The problem (the hook)

- **Track 01 says:** run a real A/B test. **Reality:** no users in four days, and no promotion.
- **What ~95% of entries do:** a script generates "visitors" with built-in conversion probabilities. **The experiment discovers nothing,** because its answer was typed in by the author.
- **Our framing:** *"An A/B test is only as honest as its users. Where do you get real users without having any?"*

**Visual idea:** a split screen.
- Left: `p_click = 0.30 if variant == "B" else 0.20` in an editor, labelled "the answer, hard-coded".
- Right: a Flagsmith results page saying "B wins". Caption: *"This proves nothing."*

---

## 3. The idea (the "aha")

### 3.1 The dataset
- **Open Bandit Dataset** (ZOZO, Japan's largest fashion e-commerce site; NeurIPS 2021). CC BY 4.0.
- For **7 days (24–30 Nov 2019)**, ZOZOTOWN's "Recommended for you" widget showed items **uniformly at random**, three slots per screen, and logged every click.
  - About **2.69M random-policy rows** across three shop sections: ALL (80 items), Men (34), Women (46).
- In the **same week, at the same time**, it also ran **Bernoulli Thompson Sampling (BTS)**, a learning algorithm, **live** on other shoppers.
  - Live CTR: random 0.35/0.51/0.48%; BTS 0.50/0.67/0.64%, i.e. **1.31–1.43× better**.

### 3.2 The replay trick (Li et al., 2011)
1. Take a recorded shopper (one row: a context, the item really shown, click or no click).
2. **Flagsmith assigns** the shopper to *control* or *smart*.
3. That version's recommender picks an item for that slot.
4. **If it equals the item really shown**, accept the row: send Flagsmith an **exposure**, and a **`rec_click` conversion** if the real person clicked.
5. Otherwise skip the row, because we don't know how that person would have reacted.

Because the logged items were uniformly random, **every version keeps on average 1 in K rows**, and the kept rows behave as if that version had run live. **This is an unbiased estimate from real human clicks under the paper's assumptions** (Li et al. 2011, Thm 1).

**Analogy for the narration:**
> "It's like a casino that dealt random cards for a week and recorded every reaction. If my strategy would've dealt the same card the casino did, I know exactly how that player reacted. Thousands of those matches tell me how my strategy would have done."

---

## 4. The experiment (what's being tested)

| Element | Value |
|---|---|
| **Business question** | A fashion shop recommends blindly (at random). Should it switch to a simple learned ranker, and by how much would clicks improve? |
| **Flag** | `rec_strategy`, a multivariate flag. Control `"control"` = **random** recommendations; variant `smart` = **smart ranker** |
| **Hypothesis** | The smart ranker raises click-through rate over random recommendations |
| **Metric** | `rec_click`, *occurrence* (one accepted impression per identity, so it equals CTR) |
| **Traffic** | The full week of the random log, all 3 shop sections, about **24.6k replayed shoppers per arm** |
| **Smart ranker** | Trained on the **BTS log only** (a separate, concurrent traffic split: like a live system with a holdout). Item score = empirical-Bayes-shrunk CTR with position adjustment, plus an affinity boost (items the user clicked before) |
| **Decision rule** (pre-registered) | Ship `smart` **only if both**: Flagsmith's 95% interval for lift is above 0, **and** our time-block bootstrap interval also excludes 0 |
| **Detectable effect** | `⟨MDE from power.json⟩`, computed before any test data was read |

---

## 5. How Flagsmith is used (show every one of these on screen)

This is the "**Use of Flagsmith**" criterion. The organisers say: *"Delete Flagsmith, and if it behaves identically you have not scored."* In Replay Lab, Flagsmith does all of the following:

1. **Assignment.** Flagsmith's experiment splits every replayed shopper about 50/50. We read the variant with the Python SDK's **local evaluation**, which honours the experiment's rollout segment.
2. **Exposures.** `track_exposure_event` for every accepted shopper, **sent before the conversion**.
3. **Conversions.** `track_event("rec_click")` for every real click.
4. **Inference.** **Flagsmith's own engine** computes lift, the 95% interval and chance to win. Our code recomputes Flagsmith's formula and reports whether it matches to 1e-6 (`formula_matches_flagsmith`, known only after the live read); say "matches" only if it does.
5. **Remote config: the ranker lives in Flagsmith.** The smart ranker's parameters are stored in a **`smart_ranker_params` remote-config flag**. The replay reads them **from Flagsmith** and checks their SHA-256 against the pre-registration at the start and the end.
   - **The line:** *"The experiment flag decides **who** gets the ranker; the remote-config flag decides **what** the ranker is."*
6. **Environments.** `experiment`, `validation` and `sandbox`, kept separate so real and test data never mix.
7. **Managed warehouse.** Flagsmith's free managed warehouse stores every event.
8. **Shipping the winner.** The experiment is **completed via the REST API with a rollout decision**, which removes the split.
9. **Proof with the Flagsmith CLI.** `flagsmith eval rec_strategy --identity …` on the same 25 shoppers per arm, **before** completion (each matches the version it got) and **after** (all now get the winner).
10. **Setup as code.** CLI plus REST scripts create the project, environments, keyed variants, metrics and experiments, so it's reproducible and idempotent.

**Visual:** a dashboard tour showing the `rec_strategy` flag with its `smart` variant, the `smart_ranker_params` JSON value, the experiment page with results, and the warehouse status.

---

## 6. Trust features (what makes this credible, and different)

| Feature | What it does | Why judges care | Where |
|---|---|---|---|
| **Pre-registration with a git tag** | Hypothesis, metric, windows, decision rule and the ranker's SHA are frozen in `PREREG.md` and tagged `prereg` *before* any test data is read | Results can't be cherry-picked | `PREREG.template.md`, script 04 |
| **Code-enforced guard** | Code physically refuses to read any random-log click before the `prereg` tag exists | "Pre-registered" is enforced, not just promised | `replay_lab/guards.py`, `data.load_window` |
| **Tag-before-start check** | The main replay refuses unless the tag's commit time is earlier than Flagsmith's experiment start; `decision.json` stores both times, the remote tag sha and a code-change flag | Shows the tag's commit time precedes the experiment start | `replay_lab/replay.py`, `analysis.prereg_evidence` |
| **Hash-locked ranker** | The ranker parameters' SHA-256 lives in PREREG, the Flagsmith flag and the artifact, and all three must match | Nobody can swap the model mid-test | `artifacts.py`, `replay.py` |
| **PREREG text in Flagsmith** | The experiment's hypothesis field holds PREREG §1 plus the commit SHA | The pre-registration is visible inside Flagsmith | `flagsmith_setup.py` |
| **Validation against reality** | The replayed BTS copy must land within ±10% of BTS's *real live* result, and must be distinguishable from random | Tests whether the method predicts reality (⟨passed / failed⟩ after the run) | `analysis.validation_report` |
| **A/A study** | 1,000 block-level permutations show the decision rule's real false-positive rate | Shows the stats were tested for false alarms | `analysis.aa_study` |
| **Sample-ratio check** | Sign-flip test on per-block imbalance catches a broken 50/50 split | Catches pipeline bugs | `analysis` |
| **Time-block bootstrap** | Accounts for cached slates (rows correlated within 10 minutes) | Honest error bars | `stats.py` |
| **Reconciliation** | Flagsmith's counts must match our local event mirror (identities within 0.5%, clicks within max(0.5%, 1)) before the rule is applied | Checks Flagsmith's counts match our local record | `analysis.reconcile` |
| **Crash-safe replay** | Progress is saved only after Flagsmith accepts the events; it aborts if Flagsmith silently stops accepting them | Exactly-once in our local accounting (Flagsmith may receive rare duplicates, which its dedup and the occurrence metric absorb) | `replay.py`, `replay_io.py` |
| **Honesty disclosure** | "Users are recorded impressions replayed from the Open Bandit Dataset (Nov 2019); not live traffic." | No over-claiming | App home page, README |

---

## 7. The hero moment (the 20 seconds that win the video)

**Setup:** BTS really ran live that week. Its true CTR is known: `⟨BTS live CTR⟩`.

**Claim:** if replay works, replaying a copy of BTS through Flagsmith should **predict** that number.

**On screen:** the **Validation chart** (`results/validation_chart.png`, app page 4) with four bars and their intervals:
1. Random, live: `⟨random CTR⟩`
2. BTS, live (truth): `⟨BTS live CTR⟩`
3. BTS predicted by the Flagsmith replay: `⟨Flagsmith replay CTR⟩` (Wilson interval)
4. BTS predicted by full-data IPW: `⟨IPW CTR⟩`, with a ±10% band around the truth

**Narration:**
> "My pipeline predicted ⟨IPW⟩. The real algorithm, running live on real users, got ⟨live⟩. That's ⟨x⟩% off, within the ±10% the original researchers achieved, and clearly different from random. ⟨If V1–V3 passed: so the method's prediction for my ranker is credible. If not: say what failed and what that limits.⟩"

**If V2 misses:**
> "My prediction was ⟨y⟩% off. Here's why: the live algorithm kept learning during the week. That limitation is documented."

Honesty is part of the Track 01 checklist ("results you can explain").

---

## 8. Feature inventory (everything built), for B-roll and the README

**Data and science**
- Downloads the official dataset with resume and SHA-256 recording, then converts the 6 CSVs to Parquet using DuckDB with strict typing.
- First-day checks D1–D8: row counts, uniform propensities, time coverage, affinity sparsity and leakage trend, CTR sanity, BTS hourly coverage. None of them read test clicks.
- Smart ranker: within-item position multipliers, Beta empirical-Bayes shrinkage, and an affinity boost shrunk with pseudo-count 2000.
- BTS replica: hourly item distributions that keep BTS's drift.
- Out-of-sample lift estimate (self-normalised IPW) and a power analysis using Flagsmith's own formula.

**Flagsmith integration**
- REST client: metrics, experiments, start, results, refresh, complete, warehouses, features, feature values. It retries on 429/5xx and never leaks keys.
- Idempotent setup: CLI plus REST, reusing existing projects and environments, saving ids after each step, writing keys straight into `.env` (mode 600, never printed).
- Start script with a live probe: 200 identities must show `in_experiment` and a balanced split.

**Replay engine** (~105k rows/second; the full 2.7M-row run takes about 30 s)
- Streams rows in time order across 3 shop sections.
- Prefilter: only asks Flagsmith about rows some recommender could match. Proven equivalent by test.
- Click-free acceptance check before any event is sent.
- Sends the exposure, then the conversion. Mirror and checkpoint advance only after a successful flush.
- Aborts on SDK event refusal or gross acceptance drift; resumes safely after a crash.
- Dry-run mode with no Flagsmith calls.

**Analysis and decision**
- Pulls Flagsmith results (handling the 5-minute refresh limit), reconciles them, applies the pre-registered rule mechanically, and writes `decision.json` with a plain-language reason.
- Validation V1–V3 and the chart; A/A study (1,000 permutations in ~0.3 s); sign-flip SRM; Beta-Binomial cross-check.

**Shipping**
- Before/after eval proof scripts and Complete with a rollout decision. Completing is refused until the "before" proof has passed.

**Explorer app (Streamlit)**
- **Home:** explanation, diagram, honesty box.
- **Shopper:** pick any recorded shopper and see their Flagsmith variant, each recommender's 3 items, the item really shown, whether they clicked, and whether the row was accepted (and why).
- **Replay:** live counters, and the acceptance rate ≈ 1/K.
- **Results:** Flagsmith numbers, cross-checks, A/A, SRM, and the decision with its reason.
- **Validation:** the hero chart.

**Engineering quality**
- 307 automated tests, test-first, with every task independently reviewed.
- Spec, design, amendment and research notes, all committed.

---

## 9. Shot list and draft narration (target 2:45)

| # | Time | Screen | Narration (draft) |
|---|---|---|---|
| 1 | 0:00–0:12 | Title card: **Replay Lab**, "a real A/B test on real shoppers, with no users" | *"This is Replay Lab: a Flagsmith A/B test on real shoppers, built in a hackathon with zero users."* |
| 2 | 0:12–0:30 | Code showing a hard-coded conversion rate, then a fake "B wins" | *"Most hackathon A/B tests script fake visitors. But then the script decides who wins, and the test proves nothing."* |
| 3 | 0:30–0:55 | Animated diagram: random log, then Flagsmith assigns, then a recommender picks, then match or skip | *"ZOZOTOWN, Japan's biggest fashion app, showed random recommendations for a week and recorded 2.7 million real reactions. Flagsmith assigns each recorded shopper a version. If that version would have shown the same item, I know their real click."* |
| 4 | 0:55–1:20 | Flagsmith dashboard: `rec_strategy` flag, `smart_ranker_params` JSON, experiment page | *"Flagsmith runs the whole experiment: it splits traffic, the ranker's parameters live in a remote-config flag, and every exposure and click goes into Flagsmith's warehouse."* |
| 5 | 1:20–1:35 | Terminal: `git tag prereg`, then `20_replay.py --experiment main` running fast with counters | *"I froze my hypothesis and decision rule in a git tag first. The code refuses to look at results before that tag exists. Then 2.7 million rows replay in about thirty seconds."* |
| 6 | 1:35–1:55 | **Hero:** Validation chart, predicted vs live BTS | *"Does replay actually work? The shop also ran a smart algorithm live that week. My pipeline predicted ⟨IPW⟩; reality was ⟨live⟩. Within ⟨x⟩%."* |
| 7 | 1:55–2:15 | Flagsmith results page, then the app's Results page with the decision panel | *"The result: the smart ranker is ⟨lift⟩ better, with a 95% interval of ⟨ci⟩. Both pre-registered checks agree, so it ships."* (or the honest "not shown" version) |
| 8 | 2:15–2:32 | Terminal: `41_eval_proof --phase before`, `40_complete_and_ship`, `41 --phase after` with 25/25 | *"Shipping is one API call. Before it, each shopper gets their assigned version; after it, every one gets the winner. Verified with the Flagsmith CLI."* |
| 9 | 2:32–2:42 | Honesty card: offline replay, impressions not people, Nov 2019, one shop | *"Honest limits: this is recorded traffic, not live, from one shop in 2019, and they're in the README."* |
| 10 | 2:42–2:45 | Repo URL and "Built with Flagsmith" | *"Replay Lab. Real users, no users required."* |

**Alternative openings** (pick one):
- *"What if you could A/B test on two million real people without having a single user?"*
- *"Every Track 01 entry has the same problem. Here's how I solved it with a 2019 dataset and a 2011 paper."*

---

## 10. Visual assets to prepare

| Asset | How | Status |
|---|---|---|
| Replay diagram (animated, 4 steps) | Excalidraw or Keynote with build animations; also a static PNG for the README | To make |
| "Fake traffic" code snippet | 3 lines in an editor with a red highlight | To make |
| Flagsmith dashboard captures | Screen recording after the live run: flag, variants, remote-config JSON, experiment results, warehouse | After live run |
| Replay terminal recording | Real run of `scripts/20_replay.py --experiment main`, sped up 4× | After live run |
| Validation chart | `results/validation_chart.png` and app page 4 | After live run |
| Decision panel | App page 3 and `decision.json` | After live run |
| Eval proof terminal | `41 --phase before`, `40`, `41 --phase after` | After live run |
| PREREG plus tag | `PREREG.md` §1 on screen and `git log --tags` | After PREREG |
| Shopper explorer clip | App page 1: click through 2–3 shoppers, one accepted and one rejected | After live run |
| Title and end cards | Simple and dark, Flagsmith purple accent | To make |
| Background music | Royalty-free, low volume | Optional |

---

## 11. Judging scorecard, mapped to video moments

| Criterion | Proof in the video |
|---|---|
| **Use of Flagsmith** | Shots 4, 5, 7 and 8: assignment, events, warehouse, inference, remote config, Complete, CLI eval |
| **Impact** | Line: *"Any team with randomised logs can pre-test a change on recorded users before risking live ones."* Show that the replay engine is reusable |
| **Creativity** | Shot 3: nobody else uses real recorded behaviour, and the casino analogy |
| **Demo video** | Clear problem → solution → proof → honesty in under 3 minutes |
| **Track 01: hypothesis** | Shot 5 (PREREG) and shot 7 |
| **Track 01: versions behind a flag** | Shot 4 |
| **Track 01: metric from real events** | Shots 3 and 6: real recorded clicks |
| **Track 01: results you can explain** | Shots 6 and 7, with the decision reason |

---

## 12. Lines to use, and lines to avoid

**Use:**
- "recorded real shoppers", "replayed", "unbiased under random logging", "pre-registered", "validated against a live run".

**Avoid:**
- "Live users" or "real-time users": they aren't live.
- "Proves the ranker will work today": it's Nov 2019 data from one shop.
- "Bayesian engine": Flagsmith's engine is a normal approximation, so say "Flagsmith's stats engine".
- Any number not produced by the actual run.

**Credits** (on screen or in the README): Open Bandit Dataset (Saito et al., 2021, CC BY 4.0) and Li, Chu, Langford & Wang (WSDM 2011).

---

## 13. Recording checklist
- [ ] Live run finished; numbers filled into this doc (search for `⟨`).
- [ ] App running with the real results; browser zoom at 125%; dark theme consistent.
- [ ] Terminal font ≥ 16 pt; no keys visible. `.env` is never opened on screen; check `git status` and the shell history.
- [ ] Flagsmith dashboard: hide the email and avatar if visible, and close unrelated tabs.
- [ ] Script read aloud and timed at ≤ 2:50.
- [ ] Captions or subtitles added (judges may watch muted).
- [ ] Exported at 1080p; uploaded (for example YouTube unlisted); link in the README.

---

## 14. Where everything lives

| Path | What |
|---|---|
| `docs/handoff/HANDOFF.md` | Full end-to-end project context and decisions |
| `docs/superpowers/specs/` | Design, build spec, **amendment 1** (binding) |
| `docs/research/` | Dataset, Flagsmith internals, replay statistics, hackathon research |
| `docs/reviews/` | Whole-project review, additions research |
| `replay_lab/`, `scripts/`, `app/`, `tests/` | The code (307 tests) |
| `PREREG.template.md` | Pre-registration template |
| `results/`, `artifacts/` | Filled by the live run (numbers for this doc) |
