# Toggle Wars (WeMakeDevs x Flagsmith): rules, judging and competitive landscape

All facts are as of 2026-11-26 (day 1 of hacking) unless marked otherwise. Discord content was read in the user's own Chrome session, read-only. Participant names are left out. Organisers are named only where their role matters.

## Q1. Exact rules, tracks, judging criteria, submission requirements, registrants, multi-track policy

### Takeaway
The event has four tracks. A single scorecard is used for every track: Use of Flagsmith, Impact, Creativity and Demo video. Each track also has its own judging checklist. Every submission needs a public GitHub repo, a README covering setup and how Flagsmith is used, and a short demo video. 6,855–6,860 people had registered by day 1. The multi-track rule contradicts itself across sources: the website says "enter one track", but the WeMakeDevs ops lead has said several times on Discord that one project may be filed under more than one track, and that a person can win at most one track. As of day 1 there is no working submission form and no published video spec.

### Cited Findings

**Logistics**
- Name: "Toggle Wars: The Flagsmith Experimentation Hackathon". Online, free and global. Hacking runs Nov 26, 8:00 AM IST to Nov 29, 8:00 PM IST, and late submissions are not accepted. Results are listed only as "Soon after", covering each track's winner and the AirPods draw. A webinar with the Flagsmith team was held Nov 23 at 8:30 PM IST ("Toggle Wars Kickoff: Win a PS5 + GTA VI and $5,000 Building with Feature Flags"). — [Schedule](https://www.wemakedevs.org/hackathons/flagsmith/schedule); [Webinar](https://www.youtube.com/live/wm2mKxQDpHQ)
- Registered count was shown as "6,855 REGISTERED", then 6,860 on a reload, on Nov 26. Earlier Discord announcements said 2,000+ on Nov 21 and 3,000+ on Nov 23, so registrations roughly doubled in the last 3 days. — [Overview](https://www.wemakedevs.org/hackathons/flagsmith); Flagsmith Discord #updates (Nov 21, Nov 23 posts)
- The user is registered as leader of a team named "BitX" (1 of 4 seats filled), as shown on the logged-in hackathon page. — [Rules page, logged-in view](https://www.wemakedevs.org/hackathons/flagsmith/rules)

**The 12 house rules (verbatim gist)** — [Rules](https://www.wemakedevs.org/hackathons/flagsmith/rules)
1. Teams of 1–4. Each person can be on one team, and each team submits one project.
2. Every member must register with a WeMakeDevs account.
3. Hacking window as above. Late submissions are not accepted.
4. "You can get a head start: try Flagsmith and start building your idea with it before the hackathon begins. That's allowed."
5. "Flagsmith has to be a core part of your project. Enter one track, and your project is judged in that track."
6. Frameworks, OSS libraries, public APIs and datasets are allowed.
7. AI coding assistants are allowed, but "You have to understand the code you submit and be able to explain it."
8. "Every submission needs a public GitHub repository, a README with setup steps and how you used Flagsmith, and a short demo video of the working project."
9–12. Online and free; you own your IP; Code of Conduct applies (plagiarism or judge tampering means disqualification); WeMakeDevs may disqualify entries; judging decisions are final.

**Tracks and prizes ($5K cash total, plus a PS5 + GTA 6 bundle and an AirPods draw)** — [Overview](https://www.wemakedevs.org/hackathons/flagsmith)
- **Track 01: Test Something Real, $2,000 cash.** "Build an app and run a real A/B test on it with Flagsmith Experimentation. The experiment is what counts." Example ideas: 3-field vs 6-field signup (tracked by signups); annual vs monthly plan shown first (checkouts); setup quiz vs straight-to-dashboard; two landing headlines; empty first screen vs sample data. Tip: "You only have four days of data, so pick a metric that fires early in a visit." Judges look for: "One experiment done well beats many features", "A clear hypothesis to test", "Versions behind a flag", "A metric from real events", "Results you can explain".
- **Track 02: AI Agents and Feature Flags, $1,000 cash.** "Build an agent or a tool that works with Flagsmith for you, like setting up experiments from a prompt." Example ideas: turn a feature request into a flagged rollout; a PR reviewer that wraps risky code in flags; an agent that opens PRs to remove stale flags; rolling out the winner after human approval; a bot that explains which flags a user sees. Tip: "The interesting part is deciding what the agent does on its own and where it stops to ask a person." Judges look for: "Flagsmith CLI, API or MCP server", "Saves real time", "A human approves changes", "Clear output".
- **Track 03: Build on Open Source Flagsmith, PS5 + GTA 6 bundle.** "Run Flagsmith yourself and build around it: an integration, a dashboard, a plugin or a starter template." Example ideas: a VS Code plugin with live flag values inline; a terminal dashboard to toggle flags across environments; a one-command Docker setup with a sample app; a framework starter template; an admin-panel plugin. Tip: "Getting Flagsmith running is where you start, not the project itself. Build the thing you wished existed…" Judges look for: "Self-hosted Flagsmith", "Integrations and plugins", "Developer tools", "Easy for others to reuse".
- **Track 04: Flagsmith Agent Skills, $500 cash.** "Build an Agent Skill that takes an agent through a whole Flagsmith job with the Flagsmith CLI: a complete workflow, not a single command. Winning skills get merged into the official Flagsmith skills repo." Example ideas: *Ship this safely* (flagged gradual rollout with rollback ready); *Get rid of flag debt* (find stale flags, remove dead code, open PR, archive flags); *Put out the fire* (trace a broken feature to its flag, kill it, leave a trail); *Prove it works* (set up an experiment, roll the winner out to everyone); *Move us to Flagsmith* (inventory a homegrown or competitor flag setup and migrate it). Tip: "The CLI chains with git, gh, grep and CI, and --json with --jq fetches only what the agent needs. Token count is judged, so keep the output small and record the count for your demo run." Judges look for: "Completes the whole job", "Token efficiency", "Creative use of the CLI", "Safety around production changes".
- **Bonus:** one random person who stars github.com/Flagsmith/flagsmith wins AirPods.

**Universal scorecard (every track)** — [Overview #judging](https://www.wemakedevs.org/hackathons/flagsmith)
- Use of Flagsmith: "Is Flagsmith a core part of the project? Do the flags or the experiments do real work?"
- Impact: "Does it solve a real problem? Would a developer or a team actually use it?"
- Creativity: "Is the idea new, or does it take a familiar idea somewhere new?"
- Demo video: "Does the video clearly show the problem, what you built and how Flagsmith fits in?"
- The page gives no weights or point values.

**FAQ (key items)** — [Overview #faq](https://www.wemakedevs.org/hackathons/flagsmith)
- Track 01: "Focus on the experiment." One well-designed test counts for more than a big app, and the app only needs to be real enough to run the test.
- Track 01 real users: "No. It's a hackathon, so simulated users and traffic are fine. Script the visits and events, then run…"
- Agent Skill definition: "A packaged set of instructions a coding agent loads to do a specific job, following the Agent Skills spec", which should walk an agent through a complete Flagsmith job using the CLI.
- Track 04 vs Track 02: Track 02 is any agent or tool that works with Flagsmith. Track 04 is specifically a CLI-based Agent Skill.
- Flagsmith is free to self-host, and Flagsmith Cloud has a free start. Help is in the Flagsmith Discord.

**Sponsor and technical facts** — [Overview #sponsor](https://www.wemakedevs.org/hackathons/flagsmith)
- Experimentation is "Flagsmith's new A/B testing product". It runs on existing flags, collects app events and uses a built-in Bayesian stats engine. You can use Cloud or self-hosted Docker, with the managed warehouse or your own ClickHouse/Databricks. SDKs with Experimentation support: JavaScript, React, Python, Java, Node.js, Go, Flutter.

**Resources tab links** — [Resources](https://www.wemakedevs.org/hackathons/flagsmith/resources)
- [Experimentation docs](https://docs.flagsmith.com/experimentation); [Set up with a coding agent](https://docs.flagsmith.com/experimentation/set-up-with-a-coding-agent); [Flagsmith CLI docs](https://docs.flagsmith.com/integrating-with-flagsmith/CLI) ("What Track 04 skills are built on"); [Agent Skills spec](https://agentskills.io/specification) ("The format a Track 04 skill follows"); [demo video](https://screen.studio/share/zGVJ4wBv); [demo app](https://github.com/Flagsmith/experimentation-demo-app); [PayPal button example](https://docs.flagsmith.com/experimentation/example-paypal-button); [self-host with Docker, Experimentation included](https://docs.flagsmith.com/deployment-self-hosting/hosting-guides/docker#experimentation); and guides on Bayesian A/B testing, a stats glossary (lift, win probability) and "How Flagsmith tests its own sign-up page".
- The demo app repo returns 404 on the GitHub API (it is private or missing). A participant on Discord reported the same thing. — `gh api repos/Flagsmith/experimentation-demo-app` → 404; Flagsmith Discord #questions

**Organiser clarifications on the Flagsmith Discord (#questions forum; WeMakeDevs ops lead; a Flagsmith staff responder)**
- **Multi-track:** "You can win only one track but you can submit one project in multiple tracks to just increase your chances of winning" (Nov 20). "You can submit only one project but that project can go under two tracks" (Nov 23). Asked whether three different projects could go one per track: "No" (Nov 26); "No only one project can be submitted" (Nov 24). Asked whether one project can go into more than one track: "Yes" (Nov 26). — Flagsmith Discord #questions. **This contradicts** rule 05 on the [Rules page](https://www.wemakedevs.org/hackathons/flagsmith/rules) ("Enter one track, and your project is judged in that track").
- **Simulated traffic:** "Fake traffic or simulated traffic should work" (ops lead, Nov 21). For posting an app link to get traffic, the answer was "Generate simulated traffiic". Flagsmith staff on scripted or synthetic identities: "Yes, they count" (Nov 23). — Discord #questions. A day-1 question asking whether AI-agent runs can be the "users" in a Track 01 test had no answer yet.
- **Experimentation on the free plan:** Flagsmith staff: "Experimentation is included in our free accounts" (Nov 23, repeated in several threads).
- **MCP:** Flagsmith staff: "You can create experiments and read results via the MCP" (Nov 23). **Conflicts with** the official setup-prompt doc, which tells the agent not to use the MCP server because it "can't start experiments". — [Set up with a coding agent](https://docs.flagsmith.com/experimentation/set-up-with-a-coding-agent)
- **Track 03:** answers to a Track 03 entrant (Nov 26): "Open source only"; integrations are "Choose according to you"; "Flagsmith through a separate application is acceptable" (contributing to core isn't required); a fully deployed app is "Not mandatory" (a local Docker demo is fine).
- **Track 02 "tools":** "Tools in track 2 mean AI tools" (Nov 17). When a participant worried their ideas were "just MCP+claude wrapper", Flagsmith staff declined to give ideas and pointed to open issues, the blog and the docs for "a specific use case agentically with flags" (Nov 18).
- **Track 01 focus:** Flagsmith staff: "We would recommend focusing on Experimentation since that should be the focus of Track 01." (Nov 19)
- **Submission portal:** as of Nov 26 evening the website "Submit" path says "No submissions for this one … takes registrations only", and several day-1 threads asking where to submit had no answer. On Nov 23 the ops lead said repo visibility and demo-video specs (length, format, hosting) would come "soon, focus on building right now". On Nov 26, Flagsmith staff deferred submission-format questions to WeMakeDevs (tagging the ops lead and Kunal Kushwaha). — Discord #questions
- **Head start:** the Rules page explicitly allows building before kickoff (rule 04), and the COO's Nov 18 blog advises deploying a public app with the flag wired before kickoff. One participant wrote on Discord that they were "following the rule quoted in Discord (no code or scaffolding before kickoff)", and a #general comment says you "can't build anything main stuff before it starts". These conflict. The official Rules page is the written authority. — [Blog](https://www.wemakedevs.org/blogs/how-to-run-a-real-ab-test-with-flagsmith-experimentation); Discord
- **Signup tips from participants:** Flagsmith Cloud signup may ask for a work email; Flagsmith staff advise "continue with Google" instead (Nov 26, #general). The managed warehouse shows "pending" until real SDK events arrive (`enableEvents: true` in JS plus an identity set). After that, metric and experiment creation via the Management API worked (participant tip, #questions).
- **Track 04 announcement timing:** the Nov 20, 21 and 23 #updates announcements list only three tracks (Track 01–03). Track 04 ($500) appears on the website now but was not in those Discord promos, so it was likely added late. — Discord #updates

**Discord server identity:** guild 517647859495993347, the link the user gave, is the **Flagsmith** community server, not WeMakeDevs. The user is a member. Hackathon channels there are #start-here, #updates (announcements) and #questions (forum). #find-teammates is referenced but not on the user's channel list. The WeMakeDevs Discord did not appear in the user's server list.

**COO blog guidance on what a good Track 01 experiment looks like** (the WeMakeDevs COO, Nov 18) — [Blog](https://www.wemakedevs.org/blogs/how-to-run-a-real-ab-test-with-flagsmith-experimentation)
- "A good hackathon experiment is one sentence long". "Settle the question you want answered rather than the app you want to build." Their example had 502 visitors and a 14.9% lift with a 95% credible interval from −14.1% to +44.0%. Flagsmith called a winner at 84%, but the author would keep the test running rather than ship on "an 84% that still has noise in it". Judges want you to explain which reading you acted on and why. "Start on the 26th with a working app and a question."

### Inferences
- The multi-track allowance from the ops lead is the most recent and repeated organiser statement, but it contradicts the written rule. The safest play is to design one project that clearly fits a primary track and secondarily fits another, and to ask for written confirmation in #questions before filing it under two.
- The judges (Flagsmith and the COO's blog) reward statistical honesty: credible intervals, refusing to ship on noise, and explaining the decision. That directly suits an ML/stats background.
- Track 04 judging is unusually concrete: tokens are counted, so you need a recorded token count for the demo run, plus a safety story.
- Because submission specs aren't published yet, the README, repo and video should be ready to adapt. Expect a WeMakeDevs project-submission form similar to past events (past projects pages list Code, Demo, Live and Blog links).

### Gaps
- The judges aren't named anywhere. The rules mention "judges" only generically. The closest WeMakeDevs analogue (Flip the Switch, Nov 2026) said finalists were "judged by Switch, DevTools Academy, and WeMakeDevs" ([page](https://www.wemakedevs.org/hackathons/switch)). By analogy, expect Flagsmith staff plus WeMakeDevs (Kunal Kushwaha, the WeMakeDevs COO), but this is unconfirmed.
- No scorecard weights, demo video length limit, or submission URL or date (beyond the deadline) were found.
- The webinar's description and comments could not be read (WebFetch got only the title). Speakers are unconfirmed.
- a Flagsmith staff member's exact Flagsmith role could not be verified on the web. He answers as Flagsmith ("our free accounts"). "Jakob Holmgren" was also tagged as a likely Flagsmith person but is unverified.

## Q2. Where is the "official Flagsmith skills repo" for Track 04?

### Takeaway
No public Flagsmith "skills" repo exists yet. The org has no repo named skills, agent-skills, flagsmith-skills or similar, and the only SKILL.md files in the org are internal Speakeasy codegen skills inside `Flagsmith/flagsmith-mcp`. The repo is probably unreleased or private. Ask in #questions.

### Cited Findings
- Probing `Flagsmith/skills`, `agent-skills`, `flagsmith-skills`, `claude-skills`, `flagsmith-agent-skills` and `ai-skills` on the GitHub API returned 404 for all. The Flagsmith org has 90 public repos, none of them a skills collection. — GitHub API (`gh repo list Flagsmith`)
- A code search for `org:Flagsmith filename:SKILL.md` finds only `Flagsmith/flagsmith-mcp/.agents/skills/{speakeasy-context, improve-sdk-naming, generate-mcp-server, configure-sdk-options, diagnose-generation-failure, generate-terraform-provider}/SKILL.md`. These are build tooling for the MCP server, not user-facing Flagsmith skills. `flagsmith-mcp` was created 2026-03-13. — [github.com/Flagsmith/flagsmith-mcp](https://github.com/Flagsmith/flagsmith-mcp)
- `Flagsmith/AGENTS.md` holds Flagsmith's internal agent coding rules, e.g. "HO02: Never guess", "CO01: Choose right over fast", "DC02: Write minimal documentation". It could guide the style of a mergeable skill. — [github.com/Flagsmith/AGENTS.md](https://github.com/Flagsmith/AGENTS.md)
- The new CLI is `Flagsmith/flagsmith-cli` ("next-generation", Go, updated 2026-11-25). Its README documents `flagsmith init` (writes `flagsmith.json`), `segment create --rules @rule.json`, `environment document`, and global `--json` / `--jq <expr>` (or `FLAGSMITH_JSON_OUTPUT`). There is also a `setup-cli` GitHub Action and a Homebrew tap. — [flagsmith-cli](https://github.com/Flagsmith/flagsmith-cli); [setup-cli](https://github.com/Flagsmith/setup-cli)
- A participant flagged a CLI confusion: the current `@flagsmith/cli` vs the legacy `flagsmith-cli` npm package. They asked whether it supports creating multivariate flags on self-hosted instances. This was unanswered on day 1. — Discord #questions
- Third-party community Flagsmith skills already exist on skills.sh and claudskills.com, though not from Flagsmith. — [skills.sh](https://www.skills.sh/membranedev/application-skills/flagsmith); [claudskills](https://claudskills.com/skills/flagsmith/)

### Inferences
- A winning Track 04 skill should probably follow the agentskills.io spec exactly, match the style of Flagsmith's AGENTS.md rules, and target the Go CLI (`--json --jq`), so it is easy to merge into whatever repo Flagsmith creates.

### Gaps
- The actual destination repo is unknown. It may be created after the event.

## Q3. What has historically won WeMakeDevs hackathons?

### Takeaway
WeMakeDevs gives one grand prize per track, chosen "by the judges". Recent winners (2025–2026) are narrowly scoped, opinionated developer or ops tools with one crisp "proof" moment. They feature human approval gates, verification before action, deterministic before/after evidence, and polished READMEs (GIF hero, mermaid diagrams, one-command demo, "what it is NOT"). Most winners include a YouTube demo, and many include a live link. Generic "AI wrapper" apps rarely win.

### Cited Findings
- **Agent Harness Hackathon (TrueFoundry/TrueForge, 2026), the format most like a dev-tool hackathon**
  - Best Use of TrueForge, ONCALL: an on-call agent that carries an incident through to rollback, "recording each step before it runs". It checkpoints the expected revert before pushing and reconciles interrupted runs.
  - Best Code Quality, CapyGuard: separates reading from judging so untrusted content can't instruct the judging agent.
  - Best Blog, Mayday: an incident responder that "waits for a human before changing anything".
  - Best Use of Bright Data, AgentRadar: treats review findings as hypotheses and labels them confirmed, unreproduced, and so on.
  - Source: [trueforge projects](https://www.wemakedevs.org/hackathons/trueforge/projects); X: [WeMakeDevs](https://x.com/WeMakeDevs/status/2098065522458022141)
- **ONCALL README pattern:** badges; a mermaid technical map; a "Deep dive | What it proves" table linking docs for architecture, safety boundaries, durable remediation, security model, verification strategy and design decisions; a one-line pitch. — [ONCALL repo](https://github.com/ElijahUmana/oncall-trueforge-hackathon)
- **Agents of SigNoz (Jul 2026), one winner per track**
  - Track 01, OpenTelemetry Instruments for CrewAI: fills a real ecosystem gap (CrewAI had no OTel support).
  - Track 02, DebugProof: "a release gate that injects the same failure into a baseline and a candidate build, then scores the SigNoz evidence to block a release that isn't debuggable."
  - Track 03, RootCause: observability for a hydroponic farm.
  - All three have YouTube demos.
  - Source: [signoz projects](https://archive.wemakedevs.org/hackathons/signoz/projects)
- **DebugProof README pattern:** a one-line value prop ("Prove every release is diagnosable"); explicitly "intentionally **not** AI evaluation, anomaly detection, or runtime self-healing"; a side-by-side "Baseline v1 PASS 100/100 / Candidate v2 FAIL 40/100" release passport; an offline deterministic demo (`uv run debugproof demo`) plus a local end-to-end path. — [DebugProof](https://github.com/Dhruv-Sachdev1313/debugproof)
- **The Hangover Part AI (Cognee, Jun–Jul 2026)**
  - Track 1 winner, Lethe: on-call memory that "forgets, and proves it". It hard-deletes data, then re-queries to prove it's gone.
  - README: banner GIF; an "18 seconds" hero GIF of the same question asked twice; a live HF Space; a receipt ("Forgot 2 documents · 10 graph nodes…"); a comparison against competitors (Azure SRE Agent, Graphiti, mem0).
  - Track 2 winner: Classroom Memory.
  - Best blog: RealtyRecall.
  - Source: [cognee projects](https://archive.wemakedevs.org/hackathons/cognee/projects); [Lethe](https://github.com/vinayaksonthalia/lethe)
- **Graph Hacks (FalkorDB, Oct 2026):** one winner per track, "Picked by the judges", from projects filed over four days. Winners were Precedent Graph (is a Supreme Court judgment still good law?), Pathaway (prize: PS5 + GTA VI) and KT Brain. The best blog had a quantified title: "Recall 33 stores, not 71". — [falkordb projects](https://www.wemakedevs.org/hackathons/falkordb/projects)
- **FutureStack GenAI 2025 (Cerebras/Meta/Docker, older, Oct 2025):** VoiceGraph (Cerebras), Sure AI (Llama), SRE Sentinel (Docker: monitors containers, does RCA and fixes via MCP). 5,000+ registrations. — [futurestack projects](https://archive.wemakedevs.org/hackathons/futurestack25/projects); [X](https://x.com/WeMakeDevs/status/1978741463698841952)
- **The UI Strikes Back (Tambo, Feb 2026):** 1st DealDesk-Tambo (an AI contract workspace), 2nd Fireflow (an NL-to-n8n-style workflows tool), 3rd Brilliant (a chat calendar). — [tambo projects](https://archive.wemakedevs.org/hackathons/tambo/projects)
- **Back to the Metadata (OpenMetadata, Apr 2026):** three winners are named, but no project details are published. — [openmetadata projects](https://archive.wemakedevs.org/hackathons/openmetadata/projects)
- **Scale of the field:** the Flip the Switch hackathon (Nov 4–7, 2026; $10K; similar 4-criterion rubric: use of sponsor, technical execution, creativity and impact, presentation via demo video and README) had **702 submitted projects**. — [switch](https://www.wemakedevs.org/hackathons/switch); [switch projects](https://www.wemakedevs.org/hackathons/switch/projects)
- **Bharat Builds Tour First Commit (AWS, Sep 2026):** "16,000+ participants … only 3 teams came out on top". — [X](https://x.com/WeMakeDevs/status/2103406969923219680); [winners](https://www.wemakedevs.org/aws/first-commit/projects)
- **Flagsmith's own earlier hackathon (older, 2025):** Hack the Flag on HackQuest (Jan–Mar 2025, $1,000) judged on innovation, UX, relevance to theme and presentation. — [HackQuest](https://www.hackquest.io/hackathons/HackTheFlag)

### Inferences
- Recurring winner DNA: (1) a narrow, named problem developers feel ("block a release that isn't debuggable", "forget and prove it"); (2) the sponsor's product doing load-bearing work; (3) human-in-the-loop and verification-before-action safety; (4) a single deterministic "hero beat" shown in under 20 seconds, which demos and GIFs exploit; (5) a README that says what the project is *not* and links "what it proves" docs; (6) a reproducible offline or one-command demo, plus a live link where possible.
- Expect roughly 500–1,000 submissions here (6,860 registrants; Switch had 702 submissions at a similar scale), with one winner per track. Standing out on demo clarity and rigor matters more than feature count.

### Gaps
- No published judge feedback or scoring rationale was found for any past WeMakeDevs event. Winner blurbs are the only signal.
- I didn't watch the winners' demo videos, so their video structure was not analyzed.

## Q4. What are competitors in THIS hackathon building? Which tracks and ideas are crowded?

### Takeaway
A GitHub search on day 1 already shows about 160 Flagsmith repos created since Nov 14, many explicitly for Toggle Wars. The most crowded spaces are the example ideas from the hackathon page: stale-flag cleanup agents, "prompt → experiment with human approval" agents (at least 8 repos named FlagPilot or similar), 3-field vs 6-field signup tests, landing-headline tests, and "ship safely / gradual rollout" skills. Track 04 got its first wave on day 1, mostly copying the five suggested ideas. Less-crowded niches: statistically rigorous experiment tooling, Track 03 deep integrations (Grafana, Postgres, VS Code), and creative Track 01 hypotheses.

### Cited Findings (GitHub search `flagsmith created:>=2026-11-14`, 160 results; `"toggle wars"`, 30 results; run 2026-11-26 via `gh search repos`)
- **Track 02 "prompt-to-experiment, human-approved" agents (very crowded):** flagpilot (several separate repos: "one prompt in, one Flagsmith experiment out, human approved"; "Closed-loop AI Flagsmith Experimentation Engineer with Human Approval Gates"; "AI agent that runs Flagsmith A/B experiments end to end"), FLAGPILOTX (GitHub issue → experiment), ExpAgent, togglepilot, testpilot (MCP + CLI + dashboard), experimentation-copilot, experiment-steward, flagsmith-preflight, studio-experiment-pilot, toggle-wars-agent, flagforge (MCP server: "set up feature flags and A/B experiments with one AI prompt"). On Discord, one team called its Track 02 idea "an AI agent that takes the busywork out of running experiments… keeping a human in charge of every change". — GitHub; Discord #questions
- **Stale-flag / flag-debt cleanup (very crowded across Tracks 02, 03 and 04):** flag-reaper (plus a demo shop), flag-janitor (two repos), flagsmith-sweeper (GitHub Action), flag-debt (CLI + Action, self-hosted), flagguard-ai, FlagPilot-AI ("flag debt manager Agent Skill"), FlagSmithOps (skills: "safe flag cleanup and incident response"). A Track 03 Discord post planned a starter template with agent tooling for the full lifecycle, including stale-flag PRs.
- **Release safety / rollback / kill switch:** flag-circuit-breaker (auto kill switch on error jump), Flagsmith_Agent (Google ADK + MCP auto-revert), FeatureGuard-AI, SentinelsOps-FlagsmithGaurd, releasepilot, relay-flags (agent changes ship behind flags sized by risk), switchyard (release-safety lab), FlagFlight and rollback-drill, flagpact (test a config change against every app version), flag-contract (contract tests), rollout-replay and rollout-preflight. FlagForge (Track 03 on Discord): dependency analysis, release risk, runtime monitoring.
- **Track 04 Agent Skills seen on day 1:** flagsmith-why (explain, compare, code-gated safe fix), flagsmith-incident-triage ("Put out the fire"), ship-it-safely and ship-safely ("Ship this safely": recon, approval stop, gradual rollout, health gates, kill), flagsmith-prove-it-skill ("Prove it works"), flagsmith-migrate-parity and liftover ("Move us to Flagsmith" from Unleash/env vars with a per-user parity proof), FlagGuard (rehearse a flag change with approval and verified rollback), FlagSmithOps, FlagPilot-AI, flagpilot. All five suggested ideas already have at least one competitor.
- **Experiment-quality / stats tooling (directly overlaps an ML/stats background):** **marshal**, "Adaptive traffic allocation for self-hosted Flagsmith Experimentation: traffic follows the evidence" (a bandit approach); **verdict** / **flagsmith-verdict**, "refuse to ship on noise", a single decision when results arrive; **lander-flagsmith**, "lands the Flagsmith experiments you already have, and refuses the ones you should not trust"; **last-call** (finish experiments, ship winner via PR); **flagmedic** (catches broken measurement before shipping); **experiment-doctor** (finds setup bugs that silently drop events; Track 01); **lintmus** (lints SDK code for experiment-breaking mistakes); **expdrift** (PR checks of event names, IDs and variation keys against live experiments); FlagPilot-AI variant ("identifies unreliable A/B test results"); FlagIQ; **understudy** ("Rehearse a Flagsmith experiment on AI personas before real traffic arrives"; Track 01).
- **Track 01 classic A/B apps (crowded with the suggested ideas):** at least three 3-field vs 6-field signup tests (toggle-wars-signup, Pulseflow, onboardlift), landing-headline tests (buzzitbro), CTA tests (courseclick-lab), plus more original ones: install-ab (A/B/C of a CLI install section), pacing-wars (retry with jitter vs token pacing on 429s), goslow (real page-speed test with Chrome), payfirst (COD vs UPI-prepaid nudge), CiteTrace (do highlighted citations help verify AI claims), prompt-releases and roast-my-code (A/B testing AI prompts), recalldeck (recall-first vs re-read study), parcel-math, mausamcover, bous-paw (fees upfront), heirloom, rollback-drill.
- **Track 03 self-hosted / OSS builds:** flagscope (Experimentation inside Grafana), pgsmith (flag evaluation compiled to SQL inside Postgres), flaglens and FlagLens (a VS Code extension and a drift dashboard), flagsmith-x-ray-extension (Chrome), flagledger (tamper-evident audit / ISO 27001 sidecar), FlagGate (approval + audit), ToggleDock (self-hosted devtools playground), flag-flight-recorder (reproduce flag-dependent failures as regression tests), greengate (carbon-aware flags), flagsmith-railway-template, Flagsmith-on-kubernetes, flagshots (a GitHub Action that screenshots each variant on PRs), RoboFlag (physical AI rollouts), RelayQuell.
- **Noise:** many repos tagged Flagsmith with Sarvam AI / NudgeBee / festive themes (raktflow, shagun-ledger, bolo, puja-saathi, etc.) appear to belong to a different concurrent hackathon that also uses Flagsmith, not Toggle Wars.
- **Track counts by explicit label in repo name or description:** Track 01: 16, Track 02: 5, Track 03: 2, Track 04: 3; "skill" appears in 12 repos. — GitHub search, 2026-11-26
- **Discord sentiment:** a participant felt Track 02 ideas "can get implemented in just claude+mcp way" and would have "very low chance to win as simple wrapper". Track 03 confusion about what counts was common ("can't understand what do"). There were no Track 04-specific questions in #questions as of day 1. — Discord #questions / #general

### Inferences
- Crowded: generic prompt→experiment agents, stale-flag cleanup, ship-safely skills, and the 3-vs-6-field signup test. Winning there needs a clearly superior proof moment.
- Highest leverage for a Bayesian/ML-savvy builder: experiment-rigor tooling that the official blog explicitly values ("refuse to ship on an 84% that still has noise"). It is already contested by marshal, verdict, lander, flagmedic and experiment-doctor, so differentiation would need real statistical depth (e.g., sequential-testing correctness, sample-ratio-mismatch detection, guardrail metrics, power/expected-loss stopping rules, validated with simulation). Alternatively, use it as a Track 01 entry whose experiment is itself unusually rigorous.
- Track 04 ($500) is the smallest prize, but the bar is concrete (token count, safety) and the reward includes being merged into an official Flagsmith repo, which is strong for an OSS/GSoC profile. It now has at least 10 competitors, all built on the five suggested ideas. An unsuggested but complete job (e.g., "experiment health check / SRM audit then ship winner", or "flag-interaction audit") might stand out.
- The ops lead's multi-track statements mean a strong Track 01 experiment built with a skill or agent could be filed under a second track as well, if organisers confirm in writing.

### Gaps
- The GitHub search caps results and only finds public repos with "flagsmith" or "toggle wars" in metadata. Many entrants will have private or unnamed repos until submission. The counts are a lower bound, and the per-track labels are self-reported.
- X/Twitter, LinkedIn and Reddit chatter about Toggle Wars could not be retrieved: web search found no indexed posts, and the WeMakeDevs X posts found were for other events. The webinar comments were not readable.
- #find-teammates and the WeMakeDevs Discord were not read. The channel isn't on the user's list, and the user doesn't appear to be in the WeMakeDevs server.
