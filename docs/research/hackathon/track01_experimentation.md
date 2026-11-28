# Toggle Wars Track 01 ("Test Something Real"): Flagsmith Experimentation fact base and winning-project ideas

Research date: 2026-11-26 (hacking window opened 8 AM IST today). All facts are cited; anything uncited is in Inferences or Gaps.

## Q1. What exactly do the hackathon and Track 01 ask for, and how is it judged?

### Takeaway
Track 01 rewards one tightly designed experiment, with real events and an explanation you can defend, over app size. Judging uses four general criteria (Use of Flagsmith, Impact, Creativity, Demo video) with no published weights. Simulated traffic is explicitly allowed.

### Cited Findings
- Dates: hacking runs 8:00 AM IST Nov 26 to 8:00 PM IST Nov 29, 2026. No late submissions. You may start building with Flagsmith before the event. — [Rules](https://www.wemakedevs.org/hackathons/flagsmith/rules)
- Teams of 1–4. One project, entered in one track and judged only in that track. AI coding assistants are allowed, but "you must understand the submitted code and be able to explain it." — [Rules](https://www.wemakedevs.org/hackathons/flagsmith/rules)
- Submission requires a public GitHub repo, a README with setup steps and an explanation of how Flagsmith is used, and a short demo video of the working project. — [Rules](https://www.wemakedevs.org/hackathons/flagsmith/rules)
- Track 01 is worth $2,000 cash. The tagline is "The experiment is what counts, not the size of the app." The track criteria are: "One experiment done well beats many features", a clear hypothesis, versions behind a flag, a metric from real events, and results you can explain. — [Hackathon page](https://www.wemakedevs.org/hackathons/flagsmith)
- Other prizes: Track 02 (AI agents, $1,000), Track 03 (open-source self-host, PS5 + GTA 6), Track 04 ($500), and AirPods for a random person who stars Flagsmith on GitHub. — [Hackathon page](https://www.wemakedevs.org/hackathons/flagsmith)
- General scorecard (no weights published): (1) Use of Flagsmith: is it core, and do the flags or experiments do real work? (2) Impact: does it solve a real problem that developers or teams would use? (3) Creativity: is the idea new, or a familiar idea applied in a new way? (4) Demo video: does it show the problem, the build, and where Flagsmith fits? — [Hackathon page](https://www.wemakedevs.org/hackathons/flagsmith)
- FAQ: "simulated users and traffic are fine", so you can script visits and events. — [Hackathon page](https://www.wemakedevs.org/hackathons/flagsmith)
- The official WeMakeDevs explainer summarises what judges want: "a clear question, both versions behind a flag, a metric fed by real events, and results you can explain." It also says judges look at whether you can explain which reading of the result you acted on and why. — [WeMakeDevs blog: How to Run a Real A/B Test](https://www.wemakedevs.org/blogs/how-to-run-a-real-ab-test-with-flagsmith-experimentation)
- The organisers' idea list is deliberately small: pricing-page headline, a 3-step wizard vs one long form, "Copy" vs "Copy snippet" on docs, gallery-first vs reviews-first, invite-button wording, and empty-state prompts. "The build is a day, the instrumentation is an afternoon." Narrow questions are preferred: "does a three-step wizard get more completed signups than one long form", not "does our onboarding work". — [WeMakeDevs: Project Ideas & Getting Started](https://www.wemakedevs.org/blogs/toggle-wars-project-ideas-and-getting-started)
- The organisers' warning on traffic: "Getting a few hundred sessions through a deployed app is a task in its own right." They recommend running an A/A test to see the noise. — [WeMakeDevs: Project Ideas](https://www.wemakedevs.org/blogs/toggle-wars-project-ideas-and-getting-started)

### Inferences
- With no published weights, "Impact" and "Creativity" are where entries will be separated. Most entrants will meet the track's must-haves (flag, metric, explanation) because the official blog spells them out.
- Real human traffic is the clearest differentiator open to Yajat. The organisers expect most people to struggle to get a few hundred sessions, and most visible competitor repos rely on simulated or AI-persona traffic (see Q3).

### Gaps
- No weights or point values per criterion were found.
- The rules page does not define "pre-existing code". One competitor openly builds on an app that existed before the event and marks the first commit as the boundary ([heirloom-toggle-wars](https://github.com/TUMO-MOGAME/heirloom-toggle-wars)). Whether judges penalise that is unknown.

## Q2. How does Flagsmith Experimentation (beta) work today, and what are the limits, latency, plans and bugs?

### Takeaway
It is an end-to-end pipeline: a multivariate flag serves the variants, the SDK sends exposure and conversion events to a warehouse, and a Bayesian engine reports lift, a 95% credible interval and chance to beat control. On Cloud, the managed Flagsmith warehouse is a one-click enable. Bring-your-own warehouses need Scale-Up or above on Cloud but are free when self-hosted. The biggest operational risks in a 3.5-day window are first-event processing ("can take up to a few hours"), silently dropped events, and a known bug where ending an experiment doesn't roll out the winner.

### Cited Findings

**Architecture and flow**
- It is in beta and scoped to an environment. Flow: connect a warehouse (once per environment), create metrics, create an experiment on a multivariate flag (rollout %, split, primary metric), instrument with the SDKs, then read lift, credible interval and win probability, and roll out the winner. — [Experimentation overview](https://docs.flagsmith.com/experimentation)
- Event-capable SDKs and minimum versions: JS/React `@flagsmith/flagsmith` 12.4.0+, Python `flagsmith` 6.3.0+, Java 8.2.0+, Node `@flagsmith/nodejs` 9.1.0+ (the old `flagsmith-nodejs` package can't send events), Go `flagsmith-go-client/v5` v5.3.0+, Flutter 6.2.0+. — [Set up with a coding agent (docs source)](https://github.com/Flagsmith/flagsmith/blob/main/docs/docs/experimentation/set-up-with-a-coding-agent.mdx)
- Init with events: `flagsmith.init({ environmentID, enableEvents: true })` plus `identify('user_42')`. Events are batched every 10 s. Flush before exit (`flushEvents()` in JS, `close()` in Java/Node). — [Run an experiment](https://docs.flagsmith.com/experimentation/run-an-experiment)
- Exposure is recorded by `getExperimentFlag('flag')` (React: `useExperiment('flag')`). If evaluation and display happen in different places, call `trackExposureEvent` at display time. Exposures are deduplicated per identity. — [Run an experiment](https://docs.flagsmith.com/experimentation/run-an-experiment); [PayPal example](https://docs.flagsmith.com/experimentation/example-paypal-button)
- Conversion: `flagsmith.trackEvent('purchase', { value: 99.5 })`. The name is case-sensitive, and "Unmatched events are silently ignored." Conversions count only after the identity's first exposure. — [Run an experiment (docs source)](https://github.com/Flagsmith/flagsmith/blob/main/docs/docs/experimentation/run-an-experiment.mdx)
- Prerequisites: a connected warehouse (the ingestion service "rejects events for environments without one"), every variation labelled/keyed, and the same identifier for flags and events. "Exposures without an identity are skipped." — [Run an experiment](https://docs.flagsmith.com/experimentation/run-an-experiment)
- Timestamps more than 10 days old or more than 24 h in the future are rejected. A batch over 2 MiB is rejected in full. — [Run an experiment](https://docs.flagsmith.com/experimentation/run-an-experiment); [Self-hosting](https://docs.flagsmith.com/experimentation/self-hosting)

**Experiment configuration**
- The flag must be multivariate, and its current value is control. A flag can be in only one active experiment at a time. Rollout % sets who enters; the split must sum to 100. Bucketing is deterministic on the identity key. — [Create an experiment](https://docs.flagsmith.com/experimentation/create-an-experiment)
- An experiment "starts immediately" (there's no draft state). The flag and its variations are locked while it runs, but the rollout % can still be edited. Ending is permanent: "the experiment cannot be restarted." — [Create an experiment](https://docs.flagsmith.com/experimentation/create-an-experiment)
- Changing the rollout mid-experiment "can affect the statistical validity of your results." — [Run an experiment](https://docs.flagsmith.com/experimentation/run-an-experiment)
- Metric aggregations: Occurrence (0/1 per identity), Count, Sum, and Mean (Sum and Mean use the numeric `value`). Direction can be higher-is-better, lower-is-better, or informational. Metrics are per environment and reusable. Delivery is at-least-once, so duplicates can "slightly inflate" Count/Sum/Mean, while Occurrence and exposures are unaffected. — [Create metrics](https://docs.flagsmith.com/experimentation/create-metrics)
- Organisers' tip: make the flag multivariate from the start, because converting a boolean later invalidates earlier exposures. Use a stable identifier and a default-flag handler for outages. — [WeMakeDevs: Project Ideas](https://www.wemakedevs.org/blogs/toggle-wars-project-ideas-and-getting-started)

**Statistics engine**
- The engine is Bayesian, and a frequentist engine is "Deferred". It reports lift, a 95% credible interval and chance to beat control: >95% is "winning", <5% is "losing", anything between is inconclusive. Docs say it is "safe to check whenever you like: peeking doesn't inflate your error rate the way repeated p-value checks do." Risk/expected loss is "Not currently planned". Priors aren't documented. — [Statistics glossary](https://docs.flagsmith.com/experimentation/statistics)
- Minimum data: "collecting data" until every arm has ≥50 identities, plus ≥5 conversions per arm for conversion metrics. The SRM check runs only at ≥100 identities and fires at a one-in-a-thousand (or rarer) imbalance, with the instruction "don't act on the results". — [Statistics glossary](https://docs.flagsmith.com/experimentation/statistics)
- The results page shows a summary (enrolled, winning variation, chance to be best, lift), a recommendation banner at 95%, and an analysis table (exposures, value, delta, CI, win probability). The Exposures panel quarantines identities that were served more than one variation. Results are computed on demand, and **Refresh is limited to once every 5 minutes**. — [Analyse an experiment](https://docs.flagsmith.com/experimentation/analyse-an-experiment)

**Warehouse, plans and latency**
- Options: the managed Flagsmith warehouse ("only available on Flagsmith Cloud"), or bring-your-own ClickHouse, Databricks or PostgreSQL. Snowflake and BigQuery are "coming soon". On Cloud, BYO "requires a Scale-Up or Enterprise subscription". Self-hosted has no plan restriction. — [Connect a warehouse](https://docs.flagsmith.com/experimentation/connect-a-warehouse)
- Managed setup is Environment Settings › Warehouse › Flagsmith › Enable. States go Created → Pending Connection → Connected (on the first event) → Errored. "Processing the first event can take up to a few hours." The status refreshes about once a minute, and only while the Warehouse tab is open. — [Connect a warehouse](https://docs.flagsmith.com/experimentation/connect-a-warehouse)
- Pricing page: Free is $0 with 50,000 requests/month, "Up to 100,000 Users in Experiments" and 1 team member. Start-Up ($40–45/mo) lists "A/B and MVT Testing". "Bring-Your-Own Experimentation Warehouse" first appears on Scale-Up ($250–300/mo). No event limits are listed. — [Flagsmith pricing](https://www.flagsmith.com/pricing)
- The official WeMakeDevs walkthrough used the managed warehouse. The hackathon FAQ says you can "start on Flagsmith Cloud for free". — [WeMakeDevs blog](https://www.wemakedevs.org/blogs/how-to-run-a-real-ab-test-with-flagsmith-experimentation); [Hackathon page](https://www.wemakedevs.org/hackathons/flagsmith)
- In the open-source API, the experimentation permission checks only `settings.EXPERIMENTATION_ENABLED` and whether the user is an environment admin. There is no plan check in that class (Cloud billing gates may live elsewhere). — [api/experimentation/permissions.py](https://github.com/Flagsmith/flagsmith/blob/main/api/experimentation/permissions.py)
- Self-hosting: set `EXPERIMENTATION_ENABLED=true`. The "Flagsmith database" (Postgres) store connects immediately but is "evaluation only". The `docker-compose.yml` in the main repo "runs every experimentation service, with a local ClickHouse". "Flagsmith never deletes events." No edition restriction. — [Self-hosting](https://docs.flagsmith.com/experimentation/self-hosting)

**Agent/CLI setup**
- Flagsmith publishes a copy-paste coding-agent prompt. It uses Flagsmith CLI v2 (`brew install Flagsmith/tap/flagsmith`) to create the flag (`flagsmith feature create … --value control`, `flagsmith feature variant add … --key <key> --weight 0`), the metric (`POST api/v1/environments/<key>/experiment-metrics/` with `{"aggregation":"occurrence","direction":"up","definition":{"version":1,"event":"<event>"}}`) and the experiment (`POST …/experiments/`). It notes: "Don't use the Flagsmith MCP server: it can't start experiments", "Every variation needs a key: one without a key records no exposures", and "`control` is reserved". — [Set up with a coding agent (docs source)](https://github.com/Flagsmith/flagsmith/blob/main/docs/docs/experimentation/set-up-with-a-coding-agent.mdx)

**Known bugs and gotchas (GitHub, as of 2026-11-26)**
- #9120 (open, filed today): after an experiment is completed, its `experiment-<id>-rollout` system-segment override keeps splitting identities. Following the documented "end it, then update the flag" order reaches no one (300 identities: control 144 / v2 156 before and after). The override is removed only when the flag's next experiment starts. — [Issue #9120](https://github.com/Flagsmith/flagsmith/issues/9120)
- A working workaround, from a competitor's spike log: pause, set the default to the winner, set rollout to 0% with the winner's weights, then complete. After that, 300/300 identities got v2. — [turnout spikes/RESULTS.md](https://github.com/tharunkumardeveloper/turnout/blob/main/spikes/RESULTS.md)
- #8766 (open): MV-option edits on live experiments are validated only in the frontend, so the API can add options mid-experiment. — [Issue #8766](https://github.com/Flagsmith/flagsmith/issues/8766)
- Same spike log (self-hosted 2.291.0, secondhand but cites source lines):
  - The SRM result was `null` even with 222 identities.
  - Mean metrics average over every exposed identity, with identities that sent no event counted as 0, so means get diluted.
  - A Mean 0/1 guardrail where control's mean is 0 shows "collecting data" indefinitely.
  - A partial PATCH of mv-options returns 500.
  - Local evaluation does record exposures with Node SDK 9.4.0.
  - [turnout RESULTS.md](https://github.com/tharunkumardeveloper/turnout/blob/main/spikes/RESULTS.md)
- Closed experimentation bugs show active churn: a `results.compute_failed` crash (#8274), an irreversible migration (#8748), and "Users can not edit variants if a feature is in an experimentation" (#7741). — [GitHub search, Flagsmith/flagsmith](https://github.com/Flagsmith/flagsmith/issues?q=experiment)
- A competitor built a whole Track 01 tool (Experiment Doctor) around the fact that "Flagsmith Experimentation loses events silently". It lists 11 failure modes, among them a missing `enableEvents`, a case mismatch, unkeyed variations, no flush, an old SDK, `getValue` instead of `getExperimentFlag`, no `identify()`, and conversion before exposure. — [experiment-doctor](https://github.com/iamAdarshh/experiment-doctor)

### Inferences
- **The free-plan risk is low but not zero.** Pricing advertises 100k "Users in Experiments" on Free, organisers say start free on Cloud, and the official walkthrough used the managed warehouse. Most likely the managed warehouse works on the free plan. Verify in the first hour by enabling it and clicking "Send your first event". Fallback: self-host with docker-compose (ClickHouse) or the Postgres "evaluation only" store.
- **Do the warehouse step first** (morning of Day 1). The first event can take hours, and nothing else can be verified until then.
- **Use two Flagsmith environments**, e.g. `campus-live` (real humans only) and `simulation` (scripts, A/A, load tests). Experiments, metrics and warehouses are all per environment, so this keeps real and simulated data separate. That separation is the core honesty requirement.
- Pick **Occurrence** metrics for the primary metric. They resist duplicate events and give the cleanest 50-identity/5-conversion thresholds. Avoid Mean guardrails that can be all-zero.
- Plan the "ship the winner" step around #9120: set rollout to 0% before ending. Mentioning this bug in the README and demo also shows real depth with Flagsmith.
- Refresh is limited to once per 5 min, so build any live demo dashboard on Flagsmith's Admin API results (as roast-my-code does) and don't promise second-by-second updates.

### Gaps
- `docs.flagsmith.com/experimentation/set-up-with-an-agent` returned 404. The content was read from the docs source in GitHub instead.
- `github.com/Flagsmith/experimentation-demo-app` returned 404, and no such repo appears in the Flagsmith org listing (`gh repo list Flagsmith`). It is private, renamed or doesn't exist, so its contents couldn't be checked. The baseline everyone copies is therefore the WeMakeDevs "Overlap" walkthrough and the docs' PayPal example (Q3).
- No official statement on whether the managed warehouse is on the Free plan, or on its steady-state latency after the first event.
- No "experimentation" label exists on Flagsmith/flagsmith issues. The issues were found by keyword search.
- Priors used by the Bayesian engine are undocumented.

## Q3. What is the baseline everyone will copy, and what are competitors already building?

### Takeaway
The baseline is a one-button wording test with ~500 scripted visitors and an inconclusive 84% result. Dozens of public Toggle Wars repos already exist, and the bar for "credible write-up" is high: pre-registration at a git tag, guardrails, decision rules, and labelled simulated data. Several entries test LLM prompts or use AI personas. Almost none show real human traffic at scale, and that is the opening.

### Cited Findings
- **Official walkthrough ("Overlap")**: a timezone meeting planner (Python SDK, free Render instance, visitor ID in localStorage) tests `invite_cta` wording, "Copy invite link" vs "Get everyone's times". The metric is `invite_link_copied` (Occurrence) on the managed warehouse.
  - 502 visitors were "traffic I pushed through the demo, not people who wanted a meeting".
  - Results: control 30.4% (n=247) vs variation 34.9% (n=255), lift 14.9%, 95% CI −14.1% to 44.0%, 84% chance to win. The author would "leave it running rather than switch the default on an 84% that still has noise in it."
  - Render's free tier takes "about a minute to wake", hence the default handler.
  - [WeMakeDevs blog](https://www.wemakedevs.org/blogs/how-to-run-a-real-ab-test-with-flagsmith-experimentation)
- **Docs PayPal example**: hypothesis "Offering PayPal at checkout will increase checkout completion by at least 10% within 30 days". 10% rollout split 50/50, `useExperiment('paypal_button')`, `trackEvent('checkout_completed')`, and a persistent anonymous GUID for logged-out users. — [Example: PayPal button](https://docs.flagsmith.com/experimentation/example-paypal-button)
- **Competitor Track 01 repos found via GitHub search** ([search](https://github.com/search?q=toggle+wars&type=repositories)):
  - `prompt-releases`: A/B tests an AI support agent's prompt, graded by refund-policy-as-code, on self-hosted Flagsmith with a local model. 1,200 simulated customers: `rule_first` resolved 81.5% vs 45.3%, at >99% chance to be best. — [repo](https://github.com/vijaygopalbalasa/prompt-releases)
  - `understudy`: AI personas in a real browser rehearse an experiment on a student attendance app (preview-first vs signup-first). Pre-registration is frozen at git tag `prereg`, with a decision rule in `decision.json`. Its runs found real UI bugs (one rejected roll numbers like `22CS1047`). — [repo](https://github.com/milkandvodka/understudy)
  - `roast-my-code`: the system prompt is the flag value (mentor vs savage); the metric is `result_copied`; it has a live `/results` page from the Admin API and a passphrase-gated "ship the winner". — [repo](https://github.com/AnvitDevadiga/roast-my-code)
  - `rollback-drill`: a 75-second on-call incident game where the layout (chronological vs grouped-by-change) is the variant. Primary metric `correct_first_rollback`, secondary `decision_time_ms`, with a pre-registered plan. — [repo](https://github.com/Mounesh-S/rollback-drill)
  - `mausamcover`: Indian festival-stall rain-insurance quote framed as a story vs policy terms. Web plus Telegram bot; primary `quote_accepted`, secondary `premium_paid`, guardrail `asked_clarification`; hashed identities; real and simulated traffic reported separately. — [repo](https://github.com/suraj-sloth/mausamcover-togglewars)
  - `experiment-doctor`: a static analyser for Flagsmith Experimentation setup bugs, itself A/B tested. — [repo](https://github.com/iamAdarshh/experiment-doctor)
  - Other Track 01 themes: 3-field vs 6-field signup (at least two repos, `AadityaDeshmukh-Patil/toggle-wars-signup` and `NakulHanchate/Pulseflow-flagsmith-experiment`), COD vs UPI-prepaid nudges (`PKD5896/payfirst`), festival-themed shop (`aacho04/festivecart`), and landing headlines (`prabii/buzzitbro-experimentos`). Other tracks: `darwin` (AI agent evolves, Flagsmith picks survivors), and Track 03's `turnout` (a whole-release A/B proxy with "blind rounds", where Flagsmith was right in 96 of 98). — [GitHub search results](https://github.com/search?q=flagsmith+experimentation&type=repositories)

### Inferences
- Plain wording/button tests, signup-length tests, and "AI prompt as flag value" are already crowded. An LLM-prompt entry now needs a twist, such as real users or an objective grader, to stand out.
- The credibility toolkit is already common practice among strong competitors: pre-registration tag, primary + secondary + guardrail metrics, a decision rule written in advance, and real vs simulated reported separately. Yajat must do all of these just to keep up. Real humans plus a clear impact story is what can put him ahead.
- The AI-persona angle is taken by `understudy`, so don't build a persona simulator as the core.

### Gaps
- Can't see private repos or final submissions. The landscape is a snapshot from Day 1.

## Q4. A/B testing best practice for a 3.5-day, small-sample experiment, and what makes a write-up credible

### Takeaway
With a few hundred real users, only large effects are detectable. A Bayesian engine makes peeking less harmful but adds no information. Credibility comes from pre-registration, a fast-firing primary metric, an A/A or simulation sanity check, an SRM check, guardrails, honest reporting of an inconclusive result, and a decision rule fixed in advance.

### Cited Findings
- Peeking: checking after every observation with a 5% threshold produced a ~26.1% false-positive rate in Evan Miller's example. Rule of thumb n ≈ 16σ²/δ² per arm, with σ² = p(1−p) for conversions. Bayesian or sequential designs allow valid interim looks. — [Evan Miller, How Not To Run an A/B Test](https://www.evanmiller.org/how-not-to-run-an-ab-test.html)
- Flagsmith claims its Bayesian method is safe to peek at. — [Statistics glossary](https://docs.flagsmith.com/experimentation/statistics)
- Spotify argues most teams running Bayesian A/B tests use the platform default (usually a flat prior), and explains why it doesn't use Bayesian testing. — [Spotify Engineering](https://engineering.atspotify.com/2026/9/why-spotify-is-not-using-bayesian-a-b-testing/)
- Most tests fail: Bing's experiments win 10–20% of the time and Booking.com's about 10%. Good tests have a specific goal, a clear hypothesis, the smallest reasonable change, enough sample, and roughly 1 week to 1 month of runtime. Airbnb saw early significant results drift back to neutral. A/A tests validate setups. Target the right unit (users vs orgs). — [PostHog: 10 things we've learned about A/B testing](https://posthog.com/newsletter/what-we've-learned-about-ab-testing)
- SRM: a significant gap between expected and observed group sizes, detectable with chi-squared. Ignoring it can make a bad change look good. Microsoft ExP uses a conservative p < 0.0005 cutoff. — [Fabijan et al., KDD 2019 (Microsoft Research)](https://www.microsoft.com/en-us/research/articles/diagnosing-sample-ratio-mismatch-in-a-b-testing/); [Wikipedia: Sample ratio mismatch](https://en.wikipedia.org/wiki/Sample_ratio_mismatch)
- Flagsmith lists SRM causes: one-variant crashes, redirects that bypass bucketing, flicker, dropped events. — [Statistics glossary](https://docs.flagsmith.com/experimentation/statistics)
- Low traffic is the norm for small products. A test with a modest change can take weeks or months to reach a significant conclusion, and many practitioners recommend user research instead, or testing only high-impact changes. — [Tomasz Tunguz](https://tomtunguz.com/ab-testing-saas/); [RevenueCat: low-traffic apps](https://revenuecat.com/blog/growth/testing-strategies-for-low-traffic-apps); [Indie Hackers thread](https://www.indiehackers.com/post/how-important-is-a-b-testing-32b713b96c)
- Inconclusive results are common: one program reported 15 certified vs 85 inconclusive out of 100. — [Convert.com](https://www.convert.com/blog/a-b-testing/fix-inconclusive-ab-test-results/)
- The organisers recommend an A/A test, where the win probability will "wander" from 50% and the CI will sit wide across zero. They suggest simulating with a new UUID per visitor that stays stable within the visit. — [WeMakeDevs: Project Ideas](https://www.wemakedevs.org/blogs/toggle-wars-project-ideas-and-getting-started)
- LLM experiments: put the prompt or model version in the flag so rollback is a flag change; ramp gradually; account for non-determinism; use paired evaluation and sample-size discipline. — [FeatBit](https://www.featbit.co/blogs/ab-testing-llm-prompts); [GrowthBook](https://www.growthbook.io/insights/ab-testing-llms); [MLflow](https://mlflow.org/articles/ab-testing-prompts/); [Statsig](https://statsig.com/blog/llm-optimization-online-experimentation)

### Inferences
- **Power maths** (computed from Miller's rule, not a sourced number): at a baseline p = 0.30, detecting a +10-point absolute lift needs ~336 identities per arm (~670 total), and a +5-point lift needs ~1,350 per arm. At p = 0.10, a +5-point lift needs ~576 per arm. Realistically Yajat can get ~200–800 real campus users in 3 days. So:
  - choose an intervention with a plausibly large effect (defaults, framing of a key decision, friction removal, game difficulty), not a micro copy tweak;
  - choose a high-base-rate primary metric that fires within the session (target base rate 20–60%);
  - state the minimum detectable effect in the pre-registration.
- **Novelty effects** can't be separated from the treatment effect in 3.5 days. Acknowledge this explicitly as a limitation and show a day-by-day lift chart if the data allows.
- **Credibility checklist for judges**, as one README section:
  1. A one-sentence hypothesis with the mechanism (why) and the expected direction.
  2. The primary metric, plus one secondary and one guardrail.
  3. A decision rule fixed in advance (e.g. ship if P(beat) > 95% and the guardrail is not losing; otherwise keep control).
  4. Planned sample and stop time (Nov 29, ~2 PM IST).
  5. A git tag for the pre-registration.
  6. An A/A test in the simulation environment, showing the engine's noise.
  7. A simulation with a known true effect, showing Flagsmith recovers it.
  8. Real campus results reported separately, with lift, CI and win probability in plain words.
  9. SRM and quarantined-identity checks.
  10. Limitations: novelty, a campus-only population, and peeking.
  11. The rollout step, with the #9120 workaround.
- Present an inconclusive real result honestly. The official walkthrough already models that ("leave it running"), and judges explicitly score "results you can explain".

### Gaps
- No Flagsmith blog post on Bayesian A/B testing was found, despite the assignment's suggestion. The search returned none from flagsmith.com.
- No Reddit threads (r/ProductManagement, r/webdev, r/SaaS, r/experimentation, r/datascience) surfaced in web search. Practitioner sentiment above comes from Indie Hackers, a fragment of one HN thread ([HN item 1457920](https://news.ycombinator.com/item?id=1457920)) and vendor or analyst blogs. Treat "developer pain" claims as indirect.

## Q5. How to get real traffic in 3 days, and how to combine real and simulated traffic honestly

### Takeaway
Simulated traffic is allowed, but "a metric from real events" and Impact favour real humans. Yajat's campus WhatsApp groups are an unusual asset. The honest pattern is to keep real and simulated traffic in separate environments and label every number.

### Cited Findings
- Simulated traffic is explicitly allowed. — [Hackathon page](https://www.wemakedevs.org/hackathons/flagsmith)
- The rules page does not mention bots or traffic policy. — [Rules](https://www.wemakedevs.org/hackathons/flagsmith/rules)
- Competitors label disclosure explicitly ("About the data (honest disclosure)", "real and simulated traffic shown separately"). The official walkthrough discloses that all 502 visitors were pushed by the author. — [roast-my-code](https://github.com/AnvitDevadiga/roast-my-code); [mausamcover](https://github.com/suraj-sloth/mausamcover-togglewars); [WeMakeDevs blog](https://www.wemakedevs.org/blogs/how-to-run-a-real-ab-test-with-flagsmith-experimentation)
- Bucket on a persistent anonymous GUID for logged-out users, so bucketing and events stay consistent. — [PayPal example](https://docs.flagsmith.com/experimentation/example-paypal-button)
- Target the right unit. Randomising individuals can be contaminated when users interact (e.g. Uber riders and drivers). — [PostHog](https://posthog.com/newsletter/what-we've-learned-about-ab-testing)

### Inferences
- **Distribution plan**:
  1. Ship a usable app by Day 1 evening.
  2. Post it on Day 2 morning in 5–15 IIT Jodhpur WhatsApp groups (hostel, batch, clubs) with a reason to use it now. End-semester season and home-travel planning are timely in late Nov/early Dec. This is an assumption; check the academic calendar.
  3. Add an in-app share loop.
  4. Post again Day 3.
  5. Optionally post to r/IITJodhpur, r/Indian_Academia or X, though these won't move numbers much.
  6. Freeze analysis on Day 4 (Nov 29), ~2 PM IST, leaving time for the video.
- **Contamination risk**: friends in the same WhatsApp group compare screens ("why does yours say X?"). Prefer variants that aren't obviously visible side by side, and mention the risk as a limitation.
- **Privacy**: hash roll numbers or phone numbers before using them as identities, like mausamcover's sha256, and collect no PII in events. That matters for a campus audience and for credibility.
- **Honest blend**:
  - Environment A, `campus-live`: real humans only; this is the headline result.
  - Environment B, `simulation`: an A/A test, plus a planted-effect run showing the pipeline and engine recover a known lift.
  - Never merge the two in one Flagsmith experiment.
  - Exclude Yajat's own test sessions with a debug trait or a separate environment.

### Gaps
- No data on typical WhatsApp-group click-through rates at IITs. Real-user volume is a guess (~200–800).
- No WeMakeDevs statement on whether real users score higher than simulated ones. That is inferred from the "real events" and Impact wording.

## Q6. What makes an experiment memorable, and what creative angles go beyond landing-page tweaks?

### Takeaway
Famous tests are memorable because of a simple, surprising change, a huge measured consequence, and a story (Obama's splash page, Bing's ad headline). For Track 01, memorable means a real decision with real stakes, a mechanism you can explain, and a visible effect on real people.

### Cited Findings
- **Obama 2008**: the splash-page test, 4 buttons × 6 media items = 24 combinations. Estimated ~2.88M extra email signups and ~$60M in donations, at an average of $21 per address. This is the analytics lead's own estimate; elsewhere it's given as $57M. About 500 A/B tests ran in the 2012 campaign. — [Optimizely: Obama's $60M experiment](https://www.optimizely.com/insights/blog/how-obama-raised-60-million-by-running-a-simple-experiment/); [MarketingProfs](https://www.marketingprofs.com/articles/2014/25020/if-ab-testing-can-help-win-elections-what-can-it-do-for-your-business)
- **Bing ad headlines**: a tweak to the ad title display raised revenue 12%, more than $100M/year in the US. It sat in the backlog for months, and it initially triggered a "too good to be true" alert. — [Kohavi & Thomke, HBR (PDF via NYU Stern)](https://web-docs.stern.nyu.edu/executive/The%20Surprising%20Power%20of%20Online%20Experiments.pdf); [Trustworthy Online Controlled Experiments, ch. 1](https://www.cambridge.org/core/books/trustworthy-online-controlled-experiments/introduction-and-motivation/701E908D3B64F6948FDCE242465B1862)
- **LLM prompts and models as flag variants** is an established pattern (prompt as flag value, rollback by flag). — [FeatBit](https://www.featbit.co/blogs/ab-testing-llm-prompts); [Kameleoon docs](https://docs.kameleoon.com/developer-docs/feature-experimentation/use-cases/ab-test-llm-prompts.md)
- Competitors' creative frames: an incident-response game (`rollback-drill`), framing insurance as a story (`mausamcover`), a refund-policy-as-code grader for LLM prompts (`prompt-releases`). — repos linked in Q3.

### Inferences
- Angles still open, judging by the visible repos: behavioural-economics defaults (opt-out vs opt-in) on a real campus coordination problem; the share message as the variant, measuring a real viral coefficient; difficulty or feedback design in a learning or exam tool used by real students during exams; and an LLM tutor's hint strategy judged by an objective outcome (answer correct), not by thumbs-up.
- The demo video should open with the human problem (10 s), show both variants side by side (15 s), the Flagsmith flag/experiment/metric (30 s), the live results page and what the CI means (30 s), and the decision and rollout (15 s).

### Gaps
- No primary-source list of "most memorable" A/B tests beyond the Obama and Bing canon was gathered.

## Q7. Candidate Track 01 project ideas, with an honest assessment

Ratings are for a strong solo intermediate dev (Python/Go/TS/React/Django) over ~3.5 days. "Real traffic fit" means how naturally campus users will generate events within the window. All are Inferences built on the findings above. The design rules applied: one decision, a large plausible effect, a fast-firing Occurrence primary metric, a guardrail, real campus users, and a separate simulation environment.

1. **RideSplit IITJ: opt-out vs opt-in pooling (defaults experiment)**
   - **App:** students going home after end-sems post trips (campus ↔ Jodhpur station/airport, date/time) and get matched for cab sharing.
   - **Flag:** `pool_default`.
     - Control: "Share my ride" unchecked (opt-in).
     - Variant: checked by default (opt-out), plus a cost-split estimate.
   - **Primary metric:** `pool_opt_in` (Occurrence). Secondary: `match_contacted`. Guardrail: `trip_post_abandoned`.
   - **Why it could win:** a real campus coordination problem with money and safety stakes, and a famous mechanism (default effects) with typically large effect sizes that small samples can detect. Very distinct from every visible competitor.
   - **Risks:** dark-pattern concerns (address with a clear label and an easy uncheck); matching logic and spam control; timing depends on travel season.
   - **Feasibility:** Medium (Django/React; skip real-time matching and show a list). Real traffic fit: High if it's travel season.

2. **PYQ Sprint: an LLM tutor's hint strategy, judged by correctness**
   - **App:** an end-sem practice app on the student's own course PYQs/MCQs. Wrong answer → AI hint.
   - **Flag:** `hint_style`. Control: a direct worked explanation. Variant: a Socratic nudge question.
   - **Primary metric:** `next_question_correct` (Occurrence). Secondary: `questions_answered` (Count). Guardrail: `session_quit_after_hint`.
   - **Why it could win:** an LLM experiment judged by an objective learning outcome, not vibes; real exam-week demand; ML background shows.
   - **Risks:** needs good question content for 1–2 big first-year courses; LLM cost and latency; the LLM-prompt space is crowded (`prompt-releases`, `roast-my-code`), so the edge is real students plus a correctness metric.
   - **Feasibility:** Medium. Real traffic fit: High during end-sems.

3. **The share message is the experiment (measured viral coefficient)**
   - **App:** any small, genuinely useful campus utility (mess-menu rating, "which washing machine is free", lost & found).
   - **Flag:** `share_message`. Control: a plain link. Variant: a personalised, outcome-framed WhatsApp message.
   - **Primary metric:** `referral_landed`, attributed server-side to the sharer's identity when an invitee opens `?ref=` (Occurrence: "this user brought ≥1 person").
   - **Why it could win:** the experiment drives its own traffic (meta and memorable), is directly about how products grow in India via WhatsApp, and is a real problem every startup has.
   - **Risks:** a low base rate (few sharers bring anyone), so it may be underpowered. Mitigate with a fallback primary metric of `share_clicked`, and pre-register both.
   - **Feasibility:** High (the utility is simple, attribution is the hard bit). Real traffic fit: Medium-High. Combines well with 1 or 4.

4. **Campus reflex/puzzle game with a hostel leaderboard: difficulty-curve experiment**
   - **Flag:** `difficulty_curve`. Control: flat difficulty. Variant: an adaptive "near-miss" ramp.
   - **Primary metric:** `played_3_rounds` (Occurrence). Guardrail: `rage_quit` (quit within 5 s of a loss).
   - **Why it could win:** games spread fast in WhatsApp groups, fire many events per session, and give large effects. Hostel-vs-hostel leaderboards drive traffic.
   - **Risks:** "Impact" is weaker (it's fun, not a problem), and `rollback-drill` already uses a game frame.
   - **Feasibility:** High. Real traffic fit: High.

5. **Mess feedback: framing for honest ratings (civic/ops impact)**
   - **App:** a 10-second daily mess-meal rating app whose output goes to the mess committee.
   - **Flag:** `feedback_prompt`.
     - Control: 1–5 stars.
     - Variant: "Would you eat this again?" yes/no plus one tag.
   - **Primary metric:** `rating_submitted` (Occurrence). Secondary: `comment_added`. Guardrail: share of extreme ratings.
   - **Why it could win:** a real, visible campus problem with a stakeholder (the mess committee) and a daily usage loop.
   - **Risks:** needs buy-in; a smaller effect is likely; contamination in dining halls.
   - **Feasibility:** High. Real traffic fit: Medium-High.

6. **Exam-week study-room/library seat finder: social proof vs scarcity framing**
   - **Flag:** `availability_framing`. Control: "12 seats free". Variant: "38 people studying here now" (social proof).
   - **Primary metric:** `checked_in` (Occurrence).
   - **Assessment:** a good behavioural story, but it needs a trustworthy occupancy data source (crowdsourced check-ins only). Feasibility: Medium. Real traffic fit: Medium. Risk: the data looks fake early, with a cold-start problem.

7. **Flagsmith-powered "experiment honesty kit" (tooling angle, still Track 01)**
   - **What:** run idea 1 or 2 as the real experiment, and ship a reusable piece alongside it:
     - a pre-registration template, committed to git;
     - an A/A runner and a planted-effect simulator against a separate environment;
     - an SRM checker (chi-squared) that also works when Flagsmith's SRM is null;
     - a "ship winner" script with the #9120 workaround.
   - **Assessment:** this strengthens Impact ("teams would use it") and Use of Flagsmith. It must stay secondary, because the track says one experiment done well beats many features, and `experiment-doctor` and `turnout` already cover tooling. Feasibility: High as an add-on (~half a day).

8. **COD vs prepaid / pricing-framing fake door** (listed for completeness)
   - **Assessment:** a classic, but it's already taken (`payfirst`, `festivecart`, `mausamcover`), fake doors feel less "real", and there's no real purchase flow. Not recommended.

### Overall recommendation (Inference)
- **Strongest combination:** idea 1 (RideSplit, defaults) or idea 2 (PYQ Sprint, LLM hint strategy), whichever matches the actual IITJ calendar (travel rush vs end-sem exams). Add idea 3's share-message loop as the traffic engine, tracked as a pre-registered secondary rather than a second experiment, and idea 7's honesty kit as the rigour layer.
- **Schedule:**
  - Day 1 (Nov 26): warehouse enabled and first event sent in the first hour; flag/metric/experiment via CLI; MVP deployed; A/A in `simulation`.
  - Day 2: launch to WhatsApp groups by ~10 AM; pre-registration tag before launch.
  - Day 3: second push; mid-point check (no decisions).
  - Day 4 (Nov 29): stop ~2 PM IST, analyse, record the video, submit by ~7 PM.

### Gaps
- IIT Jodhpur's actual end-sem and vacation dates for Nov/Dec 2026 weren't checked, and they decide between idea 1 and idea 2.
- Whether campus groups allow promotional posts, and expected reach, are unknown.
- LLM API cost limits and choice of model for idea 2 weren't researched.
