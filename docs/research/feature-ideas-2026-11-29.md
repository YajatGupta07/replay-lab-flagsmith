# Replay Lab: new feature ideas (2026-11-29, deadline day)

Read-only research. Nothing in the repo was changed except this file; no Flagsmith call, no sign-up, no download.

Builds on `docs/research/improvement-backlog.md` (round 3, items 1 to 19) and `docs/reviews/additions-research.md` (A to X). Ideas already listed there are not repeated unless there is new evidence. Effort: **S** under 1.5 h, **M** 1.5 to 4 h, **L** over 4 h. Gains are judgement, not measurement.

**State checked today.** The sandbox rehearsal has run: Flagsmith reports 274 / 251 identities and 52 / 78 conversions, and `results/mirror_sandbox.csv` matches exactly (525 rows). The `flagsmith eval` parity proof passed 10/10. The CLI v2.0.0 bare-object fix in `replay_lab/ship.py` is uncommitted. There is no `PREREG.md` and no `prereg` tag yet, so `PREREG.template.md` §9 can still take text-only additions before `04_power_and_prereg.py` runs.

**Fingerprint rule for every item.** `code_sha256` covers `replay_lab/*.py` and `scripts/*.py`. All new code below goes in `tools/` or `app/`. Any new analysis on random-log clicks must call `replay_lab.guards.require_prereg()` first, so it keeps the project's own rule.

## 1. The five best

### 1. Full-data "shadow" estimate of the main lift (what would close the interval, without more data)

- **What.** `tools/full_data_lift.py` (about 60 lines). It scores both arms on **every** random-log row instead of half the matching rows:
  - control is the plain mean CTR of all 2.69M random rows;
  - smart is the IPW estimate `K_c * click * 1[smart.slate(row)[pos] == logged item]`, averaged per campaign and pooled.
  It reuses `policies.SmartRanker` and the existing 10-minute block bootstrap. It prints the lift, its 95% interval, and the interval width next to the Flagsmith replay's width.
