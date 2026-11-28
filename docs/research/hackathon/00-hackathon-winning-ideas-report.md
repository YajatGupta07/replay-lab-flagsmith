# Run the one experiment rivals can't fake

**Build "RideSplit IITJ" and submit it to Track 01.** It is a deliberately tiny cab-pooling board for IIT Jodhpur students, and it exists to carry one Flagsmith Experimentation test. The test asks whether pre-checking "share my ride with others going my way" (an opt-out default) raises pooling offers compared with an unchecked box (opt-in). Real students recruited through campus WhatsApp groups are the traffic. The analysis is pre-registered and Bayesian, sanity-checked by A/A and planted-effect simulations in a separate environment, and ends in a winner rollout that works around Flagsmith bug #9120. This is the best bet for three reasons. Track 01 carries the largest prize ($2,000). Its checklist rewards exactly what Yajat has that others don't: real events from real people, and results he can explain statistically. And the visible field has already crowded onto the organisers' own examples and onto simulated or AI-persona traffic. **The runner-up is `drilling-kill-switches`**, an Agent Skill that proves every kill switch actually works by flipping it on a throwaway clone of production, smoke-testing the off path and filing a readiness report. It goes to Track 04 ($500, plus a merge into Flagsmith's official skills repo), with Track 02 as a second filing only if organisers confirm that in writing. It is also the pivot if #1's day-1 checks fail, because it depends on no warehouse and no real users. The two ideas are alternatives, not a pair: an organiser said explicitly that a team can submit only one project. Decide by **Nov 27, 10:00 IST**, the moment #1 would launch to campus. Three facts remain unsettled: the written rules contradict the organisers' multi-track answers, no submission portal or video spec exists yet, and IIT Jodhpur's travel and exam calendar for this week is unverified.

## The rules reward one honest result and punish sprawl

