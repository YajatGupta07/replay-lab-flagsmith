# Replay Lab: what to add to win Track 01 (additions research)

Date: 2026-11-28 (Saturday). Deadline: 2026-11-29 20:00 IST, so about 36 hours remain.
Scope of this review: read-only on the repo. Web and GitHub research only. Nothing was submitted, signed into or changed.

Effort scale for a solo intermediate Python developer: **S** = under 1.5 h, **M** = 1.5 to 4 h, **L** = more than 4 h.
"Gain" figures are my judgement from the evidence below, not measurements.

---

## 0. Reality check before adding anything

`git log` shows tasks 1 to 4 of 13 are committed (scaffold, data, stats library, policies). Still to build: Day-0 checks, fit and prereg, the Flagsmith REST client, setup scripts, the replay engine, results and analysis, complete-and-ship, the Streamlit app, docs, the live run (A/A, validation and main replays, each needing a 5-minute-throttled refresh) and the video.

That is a lot for 36 hours. The organisers say a small tool that solves one problem completely beats a platform that solves five halfway, and that the video is about a quarter of the score and "cannot be recorded in the last hour" ([How to Win Toggle Wars](https://github.com/WeMakeDevs/blogs/blob/main/posts/how-to-win-toggle-wars.md)). So the rule for every addition below is:

1. Things that must happen **before the `prereg` tag** (pre-declaring a metric, a candidate table, a Flagsmith remote-config flag) are marked **PRE-TAG**. Decide them now or drop them, because they cannot be added honestly afterwards.
2. Everything else is **POST-RUN** and should only start once the main replay has finished and its numbers are archived.
3. Budget for all additions together: about 8 hours, of which the top five below are about 6 hours.
4. If the live run slips, cut from the bottom of the top-five list first, never the video or the README.

---

## 1. Summary: top 5 recommendations, ranked by win-probability gain per hour

| Rank | Addition | Effort | When | Scorecard lines helped | Why it ranks here |
|---|---|---|---|---|---|
| 1 | **README that maps itself to the scorecard, plus evidence a judge can see without Flagsmith access** (candidate G) | S (0.5 to 1 h) | POST-RUN | Use of Flagsmith, Impact, Demo | Cheapest item on the list. The best Track 03 entry I found (Turnout) opens its README with headline numbers and a features-to-judging-lines table. The closest Track 01 competitor notes its Flagsmith experiment is "visible to project members" only, so judges may not be able to open yours either. Committed screenshots plus the raw results JSON are your proof. |
| 2 | **Pre-registration anchored inside Flagsmith, with a one-picture timeline** (candidate B) | S (1 h) | PRE-TAG for the hypothesis text, POST-RUN for the picture | Use of Flagsmith, Creativity, Track 01 "results you can explain" | Pre-registration is now table stakes (several entries do it), but nobody can show Flagsmith itself holding the commitment. Put the PREREG commit SHA and the file hash in the experiment's `hypothesis` field, then show git tag time, experiment `created_at`, `started_at`, first exposure and `ended_at` on one timeline. It turns "trust me, I did not peek" into evidence. |
| 3 | **Ranker parameters served by Flagsmith remote config, plus a 20-line `recommend()` that reads the flag and the params** (candidate A) | M (2 to 3 h) | PRE-TAG (the flag and its hash go into PREREG) | Use of Flagsmith (the biggest single move), Impact, Demo hero moment | Directly answers the organisers' test "delete Flagsmith and if it behaves identically you have not scored". Today the flag only picks a key and the ranker lives in a local JSON. Put the ranker in a remote-config flag and the shipped winner becomes something Flagsmith genuinely serves. The demo gains a crisp moment: flip the flag and the recommendations change with no deploy. |
| 4 | **"Peeking study" on real, correlated replay data** (candidate D) | S to M (1.5 h) | POST-RUN (needs replay clicks, so after the tag) | Creativity, Impact, "results you can explain" | You already plan an A/A re-randomisation study. Add a daily-looks variant: how often does "ship at the first look where chance to win is at least 95%" fire falsely, versus one read at the end? An open Flagsmith issue (#9135) claims peeking is safe in the docs and shows 3.9% versus 13.4% false winners on synthetic data. Doing it on real, time-correlated clicks is new, backs your fixed-sample rule, and gives a concrete upstream contribution. |
| 5 | **A public, no-login "judge page" (static HTML on GitHub Pages) with hero chart, headline numbers, decision, Flagsmith screenshots and the raw JSON** (candidate C) | S to M (2 h) | POST-RUN | Demo, Impact, Use of Flagsmith | Two of the strongest entries ship exactly this (INTENT has a no-sign-in static dashboard; Interface Wars has a live read-only judge site). A Streamlit app that needs local setup does not serve a judge with five minutes. Build it from the committed artifacts, one `build_site.py`, no server. |

Next three, if time remains: **E** offline "reproduce in two minutes" command (S, partly already planned as `make all-dry`), **L** upstream issue comments with your verified data (S), **F** a "bring your own logged-random dataset" section with a tiny adapter contract (S to M).

Free, 10 seconds, no effort: star the Flagsmith repository. The hackathon page lists "One person who stars Flagsmith on GitHub wins AirPods at random" ([hackathon page](https://www.wemakedevs.org/hackathons/flagsmith)). Only Yajat can do this from his own account.

---

## 2. New facts found today that change the picture

1. **The rules page now appears to allow multiple tracks.** The current Rules text (as summarised by the fetch tool) says "You can enter more than one track, and your project is judged in each track you enter." The earlier competition report quoted a contradictory "Enter one track" rule. This is a small summarised read, so confirm on the page before relying on it. It does not change my advice: the only other plausible track for Replay Lab is Track 03, which needs self-hosted Flagsmith, and the experimentation ingestion pipeline was removed from the default compose on Nov 6 ([PR #8884](https://github.com/Flagsmith/flagsmith/pull/8884), per the earlier report). That is an L-sized, high-risk detour. Do not do it. Source: [Rules](https://www.wemakedevs.org/hackathons/flagsmith/rules).
2. **There is one real "replay" competitor in Track 01: `Delta17920/intent`.** Details in section 5. It replays Amazon ESCI search queries through a Flagsmith experiment and ends in an honest "keep the old ranker". It has a public static dashboard and a demo script. Its outcome is relevance labels from human annotators, not behaviour, and it has no validation against a live deployment. That is your differentiator and the README should say it plainly, without naming them.
3. **No bandit, Open Bandit or logged-propensity entry exists.** Searches for "flagsmith bandit", "offline evaluation", "counterfactual", "recommender" and "click-through dataset" on GitHub (repos created since Nov 14) returned zero results. "flagsmith replay" returned five repos, none using randomised logs.
4. **Judges may not be able to open your Flagsmith project.** INTENT's README states its experiment is "visible to project members". Plan for a judge who only has your repo and video. This drives recommendations 1, 2 and 5.
5. **The organisers want a guardrail.** "Tracking a guardrail metric you don't expect to move" is in the organisers' list of what wins. Flagsmith's statistics glossary treats a metric's direction as what makes it a goal or guardrail, and the REST API accepts several metrics per experiment. Your design has one Flagsmith metric (`rec_click`) and puts guardrails only in local diagnostics. A real guardrail inside Flagsmith is cheap (candidate H).
6. **Peeking is contested upstream right now.** Flagsmith's docs say it is "safe to check whenever you like". Issue #9135, opened Nov 26 and still unassigned, argues that is false for ship-on-first-95% rules. This is an opening for your A/A work (candidate D). Source: [issue #9135](https://github.com/Flagsmith/flagsmith/issues/9135) and the [statistics glossary](https://docs.flagsmith.com/experimentation/statistics).
7. **Remote config values can hold your ranker.** Flagsmith's remote config returns a typed string, number, boolean or JSON value ([core management docs](https://docs.flagsmith.com/managing-flags/core-management)). The maximum flag string value is 20,000 bytes ([system limits](https://docs.flagsmith.com/system-administration/system-limits), via search summary; verify on the page). Your `smart_ranker.json` for three campaigns (at most 80 items each, one score each plus a few multipliers) should be a few KB.

---

## 3. Full candidate table

Columns: **Scorecard** = which judging line it moves (Use = Use of Flagsmith, Imp = Impact, Cre = Creativity, Vid = Demo video, T01 = Track 01 checklist). **Conflict** = conflict with the pre-registration or the "one experiment" principle.

| ID | Candidate | What it is | Scorecard | Effort | Risk | Conflict | Verdict |
|---|---|---|---|---|---|---|---|
| A | Ranker as Flagsmith remote config | New non-multivariate JSON feature `smart_ranker_params` in the `experiment` environment holds the fitted ranker (per-campaign item scores, affinity multiplier) and its sha256. The replay engine builds `SmartRanker` from the flag value and aborts if the hash differs from the one recorded in `PREREG.md`. A 20-line `replay_lab/serve.py::recommend(identity, row)` reads `rec_strategy` plus the params from Flagsmith. Demo: change the flag and the slate changes live. | Use (large), Imp, Vid | M | Low to medium. A second feature is not constrained by "one experiment per feature". Make sure it has no segment override and that the local-evaluation environment document includes it. Keep it under 20,000 bytes. | None if the params hash is frozen in PREREG. In fact it strengthens the claim "the artifact tested is the artifact shipped". | **DO (PRE-TAG)** |
| B | Pre-registration anchored in Flagsmith plus timeline | Write the PREREG commit SHA and sha256 into the experiment's `hypothesis` field at creation (the API and docs expose a free-text hypothesis; [create an experiment](https://docs.flagsmith.com/experimentation/create-an-experiment)). After the run, `scripts/timeline.py` writes `results/timeline.json` and a PNG: git tag time, experiment `created_at`, `started_at`, first exposure, `ended_at` (all already returned by the REST API per your SDK/API notes). Add a screenshot of Flagsmith's audit log (the docs describe it as recording every admin action, but do not confirm API access, so use the UI). | Use, Cre, T01 | S | Low. The audit log has no confirmed API, so rely on the screenshot. A locally created git tag time is forgeable, which is why the SHA inside Flagsmith matters. | None. Reinforces the pre-registration. | **DO (hypothesis text PRE-TAG, picture POST-RUN)** |
| C | Public static judge page | `scripts/build_site.py` renders `docs/index.html` from `results/*.json` and `artifacts/*`: headline numbers, hero validation chart, decision, A/A and SRM, the honesty box, Flagsmith screenshots, links. Publish with GitHub Pages. No server, no login. | Vid, Imp, Use | S to M | Low. The Streamlit Results and Validation pages already read the same files, so reuse the chart code (Altair, `vl-convert-python` PNG export is already planned). | None. | **DO (POST-RUN)** |
| D | Peeking study on real replay clicks | Extend the planned A/A re-randomisation study: for each of 500 re-randomisations, compute Flagsmith's formula at 10 to 30 equally spaced looks and record (a) false "win" rate at a single final read, (b) false "win" rate when stopping at the first look with chance to win at least 95%. Report with the time-block structure of OBD, where the cached slates make errors worse than i.i.d. Comment the table on #9135. | Cre, Imp, T01 | S to M | Low. All statistics functions exist (`replay_lab/stats.py`). Looks need rows ordered by time, which the replay already guarantees. | None, as long as it uses A/A re-assignments of replay-window rows and runs after the tag (the prereg guard requires that). Do not change the decision rule. | **DO (POST-RUN)** |
| E | Offline "reproduce in two minutes" | `make reproduce`: from the committed mirror CSV and the raw Flagsmith results JSON, recompute n, CTR, lift, CI and chance to win with the local formulas and print "matches Flagsmith: yes/no". Needs no keys. Interface Wars and Uninvited both advertise offline replay as a feature. | Imp, Use | S | Low. Partly planned (`formula_matches_flagsmith`, `make all-dry`). | None. | **DO (POST-RUN)**, mostly packaging |
| F | "Bring your own logged-random dataset" | A short README section and `examples/custom_dataset.py` showing the whole contract: a table with `ts`, a context, the logged action, `click`, and K (uniform logging), plus a policy that maps context to action. Use the 10k OBD GitHub sample for a runnable example and a 20-row toy table for a test. Do not build a framework. | Imp | S to M | Low if limited to documentation and a thin adapter. Medium if it triggers refactors of the engine. | None, but it can become sprawl. Cap at 2 h. | **DO if time remains (POST-RUN)** |
| G | README as a scorecard map, headline block, honesty and "delete Flagsmith" paragraph | Top of README: one-sentence pitch, 4 headline numbers (rows replayed, Flagsmith n, lift and interval, validation result), a table "scorecard line to where it is demonstrated", a "what happens if you delete Flagsmith" paragraph (nothing assigns, records, scores or ships), links to the judge page, video, PREREG tag. | Use, Imp, Vid | S | None. | None. | **DO (POST-RUN)** |
| H | A real guardrail metric inside the same experiment | One extra Flagsmith metric on the same experiment, for example `tail_click` (a click on an item outside the train-window top-N popular items, N fixed in PREREG), direction informational or not_decrease, to check the smart ranker is not just collapsing onto a few best sellers. Alternative with zero interpretive risk: a `slot_1` occurrence event as a balance check. Metrics can only be set at experiment creation, so this is PRE-TAG. | Use, T01, Cre | S to M | Medium. Few tail clicks (inference stays null until at least 5 conversions per arm). Adds a second scorecard that may look noisy. | Allowed only if declared in PREREG as non-decisional. Never part of the decision rule. | **Maybe (PRE-TAG).** Do it only if setup scripts are already done and the extra event is a 3-line change. Otherwise skip. |
| I | Candidate and ablation table on the train window | Day-0 table scoring `random`, `popularity-only`, `smart without affinity boost`, `smart` with out-of-sample IPW inside the train window (fit Nov 24 to 25, evaluate Nov 26, which your design already does for the expected effect). Shows why `smart` is the finalist and answers "with and without the boost". | Imp, Cre | S | Low. | None, because it uses train-window data only and is declared in PREREG. | **DO (PRE-TAG) if it falls out of Task 5 for free** |
| J | Negative-control policy in validation | A deliberately bad policy (items with the lowest train CTR) scored by local IPW over every row. It should come out clearly below random, which shows the method discriminates in both directions, not just "agrees with BTS". | Cre, T01 | S | Low. | None if declared in PREREG as a method check. | **Maybe (PRE-TAG)**, cheap |
| K | Interactive or animated explainer | A single-file HTML widget stepping through 10 to 12 real rows: policy picks item, accept or reject, 1/K counter. | Vid, Cre | M | Medium. Easy to over-invest. | None. | **Skip as code.** Make the "animated diagram" a 20-second slide animation in the video editor instead (S). Reconsider only if everything else is done. |
| L | Upstream contributions | Post short, evidence-backed comments on open Flagsmith issues you have verified: #9135 (peeking, your table from D), #9128 (`srm_p_value` null, with your SRM numbers), #9154 (variant keys dropped), #9133 (banner ignores the 95% rule). Yajat posts them himself. | Use, Imp | S | Low. | None. | **DO after D and the run** |
| M | Star Flagsmith on GitHub | Hackathon raffle for AirPods. | none (prize) | XS | None. | None. | **DO** |
| N | Flagsmith code references via GitHub Action | Upload file and line references so Flagsmith shows a usage badge and a Usage tab for `rec_strategy` ([docs](https://docs.flagsmith.com/managing-flags/code-references)). | Use (small) | S | Low. Needs repo secret and variable. | None. | **Optional filler**, low value |
| O | Segments and identity traits for subgroup analysis | Send `campaign` or `position` traits; use a segment as experiment audience. | Use | S to M | Medium. Flagsmith's results do not break down by segment, and an audience segment would change the experiment population. | Yes: an audience segment changes the pre-registered population. | **Skip.** Keep per-campaign breakdown as the local, labelled-exploratory table you already planned. |
| P | Audit-log webhook stream, change webhooks | Stream Flagsmith audit events to a local receiver. | Use | M | Medium. | Sprawl. | **Skip** |
| Q | Flagsmith MCP server or an AI agent driving the experiment | Use `https://mcp.flagsmith.com` to create or read experiments ([MCP docs](https://docs.flagsmith.com/integrating-with-flagsmith/mcp-server)). | Use | M | Medium. Known MCP defects (#9136 PUT bug). | Sprawl into Track 02. | **Skip** |
| R | Feature Health | Needs an external provider integration. | Use | L | High. | Sprawl. | **Skip** |
| S | Second dataset (KuaiRand, Yahoo R6B) | KuaiRand has randomly exposed videos for evaluation ([paper](https://arxiv.org/abs/2208.08696), [Zenodo](https://zenodo.org/records/10439422)); licence not confirmed. Yahoo R6B was random-logged but availability is disputed. | Imp | L | High (download size, schema, licence, new quirks). | Violates "one experiment done well". | **Skip; mention as "where this works next" in README (one sentence).** |
| T | Live replay dashboard with streaming counters | Streamlit "Replay view" updating during the run. | Vid | M | Medium. | None, but poor return. | **Cut or minimise.** A terminal with counters, sped up in the video, already shows the replay (build spec shot 4). |
| U | A third arm (popularity-only) or more variants | Extra variants in the main experiment. | Cre | M | High. | Yes: changes power (1/K acceptance already limits the MDE to about +50%) and the pre-registered hypothesis. | **Do not add** |
| V | Bandit or adaptive weights through Flagsmith mid-experiment | Update variant weights from results. | Cre | L | High. #8766 shows variant edits are not safely locked; weights changes re-bucket users. | Yes: invalidates the fixed-sample design. | **Do not add** |
| W | Self-hosted Flagsmith to qualify for Track 03 | Run on own compose with a warehouse. | Use | L | High. | Sprawl. | **Do not add** |
| X | Video tactics (see section 6) | Record a rough cut today; hero in the first 20 seconds; show Flagsmith doing the work. | Vid (25% of score) | S to M | Low. | None. | **DO** |

---

## 4. Sketches for the top five (what to do, files, done-when)

### Rank 1: README scorecard map and portable evidence (G)
- Put this block above the fold: pitch line, honesty box, four headline numbers, then a table with rows *Use of Flagsmith / Impact / Creativity / Demo video / Track 01 checklist* and a "where to see it" cell each (file, line, screenshot).
- Add a short section "Delete Flagsmith and what breaks" listing assignment, exposure and conversion events, inference, rollout and the `eval` proof.
- Commit: `docs/img/flagsmith_results.png`, `flagsmith_experiment_setup.png`, `flagsmith_audit_log.png`, the raw `results/*.json` fetched from Flagsmith, and the video link.
- Keep competitor names out. State the contrast in neutral terms: "Outcomes are recorded human clicks on randomly logged recommendations, not relevance labels or scripted users."
- Done when: a stranger can verify every headline number from files in the repo with no Flagsmith access.

### Rank 2: Pre-registration inside Flagsmith (B)
- PRE-TAG: when `10_flagsmith_setup.py` creates the experiment, set `hypothesis` to the H1 sentence plus `prereg=<commit sha>; PREREG.md sha256=<hash>`. Create the experiment after tagging (it is created before start anyway).
- POST-RUN: `scripts/timeline.py` reads `created_at`, `started_at`, `ended_at` from the experiment JSON, the first-exposure bucket from the exposures time series, and `git for-each-ref --format='%(creatordate:iso-strict)' refs/tags/prereg`. It asserts tag < experiment `created_at` < `started_at` < first exposure and writes one PNG.
- Done when: the PNG is in the README, the video shows the Flagsmith experiment page with the hypothesis text, and the assertion passes.
- Caveat: tag creation time can be forged locally. The commit SHA stored inside Flagsmith, plus the public push history, is what makes this credible. Say so in the limitations.

### Rank 3: Ranker served from remote config (A)
- PRE-TAG: after `03_fit_smart.py`, create feature `smart_ranker_params` (string or JSON value) with the compact ranker JSON. Record its sha256 in `PREREG.md`.
- `SmartRanker.from_flag_value(str)` plus a hash check in the engine. The engine refuses to start if `sha256(flag value) != PREREG hash`.
- `replay_lab/serve.py::recommend(identity, row)`: reads `rec_strategy` via local evaluation; `control` returns the random slate, `smart` returns the ranker slate from the remote-config value. Add a test with a mocked Flagsmith.
- Video hero add-on (10 seconds): change `rec_strategy` default in the dashboard and re-run `recommend` on the same recorded row. The slate flips. No deploy.
- Done when: the replay uses the params read from Flagsmith, the hash check passes, and `recommend` flips with the flag.
- Risks: value over 20,000 bytes (check size first); leaving the flag out of local evaluation by mistake; editing the value during the run (don't; the audit log will show it).

### Rank 4: Peeking study (D)
- Reuse the A/A re-randomisation code. For each of 500 draws, split the accepted replay-window rows 50/50 at random (keep original timestamps), compute Flagsmith's formula at L equally spaced time looks (use L = 10 and L = 30), and record the final-read false-win rate and the first-crossing false-win rate.
- Report one small table and one chart. Expect the first-crossing rate to be well above 5% (issue #9135 found 13.4% for 30 looks on i.i.d. synthetic data; correlated cached slates should make it at least as bad).
- This strengthens your fixed-sample decision rule and answers the glossary claim with data. Mark it clearly as a robustness check, not part of the decision.
- Done when: `results/peeking_study.json` and a chart exist, and the README quotes the two rates.

### Rank 5: Judge page (C)
- `scripts/build_site.py` reads `results/decision.json`, `results/validation.json`, `results/timeline.json`, `results/peeking_study.json` and writes `docs/index.html` with inline SVG or PNG charts. Enable GitHub Pages on `/docs`.
- Fallback if short on time: skip the page and make sure the README embeds the same charts. Do not spend more than 2 hours here.

---

## 5. Competitor snapshot (GitHub, 2026-11-28)

Method: GitHub search for repos created since Nov 14 to 26 mentioning Flagsmith, "toggle wars" and replay-style terms. About 150 Flagsmith repos have appeared since Nov 26 (the search is paginated and capped, so this is a lower bound; private repos are invisible). Almost all have 0 stars. Track mix: heavy on Track 02 and 04 agents and skills, with Track 01 mostly on the organisers' example ideas. Sources: [GitHub search, Flagsmith since Nov 26](https://github.com/search?q=flagsmith+created%3A%3E%3D2026-11-26&type=repositories), [GitHub search, toggle wars](https://github.com/search?q=toggle+wars+flagsmith+track+01&type=repositories).

| Entry | Track | What it does | Data | What it shows that we should note | Differentiation for Replay Lab |
|---|---|---|---|---|---|
| [Delta17920/intent](https://github.com/Delta17920/intent) | 01 | Replays historical queries from the Amazon ESCI dataset through a Flagsmith experiment comparing two search rankers (8,000 held-out identities). Result: keep the old ranker (55.4% chance to win, interval crosses zero). | Human relevance judgments, not clicks. No live deployment to validate against. | Public static dashboard on Vercel with no login, screenshots, flowchart, `DEMO_SCRIPT.md`, regression-radar segments (exploratory), guardrail metrics, 9 Python tests plus Playwright. | Ours uses **recorded human behaviour on randomly logged recommendations**, with an **unbiased estimator** and a **validation against the live algorithm**. Match their packaging: a public no-login page and a demo script. |
| [PDGamerSG/interface-wars](https://github.com/PDGamerSG/interface-wars) | 01 (and agent tooling) | Flagsmith picks the interface an AI agent uses to operate Flagsmith (MCP vs CLI vs CLI+skill); 255 trials, pre-registered. | Real agent runs in sandboxes. | Live read-only judge site, offline `npm run demo` readout, ten documented Flagsmith/MCP defects, honest fragile-win note (interval lower bound at zero). | They set the bar for honesty about fragile results and for "judge can verify offline". Copy the offline-verify and judge-site habits. |
| [aryangorde6/uninvited](https://github.com/aryangorde6/uninvited) | 01 | Does a longer SSH ban keep attackers away? Real attackers on 48 AWS servers; a Flagsmith flag sets the ban length and assigns arms. | Genuinely real (65 attackers, tiny arms). | Pre-registration, integrity gate, A/A noise floor, live site reading one anonymised snapshot, standard-library report script. | Real but tiny sample. Ours has far larger real-behaviour volume. They show offline verification is expected. |
| [aravindanand2019-sudo/null-hypothesis](https://github.com/aravindanand2019-sudo/null-hypothesis) | 01 | A/B test of Flagsmith's own Python docs on 171 AI coding agents; +240% lift. | LLM agents (not human). | Raw Flagsmith results JSON committed, screenshots in `media/`, a cost-guardrail event. | Their traffic is simulated by design. Their "raw JSON plus screenshots" evidence habit is worth copying. |
| [tharunkumardeveloper/turnout](https://github.com/tharunkumardeveloper/turnout) | 03 | Reverse proxy that A/B tests whole-site versions with Flagsmith; the most polished entry I saw (10 stars). | Real headless-browser visits and demo apps. | Headline numbers and a "Track 03 at a glance" table at the top of the README, one-line installers, 2:50 YouTube video, upstream bugs filed, blind rounds that check Flagsmith's calls, Feature Health and Code References used, 700 tests. | Different track, but it is the README and evidence template to beat on polish. It also proves the "extra checks beat 95%-only rules" story, which supports our two-condition decision rule. |
| [shreepalgoyal/trial-flagsmith-experimentation](https://github.com/shreepalgoyal/trial-flagsmith-experimentation) | 02/01 | Experiment protocols as code: validates setup, gates changes, refuses to ship noise. | Synthetic (declared +18% effect recovered as +20.1%). | Guardrail metric, second remote-config flag, skill with a measured 91% token cut. | Another "refuse to ship on noise" entry, so that stance alone is not unique. Ours is demonstrated on real behaviour. |
| [Yash-Padiya/RankWars-Flagsmith](https://github.com/Yash-Padiya/RankWars-Flagsmith) | 01 | Popularity-blended search ranking vs relevance only. | 300 simulated shoppers with a built-in 70/30 popularity preference. Result +710% lift. | Exact-expected-conversion script that shows the lift is baked into the simulator. | Illustrates precisely the weakness we avoid: the script's own probabilities decide the winner. |
| [prabii/buzzitbro-experimentos](https://github.com/prabii/buzzitbro-experimentos), [S-h-u-b-h-1/CiteTrace](https://github.com/S-h-u-b-h-1/CiteTrace), [Abhishek-ias/DataFlow-Flagsmith-A-B-Experimentation](https://github.com/Abhishek-ias/DataFlow-Flagsmith-A-B-Experimentation), [milkandvodka/understudy](https://github.com/milkandvodka/understudy), [suraj-sloth/mausamcover-togglewars](https://github.com/suraj-sloth/mausamcover-togglewars) | 01 | Headline, citations, onboarding, AI-persona and payment-nudge tests. | Mostly simulation or rehearsal data. Several do A/A and pre-launch runs. | A/A and simulation-versus-real separation is common. | These are the crowded lane the design already identified. |
| Several 3-field vs 6-field, FestiveCart, quiz and landing-page tests | 01 | Organiser example ideas. | Mostly scripted. | Little. | Not competition for a differentiated entry. |

Takeaways:
- **What is now table stakes in Track 01:** pre-registration, A/A runs, SRM checks, real-versus-simulated disclosure, honest "cannot call it" outcomes.
- **What is still rare:** recorded human behaviour at scale, an unbiased estimator, validation against a real deployed algorithm. Replay Lab is alone here; the nearest entry is INTENT, which uses labels rather than behaviour.
- **What the strongest entries add that Replay Lab's plan lacks:** a public no-login judge page (INTENT, Interface Wars, Uninvited), offline reproduction (Interface Wars, Uninvited), raw Flagsmith evidence in the repo (null-hypothesis), headline numbers and a features-to-criteria table (Turnout), a guardrail metric (Trial, null-hypothesis, Interface Wars), upstream issue reports (Turnout).

---

## 6. Demo video and README tactics (from the organisers and strong entries)

From the organisers ([How to Win](https://github.com/WeMakeDevs/blogs/blob/main/posts/how-to-win-toggle-wars.md), [Overview](https://www.wemakedevs.org/hackathons/flagsmith), [the organisers' own A/B test post](https://www.wemakedevs.org/blogs/how-to-run-a-real-ab-test-with-flagsmith-experimentation)):
- Video is about 25% of the score, 2 to 3 minutes, roughly 15 seconds on the problem, most of the time on the working product, and a clear look at where Flagsmith fits. Do not record in the last hour. Record Saturday if possible.
- Flagsmith should be "the mechanism rather than a wrapper around one". Candidate A is the most direct way to demonstrate it.
- Explain uncertainty: "the direction is fairly clear and the size is not". Say which reading you took and why. Your pre-registered rule does this mechanically.
- Common losers: treating win probability as a verdict, stopping early on a favourable number, overselling an interval that crosses zero, wiring mistakes that give healthy dashboards with meaningless data. Your design already avoids these; candidate D turns the "stopping early" point into a number.
- Assume the reader has none of your setup: list environment variables, give a runnable command, say what success looks like.

Practical video plan for this weekend:
1. **Today**: record the Flagsmith dashboard footage you will need (feature with variants, experiment page with hypothesis, audit log) as soon as the experiment exists. Record the terminal replay once on the sandbox so there is a fallback cut.
2. Hero first, within 20 seconds: one chart, "predicted from replay versus what really happened live". Then the Flagsmith results page. Then the decision rule applied on screen.
3. Include the "delete Flagsmith" beat in one spoken sentence.
4. End with the honesty card (offline, impressions not people, position model, one week) and the repo URL.
5. Put the video link, results chart, and judge-page link at the top of the README.

Fallback insurance: no submission portal or video specification existed on Nov 26 per the earlier report. Check the Submission tab and Discord for the portal today, and submit a valid, README-complete entry as soon as the main run finishes, then update it rather than waiting for the final hour.

---

## 7. What NOT to add, and why

| Do not add | Reason |
|---|---|
| A third arm, more rankers or a bigger model | Changes the pre-registered hypothesis and power. With 1/K acceptance the MDE is already about +50% relative. More arms dilute identities. |
| Bandit or adaptive weights in Flagsmith | Flagsmith warns that changing rollout can invalidate results, and variant edits in a running experiment are not safely locked (#8766). Conflicts with the fixed-sample design. |
| Segments as the experiment audience, or subgroup experiments | Changes the pre-registered population, and Flagsmith results are not broken down by segment. Keep the labelled-exploratory local table. |
| A second dataset (KuaiRand, Yahoo R6B) | Large effort, unconfirmed licence or availability, and it directly violates "one experiment done well". One sentence under "next steps" is enough. |
| Self-hosting Flagsmith for Track 03 | The default compose no longer ships the experimentation ingestion pipeline (per earlier report). Large, risky, unrelated to the pitch. |
| Flagsmith MCP, an AI agent, or an "ask your experiment" chatbot | Becomes a Track 02 project. Known MCP defects (#9136). Adds sprawl and an LLM dependency to a pitch whose strength is "no fake anything". |
| Feature Health, audit-log webhooks | Need external integrations and add nothing to the experiment. |
| A live streaming replay dashboard | High effort, low judge value. A sped-up terminal does the job. Consider cutting the Streamlit "Replay" and possibly "Shopper" pages if the schedule slips, and let the static judge page carry Results and Validation. |
| LLM-generated item names or images | Would break your rule against invented product names and images. |
| Anything that touches the decision rule, metric, windows or variants after the tag | The whole entry rests on not doing this. The `prereg` guard exists for this reason. |
| Naming or criticising other entries in the README | Not needed; state your own differences factually. |

---

## 8. Ordering recommendation

1. **Before the tag** (cheap decisions with large payoff): A (remote-config ranker and its hash in PREREG), B (hypothesis text with PREREG SHA), and, only if trivial, I and J (declare candidate table and negative control) and H (one guardrail metric).
2. **During the live run**: capture Flagsmith screenshots, audit log and raw JSON as each experiment completes; record the sandbox terminal.
3. **After the main result is archived**: D (peeking study), B picture, E (reproduce), C (judge page), G (README), L (upstream comments, posted by Yajat), X (video), M (star).
4. If time is short, drop in this order: C, D, F, then A's `recommend()` demo (keep the hash check). Never drop G or the video.

---

## 9. Sources

Hackathon and organisers
- Overview, tracks, judging, FAQ: https://www.wemakedevs.org/hackathons/flagsmith
- Rules: https://www.wemakedevs.org/hackathons/flagsmith/rules
- Resources: https://www.wemakedevs.org/hackathons/flagsmith/resources
- How to Win Toggle Wars: https://github.com/WeMakeDevs/blogs/blob/main/posts/how-to-win-toggle-wars.md
- How to run a real A/B test with Flagsmith Experimentation: https://www.wemakedevs.org/blogs/how-to-run-a-real-ab-test-with-flagsmith-experimentation
- Past hackathon project directory (Flip the Switch, 702 projects, no winner info): https://www.wemakedevs.org/hackathons/switch/projects

Flagsmith documentation and issues
- Experimentation overview: https://docs.flagsmith.com/experimentation
- Create an experiment: https://docs.flagsmith.com/experimentation/create-an-experiment
- Create metrics: https://docs.flagsmith.com/experimentation/create-metrics
- Run an experiment: https://docs.flagsmith.com/experimentation/run-an-experiment
- Analyse an experiment: https://docs.flagsmith.com/experimentation/analyse-an-experiment
- Statistics glossary: https://docs.flagsmith.com/experimentation/statistics
- Core management (remote config types): https://docs.flagsmith.com/managing-flags/core-management
- System limits (20,000-byte flag value): https://docs.flagsmith.com/system-administration/system-limits
- Audit logs: https://docs.flagsmith.com/administration-and-security/governance-and-compliance/audit-logs
- Code references: https://docs.flagsmith.com/managing-flags/code-references
- MCP server: https://docs.flagsmith.com/integrating-with-flagsmith/mcp-server
- Issue #9135 (peeking claim): https://github.com/Flagsmith/flagsmith/issues/9135
- Internal notes citing #9120, #9128, #9133, #8766, #9136, #9154: `docs/research/flagsmith_sdk_api_cli.md`

Competitor repositories (all read 2026-11-28)
- https://github.com/Delta17920/intent
- https://github.com/PDGamerSG/interface-wars
- https://github.com/aryangorde6/uninvited
- https://github.com/aravindanand2019-sudo/null-hypothesis
- https://github.com/tharunkumardeveloper/turnout
- https://github.com/shreepalgoyal/trial-flagsmith-experimentation
- https://github.com/Yash-Padiya/RankWars-Flagsmith
- https://github.com/prabii/buzzitbro-experimentos
- https://github.com/S-h-u-b-h-1/CiteTrace
- https://github.com/Abhishek-ias/DataFlow-Flagsmith-A-B-Experimentation
- https://github.com/milkandvodka/understudy
- https://github.com/suraj-sloth/mausamcover-togglewars

Datasets considered and not recommended
- KuaiRand paper: https://arxiv.org/abs/2208.08696 and Zenodo record https://zenodo.org/records/10439422 (licence not verified)
- Yahoo R6B availability is disputed (search summaries only; not verified)

Caveats on this research
- Several pages were read through a summarising fetch tool, so exact wording (especially the Rules page and the Flagsmith docs) should be rechecked on the page before you quote it.
- The 20,000-byte flag value limit came from a search summary of the system-limits page. Confirm it before relying on it, and measure the actual JSON size first.
- GitHub counts are lower bounds. Private repositories are invisible until submission.
- Gain and effort figures are judgement, not measurement.
