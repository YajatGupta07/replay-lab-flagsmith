# Replay Lab: prioritised improvement backlog (round 3)

Written 2026-11-29 03:40 IST, about 16 hours before submissions close (20:00 IST). Read-only research on the repo; web and GitHub reads only. Nothing was submitted, signed into or changed except this file.

Builds on `docs/reviews/additions-research.md` (candidates A to X), `docs/reviews/improvements-research.md` and `docs/reviews/project-review-2.md`. Items already decided there are not repeated except where today's evidence changes the answer.

Effort scale (same as earlier reports): **S** under 1.5 h, **M** 1.5 to 4 h, **L** over 4 h. Gain and risk are my judgement, not measurements.

## 0. State of play and what changed since the last reports

Facts checked today:

- **Nothing live has happened yet.** No `data/`, no `artifacts/`, no `results/`, no `prereg` tag, the `flagsmith` CLI is not installed (`which flagsmith` is empty). The repo is still `PRIVATE` with no topics and no homepage. Rule 8 needs a public repo, a README with setup steps and Flagsmith usage, and a short demo video ([rules](https://www.wemakedevs.org/hackathons/flagsmith/rules)).
- **Rule 05 is confirmed multi-track.** "You can enter more than one track, and your project is judged in each track you enter." The page says nothing about one prize per project; the earlier Discord note says a project can win only one. Source: [rules](https://www.wemakedevs.org/hackathons/flagsmith/rules).
- **No submission portal is named** on the overview, schedule or resources pages, and `/projects` returns 404. Find the real portal (Discord, the site's Submission tab) early. Not solvable by research.
- **Free plan facts that matter** ([pricing](https://flagsmith.com/pricing)): 1 project, 1 team member, unlimited environments, 50k API requests per month, 100k users in experiments. Audit log, change requests, feature health and code references are not listed for Free. Scheduled flags and change requests are listed only on paid tiers.
- **Audit log may be hidden on Free.** Issue [#9172](https://github.com/Flagsmith/flagsmith/issues/9172) (opened yesterday) shows the audit API returns `200` with `count: 0` when the plan's `audit_log_visibility_days` is 0, so an empty log is indistinguishable from "no changes". That was shown on self-hosted; Cloud Free is unverified. Check the dashboard Audit log page once (30 seconds) before building any evidence on it.
- **Code fingerprint gotcha (important for every post-run item below).** `guards.CODE_GLOBS = ("replay_lab/*.py", "scripts/*.py")`. Adding or editing any file matching those globs after the tag changes `code_sha256` and shows up as `code_changed_since_prereg` in `decision.json`. So all post-run tooling must live outside those globs: `tools/`, `examples/`, `site/` or the repo root. `app/`, `tests/`, `Makefile`, `README.md` and `.github/` are also outside the globs.
- **Timing:** about 16 hours left, but the live run, README, video and publishing are all still ahead. Per the earlier reports, the video should not be recorded in the last hour, and a good target is recording by about 15:00 IST and submitting by about 18:00 IST.

## 1. Ranked backlog

Ranking is expected score gain per hour, given that the code is complete and the live run has not started. "Before tag?" means the change must be committed before `04_power_and_prereg.py` computes `code_sha256` and before `git tag prereg`.

| # | Item | Why judges care | Effort | Risk | Before tag? | Recommendation |
|---|---|---|---|---|---|---|
| 1 | **README as a scorecard map**: links row, four headline numbers, hero chart, "For judges" table that mirrors the organisers' write-up structure and the Track 01 checklist, "delete Flagsmith" paragraph, "Use it on your own log" contract, findings link (section 3) | Most judges open the README first; Use of Flagsmith and Impact are decided there; Rule 8 requires it | M | Low | No (post-run) | **DO** |
| 2 | **Demo video v3**: cold open on the hero, shorter problem, one real shopper walked through the explorer, burned-in captions, persistent honesty banner, both endings scripted (section 4) | About 25% of the score | L | Medium (schedule) | No | **DO**, record by about 15:00 IST |
| 3 | **Evidence folder plus `tools/reproduce.py`**: raw Flagsmith results JSON, mirror, screenshots, and a script that recomputes the decision from them and prints `matches Flagsmith: yes/no` | Judges cannot open the private Flagsmith project; this is the proof they can check | S to M | Low | No | **DO** |
| 4 | **Flagsmith findings doc**: only things our live run actually reproduced, each linked to an upstream issue or a proposed comment (section 6) | Flagsmith staff read these; four of the strongest entries have one | S to M | Low | No | **DO** (Yajat posts anything outward-facing himself) |
| 5 | **"What would close the interval" paragraph and a local covariate-balance table**, both computed from the committed mirror in `tools/` | Organisers reward explaining a wide interval and what would narrow it; the balance table is the guardrail-style "metric you do not expect to move" without touching the engine | S | Low | No (code in `tools/`) | **DO** |
| 6 | **PREREG template text additions, zero code**: declare the balance table and the peeking illustration as exploratory and non-decisional; say that presentation tooling lives outside `replay_lab/` and `scripts/` | Lets post-run extras be reported without looking like forking paths | S (10 min) | Very low | **Yes** | **DO** |
| 7 | **Add `row_id` to the mirror CSV** (`MIRROR_COLUMNS` in `replay_lab/replay_io.py`) | Lets anyone re-join every accepted row to the public dataset, which makes "metric from real events" checkable; closes review-2 minor M3 | S | Low to medium (resume truncation, tests, app loaders read columns by name) | **Yes** | **DO if done before `04` runs**, else skip (a post-tag edit is a disclosed deviation) |
| 8 | **Capture GitHub-side tag timestamps** right after pushing the tag (`gh api repos/YajatGupta07/replay-lab/events` filtered to the tag create or push event, saved to `results/prereg_push_event.json`) | A server-side time for the tag that does not depend on the local clock; complements the Flagsmith `hypothesis` SHA | S (10 min) | Low (verify one call first; events may only be retrievable while the repo is private or recent) | No (right after tag) | **DO**, verify first |
| 9 | **Static judge page**: one root `index.html` that `fetch`es the committed `results/*.json`, plus the chart, screenshots and video embed; GitHub Pages from `main` root (section 2) | A five-second no-login view; INTENT, Interface Wars, Verdict and Call It all ship one | M | Low (needs repo public) | No | **DO if items 1 to 5 are done by about 13:00 IST** |
| 10 | **README clip**: 10 to 15 s silent capture of the explorer's Shopper page (accepted and rejected row) | Shows the replay trick in motion; Call It uses a GIF this way | S | Low | No | Optional |
| 11 | **CI workflow and badge** (`uv sync`, `pytest`, `make all-dry`) | Four strong entries have a CI badge; shows the 289 tests run for anyone | S | Low if it is green before you add the badge; a red badge hurts | No | Optional |
| 12 | **Peeking illustration** in `tools/peeking_study.py` on the block permutations (open issue [#9135](https://github.com/Flagsmith/flagsmith/issues/9135), still 0 comments) | Creativity, a concrete upstream contribution | M | Low | No | Stretch only, after item 9 |
| 13 | **`examples/` toy replay** (a 20-row table and about 40 lines showing accept or skip plus IPW) | Backs the Impact claim with something runnable | M | Low sprawl if capped at 1 h | No | Stretch; the README contract (item 1) is the 80% version |
| 14 | **Repo topics** (`flagsmith`, `toggle-wars`, `ab-testing`, `off-policy-evaluation`) and description | Judges can filter by `topic:toggle-wars`; 16 repos use it today | S (5 min) | None | No | **DO** at publish time (Yajat's call, since it is outward-facing) |
| 15 | **Flagsmith Code References GitHub Action** | Small "Use of Flagsmith" tick (usage badge on `rec_strategy`) | S | Low to medium (needs a second org API key as a GitHub secret; plan availability not stated) | No | Skip unless everything else is done |
| 16 | Pre-tag **negative-control policy V4** in the validation (a deliberately bad replica must score below random) | Shows the method discriminates downwards too | M | Medium (touches `analysis.validation_report`, chart, PREREG, tests just before the tag) | Yes | **NO** (section 1) |
| 17 | **Flagsmith-side second metric** (balance or guardrail event) | Organisers list guardrails as a winner | M to L | High (sink, setup, results parsing assumes `metrics[0]`, quota, re-rehearsal) | Yes | **NO** (section 1) |
| 18 | **Track 04 Agent Skill** or Track 02 filing | Extra prize pool | L | High | No | **NO** (section 5) |
| 19 | Package entry point or console script, second dataset, segments, webhooks, change requests, feature health | none that is real | M to L | Sprawl | | **NO** (do-not-do list) |

## 2. Post-run presentation (areas 2 and 3 of your brief)

### 2.1 What the strongest current entries do (read today)

- **Turnout** ([repo](https://github.com/tharunkumardeveloper/turnout), 10 stars, Track 03): README opens with a header image, then a link row (video 2:50, live demo, get started, how Flagsmith is used), CI and licence badges, a numbers image ("105 of 111 blind rounds decided right"), then a "Track 03 at a glance" table with one row per judging line. Homepage is a live demo.
- **Call It** ([repo](https://github.com/autumnmoon17/call-it), entered in Tracks 1, 2 and 4): GitHub Pages site at `autumnmoon17.github.io/call-it/` (a `.nojekyll` file and `index.html` at the repo root), a GIF in the README, a "For judges" table that maps every checklist line to a file (for example "A clear hypothesis: `experiment.md`, committed before the experiment started"), a `docs/flagsmith-findings.md`, and a "How this was built" disclosure.
- **Verdict** ([repo](https://github.com/Daimx1214/verdict)): live Vercel site, evidence screenshots committed to `public/evidence/`, locked metric, a decision written before the start, an honest "keep control".
- **INTENT** ([repo](https://github.com/Delta17920/intent)): shields badges for track, Flagsmith and dataset, a results table with identity counts, a chart (`docs/assets/native-lift.svg`) with the interval, an explicit "retain Lexical V1" recommendation.
- **Handoff** ([repo](https://github.com/vivekyarra/prompt-vs-skill)): results SVG with credible intervals as the hero image, CI and grader badges, a one-line no-credentials dry run directly under the hero, links to the video and to findings filed upstream ([#9170](https://github.com/Flagsmith/flagsmith/issues/9170)).
- **Interface Wars** ([repo](https://github.com/PDGamerSG/interface-wars)): "Two-minute tour" bullet list, offline `npm run demo` that replays the recorded experiment with no key, a pre-registration file, and an upstream findings file with PR and issue status.

Pattern: the first screen has video, live/judge link and a runnable no-credentials command; the second has the numbers and the honest caveat; there is a table mapping criteria to files; and the repo records what was found upstream.

### 2.2 Concrete README layout for Replay Lab

The organisers' own write-up outline ([how to run a real A/B test](https://www.wemakedevs.org/blogs/how-to-run-a-real-ab-test-with-flagsmith-experimentation)) is: question, app and architecture, variations, metric defined first, traffic split, results (exposures, rates, interval), disclosures. Mirror it in the "For judges" table so a judge ticks boxes in the order they were told to.

1. Title, one-line pitch, honesty line (already there).
2. Link row: **Video**, **Judge page**, **Pre-registration (tag `prereg`)**, **How Flagsmith is used**, **Reproduce**, **Limits**.
3. Badges (static shields, no new tooling): `Toggle Wars | Track 01`, `Flagsmith Experimentation`, `tests | 289 passing` (re-check the number on the final commit), `data | Open Bandit Dataset CC BY 4.0`, licence. Add a CI badge only if item 11 is green.
4. **Headline block** (markdown, no image tooling): four bold numbers with their source files: replayed identities per arm and Flagsmith `n`, lift with the 95% interval and the decision, validation error against BTS live, A/A false-positive rate. Then `results/validation_chart.png` directly below.
5. **For judges** table (one row per line, each with a file, screenshot or video timestamp):
   - Track 01: hypothesis (`PREREG.md` §1 at tag `prereg`, plus the SHA in the Flagsmith hypothesis field), versions behind a flag (`rec_strategy`, `smart_ranker_params`), metric from real events (`rec_click`, mirror joined to the public dataset by `row_id`), results you can explain (decision panel text, "what would close the interval").
   - Use of Flagsmith, Impact, Creativity, Demo video.
6. **Delete Flagsmith and what breaks**: assignment, exposure and conversion events, inference, the ranker itself (remote config), ship via Complete, CLI eval proof.
7. **Reproduce in 2 minutes (no keys)**, with expected output in a code block: `uv sync`, then `uv run python tools/reproduce.py` (recomputes n, CTR, lift, interval, chance to win from committed Flagsmith JSON plus mirror and prints whether it matches `decision.json`), then `make all-dry` for the whole plumbing on synthetic data.
8. **Use it on your own log** (docs only, about 15 lines): the contract is a table with `ts`, a context, the logged action, `position` (optional), `click` and the logging policy's propensity. The policy must have logged uniformly at random, or with known propensities, over the actions you want to compare. State plainly that today's engine reads the Open Bandit layout and that porting means writing a loader to that schema. One sentence on where it works next.
9. Pre-registration section: the tag, the push time (item 8), "tag creation time is locally forgeable; the commit SHA stored in Flagsmith's server-timestamped experiment record is the anchor".
10. Findings filed with Flagsmith (item 4), limits, credits, licence.

### 2.3 Evidence folder and `tools/reproduce.py` (item 3)

- Commit to `docs/evidence/` (not `results/`, which the pipeline writes): the Flagsmith experiment page showing the hypothesis text with the PREREG SHA and created date, the flag with variants, the `smart_ranker_params` JSON value, the warehouse card, the results page before Complete, the Complete dialog, the audit log only if it is visible (see section 0), and the Organisation Usage page. Take them before Complete, because the experiment UI changes afterwards.
- `tools/reproduce.py` should be about 50 lines: load the committed `flagsmith_results_main_*_final.json` and `mirror_main.csv`, call `analysis.reconcile` and `analysis.decide` (pure functions that take results and mirror), diff against `results/decision.json`, print one `matches: yes/no` line. Because it lives under `tools/`, it does not change `code_sha256`. Add one test under `tests/` on the synthetic fixture. Builder must be able to explain every line; keep it that small.
- `make reproduce` target in the Makefile (outside the globs).

### 2.4 Static judge page without a build step (item 9)

- GitHub Pages cannot publish from a private repo on the Free plan, and for public repos it allows `main` with either `/` or `/docs` as the source ([docs](https://docs.github.com/en/pages/getting-started-with-github-pages/creating-a-github-pages-site)). Pages changes can take up to 10 minutes to appear, so publish early.
- Do not use `/docs`: it is the project docs folder (handoff, strategy notes, reviews) and Pages would serve it all. Use the repo root: `index.html` plus an empty `.nojekyll`, which is the layout Call It uses.
- Design (about 120 lines, hand-written): the page `fetch`es `results/decision.json`, `results/validation.json`, `results/aa_study.json` and renders the numbers, so it cannot drift from the committed artifacts. It embeds `results/validation_chart.png`, the evidence screenshots, the YouTube embed and the honesty box, and has a `<noscript>` link to the README. No framework, no server.
- Fallback if short on time: skip it. The README with the same chart and table carries 80% of the value.

### 2.5 Smaller packaging items

- **Hero image:** `results/validation_chart.png` already exists from `build_validation_chart` (Altair, `vl-convert`). Keep the colour rule from the earlier report: control grey, smart in Flagsmith purple, live truth in amber or white.
- **Clip instead of a GIF:** `ffmpeg`, `kap` and `gifski` are not installed, and Yajat wants to be asked before large downloads. Options: record with the built-in macOS screen capture (Shift-Cmd-5) and drag the MP4 into a GitHub issue or PR comment box, which gives a `user-attachments` URL that renders as an inline player when pasted into the README (verify on the day; there is a size cap). Or use Screen Studio, which exports GIF and MP4 ([screen.studio](https://screen.studio/): macOS only, $9 per month billed yearly or $29 monthly, no free trial stated).
- **Mermaid:** already in the README and renders on GitHub. Keep it, and add the five-box "Flagsmith does the work" flow only if it fits in one screen.
- **Thumbnail:** make the first frame of the video the hero chart, and use the same image as the README link thumbnail (`[![video](thumb.png)](youtube-url)`).
- **Scrub before public:** personal details, hackathon strategy notes, usage-budget lines and the untracked `reports/` and `research_notes/` (review-2 M1 and M2). Run a secrets scan (`git log -p | rg 'ser\.|Api-Key'`) and check `git status` for `.env.tmp`.
- **Topics and description** (item 14).

## 3. Before-the-tag changes (area 1)

Today is deadline day and the sandbox rehearsal, data download, Day-0, fit and PREREG review are still ahead, so any pre-tag code change competes with a live-run schedule that already has real risk. The rule I would apply: only changes that are tiny, mechanical, covered by the existing tests and clearly useful for credibility.

### 3.1 Do (items 6 and 7)

**Item 6, PREREG text, zero code.** Add to `PREREG.template.md` §9 (reported, not decisional): a local covariate-balance table on the accepted rows (campaign, position, hour-of-day share per arm, standardised differences), computed from the mirror; the peeking illustration; per-campaign breakdown (already there). Add to §10 one sentence: presentation tooling (judge page, reproduce script, charts) lives outside `replay_lab/` and `scripts/` and does not touch the decision. Run `uv run pytest tests/test_scripts.py` afterwards in case a test pins template placeholders. This turns the balance table and peeking study into pre-registered exploratory analyses at no engine risk, which is the cheap version of "a pre-registered secondary metric".

**Item 7, `row_id` in the mirror.** Append `"row_id"` to `MIRROR_COLUMNS` in `replay_lab/replay_io.py` and write it where mirror rows are built (the replay loop already has `row.row_id`). It lets a judge re-join each accepted row to the public file with a unique key rather than a timestamp match. Do it only before `04`; after the tag it is a disclosed deviation. Re-run `uv run pytest` and `make all-dry`.

### 3.2 Considered and rejected before the tag

- **Pre-registered negative-control policy V4 (item 16).** The idea (a deliberately bad replica must score clearly below random) is sound, but V3 already shows the IPW interval excludes random in the upward direction, the main experiment is itself a random-versus-smart contrast, and V4 needs a new replica construction, an extra `_ipw_numerator` call, a chart bar, a PREREG clause and tests in code that was just reviewed. Gain is small, risk of a late slip is real. If it is ever done, the only acceptable shape is: reverse the BTS replica's item weights, report IPW and its block-bootstrap interval in `validation.json`, declare it in PREREG §8 as non-decisional "V4".
- **A second Flagsmith metric (item 17)** such as a pre-treatment event (night-time impression, slot 1) as a balance check, or a "tail item" guardrail. Why not: it needs a second event per accepted row in the sink (more events against the unverified request and users quota), a second metric creation and attachment in `flagsmith_setup` (the API accepts several `metrics` per experiment and each has an `expected_direction` of increase, decrease, not_increase or not_decrease, with no neutral value, so a balance check would have to carry a misleading direction), and the analysis code reads `payload.metrics[0]` in `_metric()`. It would also invalidate the sandbox rehearsal. The local balance table in item 5 gives the same reassurance at no risk. Organisers do list guardrails among what wins ([how to win](https://github.com/WeMakeDevs/blogs/blob/main/posts/how-to-win-toggle-wars.md)); the local table plus the SRM check and A/A study is the honest equivalent for a one-metric replay.
- **Reusable package entry point or console script.** `package=false` in `pyproject.toml` is deliberate; turning the repo into an installable package adds packaging surface and does not change what a judge sees.
- **A bring-your-own-log adapter or CLI in `replay_lab/`.** The engine is tied to the OBD schema (three campaigns, `random` and `bts` folders, fixed windows). A real adapter is M to L and would be pre-tag code touching `data.py` and `replay.py`. Do the documentation contract (README step 8) now, and an `examples/` toy later if time allows.

## 4. Demo video (area 3)

### 4.1 What the organisers say

From [How to Win Toggle Wars](https://github.com/WeMakeDevs/blogs/blob/main/posts/how-to-win-toggle-wars.md): the video is 25% of the scorecard; two or three minutes is plenty; about 15 seconds on the problem, most of the runtime on the project working, and a clear look at the Flagsmith side; record on Saturday, not in the last hour ("it shows"). The scorecard question is "Does it clearly show the problem, what you built, and how Flagsmith fits?" ([overview](https://www.wemakedevs.org/hackathons/flagsmith)). The organisers' own demo video is a Screen Studio share link ([resources](https://www.wemakedevs.org/hackathons/flagsmith/resources)), so Screen Studio output is the house look, but nothing requires it. Rules give no length or hosting limit.

### 4.2 Gap in the current `DEMO-SOURCE.md` shot list

Shots 1 to 3 (title card, fake-traffic code, animated diagram) run to 0:55 before Flagsmith appears on screen. The organisers ask for about 15 seconds on the problem. The improvements report already moved the hero to the front; the list below goes one step further and replaces the animated diagram by a real shopper.

### 4.3 Storyboard v3 (target 2:40, hard cap 2:55)

| # | Time | Screen | Narration idea | Notes |
|---|---|---|---|---|
| 0 | 0:00 to 0:12 | Cold open on `validation_chart.png` with the bars drawing in; first frame doubles as the thumbnail | "My Flagsmith experiment predicted ⟨x⟩ click-through. The algorithm that really ran live got ⟨y⟩. No live users were harmed." | Conditional on the real V2 result; see 4.5 for the miss version |
| 1 | 0:12 to 0:27 | Split screen: hard-coded `p_click` snippet; fake "B wins" page | "Most hackathon A/B tests script their visitors, so the script picks the winner." | Exactly one sentence, 15 s as asked |
| 2 | 0:27 to 0:55 | **Explorer Shopper page on one real recorded row**: Flagsmith variant, each recommender's three items, the item the shopper really saw, match or skip, click or not. Then the next row, which is skipped | Casino analogy over it; "if my ranker would have shown the same card, I know the real reaction" | Replaces the animated diagram; the explorer is already built. Use a small 4-box inset only for 4 seconds |
| 3 | 0:55 to 1:25 | Flagsmith UI, 125% zoom, slow cursor: experiment page with the hypothesis and PREREG SHA, `rec_strategy` with keyed `smart` variant, `smart_ranker_params` JSON, warehouse card, exposures chart | "The flag decides who gets the ranker. The remote config decides what the ranker is. Delete Flagsmith and nothing assigns, records, scores or ships." | The Use-of-Flagsmith minute |
| 4 | 1:25 to 1:40 | Terminal: `git tag` line, replay counters at 4x | "Frozen first, then replayed once." | Do not read numbers aloud |
| 5 | 1:40 to 2:05 | Flagsmith results page, then the app's decision panel | Say lift and interval in words; read the pre-registered rule; "what would close the interval" (item 5) | Same slot works for "not shown" |
| 6 | 2:05 to 2:25 | `41 --phase before`, `40_complete_and_ship`, `41 --phase after` | "Shipping is one API call; the CLI proves it." | Two large PASS lines |
| 7 | 2:25 to 2:40 | Honesty card, reuse line, repo URL | "Recorded 2019 impressions, one shop. Any team with a randomised log can pre-test a change on recorded users." | Card stays up 4 s |

### 4.4 Production upgrades specific to this project

- **Persistent lower-third** for the whole video: "Recorded Nov 2019 shopper impressions, not live users". It pre-empts the main objection and matches the honesty tone judges are seeing.
- **One number per shot, large and on screen at least 3 s, spoken once**, with a small source caption ("Flagsmith results page, as of ⟨time⟩"). Show the number the video's claim rests on at 80 pt or more.
- **Burned-in captions** (judges often watch muted). Write the SRT from the final script and keep it in `docs/video/`. If Screen Studio or iMovie or DaVinci Resolve is used, import it there. `ffmpeg` is not installed, so do not rely on it without asking first (large download).
- **Tools:** QuickTime or Shift-Cmd-5 plus iMovie or DaVinci Resolve is enough and costs nothing. Screen Studio (macOS only, $9 per month billed yearly, no free trial stated) gives automatic zoom and cursor smoothing and exports 4K MP4 or 1080p GIF. Loom compresses dense charts badly. Export 1080p MP4 and upload to YouTube unlisted; check that it plays logged out and on a phone.
- **Record in two passes:** (1) Flagsmith UI and terminal footage as each run finishes, because after Complete the experiment UI changes; screenshot before Complete too. (2) Narration last, one script read at normal speed, re-recording a sentence rather than editing around mistakes.
- **Both endings scripted.** Power is about 54% relative MDE raw (review 2), so a "not shown" main result is a real possibility. If so, say it first and calmly: the interval, what would close it ("N more weeks of logs for the +31% reference effect", computed by `stats.required_n_per_arm`), and the pre-registered rule applied mechanically. The organisers' own example says "the direction is fairly clear and the size is not" ([write-up](https://www.wemakedevs.org/blogs/how-to-run-a-real-ab-test-with-flagsmith-experimentation)).
- **Wording guardrails** (already in `DEMO-SOURCE.md` §12): never "live users", never "Bayesian engine", never a number the run did not produce. Say the Flagsmith validation bar is "consistent with" the truth and the IPW is "the precise check" (review 2, I9).
- **Hide**: `.env`, the shell history, the org name, avatar and email.

### 4.5 Cold-open variants

- V2 passes: as above.
- V2 misses: "Replay predicted ⟨x⟩. The live algorithm got ⟨y⟩, ⟨z⟩% off. Here is why: it kept learning during the week." Then continue as storyboard.
- Main result is the strongest claim and is significant: lead with it, then validation as the proof.

## 5. Competitor snapshot (area 4), 2026-11-29 early morning IST

Method: GitHub search API for Flagsmith repos created since Nov 20 to 27, sorted by update, topic `toggle-wars` (16 repos), and targeted queries (replay, open bandit, counterfactual, propensity, off-policy, dataset, criteo, movielens, kaggle, historical data, real traffic), plus READMEs of the top entries. The most recent update times in the search are around 22:00 IST on Nov 28, so the last-48-hour window is covered up to about 5 hours ago; private repos are invisible and counts are lower bounds. About 60 Flagsmith repos were updated in the last day; most are Track 02 to 04 tooling.

**Direct answers**

- **Anyone doing replay with real recorded behaviour?** No. Queries for open bandit, off-policy, counterfactual, propensity, dataset, criteo, movielens and kaggle returned nothing next to Flagsmith. "Replay" matches are different things: [Delta17920/intent](https://github.com/Delta17920/intent) (Amazon ESCI relevance labels, still the closest), [lgoyal6/flagsmith-warehouse-parity](https://github.com/lgoyal6/flagsmith-warehouse-parity) (replays SDK events against Postgres and ClickHouse to check result parity), [arnabdas1999/TrustGate](https://github.com/arnabdas1999/TrustGate) and [hrhgit/flag-bisect](https://github.com/hrhgit/flag-bisect) (replay flag configs in a sandbox), [Kevinchen1104/rollout-replay](https://github.com/Kevinchen1104/rollout-replay), [Maulik176/who-moves](https://github.com/Maulik176/who-moves). None estimates behaviour from recorded human clicks.
- **New since the last snapshot worth noting:** [autumnmoon17/call-it](https://github.com/autumnmoon17/call-it) enters Tracks 1, 2 and 4 with one project (a skill that ran the experiment, a GitHub Pages game, GIFs, a "For judges" table, a findings file). [vivekyarra/prompt-vs-skill](https://github.com/vivekyarra/prompt-vs-skill) ("Handoff", 440 real agent runs, results SVG, CI and grader badges, a 3-minute video, and Flagsmith issue #9170 filed from its data). [saanvikrishna/flagsmith-early-access](https://github.com/saanvikrishna/flagsmith-early-access) mentions a negative control. Trend: the Track 01 field has moved to agent-run and simulated experiments, and "refuse to ship on noise" tools are now common.

**What the top Track 01 entries show that we do not yet:**

| They show | Who | Our gap and fix |
|---|---|---|
| A live or Pages link a judge opens without setup | Verdict, INTENT, Interface Wars, Call It, Turnout | Judge page (item 9); repo must be public |
| A "For judges" table mapping checklist lines to files | Call It, Turnout | README item 1 |
| Raw Flagsmith evidence committed | null-hypothesis, Verdict, Interface Wars | Evidence folder (item 3) |
| An offline "replay the recorded run" command | Interface Wars (`npm run demo`) | `tools/reproduce.py` and `make all-dry` |
| Findings filed upstream with links | Handoff (#9170), Interface Wars, Call It, Turnout | Findings doc (item 4) |
| CI badge | Turnout, Handoff, Verdict | Item 11 |
| GIF or clip of the thing working | Call It | Item 10 |
| Repo topics (`toggle-wars`) | 16 repos | Item 14 |

What we have that none of them has, and what the README and video should lead with: recorded real human clicks at scale (2.69M rows), an unbiased estimator, and validation against an algorithm that really ran live.

## 6. Flagsmith features (area 6)

Only features that do real work for this experiment.

| Feature | Real work here? | Verdict |
|---|---|---|
| Experiment with hypothesis, metric, rollout and Complete | Yes, already used | Keep; show the Complete dialog and the hypothesis SHA |
| Remote config (`smart_ranker_params`) read by the replay and SHA-checked | Yes, already used | Keep; it is the "delete Flagsmith and it breaks" answer |
| Environments (`experiment`, `validation`, `sandbox`) and managed warehouse | Yes, already used | Keep |
| CLI `eval` before and after Complete | Yes, already used | Keep. Note docs call the command `flagsmith evaluate --identity` and `eval` is its alias; the code uses `eval -i`, which matches the CLI source |
| Audit log | Would be real evidence ("the ranker flag value was written once and never changed") | Only if visible on Cloud Free; check once. If the page is empty, say nothing about it (see #9172, an empty list can mean hidden) |
| Code References (GitHub Action) | Marginal: a usage badge for `rec_strategy` | Item 15, skip unless idle |
| Multiple metrics and guardrail direction | Real feature, but no honest second event exists | Rejected (section 3.2) |
| Segments, identity traits, webhooks, change requests, scheduled flags, feature health | No. A segment audience changes the pre-registered population; change requests and scheduled flags are paid-tier; webhooks and feature health add nothing to a replay | Do not add |
| MCP server | Cannot start experiments (docs and [#9158](https://github.com/Flagsmith/flagsmith/issues/9158)) | Do not add |

### Findings doc (item 4)

Include only what the live run reproduces, one paragraph each, with the upstream link and the exact observed behaviour. Likely candidates, each to be confirmed during the run before writing it:

- [#9128](https://github.com/Flagsmith/flagsmith/issues/9128): `srm_p_value` is null; we report a block sign-flip SRM instead.
- [#9133](https://github.com/Flagsmith/flagsmith/issues/9133): banner declares a winner at any probability; our rule requires the interval and the block bootstrap.
- [#9135](https://github.com/Flagsmith/flagsmith/issues/9135): peeking; link our permutation numbers if the stretch item is done.
- [#9154](https://github.com/Flagsmith/flagsmith/issues/9154): variant keys dropped on create; we add variants with `feature variant add --key`.
- [#9166](https://github.com/Flagsmith/flagsmith/issues/9166): docs advise `max_buffer_items=1`, which drops events; we use about 2000 plus explicit flushes.
- [#9164](https://github.com/Flagsmith/flagsmith/issues/9164): rollout PATCH can change the split on a running experiment; this is why the runbook forbids editing a running rollout.
- Observed in our run only (file an issue if confirmed): results refresh returns 400 after final; local evaluation stops splitting after Complete (`in_experiment=False`); whether the managed warehouse auto-connects on environment creation; how Usage counts events and users (still undefined on the [pricing page](https://flagsmith.com/pricing)).

Rule: do not claim anything that was not observed. Yajat posts any issue or comment himself (outward-facing; his call).

## 7. Optional second-track entry (area 5)

**Recommendation: no.**

What is allowed: rule 05 lets a project enter several tracks and be judged in each; the earlier Discord notes say it can win only one. Call It enters Tracks 1, 2 and 4 with one repo, so the pattern is accepted.

What Track 04 needs ([overview](https://www.wemakedevs.org/hackathons/flagsmith)): a skill that completes a whole Flagsmith job with the CLI, with token count judged, creative CLI use and production safety; the skill follows the [Agent Skills spec](https://agentskills.io/specification) (`SKILL.md` with `name` and `description`, under 500 lines, `skills-ref validate`). "Setting up an experiment and rolling out the winner" is on the organisers' idea list and Replay Lab already does exactly that through `flagsmith_setup.py` and scripts 40 and 41.

Why it still loses:

- **Cost:** writing the skill is about 1 to 1.5 h. Measuring tokens is the expensive part: it needs a fresh agent session driving a real sandbox Flagsmith environment end to end with the unverified CLI syntax, plus a rerun or two. Realistically 3 to 5 h and live-run risk on the same account, in the hours that the README and video need.
- **Competition:** Call It (nine-phase skill, four human gates, recorded runs with token counts), Interface Wars (255 trials with measured tokens: 20,329 input tokens for the skill arm), Turnout's experiment skill and about ten other skills (flag retirement, flag debt, incident triage, early access, safe rollout) are already further along. A hurried skill would not place.
- **Prize maths:** Track 04 is $500 and cannot be won in addition to Track 01. Even at a few percent chance it is worth a small fraction of the same hours spent on Track 01's $2,000.
- **Fit:** the skill would be a rewrite of the project's real story (replay) into a different one.

Track 02 (agent that works with Flagsmith, human approval) does not fit; Track 03 needs self-hosting (rejected in the earlier reports). If there is genuinely spare time at the very end, the right use is item 12 or item 13, not a new track.

## 8. Do-not-do list

- Do not change the hypothesis, metric, windows, variants, ranker or decision rule after the tag, and do not "tidy" PREREG after it beyond the deviations section.
- Do not put any new `.py` file into `replay_lab/` or `scripts/` after the tag. Use `tools/`, `examples/`, `app/`, `tests/` or the root, so `code_sha256` and `code_changed_since_prereg` stay clean.
- Do not add a Flagsmith-side second metric, a third arm, a bandit or adaptive weights, a second dataset, segment audiences, self-hosting, MCP or an AI agent.
- Do not enter Track 02, 03 or 04 with this project.
- Do not publish Pages from `/docs`, and do not make the repo public before scrubbing personal and strategy material and running a secrets scan.
- Do not install ffmpeg, Kap or gifski, or run any large download, without asking Yajat first.
- Do not claim the audit log shows anything unless the page is visibly populated (#9172).
- Do not file upstream issues or comments, push the tag, set repo topics or change repo visibility without Yajat's explicit go-ahead.
- Do not put any number in the README, page or video that the run did not produce, and do not say "live users", "Bayesian engine" or "proves it will work today".
- Do not name or criticise other entries.
- Do not spend the last two hours on features: reserve them for upload, link checks (logged out and on a phone), the submission form and a final README read.

## 9. Suggested order given about 16 hours

1. Now to about 07:00: CLI install, setup run, sandbox rehearsal (per `docs/RUNBOOK.md`), and the two pre-tag edits (items 6 and 7) with tests and `make all-dry`. Find the submission portal.
2. About 07:00 to 11:00: data, Day-0, fit, `04`, review PREREG, tag, push, capture the GitHub-side tag time (item 8), runs, analysis, evidence screenshots before Complete, ship.
3. About 11:00 to 15:00: `tools/reproduce.py`, balance table and "what would close it" (items 3 and 5), README (item 1), record the video footage and narration (item 2).
4. About 15:00 to 18:00: judge page if on schedule (item 9), findings doc (item 4), scrub, make the repo public, set topics, upload the video, check links logged out and on a phone, submit with margin.
5. Only after submission: item 12 or 13, or filing upstream comments.

## 10. Sources

Hackathon pages:
- Overview and tracks: https://www.wemakedevs.org/hackathons/flagsmith
- Rules (rule 05 multi-track, rule 8 deliverables): https://www.wemakedevs.org/hackathons/flagsmith/rules
- Resources: https://www.wemakedevs.org/hackathons/flagsmith/resources
- Schedule: https://www.wemakedevs.org/hackathons/flagsmith/schedule
- How to Win Toggle Wars: https://github.com/WeMakeDevs/blogs/blob/main/posts/how-to-win-toggle-wars.md
- How to run a real A/B test with Flagsmith Experimentation: https://www.wemakedevs.org/blogs/how-to-run-a-real-ab-test-with-flagsmith-experimentation

Flagsmith docs, pricing and source:
- Pricing and free plan: https://flagsmith.com/pricing
- Audit logs: https://docs.flagsmith.com/administration-and-security/governance-and-compliance/audit-logs
- Code references: https://docs.flagsmith.com/managing-flags/code-references
- Analyse an experiment: https://docs.flagsmith.com/experimentation/analyse-an-experiment
- Set up with a coding agent: https://docs.flagsmith.com/experimentation/set-up-with-a-coding-agent
- CLI docs: https://docs.flagsmith.com/integrating-with-flagsmith/CLI
- CLI source (`evaluate` with alias `eval`, `-i/--identity`): https://github.com/Flagsmith/flagsmith-cli/blob/main/internal/cmd/evaluate.go
- Experiment and metric models (`ExperimentMetric.expected_direction`, several metrics per experiment): https://github.com/Flagsmith/flagsmith/blob/main/api/experimentation/models.py
- Issues: https://github.com/Flagsmith/flagsmith/issues/9172 , /9166 , /9164 , /9158 , /9154 , /9135 , /9133 , /9128 , /9170
- Agent Skills specification: https://agentskills.io/specification
- GitHub Pages: https://docs.github.com/en/pages/getting-started-with-github-pages/creating-a-github-pages-site
- Screen Studio: https://screen.studio/

Competitor and example repos read today:
- https://github.com/tharunkumardeveloper/turnout
- https://github.com/autumnmoon17/call-it
- https://github.com/Daimx1214/verdict
- https://github.com/Delta17920/intent
- https://github.com/vivekyarra/prompt-vs-skill
- https://github.com/PDGamerSG/interface-wars
- https://github.com/ayush00git/notary
- https://github.com/lgoyal6/flagsmith-warehouse-parity
- https://github.com/saanvikrishna/flagsmith-early-access

Caveats:
- Several web pages were read through a summarising fetch tool; recheck exact wording on the page before quoting (especially the rules).
- Competitor counts are lower bounds and the freshest search results were about 5 hours old at the time of reading.
- I did not run any code, any Flagsmith call, or any GitHub write. The GitHub events API behaviour in item 8, the README attachment trick in section 2.5, Cloud Free audit-log visibility and Cloud Free usage counting are all unverified and flagged as such.
- Gain and effort figures are judgement, not measurement.