- **Why judges care.** The organisers say that when an interval is wide, you should explain "what it would take to close it" ([how to win](https://github.com/WeMakeDevs/blogs/blob/main/posts/how-to-win-toggle-wars.md)). Backlog item 5 answers that with "N more weeks of logs". This answers a sharper question: how much precision a 50/50 replay gives up. Off-policy estimators that use all rows are the standard tool for this ([OBP paper](https://arxiv.org/abs/2008.07146); offline A/B testing with logged probabilities, [Gilotte et al. 2018](https://arxiv.org/abs/1801.07030)).
- **Expected size (rough, to check on real data).** Assume a random CTR near 0.4% and a +31% effect. The replay gives about 100 / 130 clicks per arm, so the relative standard error of the lift is about `sqrt(1/100 + 1/130) ≈ 0.13`. The full-data version gives about 10.8k control clicks and about 260 smart clicks, so the error is about `sqrt(1/10800 + 1/260) ≈ 0.063`. That is roughly **2x narrower, worth about 4x more data**. Block correlation will widen both.
- **Criteria.** Track 01 "results you can explain", Impact, Creativity.
- **Effort.** M (2 to 3 h, including one test on the synthetic fixture).
- **Constraints.** Local only, so no Flagsmith quota is used. No promotion is needed.
- **Prereg risk.** It reads random-log clicks, so it runs only after the tag. Before `04` runs, add one exploratory line to `PREREG.template.md` §9, something like "a full-data IPW estimate of the smart vs random lift, non-decisional". That stops it looking like a forking path. If it disagrees with Flagsmith, the pre-registered decision still stands. Say so in the README.
- **Framing.** Flagsmith's experiment is the decision. This shows the price of the honest 1-in-K replay and what an IPW-based pre-screen could add. Do not present it as a second decision.

### 2. "Flagsmith's own wiring checklist, passed" table, plus render-check evidence

- **What.** A README table, no code. Each row of the checklist proposed in [#9173](https://github.com/Flagsmith/flagsmith/issues/9173) gets the line in Replay Lab that satisfies it:
  - one stable identifier per unit;
  - the flag evaluated where the variation is shown;
  - conversions sent with the same identifier;
  - one client created at startup with events on;
  - flush or close on shutdown (`FlagsmithSink.close`);
  - a timeout and a default.

  Add a row for [#9143](https://github.com/Flagsmith/flagsmith/issues/9143). That issue reports that cached pages can show a variation other than the one logged, which mislabelled 45 to 47% of exposures, and that SRM cannot catch it. In Replay Lab, an exposure is sent only when the assigned policy's item equals the item the shopper really saw, so **rendered equals assigned by construction**. Add two screenshots taken before Complete: the "quarantined identities" count (expected to be 0; the [analysis docs](https://docs.flagsmith.com/experimentation/analyse-an-experiment) explain quarantine) and the warehouse "last received event" time (new in v2.290).
- **Why.** Wiring mistakes that quietly invalidate a result are the organisers' named failure mode ([how to win](https://github.com/WeMakeDevs/blogs/blob/main/posts/how-to-win-toggle-wars.md)). Two Track 01 competitors are built only on that theme: [experiment-doctor](https://github.com/iamAdarshh/experiment-doctor) and [cached-out](https://github.com/TheNandinee/cached-out). Showing that our pipeline passes the checklist, with the sandbox's exact 525/525 reconciliation as proof, is cheap evidence for "Use of Flagsmith".
- **New supporting fact.** The [null-hypothesis](https://github.com/aravindanand2019-sudo/null-hypothesis) README says that since Python SDK 6.6.0, events are no longer sent at exit unless you call `close()`. We lock 6.7.0 and flush explicitly, and the sandbox reconciled exactly. Worth one line in the table.
- **Criteria.** Use of Flagsmith, Track 01 "metric from real events".
- **Effort.** S (30 to 45 min).
- **Constraints.** Fits both. **Prereg risk:** none (README only).
- **Optional.** A short comment on #9143 saying that replay is a natural render check. Yajat posts it himself.

### 3. "How a team gets a replayable log, using Flagsmith": the exploration-slice playbook

- **What.** A README section of about 15 lines, optionally with a diagram. Replay only works on a log where a slice of traffic was randomised. A team can get that slice from Flagsmith itself:
  1. Add a small `explore` variation (1 to 5%) that serves uniformly random recommendations and logs the propensity.
  2. Run Replay Lab's loop against a sandbox environment for each candidate.
  3. Run the real experiment only for the candidates that survive.
  4. Ship with Complete.

  This turns "any team with a randomised log" (the README's current Impact line) into a concrete workflow built on Flagsmith features.
- **Why.** Industry teams use off-policy evaluation as a screen before an online test, and report that it correlates with A/B results when debiased properly ([Gruson et al. 2019, Spotify](https://pchandar.github.io/files/papers/Gruson2019.pdf); [Gilotte et al. 2018](https://arxiv.org/abs/1801.07030)). [AutoOffAB](https://arxiv.org/abs/2312.10624) argues for regenerating offline A/B tests from fresh logs. The organisers score Impact on whether a team "would actually use this" ([how to win](https://github.com/WeMakeDevs/blogs/blob/main/posts/how-to-win-toggle-wars.md)).
- **Criteria.** Impact, plus Use of Flagsmith (a variation that does real work).
- **Effort.** S (30 to 45 min). This is the docs half of backlog item 1, step 8 ("Use it on your own log"), extended with the Flagsmith-native step that the backlog lacks.
- **Constraints.** Fits both; it is documentation and creates nothing in Flagsmith. **Prereg risk:** none. Do **not** add an `explore` variation to the real experiments.

### 4. A local guardrail: recommendation concentration

- **What.** `tools/guardrail_concentration.py` (about 30 lines) reads the committed `results/mirror_main.csv`. Per arm it reports distinct items shown, the share of the top 5 items, and a Gini coefficient. Expected direction: smart is more concentrated than random, but should not collapse onto a handful of bestsellers. State the threshold ("top-5 share below X%") before the tag. Optionally, run it on smart's slates over all random rows (that needs no clicks).
- **Why.** The organisers say to track one metric you do not expect to move, as a guardrail ([how to win](https://github.com/WeMakeDevs/blogs/blob/main/posts/how-to-win-toggle-wars.md)). The backlog rejected a Flagsmith-side second metric (item 17), and there is **new evidence for that**: [#9153](https://github.com/Flagsmith/flagsmith/issues/9153) shows the experiment page renders only `metrics[0]`, so a second metric would not even appear in the UI. Popularity concentration is the guardrail recommender teams actually watch, and the Statsig guidance puts the guardrail threshold at the largest harm you would accept missing ([Statsig on guardrails](https://statsig.com/blog/what-are-guardrail-metrics-in-ab-tests)). It is different from the backlog's covariate-balance table, which checks the randomisation, not the policy.
- **Criteria.** Track 01 (explainable result), Impact.
- **Effort.** S (about 1 h with a test).
- **Constraints.** Local only, with no quota and no clicks needed. **Prereg risk:** low. Declare it in `PREREG.template.md` §9 as an exploratory guardrail, with its threshold, before `04` runs.

### 5. "What the interval rules out" readout for either ending

- **What.** One sentence in the app's Results page (`app/pages/3_Results.py`) and in the README, generated from `decision.json`. For example: "The data rule out lifts above ⟨ci_high⟩ and below ⟨ci_low⟩; the pre-registered MDE was ⟨MDE⟩". If the result is "not shown", add the MDE-versus-weeks-of-log table from `stats.required_n_per_arm`.
- **Why.** "Inconclusive" means the interval excludes some effects that matter, and the MDE is the anchor for judging which ([GrowthBook](https://www.growthbook.io/insights/what-to-do-when-an-a-b-test-doesnt-win)). An observed effect below the MDE does not mean the test failed ([Analytics-Toolkit](https://blog.analytics-toolkit.com/?p=1804)). The organisers' own example reads a "+14.9%" result with an interval crossing zero as not a win ([how to win](https://github.com/WeMakeDevs/blogs/blob/main/posts/how-to-win-toggle-wars.md)). Power analysis says a "not shown" result is plausible, so this makes the video's second ending sound expert rather than apologetic.
- **Criteria.** Track 01 "results you can explain", Demo video.
- **Effort.** S (30 to 45 min).
- **Constraints.** Fits both. **Prereg risk:** none (`app/` and README only, presentation of pre-registered numbers).

## 2. Smaller ideas

| # | Idea | Source | Criterion | Effort | Prereg risk | Verdict |
|---|---|---|---|---|---|---|
| 6 | One LIMITATIONS line: replay is biased for policies that keep **learning** (a replayed learner sees about T/K events, so it learns more slowly). Replay Lab freezes `smart`, and `bts_replica` uses fixed hourly frequencies, so the bias does not apply, and the line explains why the ranker is frozen. | [Nicol, Mary, Preux, ICML 2014](https://arxiv.org/abs/1405.3536); Dudík et al. 2012 is already cited in `docs/research/replay_methodology.md` | Credibility (Track 01) | XS (10 min) | None | **DO** |
| 7 | Add Flagsmith's new "warehouse last received event" time and the quarantined-identities count to the evidence screenshot list in `DEMO-SOURCE.md` §13 | [release v2.290](https://releasebot.io/updates/flagsmith), [analysis docs](https://docs.flagsmith.com/experimentation/analyse-an-experiment) | Use of Flagsmith | XS | None | **DO** (part of item 2) |
| 8 | A short dev.to or WeMakeDevs-community write-up after submission | Judging does not score it | Impact (indirect) | M | None | Optional, after submitting; outward-facing, so Yajat's call |
| 9 | Per-day (2019 calendar day) lift chart | Statsig on segment consistency ([HTE](https://docs.statsig.com/experiments-plus/hte)) | Track 01 | S | Low | **NO.** About 100 clicks per arm in total means about 15 per arm per day, which is pure noise. Per-campaign is already reported. (I could not confirm ZOZOTOWN's 2019 Black Friday dates; the 2024 sale ran 27 Nov to 1 Dec, [ECのミカタ](https://ecnomikata.com/ecnews/45316/).) |
| 10 | SNIPW or DR next to IPW in validation V2 | [OBP paper](https://arxiv.org/abs/2008.07146): SNIPW is about the same as IPW for ALL | Creativity | M | **Yes** (`analysis.py`) | **NO.** Small gain, and it touches reviewed engine code |
| 11 | OpenFeature provider or Flagsmith flag dependencies (v2.293) | Release notes | Use of Flagsmith | S to M | None if in `app/` | **NO.** No real work for this experiment |
| 12 | A CI gate that runs offline IPW on a PR that changes ranker params | AutoOffAB | Impact | L | None | **NO** today. One sentence under item 3 is enough |

## 3. Possible problems with the current design

1. **Final results after Complete may never arrive on Cloud. Verify on sandbox before `main`.** [#9129](https://github.com/Flagsmith/flagsmith/issues/9129) reported that Complete did not compute final results, so `is_final` stayed false until someone refreshed. It is closed, and the fix is in Flagsmith `main` (our research notes say Complete now queues the computation). Flagsmith Cloud's running version is unknown, though. `analysis.wait_for_final` only polls GET, and `40_complete_and_ship.py` exits with "rerun later" after 30 minutes.
   - If Cloud predates the fix, this loops forever. The decision is already locked by then, so only the `_final.json` evidence is at risk.
   - **Action:** complete the sandbox experiment now (a RUNBOOK checklist item) and confirm `is_final` turns true without a refresh.
   - **Fallback:** if it does not, press "Refresh results" once in the UI after the 5-minute limit, then rerun 40. That needs no code change.
2. **The rollout after Complete must remove the split.** [#9120](https://github.com/Flagsmith/flagsmith/issues/9120): on 2.291, completing left the rollout override, so identities kept their old variation. It is fixed by `rollout_decision` in 2.295 ([#9018](https://github.com/Flagsmith/flagsmith/issues/9018), [#9021](https://github.com/Flagsmith/flagsmith/issues/9021)), which our code uses. The `41 --phase after` proof is exactly the check for this, so keep it in the video.
3. **The uncommitted `ship.py` change must land before `04`.** It is in `replay_lab/`, so if it is committed after `04` writes `code_sha256`, the run is flagged `code_changed_since_prereg`. Run `uv run pytest`, commit it, and only then run `04`.
4. **Any `PREREG.template.md` text change for items 1 and 4 must also come before `04`.** `tests/test_scripts.py` reads the template, so rerun that test afterwards.
5. **No design flaw found in the replay itself.** The sandbox matched exactly on n and on conversions, and the Edge `eval` matched SDK local evaluation 10/10. `srm_p_value` was null again ([#9128](https://github.com/Flagsmith/flagsmith/issues/9128)), as expected, and the local block SRM covers it.

## 4. Competitor update since the backlog snapshot

New or newly seen entries with the `toggle-wars` topic, Track 01 or close to it:

- [experiment-doctor](https://github.com/iamAdarshh/experiment-doctor): a static checker for wiring bugs, A/B tested with Flagsmith.
- [cached-out](https://github.com/TheNandinee/cached-out): a cache that mislabels exposures; live demo, pre-registered.
- [null-hypothesis](https://github.com/aravindanand2019-sudo/null-hypothesis): docs A/B tested on 170 agents.
- [docket](https://github.com/LangerSword/docket) and [notary](https://github.com/ayush00git/notary): "refuse to ship on noise" gates.

None uses recorded human behaviour or off-policy evaluation, so the unique angle still holds. The field leans heavily on "Flagsmith wiring is fragile" (items 2 and 5 answer that theme directly) and "do not ship on noise" (item 5).

## 5. Suggested order today

1. Before `04` (about 20 min): commit `ship.py`; add the §9 lines for items 1 and 4; run `pytest`; complete the sandbox experiment and check `is_final` (problem 1).
2. After the analysis: items 2, 5 and 6 (about 1.5 h, docs and app), then item 4 (1 h), then item 3 (45 min).
3. Item 1 only if the README and the video are on schedule (2 to 3 h). It is the strongest idea for Track 01 judges, but the video is worth more.

## Sources

- Hackathon: https://www.wemakedevs.org/hackathons/flagsmith , https://www.wemakedevs.org/hackathons/flagsmith/rules , https://github.com/WeMakeDevs/blogs/blob/main/posts/how-to-win-toggle-wars.md
- Flagsmith docs, releases and issues: https://docs.flagsmith.com/experimentation/analyse-an-experiment , https://releasebot.io/updates/flagsmith , GitHub releases v2.292 to v2.295.2, issues #9120, #9128, #9129, #9143, #9153, #9173, #9018, #9021
- Off-policy evaluation: https://arxiv.org/abs/2008.07146 , https://arxiv.org/abs/1801.07030 , https://pchandar.github.io/files/papers/Gruson2019.pdf , https://arxiv.org/abs/2312.10624 , https://arxiv.org/abs/1405.3536 , https://arxiv.org/abs/1003.5956
- A/B practice: https://www.growthbook.io/insights/what-to-do-when-an-a-b-test-doesnt-win , https://blog.analytics-toolkit.com/?p=1804 , https://statsig.com/blog/what-are-guardrail-metrics-in-ab-tests , https://docs.statsig.com/experiments-plus/hte
- Competitors: the repos linked in section 4.

**Caveats.**
- The web search found no Reddit or Hacker News threads; the filtered queries returned only blogs and papers, so community opinion is not represented.
- Several pages were read through a summarising fetch tool.
- The numbers in item 1 are back-of-envelope estimates (CTR near 0.4%, +31% effect).
- Cloud's Flagsmith version and its finalisation behaviour are unverified.
