# Track 02: AI Agents and Feature Flags (Toggle Wars): tooling, market gap, winning ideas

Research date: 2026-11-26. Scope: the Flagsmith MCP server, CLI and Admin API; competitor AI and flag features; real pain points and incidents; differentiated agent ideas for a 3.5-day build (Nov 26 to Nov 29, 8 PM IST).

## Q1. What exactly can an agent do with Flagsmith today (MCP server, CLI v2, Admin API, webhooks, feature health, code references)?

### Takeaway
Flagsmith's official MCP server is broad. It has 48 core tools, including code references, evaluation data, feature-health events, lifecycle counts and Beta experiment and metric tools. Change requests and release pipelines are Enterprise-only, and some tools work only with or only without v2 versioning. Several building blocks an "SRE-grade" agent needs (audit-log stream, webhooks, health alerts) exist only as webhooks or raw API, not as MCP tools. That leaves room for an agent that connects these pieces.

### Cited Findings
**MCP server**
- The hosted endpoint is `https://mcp.flagsmith.com`, with nothing to install. Self-hosted deployments run it as an extra container. A local stdio option runs via `uvx` from the `mcp` subdirectory of the main repo, with `TRANSPORT=stdio` and `FLAGSMITH_API_TOKEN` set. — [Flagsmith MCP docs](https://docs.flagsmith.com/integrating-with-flagsmith/mcp-server)
- Auth: OAuth for interactive clients (browser login). Headless or CI agents send an Organisation API key in `Authorization: Api-Key ser.xxx`; the `Api-Key` prefix is required. Stdio supports API key only. — [Flagsmith MCP docs](https://docs.flagsmith.com/integrating-with-flagsmith/mcp-server)
- Supported clients: Claude Code, Claude Desktop, Cursor, Codex CLI, Windsurf, Gemini CLI, VS Code, plus any client that supports Streamable HTTP MCP. — [Flagsmith MCP docs](https://docs.flagsmith.com/integrating-with-flagsmith/mcp-server)
- The 48 core tools include:
  - **Flags:** `create_feature`, `update_feature`, `get_feature_flag`, `list_project_features` (with `environment=<id>` it returns live state and override counts), `update_feature_state`, `update_environment_feature_state`.
  - **Variants:** multivariate option CRUD.
  - **Segments:** `create_project_segment`, `update_project_segment`, `create_segment_override`, `list_feature_segments`, `delete_feature_segment`.
  - **v2 versioning:** `create_/get_/publish_environment_feature_version*` and `*_version_state`.
  - **Observability and lifecycle:** `get_feature_code_references`, `get_feature_evaluation_data`, `get_feature_health_events`, `get_feature_lifecycle_counts`, `get_feature_external_resources`.
  - **Experimentation (Beta):** `create_experiment`, `get_experiment`, `get_experiment_exposures`, `get_experiment_results`, `list_experiments`, `update_experiment`, `create_metric`, `get_metric`, `list_metrics`, `update_metric`.
  - **Org:** listing organisations, projects, environments and groups, plus invites.

  — [Flagsmith MCP docs](https://docs.flagsmith.com/integrating-with-flagsmith/mcp-server)
- The 7 Enterprise-only tools are `create_environment_feature_change_request`, `list_environment_change_requests`, `list_project_change_requests`, `add_feature_to_release_pipeline`, `get_release_pipeline`, `list_project_release_pipelines` and `list_organization_roles`. — [Flagsmith MCP docs](https://docs.flagsmith.com/integrating-with-flagsmith/mcp-server)
- Stated limitations:
  - The server is an "early release" that may be rough around the edges.
  - Some tools work only on v2-versioned environments and others only on non-v2 ones. Check each environment's `use_v2_feature_versioning`.
  - Experiment exposures and results return null until they are computed.
  - The old Gram-hosted server (`app.getgram.ai/mcp/flagsmith-mcp`) is deprecated (shutdown 30 June 2026), and the `Mcp-Flagsmith-Token-Auth` header was replaced.

  — [Flagsmith MCP docs](https://docs.flagsmith.com/integrating-with-flagsmith/mcp-server)
- Flagsmith's own example prompts are basic chat-ops: "create a flag and enable in staging", "show pending change requests", "build agents that create kill switches for new deployments", "automate segment updates from external analytics data". — [Flagsmith MCP docs](https://docs.flagsmith.com/integrating-with-flagsmith/mcp-server)
- Flagsmith's launch post (Nov 2025) pitches the MCP server for identifying and removing stale flags, comparing flag status across environments, and creating change requests. It argues that "AI agents are going to become first-class members of development teams." — [Flagsmith blog: We Built Our Own MCP Server](https://www.flagsmith.com/blog/flagsmith-mcp-server) (summary from search snippet; full post not opened)

**CLI v2**
- The CLI is Go-based (module v2, v2.0.0). Commands:
  - `init` writes `flagsmith.json`; `config` shows the resolved context.
  - `flag list|get|update|enable|disable|delete|reorder`, with targeting flags `--segment`, `--identifier` and `--weight key=pct`.
  - `segment list|get|create|update|delete`, with `--rules @file`.
  - `feature list|get|create|update|delete`, `feature variant ...`, and `--archive`.
  - `org`, `project`, `environment list|get|create|update|delete|clone`, `environment key ...`, and `environment document` (local-evaluation JSON).
  - `evaluate [feature] --identity --trait k=v --persist --js --test`. `--test` fails if a named flag is disabled, which suits CI.
  - `login`/`logout` (OAuth PKCE), `auth status`, `auth token`.
  - `api <path>`: a curl-like raw Admin API call with the CLI's credentials applied.
  - Global options: `--json`, `--jq <expr>`, `--api-url`.

  — [flagsmith-cli GitHub](https://github.com/Flagsmith/flagsmith-cli)
- Write operations (`flag update/enable/disable/reorder/delete`) need Flagsmith 2.263.0 or newer. The env vars are `FLAGSMITH_API_KEY`, `FLAGSMITH_ENVIRONMENT_KEY`, `FLAGSMITH_API_URL` and `FLAGSMITH_JSON_OUTPUT`. — [flagsmith-cli GitHub](https://github.com/Flagsmith/flagsmith-cli)

**Code references, stale flags, feature health, webhooks**
- Code References are collected by a GitHub Actions reusable workflow, or three chained actions: fetch names, scan, upload. Scanning runs on the CI runner and only file paths and line numbers go to Flagsmith. It needs `FLAGSMITH_PROJECT_ID` and a `FLAGSMITH_CODE_REFERENCES_API_KEY`. Only GitHub is supported. — [Flagsmith Code References docs](https://docs.flagsmith.com/managing-flags/code-references)
- Stale-flag detection is a single binary `Stale` tag. A flag gets it when there has been no change in any environment for N days (default 30). It requires the **Scale-up or Enterprise plan** and Feature Versioning enabled on at least one environment. Flags marked "permanent" are excluded. There are no richer lifecycle stages on that page. — [Flagsmith Stale Flags docs](https://docs.flagsmith.com/managing-flags/stale-flags)
- Feature Health (Beta) accepts alerts from Grafana or Prometheus Alertmanager, or a generic webhook. The webhook payload has `feature` (required), `status` (`healthy`/`unhealthy`), optional `environment`, and `reason` with `text_blocks`/`url_blocks`. It **marks** features and environments unhealthy. The docs do not say it auto-disables flags; a Release Pipeline can use Feature Health as a kill switch to abort a release. — [Flagsmith Feature Health docs](https://docs.flagsmith.com/advanced-use/feature-health)
- Grafana alerts need a `flagsmith_feature` label that matches a feature name. — [search summary of Flagsmith feature health docs/commit](https://docs.flagsmith.com/advanced-use/feature-health)
- Environment webhooks fire `FLAG_UPDATED` on create, value or state change, or identity/segment override. The payload includes `new_state`, `previous_state` and the changing user. Audit-log webhooks stream every organisation audit entry as it happens. HMAC-SHA256 signature in `X-Flagsmith-Signature`. — [Flagsmith webhooks docs](https://docs.flagsmith.com/system-administration/webhooks); [Hookdeck guide](https://hookdeck.com/webhooks/platforms/guide-to-flagsmith-webhooks-features-and-best-practices) (third-party)
- Flagsmith's own AI content recommends storing prompts as string flags or remote config, and testing system prompts, model endpoints and inference configs. It also mentions pairing with LangWatch for evaluation. Flagsmith has no dedicated "AI Config" product in these sources. — [Flagsmith: Progressive Delivery for LLM features](https://www.flagsmith.com/blog/progressive-delivery-llm-powered-features); [Flagsmith: De-risking AI adoption](https://www.flagsmith.com/blog/de-risking-ai-adoption-feature-flags) (snippets)

### Inferences
- **The MCP server has no audit-log, webhook or identity tools.** There is also no `delete_feature` tool (only `update_feature`) and no "who changed what in the last 30 minutes" query. Any agent that needs a change timeline must subscribe to audit-log or environment webhooks, or call the raw API through `flagsmith api`. A hybrid design (MCP for actions, webhooks for events, CLI for CI) uses all three surfaces, which matches the hackathon tip.
- **Human approval is Enterprise-gated.** Flagsmith's native approval primitive is change requests, and those tools are Enterprise-only. An agent that builds its own approval layer (Slack or GitHub buttons, then execution) works on any plan and directly hits the judging criterion "a human approves changes". Before building on change requests, confirm whether the hackathon or trial account has them.
- **Stale detection is weak and plan-gated.** It is a time-since-last-change tag on paid plans only. Evaluation data, code references and lifecycle counts are available as core MCP tools, so an agent can compute a much better staleness signal than the native tag.
- **Feature Health "marks" but does not "act".** The gap between "unhealthy" and "someone flips the kill switch" is exactly where an approval-gated agent fits.
- **The v2 and non-v2 split is a practical trap.** The agent must branch on `use_v2_feature_versioning`. Handling it correctly is a "technical excellence" signal judges from Flagsmith will notice.

### Gaps
- I couldn't confirm which plan or trial the hackathon gives participants (Enterprise tools, Feature Health Beta, experiments Beta).
- I couldn't confirm exact REST endpoints and response schemas for evaluation data, feature health events or the audit-log list. Check the OpenAPI spec at api.flagsmith.com, or call `flagsmith api` live.
- The full Flagsmith MCP launch blog post was not opened; its claims come from search snippets.
- I didn't verify the official audit-log webhook payload field names. Third-party sources say they are undocumented.

## Q2. What do competitors already offer in AI plus feature flags, and where is the gap?

### Takeaway
LaunchDarkly is far ahead:
- MCP, CLI and about 30 open-source agent skills.
- A flag-cleanup skill that creates PRs, and a Copilot plugin.
- Guarded rollouts with automatic rollback.
- "AgentControl" (formerly AI Configs) for prompts and models.
- Vega, an AI root-cause assistant that starts after an automatic rollback.

GrowthBook and PostHog have MCP plus stale-flag tooling. So the three example ideas (experiment from a prompt, PR flag-wrapper, stale cleanup) and "prompt/model as flags" are **already shipped by competitors**. They are novel only within the Flagsmith ecosystem. Less-covered ground: verifying kill switches before an incident, pre-change risk analysis of a flag flip, correlating alerts with flag changes, and agent-safety guardrails around flag writes.

### Cited Findings
- **LaunchDarkly guarded rollouts for AI Configs:** traffic moves in steps, is compared on chosen metrics such as judge scores, and can notify or roll back automatically, configured per metric. A 13 March 2026 changelog entry removed relative-difference and configurable regression thresholds. — [LaunchDarkly changelog archive](https://launchdarkly.com/docs/home/changelog/archive) (via search summary)
- **LaunchDarkly cleanup:**
  - A GitHub Copilot plugin removes stale flag evaluations and archives flags.
  - Open-source `ai-tooling` skills include a flag-cleanup skill (a PR that hardcodes the winning variation) and a stale-flag discovery and removal-readiness skill.
  - Docs describe identifying the PRs that Vega creates during flag cleanup.
  - "Release Autopilot" automates flagging, rollouts, rollbacks and cleanup.

  — [launchdarkly/ai-tooling README](https://github.com/launchdarkly/ai-tooling/blob/main/README.md); [launchdarkly-github-agent](https://github.com/launchdarkly/launchdarkly-github-agent); [LD Agent Integrations page](https://launchdarkly.com/how-it-works/agent-integrations/) (page fetch failed; facts via search summary)
- **LaunchDarkly "Self-healing AI agents" post (19 Nov 2026):**
  - The loop is detect (traces, LLM-judge scores 0.0–1.0), then diagnose (config-tagged traces or Vega), then recover (roll back, fallback model, reroute), then fix through a guarded rollout.
  - AgentControl keeps prompts, models and parameters in configs.
  - Humans pre-define metrics, thresholds and fallbacks, and automation runs only those pre-approved actions before notifying on-call.
  - The post says agents "shouldn't" fix themselves without oversight.
  - Some Release Autopilot capabilities are "currently in beta".

  — [LaunchDarkly blog](https://launchdarkly.com/blog/self-healing-ai-agents/)
- **GrowthBook 4.4** added a stale-flag detection endpoint, so an agent can pull stale flags and then find code references to clean up. It has an MCP server for Cursor, Claude Code and Codex. Its guidance is that agents should propose replacement values and run tests, with archiving and removal left to engineering review. — [GrowthBook 4.4](https://www.growthbook.io/blog/growthbook-4-4); [GrowthBook MCP top 5](https://www.growthbook.io/insights/top-5-things-growthbook-mcp-server); [GrowthBook flag tech-debt guide](https://www.growthbook.io/blog/engineering-guide-feature-flag-technical-debt)
- **PostHog MCP** has flag tools, including a status check (active, stale or deleted) and soft delete. Its example prompts include "find flags not evaluated in 90 days". — [PostHog: Manage feature flags over MCP](https://posthog.com/docs/feature-flags/surfaces/mcp)
- **Harness FME (Split)** has a "release agent" with MCP tools. — [Harness FME release agent MCP tools](https://developer.harness.io/feature-management-experimentation/use-fme/release-agent/mcp-tools) (listed in search results; not opened)
- **Uber Piranha** (2020, open source) refactors stale-flag code using ASTs and sends the diff to the flag author for review. It removed about 2,000 stale flags on Android and iOS. Uber found deciding whether a flag is stale "surprisingly non-trivial"; the base criterion is a 100% rollout to treatment or control. Some flags are kept on purpose as kill switches, and authors may have left the organisation. Languages: Objective-C, Swift, Java. — [Uber Engineering: Piranha](https://www.uber.com/blog/piranha/)
- An independent scan by FlagShark (a vendor) gave PostHog's own repo a Flag Health Score of 21/100 and found 2 of 4 GrowthBook flags stale. Small sample, vendor-run. — [FlagShark blog](https://flagshark.com/blog/scanning-feature-flag-companies-stale-flags/)
- A FeatBit post (a competitor of Flagsmith) recommends that agents propose flag changes while humans keep authority over production exposure. — [FeatBit blog](https://www.featbit.co/blogs/flagsmith-ai-feature-flags-alternative) (snippet)

### Inferences
- **Saturated:** stale-flag cleanup PRs (Piranha, LaunchDarkly, GrowthBook), prompt and model configs plus guarded rollback (LaunchDarkly AgentControl), and "create a flag or experiment from chat" (every MCP server). Entries copying the three example ideas will look alike and also overlap LaunchDarkly's shipped features. Judges from Flagsmith will know this.
- **Thinly covered by anyone:**
  - **Proactive kill-switch verification** ("does flipping this flag actually work and keep the app healthy?").
  - **Pre-flight blast-radius analysis** of a flag change before it happens.
  - **Alert-to-flag-change correlation** for Flagsmith users. Vega is LaunchDarkly-only.
  - **Statistical auditing** of experiment results (SRM, peeking, underpowered tests) written as a decision memo.
  - **Guardrails for AI agents that write flags** (risk tiers, approval, dry-run).

  I found no product doing kill-switch fire drills specifically. That is absence of evidence from a limited search, not proof.
- **For Flagsmith specifically,** the strongest pitch is that Flagsmith already has the sensors (Feature Health, code references, evaluation data, webhooks) but no "brain" connecting them. An agent that closes this loop is credible, demos well, and shows deep use of Flagsmith.

### Gaps
- The LaunchDarkly agent-integrations page failed to fetch (socket hang up), so the exact LD MCP tool list wasn't verified.
- Statsig status is unclear. A search snippet claimed Amplitude would take over the Statsig brand in May 2026; this is unverified and may conflict with other reports of an earlier acquisition. Don't cite it without checking.
- I didn't research Unleash (e.g. Unleash MCP or impact metrics), Vercel Flags, or Gitar. Their AI features are unknown here.
- I found no source on whether GrowthBook or Statsig auto-check SRM. Many experimentation platforms do, so assume an SRM check alone is not novel.

## Q3. What real pain points and incidents should an entry anchor its story on?

### Takeaway
There are four well-documented incident archetypes, each mapping to an agent idea:
1. **A risky change shipped without a flag:** Google Cloud, June 2025.
2. **Pulling a kill switch that had never been exercised on that path** caused its own outage: Cloudflare, 5 Dec 2025.
3. **A repurposed or stale flag** triggered dead code: Knight Capital, 2012, more than $460M lost.
4. **The flag service itself failing or returning stale defaults:** PostHog, Sept and Oct 2025; LaunchDarkly, Oct 2025.

Flag debt is a chronic, widely acknowledged pain, but most sources are vendor blogs. I found no direct Reddit or HN threads.

### Cited Findings
- **Google Cloud, 12 June 2025:**
  - A new Service Control quota-policy feature from 29 May had a null pointer. A policy row with blank fields replicated globally within seconds, putting binaries into crash loops in every region.
  - The report says the change "did not have appropriate error handling nor was it feature flag protected", and that a flag would likely have caught it in staging.
  - Remediation: "enforce all changes to critical binaries to be feature flag protected and disabled by default." Recovery in us-central1 was slowed by missing randomized exponential backoff.

  — [Google Cloud incident report](https://status.cloud.google.com/incidents/ow5i3PPK96RduMcb1SsW)
- **Cloudflare, 5 Dec 2025:**
  - Engineers used the rulesets "killswitch", which reads from the global configuration system, following their standard procedure. It had never been applied to a rule with an "execute" action.
  - A latent bug in the older FL1 proxy (Lua reading a nil `rule_result.execute`) produced HTTP 500s from 08:47 to 09:12 UTC, affecting roughly 28% of Cloudflare HTTP traffic. It was fixed by reverting.

  — [Cloudflare postmortem](https://blog.cloudflare.com/5-december-2025-outage/) (details via excerpts and secondary coverage such as [ThousandEyes](https://www.thousandeyes.com/blog/cloudflare-outage-analysis-december-5-2025)); Cloudflare's follow-up resilience plan: [Fail small](https://blog.cloudflare.com/fail-small-resilience-plan/) (not opened)
- **Knight Capital, 1 Aug 2012:**
  - New RLP code repurposed a flag once used for the old "Power Peg" function. One of eight servers still had the old code, so flagged orders triggered it.
  - More than 4 million orders were sent while trying to fill 212 customer orders, for a loss of more than $460M. Knight had not retested Power Peg after an earlier refactor.
  - The SEC fined Knight $12M.

  — [SEC press release 2013-222](https://www.sec.gov/news/press-release/2013-222); [summary of SEC order](https://www.jrvarma.in/blog/Y2013/Knight-Capital.html)
- **Flag service outages:**
  - PostHog, 29 Sept 2025: about 1h48m, with about 78% of US flag evaluation requests failing with 504s. A separate post-mortem covers recurring flag outages in Oct 2025.
  - LaunchDarkly, 20 Oct 2025: started from an AWS regional outage and got worse when it fell back to a cold-cache legacy route that caused excessive SDK retries.

  — [PostHog post-mortem 2025-09-29](https://posthog.com/handbook/company/post-mortems/2025-09-29-flags-is-down.md); [PostHog recurring outages 2025-10-21](https://posthog.com/handbook/company/post-mortems/2025-10-21-feature-flags-recurring-outages.md); [LaunchDarkly Oct 20 post](https://launchdarkly.com/blog/what-happened-what-we-learned-and-how-were-improving/)
- An HN commenter described two major incidents in two years caused by their flag service failing to return flag states and old flags unintentionally being set to false. — [HN thread listing](https://news.ycombinator.com/threads?id=130R) (via search summary; single anecdote)
- Flag debt:
  - Vendors paraphrase Reddit developers saying code ends up "littered with conditional statements", and that flag removal belongs in the definition of done. — [Statsig perspectives](https://statsig.com/perspectives/feature-flag-debt-management) (secondhand, vendor)
  - Datadog says unused flags raise the risk of incidents when stale logic interacts with new code. — [Datadog stale flags](https://docs.datadoghq.com/ja/feature_flags/concepts/stale_flags)
  - ConfigCat says flag debt can persist "for years" with nobody sure what a flag does. — [ConfigCat](https://configcat.com/blog/2022/07/08/how-long-should-you-keep-feature-flags/)

### Inferences
- **Cloudflare's 5 Dec incident is a strong hook for a novel idea.** A kill switch is useless or even dangerous if its "off" path has never been exercised. Few teams test it, and no vendor in this research sells "kill-switch fire drills".
- **Google's remediation reads like a product spec** for a flag-coverage PR check: critical-path changes must be behind a flag that is off by default. This is close to the page's example "PR reviewer" idea, so it needs a twist, such as policy-as-code for critical paths or verifying the flag-off default path compiles and tests.
- **Knight Capital is the canonical story for a "flag-reuse / zombie flag" detector**: the same flag name re-created after archive, or a flag with a code reference in one service but not another.
- The pain-point evidence is mostly vendor marketing plus three to four primary postmortems. In a demo, cite the primary postmortems (Google, Cloudflare, SEC), not vendor blogs.

### Gaps
- I found no actual Reddit (r/devops, r/ExperiencedDevs, r/SRE) or HN threads with first-hand flag-debt quotes; search returned only vendor paraphrases. X was not searched.
- CrowdStrike, July 2024, was a content/config update (channel file), not a feature flag. I didn't re-verify details in this pass, so frame it only as a "config push without staged rollout" analogy.
- I didn't verify the dev.to claim that Cloudflare's 5 Dec killswitch disabled a "testing tool".

## Q4. Differentiated agent ideas (5–8), with honest assessment of novelty, fit and feasibility

### Takeaway
The best bets combine the sensors Flagsmith already has (Feature Health, code references, evaluation data, webhooks, the CLI's `evaluate --test`) with an approval-gated agent that turns signals into one reviewed action and a clear report. The two most differentiated and demo-able ideas:
- **(A) Kill-Switch Fire Drill:** proactively proves each kill switch works, anchored on Cloudflare, Dec 2025.
- **(B) Flag Incident Copilot:** alert, then the suspect recent flag change, then a one-click approved flip and an auto-written postmortem, anchored on Feature Health and audit webhooks.

Combining A and B into one "Flag SRE agent" with a shared approval layer is the strongest single entry. (C), the pre-flight blast-radius reviewer, is the best lower-risk alternative.

### Cited Findings
(The facts these ideas rest on, already cited above.)
- Feature Health marks features unhealthy from Grafana, Alertmanager or webhook alerts, but the docs don't say it flips flags. — [Feature Health docs](https://docs.flagsmith.com/advanced-use/feature-health)
- Environment and audit-log webhooks stream `FLAG_UPDATED` with new and previous state and the actor. — [Flagsmith webhooks docs](https://docs.flagsmith.com/system-administration/webhooks)
- MCP exposes `get_feature_code_references`, `get_feature_evaluation_data`, `get_feature_health_events`, `list_feature_segments` and the Beta experiment-results tools. Change requests are Enterprise-only. — [Flagsmith MCP docs](https://docs.flagsmith.com/integrating-with-flagsmith/mcp-server)
- The CLI has `evaluate --test`, which fails if a flag is disabled, `environment document`, `environment clone`, and a raw `api` passthrough. — [flagsmith-cli](https://github.com/Flagsmith/flagsmith-cli)
- LaunchDarkly already does auto-rollback plus Vega root-cause analysis, prompt and model configs (AgentControl), and cleanup PRs. — [LD self-healing agents](https://launchdarkly.com/blog/self-healing-ai-agents/); [LD ai-tooling](https://github.com/launchdarkly/ai-tooling/blob/main/README.md)
- The Cloudflare killswitch outage, the Google missing-flag outage, and the Knight repurposed flag. — [Cloudflare](https://blog.cloudflare.com/5-december-2025-outage/); [Google](https://status.cloud.google.com/incidents/ow5i3PPK96RduMcb1SsW); [SEC](https://www.sec.gov/news/press-release/2013-222)

### Inferences (the ideas)

**A. Kill-Switch Fire Drill agent (novelty: high; feasibility: high)**
- **What it does:**
  1. Scans flags tagged `kill-switch` (or infers likely ones from names and code references).
  2. In staging (made with `environment clone`), flips each switch.
  3. Runs a smoke-test suite (HTTP checks or Playwright) against the app.
  4. Checks that the "off" path executes: no 500s, and the fallback UI renders.
  5. Restores the flag and produces a "Kill-Switch Readiness Report", graded per switch with evidence.
  6. Optionally runs in CI nightly via GitHub Actions and the CLI.
- **Hook:** Cloudflare, 5 Dec 2025. The kill switch had never been exercised on that path.
- **Why it wins:**
  - It saves real time, since nobody tests kill switches manually.
  - Output is clear: a report card.
  - Human approval is natural, since prod drills are never auto-run, only proposed.
  - No competitor feature found.
- **Risks:** you need a demo app with real fallback paths. Writing "off-path" assertions generically is hard, so the LLM can draft smoke tests from code references, but keep the demo scoped.

**B. Flag Incident Copilot (novelty: medium-high for Flagsmith, medium overall; feasibility: medium-high)**
- **What it does:**
  1. An Alertmanager alert or Feature Health "unhealthy" event arrives.
  2. The agent pulls flag changes from the last N minutes (audit or env webhook log), plus code references and evaluation data.
  3. It ranks the suspects and posts in Slack or a GitHub issue: "`new_checkout_flow` was enabled for 50% in prod 6 minutes before error rate spiked; its code refs touch `payment.py`. Approve disabling?"
  4. On the button press it flips the flag via MCP, or creates a change request if Enterprise.
  5. It watches recovery and drafts a postmortem timeline.
- **Why it wins:** it closes Flagsmith's "marks unhealthy but doesn't act" gap. Human-in-the-loop is natural, and the demo is dramatic: inject a fault, watch the bot catch it.
- **Novelty caveat:** LaunchDarkly has auto-rollback plus Vega. Pitch this as "Flagsmith gets this, open and approval-first."
- **Risks:** infrastructure setup (Prometheus or Grafana alert to Flagsmith plus the agent) can eat a day. Use the generic webhook provider and a synthetic alert to save time.

**C. Pre-flight Blast-Radius Reviewer for flag changes (novelty: medium-high; feasibility: high)**
- **What it does:** before any flag change goes to prod (proposed by a human in Slack, or by another AI agent through MCP), the agent produces a risk brief:
  - Which code paths are affected (code references).
  - What traffic hits them (evaluation data).
  - Which segments and overrides are affected.
  - Staging and prod drift for this flag.
  - Whether this flag was ever evaluated "off" in prod.
  - Whether the name was reused after archive (the Knight pattern).
- It then routes the change by risk tier: low-risk auto-applies in staging, high-risk needs approval.
- **Why it wins:** "clear output plus human approves" is the core of the idea. It reuses many Flagsmith surfaces, so it scores well on "use of Flagsmith".
- **Risks:** less visually dramatic than A or B, and evaluation data may be sparse in a fresh demo project, so seed traffic with a script.

**D. Guardrail proxy for AI coding agents writing flags, a "flag-safe MCP" (novelty: medium-high; feasibility: high)**
- **What it does:** a thin MCP server that wraps Flagsmith's MCP or API for Claude Code, Cursor and other agents:
  - Reads pass through.
  - Staging writes are allowed.
  - Prod writes become a dry-run diff plus a Slack or GitHub approval.
  - Every agent action gets an attributed audit trail.
  - Policy-as-code in a YAML file, e.g. "no agent may change a flag tagged `kill-switch` in prod".
- **Why it wins:** it is timely (agents with prod access are a live fear), it is the literal embodiment of "human approves changes", and it works without the Enterprise change-request feature.
- **Risks:** it is infrastructure-y, so the demo needs a story. Pair it with A, B or C as the safety layer.

**E. Experiment Decision-Memo plus Stats Auditor (novelty: medium; feasibility: medium)**
- **What it does:**
  1. Reads `get_experiment_results` and `get_experiment_exposures` (Beta).
  2. Runs sanity checks: sample-ratio mismatch (chi-square), underpowered tests (MDE vs n), peeking or early stopping, multiple metrics or comparisons, and guardrail metrics.
  3. Writes a one-page decision memo: ship, kill or extend.
  4. On approval, publishes the winning variant and opens a cleanup PR.
- **Why it fits Yajat:** an ML or stats background makes the stats layer credible and explainable.
- **Risks:**
  - The experiment and metric tools are Beta, and results are null until computed, so you may need simulated data.
  - It sits next to the page's "experiments from a prompt" example.
  - SRM checks exist in some platforms.

**F. LLM-app prompt and model flags with an eval-driven rollout ("AgentControl for Flagsmith") (novelty: low market-wide, medium within Flagsmith; feasibility: medium)**
- **What it does:**
  - A small SDK wrapper stores the system prompt, model and temperature as Flagsmith multivariate or remote-config values.
  - An LLM-judge scores live responses.
  - An agent proposes the next variant, ramps traffic in steps, and recommends rollback on regression, with human approval.
- **Honest assessment:** LaunchDarkly AgentControl plus guarded rollouts already do this, so judges may see it as a clone. It is only worth building if positioned as "open, Flagsmith-native" and executed very well.

**G. Environment-drift Detective and Promotion Planner (novelty: low-medium; feasibility: high)**
- **What it does:** diffs flag states, values and segment overrides across dev, staging and prod. It explains the drift in plain English ("prod has 3 segment overrides staging lacks; `beta_pricing` enabled in prod only"), then generates a promotion plan as approvable steps.
- **Honest assessment:** useful but generic. Flagsmith's own MCP blog already pitches "compare flag status across environments". Better as a sub-feature of C.

**H. Flag-coverage gate in CI, after Google's remediation (novelty: low-medium; feasibility: high)**
- **What it does:** policy-as-code marks critical paths (e.g. `payments/`, `auth/`). The PR check fails if changed code in those paths isn't guarded by a flag that is off by default in prod, checked through `flagsmith evaluate --test` or the API. The agent proposes the wrap and creates the flag via MCP.
- **Honest assessment:** this is a variant of the page's example "PR reviewer wraps risky code in flags", which many will copy. The Google-remediation framing and default-off verification are the differentiators, but it probably won't stand out.

**Recommendation and build plan (fits 3.5 days, solo or pair):**
- **Core:** a "Flag SRE Agent" in Python (FastAPI) or Go, combining A and B with D's approval layer:
  - Flagsmith MCP for actions.
  - Webhooks for events.
  - The CLI for CI drills.
  - Slack or GitHub buttons for approval.
  - A small demo app (e.g. Flask or Next.js checkout) with fault injection.
- **Day 1:** demo app, Flagsmith project, webhook receiver, approval flow.
- **Day 2:** the Incident Copilot loop end to end with a synthetic alert.
- **Day 3:** Fire Drill with a readiness report and a GitHub Action.
- **Last half-day:** README with architecture diagram, demo video (lead with the Cloudflare and Google stories in 20 seconds, then a live catch-and-flip), and polish.
- **Must-haves for judging:**
  - Explicit approval step before every write.
  - Clear Markdown/HTML report artifacts.
  - Handle the v2 and non-v2 versioning branch.
  - Show at least five distinct Flagsmith surfaces used: MCP, webhooks, Feature Health, code references, CLI.
- **Main risks:**
  - Enterprise or Beta features may be unavailable, so design fallbacks: the generic health webhook, an own approval layer instead of change requests.
  - Infra yak-shaving: use a synthetic alert generator rather than full Prometheus if time runs short.
  - LLM nondeterminism in prod actions: keep the LLM for ranking and explaining, and make the actual flip a deterministic, approved API call.

### Gaps
- No direct evidence exists on what other Toggle Wars participants are building; the "many will copy the examples" assumption comes from the brief, not verified.
- I didn't verify whether a Flagsmith free or trial account includes Feature Health (Beta), experiments (Beta), code references or webhooks. Check on Day 0 before committing to A or B.
- Novelty claims ("no competitor does kill-switch fire drills") come from a limited search of vendor docs and blogs, so treat them as likely, not proven.
- I didn't check for existing open-source projects on GitHub that do Flagsmith incident bots or kill-switch testing; the GitHub MCP connection failed this session. A quick GitHub search before building is advisable.