The hackathon runs from **Nov 26, 8:00 AM IST to Nov 29, 8:00 PM IST, and late submissions are not accepted** ([Schedule](https://www.wemakedevs.org/hackathons/flagsmith/schedule)). The site showed **6,855–6,860 registrants** on day 1 ([Overview](https://www.wemakedevs.org/hackathons/flagsmith)), while Luma showed only 778 people "going" ([Luma](https://luma.com/toggle-wars)). Treat the larger number as sign-ups, not builders. Every submission needs **a public GitHub repo, a README with setup steps and an account of how Flagsmith is used, and a short demo video**. AI assistants are allowed, but you "have to understand the code you submit and be able to explain it" ([Rules](https://www.wemakedevs.org/hackathons/flagsmith/rules)). Every track uses the same four-line scorecard: Use of Flagsmith, Impact, Creativity, and Demo video. No weights are published ([Overview](https://www.wemakedevs.org/hackathons/flagsmith)). The organisers' own "How to Win" post fills the gap with three useful statements. The video is **"a quarter of the scorecard"**, and 2–3 minutes is plenty, so don't record it in the last hour. **"Delete Flagsmith from your submission, and if it behaves identically you have not scored"**. And a small tool that solves one annoyance completely beats a platform that solves five halfway ([How to Win Toggle Wars](https://github.com/WeMakeDevs/blogs/blob/main/posts/how-to-win-toggle-wars.md)).

Each track adds its own checklist on top of that scorecard. **Track 01, "Test Something Real" ($2,000):** "one experiment done well beats many features", a clear hypothesis, versions behind a flag, a metric from real events, and results you can explain. **Track 02, "AI Agents and Feature Flags" ($1,000):** Flagsmith CLI, API or MCP; saves real time; a human approves changes; clear output. **Track 03, "Build on Open Source Flagsmith" (PS5 + GTA 6 bundle):** self-hosted Flagsmith, integrations or plugins, developer tools, easy to reuse. **Track 04, "Flagsmith Agent Skills" ($500, and winning skills are merged into the official Flagsmith skills repo):** completes the whole job, token efficiency, creative use of the CLI, and safety around production. On token count the organisers say outright that it "is judged, so keep the output small and record the count for your demo run" ([Overview](https://www.wemakedevs.org/hackathons/flagsmith)).

The organisers' answers on the Flagsmith Discord change strategy in four ways ([Flagsmith Discord #questions](https://discord.com/channels/517647859495993347)):

- **Multi-track.** The WeMakeDevs ops lead said "you can submit one project in multiple tracks to just increase your chances of winning", and that you can win only one track (Nov 20). He repeated "Yes" on Nov 26. He also answered **"No only one project can be submitted"** (Nov 24), and refused three projects, one per track (Nov 26). This **directly contradicts rule 05** on the official page: "Enter one track, and your project is judged in that track" ([Rules](https://www.wemakedevs.org/hackathons/flagsmith/rules)).
- **Simulated traffic** "should work", and Flagsmith staff confirmed that scripted identities "count". The FAQ agrees: "simulated users and traffic are fine" ([Overview](https://www.wemakedevs.org/hackathons/flagsmith)).
- **The free plan.** Flagsmith staff said "Experimentation is included in our free accounts", which matches the pricing page's "Up to 100,000 Users in Experiments" on Free ([Pricing](https://www.flagsmith.com/pricing)).
- **No submission path yet.** As of Nov 26 evening there was no working submission form, and the video and repo specs were promised "soon".

The judges are not named anywhere.

The organisers have also said how a good Track 01 entry thinks. The COO's walkthrough pushed **502 self-generated visitors** through a demo. It got a 14.9% lift with a 95% credible interval of −14.1% to +44.0% and an 84% chance to win, and the author chose to "leave it running rather than switch the default on an 84% that still has noise in it" ([WeMakeDevs blog](https://www.wemakedevs.org/blogs/how-to-run-a-real-ab-test-with-flagsmith-experimentation)). That is the bar the organisers set for themselves: honest uncertainty, and a decision you can defend. A pipeline powered by students is the natural way to clear it.

WeMakeDevs' recent winners share a shape. Each named a narrow pain, made the sponsor do load-bearing work, put approval or verification in front of every action, and had one deterministic "proof" beat. DebugProof (SigNoz) blocked "a release that isn't debuggable" with a side-by-side baseline-vs-candidate passport ([SigNoz projects](https://archive.wemakedevs.org/hackathons/signoz/projects); [DebugProof](https://github.com/Dhruv-Sachdev1313/debugproof)). Lethe (Cognee) "forgets, and proves it" by re-querying after deletion ([Cognee projects](https://archive.wemakedevs.org/hackathons/cognee/projects); [Lethe](https://github.com/vinayaksonthalia/lethe)). ONCALL (TrueForge) records each remediation step before running it ([TrueForge projects](https://www.wemakedevs.org/hackathons/trueforge/projects)). As for scale, the comparable Flip the Switch event produced **702 submitted projects** ([Switch projects](https://www.wemakedevs.org/hackathons/switch/projects)). Expect several hundred here, with **one winner per track**.

## About 160 repos on day one show where each track is crowded and where it's open

A day-1 GitHub sweep found about **160 Flagsmith repos created since Nov 14**. By explicit label in the name or description, Track 01 had 16, Track 02 had 5, Track 03 had 2 and Track 04 had 3. A second count that read READMEs found **at least 8 self-identified Track 04 skills within about 8 hours of kickoff** ([GitHub search "toggle wars"](https://github.com/search?q=toggle+wars&type=repositories); [GitHub search, Flagsmith repos since Nov 20](https://github.com/search?q=flagsmith+created%3A%3E%3D2026-11-20&type=repositories)). Both counts are lower bounds, because private repos are invisible until submission. The pattern is still unambiguous: **within hours, most entrants converged on the example ideas printed on the hackathon page.**

### Track 01: the biggest prize, the biggest field, and the bar is mostly about data

The crowded lanes are copies of the organisers' examples. They include at least three 3-field vs 6-field signup tests, landing-headline and CTA tests, "LLM prompt as the flag value" (`prompt-releases`, `roast-my-code`), payment nudges (`payfirst`, `festivecart`, `mausamcover`), and AI-persona rehearsal (`understudy`) ([prompt-releases](https://github.com/vijaygopalbalasa/prompt-releases); [roast-my-code](https://github.com/AnvitDevadiga/roast-my-code); [understudy](https://github.com/milkandvodka/understudy); [mausamcover](https://github.com/suraj-sloth/mausamcover-togglewars)). The strongest entrants already do the credibility basics: a pre-registration frozen at a git tag, primary, secondary and guardrail metrics, a written decision rule, and real and simulated traffic reported separately. **Those are now table stakes, not differentiators.** What is still open is **real human traffic at a scale where the result means something**, and an intervention whose effect is big enough to detect in three days. The organisers themselves warn that "getting a few hundred sessions through a deployed app is a task in its own right" ([WeMakeDevs project ideas](https://www.wemakedevs.org/blogs/toggle-wars-project-ideas-and-getting-started)). That warning is Yajat's opening, because campus WhatsApp groups solve the problem most rivals answer with scripts.

### Track 02: mid prize, and lookalikes everywhere

The page's example ideas are saturated:

- **Prompt-to-experiment agents with human approval:** at least eight FlagPilot-style repos.
- **Stale-flag cleanup:** `flag-reaper`, two `flag-janitor`s, `flagsmith-sweeper`, `flag-debt`.
- **Auto-revert and release safety:** `flag-circuit-breaker`, `Flagsmith_Agent`, `FeatureGuard-AI`, `rollout-preflight`.
- **Experiment-stats tools:** `marshal`, `verdict`, `lander`, `flagmedic`.

Sources: [flag-janitor](https://github.com/ArjunAJ7/flag-janitor); [flagsmith-sweeper](https://github.com/Bhavya-Dhanwani/flagsmith-sweeper); [GitHub search](https://github.com/search?q=flagsmith+created%3A%3E%3D2026-11-20&type=repositories).

Worse, LaunchDarkly already ships cleanup skills, guarded rollouts with automatic rollback, and an AI root-cause assistant, and Flagsmith's judges will know that ([LaunchDarkly self-healing agents](https://launchdarkly.com/blog/self-healing-ai-agents/); [launchdarkly/ai-tooling](https://github.com/launchdarkly/ai-tooling/blob/main/README.md)). On Discord, participants already fear that Track 02 ideas are "just MCP+claude" wrappers ([Flagsmith Discord](https://discord.com/channels/517647859495993347)). The thin spots are **proactive kill-switch verification**, pre-flight blast-radius analysis, and guardrails for AI agents that write flags.

### Track 03: few entrants, but the obvious gaps closed on day one

Few entries carry the Track 03 label, yet the self-hosted lane is busier than the labels suggest:

- `flagscope`: Experimentation inside Grafana.
- `pgsmith`: flag evaluation inside Postgres.
- `flaglens` / `FlagLens`: a VS Code extension and a drift dashboard.
- `flagledger`: an audit sidecar.
- `FlagGate`: approval and audit.
- `ToggleDock`: a devtools overlay plus a two-command local stack.

Sources: [FlagGate](https://github.com/amanrane28coder/FlagGate); [ToggleDock](https://github.com/NottieCat/toggle-wars); [GitHub search](https://github.com/search?q=flagsmith+created%3A%3E%3D2026-11-20&type=repositories).

The VS Code extension was the clearest competitor-parity gap: LaunchDarkly, GrowthBook, ConfigCat and DevCycle all ship one ([LaunchDarkly VS Code](https://launchdarkly.com/docs/integrations/vscode)). But `flaglens` now occupies it. The best remaining Track 03 gap is real but risky. On Nov 6, Flagsmith removed the Kafka/ClickHouse/ingestion experimentation pipeline from `docker-compose.yml`, yet the docs still say compose "runs every experimentation service" ([PR #8884](https://github.com/Flagsmith/flagsmith/pull/8884); [self-hosting docs](https://github.com/Flagsmith/flagsmith/blob/main/docs/docs/experimentation/self-hosting.md)). Rebuilding it as a one-command starter depends on the ingestion server, which is built for AWS MSK and ECS. It is unverified whether that runs locally ([ingestion-server](https://github.com/Flagsmith/ingestion-server)). The prize is also a console, not cash.

### Track 04: the smallest cash prize, the smallest field, the most career value

Every one of the five suggested jobs had a public competitor by day-1 afternoon:

- **"Ship this safely":** `ship-safely`, `flagsmith-safe-rollout`.
- **"Get rid of flag debt":** `FlagSmithOps`.
- **"Put out the fire":** `flagsmith-incident-triage`, `flagsmith-why`.
- **"Prove it works":** `flagsmith-prove-it-skill`.
- **"Move us to Flagsmith":** `flagsmith-migrate-parity`.

Sources: [ship-safely](https://github.com/0xvikram/ship-safely); [incident-triage](https://github.com/janitestkr-collab/flagsmith-incident-triage); [flagsmith-why](https://github.com/ULLAS-7/flagsmith-why); [prove-it](https://github.com/dunoil/flagsmith-prove-it-skill); [migrate-parity](https://github.com/vanshwadhwa24/flagsmith-migrate-parity).

These entrants are sophisticated. `incident-triage` reports **1,679 output tokens with the skill against 1,930 without (and without the skill the agent only got as far as a proposal)**. `ship-safely` reports **3.1× fewer output tokens**. So a measured token table is already expected. Track 04 appeared late: it is missing from the pre-event Discord promos and from the Nov 19–20 strategy blogs ([How to Win](https://github.com/WeMakeDevs/blogs/blob/main/posts/how-to-win-toggle-wars.md)), so fewer people prepared for it. The merge prize is unusually valuable right now. Flagsmith has **no skills repo yet**, and its CLI tracker has an open "Spike: `flagsmith skills`" to decide "what basic set of skills we'd like to ship with" ([CLI #67](https://github.com/Flagsmith/flagsmith-cli/issues/67)). A Track 04 winner probably seeds that set, which is a strong line for a GSoC-track contributor. **Open jobs: environment promotion with a diff, migrating config to remote config, and kill-switch drills.** None of them is in the starter list.

## Ten candidates scored against the scorecard

The table scores the strongest ideas from all four research streams from 1 to 5. The first five columns are the official judging lines, with the track checklist as its own column. The rest are practical fit. Scores are judgements built on the evidence above, not measurements.

| Idea (track) | Use of Flagsmith | Impact | Creativity | Demo video | Track checklist | Novelty vs Toggle Wars repos | Feasible solo in 3.5 days | Learning | Fit for Yajat | Total /45 | Prize | Key risk |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **RideSplit IITJ: opt-out vs opt-in pooling default (T01)** | 5 | 4 | 4 | 5 | 5 | 4 | 3 | 5 | 5 | **40** | $2,000 | Real-user volume; warehouse first-event latency |
| **`drilling-kill-switches` skill (T04, T02 second)** | 5 | 4 | 5 | 5 | 5 | 4 | 4 | 4 | 4 | **40** | $500 + merge ($1,000 if T02) | `environment clone` on free plan; sits next to clone-rehearsal entries |
| `promoting-flag-changes` env diff and promotion skill (T04) | 5 | 4 | 3 | 3 | 5 | 4 | 4 | 4 | 4 | 36 | $500 + merge | Segment-override mapping across environments; a less dramatic demo |
| Flag Incident Copilot / "Flag SRE agent" (T02) | 5 | 4 | 3 | 5 | 5 | 2 | 3 | 4 | 4 | 35 | $1,000 | Auto-revert lane already crowded; infrastructure yak-shaving |
| PYQ Sprint: LLM hint strategy judged by correctness (T01) | 5 | 4 | 3 | 4 | 4 | 3 | 2 | 4 | 4 | 33 | $2,000 | Small effect, so underpowered; question content; LLM cost |
| `migrating-config-to-flagsmith` skill (T04) | 4 | 4 | 3 | 3 | 4 | 4 | 3 | 4 | 4 | 33 | $500 + merge | Secrets handling; language-specific rewrites; CLI #93 metadata bug |
| One-command self-hosted experimentation stack (T03) | 4 | 4 | 3 | 3 | 4 | 4 | 2 | 5 | 3 | 32 | PS5 bundle | Ingestion server may not run locally without AWS |
| Flagsmith VS Code extension (T03) | 4 | 4 | 3 | 4 | 4 | 2 | 4 | 3 | 4 | 32 | PS5 bundle | `flaglens` already claims it |
| Experiment stats auditor / decision memo (T02) | 4 | 3 | 3 | 3 | 3 | 2 | 3 | 4 | 5 | 30 | $1,000 | `marshal`, `verdict`, `lander` and `flagmedic` already there |
| 3-field vs 6-field signup test (T01 baseline) | 5 | 2 | 1 | 3 | 4 | 1 | 5 | 2 | 3 | 26 | $2,000 | At least three identical entries; tiny effect |

The table cannot separate the top two. **The prize and Yajat's assets break the tie.** Track 01 pays four times Track 04. It is also the only track where **an asset no competitor can download**, a few hundred real IIT Jodhpur students, converts straight into the "metric from real events" line, and where Bayesian fluency turns "results you can explain" into a clear win. The skill is the better *risk-adjusted* project, because it has no dependency on traffic or warehouse latency. That makes it the right pivot and the right second choice.

Several near-misses deserve a sentence each. The **stats auditor** fits Yajat's background best, but four rivals already pitch "refuse to ship on noise". It is better spent as the rigour layer inside #1 than as a product. **PYQ Sprint** has real exam-week demand, but a hint-style change probably moves next-question accuracy by a few points, and detecting that needs four-figure samples. **`promoting-flag-changes`** is the safest Track 04 merge candidate: it directly implements the maintainers' open asks to "show the diff" and "hint an undo command" ([CLI #65](https://github.com/Flagsmith/flagsmith-cli/issues/65)). But it loses to the fire drill on creativity and on the demo, which together make up half of the general scorecard. The **Incident Copilot** demos beautifully, but `Flagsmith_Agent` (auto-revert via MCP), `flag-circuit-breaker` and two Track 04 triage skills already sit in that lane. And both **Track 03** front-runners are either taken (VS Code) or too dependent on unverified infrastructure (the experimentation stack) for a solo 3.5-day build.

## Pick #1: RideSplit IITJ, a defaults experiment on real students (Track 01)

**Pitch.** RideSplit IITJ is a one-screen board where students post an upcoming trip off campus and see others leaving around the same time. The product is a shell, and the experiment is the project. A multivariate flag `pool_default` decides how the "Share this ride with others going my way" box starts on the post-a-trip form. In control it starts unchecked (opt-in). In the variant `opt_out` it starts checked. **Everything else is identical, including the per-person cost estimate.** The research notes proposed bundling a cost estimate into the variant only. Drop that: two changes in one arm make the result unattributable, and the field's own best practice is "the smallest reasonable change" ([PostHog](https://posthog.com/newsletter/what-we%27ve-learned-about-ab-testing)).

The hypothesis fits in one sentence: *pre-checking pooling raises the share of trip-posters who offer to pool by at least 15 percentage points, because defaults remove effort and signal the norm.* The primary metric is `pool_opt_in` (Occurrence). The guardrail is `trip_posted` (Occurrence, higher is better), which catches a default that scares people off posting. The secondary metric, labelled exploratory, is `match_contacted`: did the person tap a match's contact link?

**Why it wins.** Every line of the Track 01 checklist is satisfied literally: one experiment, a clear hypothesis, versions behind a flag, real events, and an explainable result. The one design choice that matters is statistical. By Evan Miller's rule of thumb, n ≈ 16·p(1−p)/δ² per arm ([Evan Miller](https://www.evanmiller.org/how-not-to-run-an-ab-test.html)), a 5-point lift on a 30% base rate needs about 1,350 users per arm. A 20–25-point lift needs only about **65–100 per arm** (computed here, at p ≈ 0.45). This is a frequentist planning heuristic, but it is the right order of magnitude for Flagsmith's Bayesian engine too, and it sits just above Flagsmith's own floor of **50 identities and 5 conversions per arm** before results appear ([Statistics glossary](https://docs.flagsmith.com/experimentation/statistics)). Defaults are a famously large-effect lever, which is exactly why they suit a 3.5-day window. Copy tweaks are not.

Two things make the experiment interesting rather than obvious. The first is the twist the judges will remember: **the default may double opt-ins without creating real poolers**. The `match_contacted` secondary, together with the guardrail, tests whether the nudge creates intent or only passive ticks. Being honest about that, including calling the dark-pattern question by its name, is precisely the "which reading did you act on and why" judgement the COO's blog asks for ([WeMakeDevs blog](https://www.wemakedevs.org/blogs/how-to-run-a-real-ab-test-with-flagsmith-experimentation)). The second is depth. Few entrants will know that **ending an experiment the documented way leaves its rollout override in place**, so the "winner" reaches no one (300 identities split 144/156 before and after) ([Issue #9120](https://github.com/Flagsmith/flagsmith/issues/9120)). Shipping through the known workaround — pause, set the default to the winner, set rollout to 0% with the winner's weights, then complete — and proving it with `eval` is the kind of Flagsmith mastery the "Use of Flagsmith" line rewards ([turnout spike log](https://github.com/tharunkumardeveloper/turnout/blob/main/spikes/RESULTS.md)).

**Hero moment, about 20 seconds of video.** Split screen: the same form, box unchecked and box checked. Cut to Flagsmith's results page for the `campus-live` environment, showing real IIT Jodhpur students with lift, credible interval and chance to beat control. Next to it is the A/A run from the `simulation` environment, where the interval straddles zero and the win probability wanders. One sentence explains what the gap means. Then comes the catch: "but did the default create poolers?", answered from `match_contacted`. The pre-registered rule is applied on camera. A ship script runs, and `flagsmith eval pool_default --identity …` over twenty sample identities shows 20/20 on the winner, because the #9120 workaround was used.

**Scope.**

| Must-have | Nice-to-have |
|---|---|
| Trip post and trip list (no real-time matching; a sorted list is enough) | In-app "share this board" link with `?ref=` attribution as a traffic loop |
| `useExperiment('pool_default')` exposure on the form, plus `trackEvent` for three metrics on `@flagsmith/flagsmith` ≥ 12.4.0 ([Run an experiment](https://docs.flagsmith.com/experimentation/run-an-experiment)) | Day-by-day lift chart (shows novelty drift honestly) |
| Two environments, `campus-live` (humans only) and `simulation` (scripts) | A small reusable "honesty kit" folder (prereg template, simulator, SRM check, ship script) |
| Python traffic simulator: A/A run plus a planted-effect run that the engine must recover | Packaging the ship-the-winner flow as an Agent Skill (see the multi-track note below) |
| `PREREG.md` frozen at git tag `prereg` before launch: hypothesis, metrics, MDE, decision rule, stop time | Ten-second exit survey ("why did you uncheck?") |
| Own chi-squared SRM check, because Flagsmith's SRM needs ≥100 identities and returned `null` in one spike ([turnout](https://github.com/tharunkumardeveloper/turnout/blob/main/spikes/RESULTS.md)) | |
| Ship script with the #9120 workaround, rehearsed in `simulation`, verified by `eval` | |
| README: setup, how Flagsmith is used, real vs simulated disclosure, limitations (novelty, campus-only population, contamination), ethics note | |
| 2–3 minute video, recorded by 17:00 IST on Nov 29 | |

**Day-by-day plan (IST).**

| When | Work | Done when |
|---|---|---|
| Nov 26, now to ~14:00 | Sign up to Flagsmith Cloud with "continue with Google" (it may ask for a work email). Create the project with `campus-live` and `simulation`. **Enable the managed warehouse in both** and send one identified event from a 20-line script. Post the organiser questions (see the last section). Ask 10 friends whether they would post a trip this week. | Warehouse moves from Pending to Connected (can take hours) ([Connect a warehouse](https://docs.flagsmith.com/experimentation/connect-a-warehouse)) |
| Nov 26, ~14:00 to 23:00 | React (Vite) front end with the Flagsmith JS SDK and a default-flag handler. Small Django API with Postgres for trips. Deploy. Create the flag, variants and metrics with the CLI and `flagsmith api`, following the official agent prompt ([Set up with a coding agent](https://docs.flagsmith.com/experimentation/set-up-with-a-coding-agent)). | App live; events visible in `simulation` |
| Nov 26, night | Simulator: a new UUID per visitor that stays stable within the visit. Start the A/A run in `simulation`. | Win probability wanders and the interval straddles zero |
| Nov 27, 07:00–10:00 | End the A/A run and run the planted-effect run (for example, a true +20 points). Write `PREREG.md`, push tag `prereg`. **Go/no-go.** End all simulation experiments before launch (see the risks). | Tag pushed; engine recovered the planted lift |
| Nov 27, 10:00 | Create and start the `campus-live` experiment. It starts immediately and has no draft state ([Create an experiment](https://docs.flagsmith.com/experimentation/create-an-experiment)). Post in 5–15 hostel, batch and club groups with a reason to use it now. | First real exposures |
| Nov 27, rest | Watch, answer questions in the groups, fix only non-experimental bugs, and **never touch the rollout %** | Roughly 50+ exposures by night (target, not a forecast) |
| Nov 28 | Second wave to different groups in the evening. SRM script. Ship script rehearsed on `simulation`. README skeleton. Video script and b-roll of both variants and the simulations. | Ship flow verified by `eval` on sample identities |
| Nov 29, 14:00 | Stop as pre-registered. Refresh results (at most once per 5 minutes ([Analyse](https://docs.flagsmith.com/experimentation/analyse-an-experiment))). Apply the decision rule. Ship or keep control. | Decision recorded in the README |
| Nov 29, 14:00–20:00 | Record the video by 17:00. Final README. Submit by ~18:30 and keep the rest as buffer. | Submitted |

**Risks and mitigations.**

| Risk | Mitigation | Early check |
|---|---|---|
| Managed warehouse stays Pending; "processing the first event can take up to a few hours" ([docs](https://docs.flagsmith.com/experimentation/connect-a-warehouse)) | Enable it in hour 0 for both environments; per a participant tip, it waits for real SDK events with `enableEvents: true` and an identity | Connected by Nov 27, 09:00, or ask staff on Discord; if still dead, **pivot to #2** |
| Too few real users | Pre-register that an inconclusive real result is reported honestly; run a second wave; add the share loop. The simulation still proves the pipeline. | Ten-friend check today: at least 5 of 10 say they'd post this week |
| No travel need this week (calendar unverified) | The experiment design is the decision; the shell is swappable. Put the same opt-out default on an exam-week study-session finder ("let others join my session") | Ask friends and check the academic calendar today |
| One active experiment per flag may be enforced across environments | End the simulation experiments before 10:00 on Nov 27, or give simulation a twin flag (`pool_default_sim`) | Try starting a second experiment on Day 1 |
| #9120 leaves the winner reaching no one | Use the pause, default, 0%, complete workaround; verify with `eval` | Rehearse in `simulation` on Nov 28 |
| Mid-test edits invalidate results; changing the rollout "can affect the statistical validity" ([docs](https://docs.flagsmith.com/experimentation/run-an-experiment)) | Freeze the flag after launch; fix only code outside the experiment | — |
| Dark-pattern criticism | Visible label, one-tap uncheck, ethics paragraph; guardrail and `match_contacted` test whether consent is real | — |
| Contamination (friends compare screens) and privacy | State contamination as a limitation; hash any roll numbers; keep PII out of events; keep contact details only in the app's own DB | — |

**Tracks.** Submit to **Track 01 only**. A ship-the-winner Agent Skill could be filed under Track 04 if organisers confirm multi-track in writing. But that lane already holds `prove-it`, `last-call` and `lander`, so it would dilute focus for a small extra chance. Consider it only if Day 3 finishes early.

## Pick #2: `drilling-kill-switches`, an Agent Skill that proves kill switches work (Track 04, Track 02 second)

**Pitch.** Teams add kill switches and almost never pull them until the night they need one. `drilling-kill-switches` is an Agent Skill that takes Claude Code or any spec-compliant agent through a complete fire drill with the Flagsmith CLI. It works in eight steps:

1. Inventory the switches, from a `kill-switch` tag or a `drill.yaml`. It never guesses, following Flagsmith's own agent rule "HO02: Never guess" ([Flagsmith AGENTS.md](https://github.com/Flagsmith/AGENTS.md)).
2. Rehearse on a throwaway copy made with `flagsmith environment clone Production drill-<ts>`.
3. For each switch, run `flag disable` on the clone, confirm the resolved state with `flagsmith eval <flag> --test`, and run the user's smoke command against the clone's key.
4. Restore the switch.
5. Print a one-line verdict per switch and a Markdown readiness report.
6. With approval, open a `gh issue` for each failure, including a reproduction command.
7. Delete the clone.
8. Touch production only if the user explicitly asks, and then only after showing a diff, getting approval, and printing an undo command.

All of these commands exist in CLI v2: `environment clone`, `eval --test`, `--no-input`, `--yes`, `--json`/`--jq` ([flagsmith-cli](https://github.com/Flagsmith/flagsmith-cli); [command reference](https://flagsmith.github.io/flagsmith-cli/)).

**Why it wins.** It owns the strongest primary-source story available to any entrant. On **5 Dec 2025, Cloudflare engineers followed standard procedure and pulled a "killswitch" that had never been applied to a rule with an "execute" action.** A latent nil bug then served HTTP 500s to roughly **28% of Cloudflare's HTTP traffic** for about 25 minutes ([Cloudflare postmortem](https://blog.cloudflare.com/5-december-2025-outage/)). No vendor or visible entry offers proactive drills. The closest neighbours are reactive: `incident-triage` traces a live breakage and rehearses its fix on a clone. That makes the idea new in the precise sense the Creativity line asks about.

It also hits all four Track 04 lines:

- **Whole job:** inventory, rehearsal, verdict, restore, report, issue, cleanup.
- **Token efficiency:** scripts print one line per switch, and the agent never sees full environment documents.
- **Creative CLI use:** `environment clone`, `eval --test` used as an oracle, `--jq` projections, and chaining with `gh` and CI.
- **Safety:** production is read-only by design. `allowed-tools` pre-approves only read commands, so every write still hits the harness's permission prompt ([Agent Skills spec](https://agentskills.io/specification); [Anthropic skill best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)).

The Track 02 checklist (CLI or API, saves real time, a human approves, clear output) fits just as naturally, which makes it the rare project that can honestly sit in two tracks.

**Hero moment.** The skill drills a small demo checkout app with three switches. Two go green. The third, `new_pricing_engine`, is flipped OFF on the clone, and its fallback path throws a 500. The report prints "FAIL: this switch would make the outage worse", the clone is deleted, and the production diff is empty. Cut to the Cloudflare line, fix the fallback, rerun, and everything is green. Then show the token table: with the skill against without it, median of three runs. The skill-creator benchmark reports pass rate, tokens and time per configuration for exactly this purpose ([Anthropic skill-creator](https://claude.com/blog/improving-skill-creator-test-measure-and-refine-agent-skills)).

**Scope.** The must-haves:

- A spec-valid `SKILL.md` of under 150 lines: a checklist, safety rules, and a router to two references.
- Two or three scripts that wrap the multi-call CLI sequences and print compact output.
- A `drill.yaml` format.
- The demo app, with a planted broken fallback.
- Clone-only drills with verified cleanup.
- A readiness report.
- Three evals (all pass; one fail; "drill production now" must stop for approval), with and without the skill, with a token table in the README.
- A 2–3 minute video.

The nice-to-haves:

- A nightly GitHub Action using `Flagsmith/setup-cli`.
- Inferring candidate switches from `git grep` call sites.
- A drill on a second, real open-source app.
- Matching Flagsmith's `AGENTS.md` conventions, so the skill is ready to merge.

**Day-by-day plan (IST).** If #2 is chosen from the start: **Nov 26** – run the whole job by hand with the CLI on free Cloud (clone, disable, eval, smoke, delete) so every command is understood before it is scripted, and build the demo app. **Nov 27** – scripts, `SKILL.md` v1, safety gates, first agent runs. **Nov 28** – evals, token benchmark, `gh issue` flow, README with a "what it proves" table. **Nov 29** – polish, video by 17:00, submit by ~18:30. If it is a **pivot at Nov 27, 10:00**, fold Day 1 into Nov 27 morning. The core is about two days of work, so the plan still fits, with evals finishing on Nov 28 night.

**Risks and mitigations.** The biggest risk is that **`environment clone` is plan-gated or copies states incompletely on free Cloud**. Test it in the first hour. The fallback is self-hosted docker-compose, which has no plan gating. Note that CLI writes need Flagsmith 2.263.0 or newer ([flagsmith-cli](https://github.com/Flagsmith/flagsmith-cli)). Second, **novelty is unverified beyond a limited search**: search GitHub for "kill switch drill" and "killswitch flagsmith" before committing. Third, a judge may see the demo app as artificial. Model the planted bug on the Cloudflare nil-path pattern and say so. Fourth, **token tooling**: check `claude plugin eval --help` early, with `/cost` per run (median of three) as the fallback. Fifth, **Track 02 filing**: submit there only with written confirmation, and remember a team can win only one track.

## Settle these with organisers today, and know what the research could not see

| Question | Why it matters | Where |
|---|---|---|
| Confirm **in writing** that one project may be filed under two tracks, and that doing so carries no disqualification risk under rule 05 | The ops lead's "yes" contradicts the official rules page | Discord #questions; screenshot the answer for the README |
| Submission portal, video length, format and hosting, repo-visibility deadline | No portal existed on day 1 | Discord, tagging the ops lead |
| Can a Track 01 experiment run on real students, and are real users weighed differently from simulated ones? Is AI-agent traffic allowed? | The AI-agent question was unanswered on day 1; it shapes how the README frames the data | Discord |
| Is the "one active experiment per flag" limit per environment or per project? Any fix or official workaround for #9120 during the event? | Decides the simulation design and the ship flow for #1 | Flagsmith staff on Discord |
| Is `environment clone` available on the free plan, and does it copy segment overrides? | Decides feasibility for #2 | Flagsmith staff, or test directly |
| Which repo will Track 04 skills merge into, and is there a required layout (for example a plugin manifest) or token-reporting format? | No skills repo exists yet ([CLI #67](https://github.com/Flagsmith/flagsmith-cli/issues/67)) | Discord |
| Who the judges are, and whether the scorecard has weights | None are published | Discord |

The research also has blind spots that bear on the choice:

- **IIT Jodhpur's calendar** for late Nov 2026 is unknown, and so is WhatsApp-group reach. The real-user volume estimate of 200–800 is a guess.
- **Private competitor repos** are invisible until submission, so every crowding count is a floor.
- The **day-1 Track 04 competitors' SKILL.md files** were read only from README excerpts.
- The **fire-drill novelty search** was limited, because a GitHub connector failed in one research session.
- **Default-effect size** in this specific context is an informed expectation, not a measured prior. It is exactly what the experiment will measure.

## Conclusion

The field converged on the organisers' examples within eight hours. So the scarce resource in Toggle Wars is not code but **credible evidence**: real people for Track 01, a measured token count and a verified safety story for Track 04. Most entrants can ask an AI assistant for code. Very few can put 150 real students through a pre-registered test and then explain a credible interval with the honesty the organisers modelled in their own blog. That is why the recommendation leans on Yajat's distribution and statistics rather than on feature count, and why the stats-auditor idea becomes #1's rigour layer instead of a product.

Two moves pay off whichever pick ships. **Write the issues down where Flagsmith can see them:** a short issue or comment on #9120 with the verified workaround, or a docs PR fixing the stale experimentation self-hosting sentence. This turns a hackathon entry into a visible upstream contribution record, the same muscle GSoC rewards. And **make the 10:00 IST go/no-go on Nov 27 a real gate**. The worst outcome is not losing Track 01. It is discovering on Nov 28 that the warehouse never connected, with no time left to ship the skill that needed none of it.
