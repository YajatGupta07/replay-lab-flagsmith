# Track 03 "Build on Open Source Flagsmith": ecosystem gaps and candidate ideas (as of 2026-11-26)

Method note: most facts below come straight from the GitHub API (via `gh`) against github.com/Flagsmith on 2026-11-26, plus docs source files in `Flagsmith/flagsmith/docs/docs/**` (the source of docs.flagsmith.com). Reaction counts on Flagsmith issues are very low overall (max 7). Reactions are a weak demand signal here: Flagsmith triages via Linear (a `linear-code[bot]` backlinks most new issues), not via upvotes.

## 1. Self-hosting Flagsmith today: docker-compose, Helm, experimentation stack, EXPERIMENTATION_ENABLED, and pain points

### Takeaway
Basic self-hosting is now easy: one `docker-compose.yml` with Postgres, API/UI and task processor. Experimentation (beta) is on by default and stores events in Postgres. On 2026-11-06 the production-grade experimentation pipeline (ingestion-server → Kafka → warehouse-delivery → ClickHouse) was **removed** from docker-compose. There is now no turnkey way to run it outside Helm/AWS, and part of the docs still describe the old setup. Open pain points: `latest` image tags with no upgrade story, no HA/DR guidance, no per-org warehouse on self-hosted, and an open "self-hosted product metrics" epic.

### Cited Findings
**Current docker-compose**
- The current `docker-compose.yml` runs `postgres` (15.5-alpine), `migrate-db`, `flagsmith` and `flagsmith-task-processor`, with `EXPERIMENTATION_ENABLED: 'true'`, `PROMETHEUS_ENABLED: 'true'`, `USE_POSTGRES_FOR_ANALYTICS`, and a new `WAREHOUSE_CREDENTIALS_SECRET: secret # Change this in production`. All Flagsmith images are `docker.flagsmith.com/flagsmith/flagsmith:latest`. — [docker-compose.yml](https://github.com/Flagsmith/flagsmith/blob/main/docker-compose.yml)
- Recent commit history of docker-compose.yml:
  - 2026-10-16 "feat(docker): run experimentation infra in docker compose (#8752)"
  - 2026-11-06 "feat(docker): Run experimentation on the Flagsmith Postgres database in docker compose (#8884)"
  - 2026-11-19 "fix(docker): restart long-running services after a host reboot (#9014)"
  
  — [commits](https://github.com/Flagsmith/flagsmith/commits/main/docker-compose.yml)
- PR #8752 had added Kafka, ClickHouse, the ingestion server and warehouse delivery to docker-compose by default, plus `experimentation/clickhouse/events.sql`, `docker-compose.flags-only.yml` and `make docker-up`. It was tested end-to-end: events posted to the ingestion server landed in `flagsmith_exp.events`. — [PR #8752](https://github.com/Flagsmith/flagsmith/pull/8752)
- PR #8884 then dropped "Kafka, ClickHouse, the ingestion server and warehouse delivery from `docker-compose.yml`". The reason given: "The API now stores SDK events in its own Postgres". — [PR #8884](https://github.com/Flagsmith/flagsmith/pull/8884)

**Experimentation docs and the stale-docs inconsistency**
- Experimentation works in both Open Source and Enterprise "with no edition restriction". You turn it on with `EXPERIMENTATION_ENABLED=true` on the API; without it the Warehouse tab does not appear. — [docs source: experimentation/self-hosting.md](https://github.com/Flagsmith/flagsmith/blob/main/docs/docs/experimentation/self-hosting.md)
- The same page gives two storage modes:
  - **"Flagsmith database"** (Postgres only). Marked "For evaluating experimentation only… can slow Flagsmith down."
  - **"Your own warehouse"** (ClickHouse, Databricks, PostgreSQL). This mode needs you to "also run the event ingestion service, Kafka and warehouse delivery".
  
  — [experimentation/self-hosting.md](https://github.com/Flagsmith/flagsmith/blob/main/docs/docs/experimentation/self-hosting.md)
- **Stale-docs inconsistency.** The same page still says "[Docker]: the docker-compose.yml runs every experimentation service, with a local ClickHouse". That stopped being true after #8884. The Docker hosting guide has been updated to the Postgres-only flow. — [experimentation/self-hosting.md](https://github.com/Flagsmith/flagsmith/blob/main/docs/docs/experimentation/self-hosting.md) vs [hosting-guides/docker.md](https://github.com/Flagsmith/flagsmith/blob/main/docs/docs/deployment-self-hosting/hosting-guides/docker.md)
- More experimentation limits from the self-hosting page:
  - Events older than 10 days or more than 24h in the future are rejected.
  - Batches over 2 MiB are rejected whole.
  - "Flagsmith never deletes events."
  - The SDKs send events to Flagsmith Cloud by default, so each SDK's events URL must be repointed.
  
  — [experimentation/self-hosting.md](https://github.com/Flagsmith/flagsmith/blob/main/docs/docs/experimentation/self-hosting.md)
- Plan and warehouse rules:
  - On Cloud, BYO warehouses need Scale-Up/Enterprise. Self-hosted has no plan restriction.
  - One warehouse connection per environment.
  - Snowflake and BigQuery are "coming soon". Snowflake PRs #9007/#9008/#9078/#9089 are in flight as of Nov 18–24, 2026.
  
  — [Connect a warehouse](https://docs.flagsmith.com/experimentation/connect-a-warehouse); [PR #9078](https://github.com/Flagsmith/flagsmith/pull/9078)
- Helm: the chart "runs the ingestion service and warehouse delivery, with your own Kafka and warehouse". — [experimentation/self-hosting.md](https://github.com/Flagsmith/flagsmith/blob/main/docs/docs/experimentation/self-hosting.md); [flagsmith-charts](https://github.com/Flagsmith/flagsmith-charts) (46★, pushed 2026-11-25)

**The pipeline components**
- **ingestion-server** (Rust + axum, created 2026-10-05, 0★):
  - Authenticates by `X-Environment-Key`, validates batches, and produces to Kafka (Amazon MSK), from where ClickHouse ingests.
  - Has a WAL, returns 202/400/503, and delivery is at-least-once.
  - "deployed as an ARM64 container on ECS Fargate"; a Dockerfile exists in the repo.
  
  — [Flagsmith/ingestion-server](https://github.com/Flagsmith/ingestion-server)
- **warehouse-delivery** (Python 3.14 + uv, created 2026-09-22):
  - Reads the `external_warehouse_events` topic, inserts into each customer's warehouse, and retries via `external_warehouse_events_retry`.
  - Reads connections from the Postgres view `experimentation_delivery_connections`.
  - `KAFKA_AUTH=none` is supported for local brokers.
  - Needs the same `WAREHOUSE_CREDENTIALS_SECRET` as the API.
  
  — [Flagsmith/warehouse-delivery](https://github.com/Flagsmith/warehouse-delivery)

**Open self-hosting issues**
- #9013 (opened 2026-11-18), "docker-compose.yml has no restart policy". The restart policy is now fixed by #9014, but the reporter also flagged:
  - images tagged `latest`, so two installs a week apart get different versions, "with no version to roll back to";
  - no upgrade line.
  
  The issue is still open. — [#9013](https://github.com/Flagsmith/flagsmith/issues/9013)
- #7428, "Docs gap: no HA / DR / failover reference architecture for self-hosted Flagsmith". Its own wording: "a recurring blocker in security reviews for regulated self-hosted customers". It asks for RTO/RPO, PodDisruptionBudgets, backup/restore and multi-region guidance. — [#7428](https://github.com/Flagsmith/flagsmith/issues/7428)
- #7429, "no self-hosted upgrade runbook". It was partly addressed by PR #8890 "docs: add self-hosted upgrade and rollback guide" (closed 2026-11-05). — [#7429](https://github.com/Flagsmith/flagsmith/issues/7429); [PR #8890](https://github.com/Flagsmith/flagsmith/pull/8890)
- Other open issues:
  - #8853 (2026-10-29): "Self-hosted: no way to set one warehouse for every environment." Each environment must be connected individually. — [#8853](https://github.com/Flagsmith/flagsmith/issues/8853)
  - #5065 "Epic: self-hosted product metrics" (11 comments): export metrics into Prometheus to monitor the install. — [#5065](https://github.com/Flagsmith/flagsmith/issues/5065)
  - #6206 "Self-hosted UX improvements" (empty body). — [#6206](https://github.com/Flagsmith/flagsmith/issues/6206)
  - #6008 "Improve local containers setup" (port conflicts). — [#6008](https://github.com/Flagsmith/flagsmith/issues/6008)
  - #3967 "Single Tenant self hosted instance that auto invites all users to a single Org". — [#3967](https://github.com/Flagsmith/flagsmith/issues/3967)
  - #2278 "Allow self hosted customers to specify Datadog widget host". — [#2278](https://github.com/Flagsmith/flagsmith/issues/2278)
- Observability that already exists:
  - `PROMETHEUS_ENABLED` exposes `/metrics` on port 9100.
  - StatsD is supported.
  - OTLP traces and logs via `OTEL_EXPORTER_OTLP_ENDPOINT` ("SigNoz, Grafana Tempo, Jaeger, Datadog").
  
  — [metrics.mdx](https://github.com/Flagsmith/flagsmith/blob/main/docs/docs/deployment-self-hosting/observability/metrics.mdx); [opentelemetry.md](https://github.com/Flagsmith/flagsmith/blob/main/docs/docs/deployment-self-hosting/observability/opentelemetry.md)
- The official `Flagsmith/self-hosted` repo (119★) is only a Helmfile for **Enterprise** with kube-prometheus-stack and one `flagsmith-api-dashboard.json` Grafana dashboard. It is "provided as reference examples with no security, stability or backwards compatibility guarantees". Its image pull needs private quay.io credentials. — [Flagsmith/self-hosted](https://github.com/Flagsmith/self-hosted)
- **OSS vs Enterprise gating.** The Enterprise images add SAML, Workflows (Change Requests, Flag Scheduling), LDAP, Oracle/MySQL and AppDynamics. RBAC and Change Requests need Scale-Up/Enterprise. — [enterprise-edition.md](https://github.com/Flagsmith/flagsmith/blob/main/docs/docs/deployment-self-hosting/enterprise-edition.md); [rbac.md](https://github.com/Flagsmith/flagsmith/blob/main/docs/docs/administration-and-security/access-control/rbac.md); [change-requests.md](https://github.com/Flagsmith/flagsmith/blob/main/docs/docs/administration-and-security/governance-and-compliance/change-requests.md)
- A maintainer confirmed RBAC "wasnt in the open source version at any point" and that features have never moved from open to closed. — [Discussion #3455](https://github.com/Flagsmith/flagsmith/discussions/3455)
- The Edge Proxy has a new Rust rewrite (edge-proxy-rs) that claims 6–10x the Python version's throughput. — [Flagsmith/edge-proxy-rs](https://github.com/Flagsmith/edge-proxy-rs)

### Inferences
- The biggest self-hosting gap that is concrete, demoable and on-theme is a **reproducible production-like experimentation stack for docker-compose / single-VM users**. The pieces exist: PR #8752's compose file is in git history, and both services have Dockerfiles and `KAFKA_AUTH=none`. Flagsmith officially dropped it from compose for simplicity. A Track 03 entry can re-package it as a separate, opt-in starter (Redpanda/Kafka + ClickHouse + ingestion-server + warehouse-delivery + Grafana).
- The stale sentence in `experimentation/self-hosting.md` is a cheap, legitimate upstream docs PR.
- Operational hardening (pinned tags, backup/restore, upgrade script, TLS proxy, Prometheus/Grafana for OSS) is clearly wanted (#9013, #7428, #5065). It is less novel, and at least one competing Track 03 team already pitches a "2-command local stack" (see Q5).

### Gaps
- Could not confirm whether ingestion-server and warehouse-delivery images are publicly pulled from a registry. `gh` lacked the `read:packages` scope. If they are not public, they would need to be built from the Dockerfiles.
- Not verified hands-on whether the current Flagsmith API image still accepts a BYO ClickHouse connection + ingestion-server path on plain docker-compose after #8884. The docs say "Your own warehouse" still requires those services.
- No Reddit/HN threads on Flagsmith self-hosting pain were surfaced by search. The pain evidence is from GitHub only.

## 2. Most-requested features/integrations; which integrations exist vs missing compared with competitors

### Takeaway
Flagsmith already covers many of the "obvious" integrations: Terraform, Backstage, n8n, Jira, MCP server, Grafana annotations, Prometheus, OTel, Datadog, Sentry, GitHub/GitLab, Slack, Vercel Flags SDK adapter and OpenFeature. The clearest **missing developer-tool integration versus competitors is an IDE extension (VS Code/JetBrains)**. Most competitors ship one; no Flagsmith one was found. Other gaps: flexible webhooks (templated payloads, more event types), GitOps flags-as-code, OFREP (core team is on it), HA/DR, and integration health.

### Cited Findings
**Most-reacted open issues** (all reaction counts are small)
- #1674 "Epic: Dependent flags" (7).
- #5298 "Balatro adoption" (4).
- #3457 "Feature Value Validation Settings" (4).
- #3617 "Implement OpenFeature OFREP" (3).
- #687 "Show before and after flag state changes as part of relevant Integrations" (2).
- #651 "kill switch for a flag/environment" (2).
- #542 "Compare environments: apply feature(s) from one environment to another" (2).
- #6726 "Show segment rule changes (diff) in audit log" (2).
- #7679 "OpenAPI schema does not match live responses" (2).
- #4524 "Docs for Unit testing" (2).

— [GitHub search sorted by reactions](https://github.com/Flagsmith/flagsmith/issues?q=is%3Aissue+is%3Aopen+sort%3Areactions-%2B1-desc)

**OFREP**
- Being implemented by the core team: epics #8434, #8435 and #8437 were opened 2026-09-02. #8434 is "pending Server Side Events support in the bulk endpoint". — [#8434](https://github.com/Flagsmith/flagsmith/issues/8434)
- Inference: OFREP is a poor hackathon target because of the overlap.

**Discussions (ideas)**
- #2133 "JIRA integration" (7↑). It has since been built: [flagsmith-jira-integration](https://github.com/Flagsmith/flagsmith-jira-integration). — [#2133](https://github.com/Flagsmith/flagsmith/discussions/2133)
- #5032 "Better Webhook support" (5↑). The author wants to send flag-change notifications to Google Chat without hosting their own endpoint, and wants a templated/projected payload like SignalFx. — [Discussion #5032](https://github.com/Flagsmith/flagsmith/discussions/5032)
- #1839 "Identity Contexts" (5↑). — [Discussion #1839](https://github.com/Flagsmith/flagsmith/discussions/1839)
- #3983 "Support a pure GitOps workflow". A maintainer pointed to Terraform as a partial answer and mentioned featurevisor/flagd as GitOps-native examples. — [Discussion #3983](https://github.com/Flagsmith/flagsmith/discussions/3983)
- #5068 "View all users in a segment". — [Discussion #5068](https://github.com/Flagsmith/flagsmith/discussions/5068)
- #3848 "PII Detection". — [Discussion #3848](https://github.com/Flagsmith/flagsmith/discussions/3848)

**Webhook and integration issues**
- #72 "Web Hook sends only one type of event (FLAG_UPDATED)" (good first issue, opened 2021). — [#72](https://github.com/Flagsmith/flagsmith/issues/72)
- #5629 "Refactor feature change webhook into a proper audit-log based integration". — [#5629](https://github.com/Flagsmith/flagsmith/issues/5629)
- #8223 "Slack integration drops segment create/update/delete events". — [#8223](https://github.com/Flagsmith/flagsmith/issues/8223)
- #4324 "Track integration health" (good first issue): "hard to tell whether an integration they configured actually works". — [#4324](https://github.com/Flagsmith/flagsmith/issues/4324)
- #8218 "Security: SSRF via unvalidated webhook and integration URLs". — [#8218](https://github.com/Flagsmith/flagsmith/issues/8218)
- #3076 "Build upon the feature import export tool to automate Flagsmith on Flagsmith" and #6797 "Spike: Unified provisioning system". — [#3076](https://github.com/Flagsmith/flagsmith/issues/3076); [#6797](https://github.com/Flagsmith/flagsmith/issues/6797)

**Existing documented third-party integrations** (docs source dirs)
- Analytics: Adobe, Amplitude, Heap, Mixpanel, RudderStack, Segment.
- Observability: AppDynamics, Datadog, Dynatrace, Grafana, New Relic, Prometheus, Sentry.
- Project management: GitHub, GitLab, Jira, ServiceNow, Slack.
- CI/CD: Terraform.
- Cohort sync: Amplitude, CSV import.
- Also Backstage and Webhook.

— [docs/third-party-integrations](https://github.com/Flagsmith/flagsmith/tree/main/docs/docs/third-party-integrations)

- Backend integration modules in `api/integrations`: amplitude, datadog, dynatrace, flagsmith, github, gitlab, grafana, heap, launch_darkly (importer), lead_tracking, mixpanel, new_relic, pylon, rudderstack, segment, sentry, slack, vcs, webhook. — [api/integrations](https://github.com/Flagsmith/flagsmith/tree/main/api/integrations)
- The Grafana integration already exists. It sends flag-change events as organisation-level annotations. — [grafana.md](https://github.com/Flagsmith/flagsmith/blob/main/docs/docs/third-party-integrations/observability-and-monitoring/grafana.md)
- Developer tooling already present: CLI (v2, Go), MCP server docs, OpenFeature docs, and a legacy CLI. — [docs/integrating-with-flagsmith](https://github.com/Flagsmith/flagsmith/tree/main/docs/docs/integrating-with-flagsmith)
- A Vercel Flags SDK adapter `@flags-sdk/flagsmith` exists. — [unpkg README](https://app.unpkg.com/@flags-sdk/flagsmith@1.0.0-8454fcf8-20250901094120/files/README.md)

**IDE extensions: the clearest gap**
- Competitors with official IDE extensions: LaunchDarkly (VS Code, plus a Copilot extension), ConfigCat, DevCycle, GrowthBook, Harness FME/Split, AB Tasty, VWO and Statsig.
  - LaunchDarkly offers hover details, flag-key autocomplete and toggling. Its VS Code extension is limited to select plans.
  - GrowthBook offers a Features panel.
  - DevCycle offers stale-flag detection.
  
  — [LaunchDarkly VS Code docs](https://launchdarkly.com/docs/integrations/vscode); [ld-vscode](https://github.com/launchdarkly/ld-vscode); [ConfigCat VS Code](https://configcat.com/docs/integrations/vscode/); [DevCycle blog](https://devcycle.com/blog/bring-feature-flags-to-your-ide-with-the-new-vs-code-extension); [GrowthBook VS Code](https://docs.growthbook.io/tools/vscode-extension.md); [Harness](https://developer.harness.io/feature-management-experimentation/management-and-administration/integrations/visual-studio-code-extension)
- No Flagsmith VS Code extension was found:
  - Web search for "Flagsmith VS Code extension" returned only competitors.
  - A GitHub repo search for "flagsmith vscode" returned 0 repos.
  - The Flagsmith org has no such repo.
  
  — [GitHub repo search](https://github.com/search?q=flagsmith+vscode&type=repositories); [Flagsmith org repos](https://github.com/orgs/Flagsmith/repositories)
- LaunchDarkly has a third-party Raycast extension (unofficial). — [Raycast LaunchDarkly](https://raycast.com/luarmr/launchdarkly)
- GitHub repo searches returned 0 repos each for:
  - flagsmith raycast, flagsmith home assistant, flagsmith grafana, flagsmith opentelemetry, flagsmith pulumi;
  - flagsmith github action, flagsmith kubernetes operator, flagsmith obsidian, flagsmith cloudflare, flagsmith supabase;
  - flagsmith ofrep, flagsmith slack bot, flagsmith jetbrains, flagsmith chrome extension.
  
  Note that `Flagsmith/setup-cli` (a GitHub Action that installs the CLI) and `Flagsmith/ci` do exist in the org. — [GitHub repo search](https://github.com/search?q=flagsmith&type=repositories); [Flagsmith/setup-cli](https://github.com/Flagsmith/setup-cli)
- LaunchDarkly "Edge tools" integrations cover Akamai, Cloudflare, Netlify and Vercel, each with an edge SDK. — [LaunchDarkly integrations](https://launchdarkly.com/docs/guides/integrations/using-integrations)
- Enterprise docs list Pulumi scripts (AWS), Terraform scripts and a Kubernetes Operator as **contact-sales** orchestration options. The open repo `flagsmith-openshift-operator` was last pushed 2025-08-26 with 0★. — [enterprise-edition.md](https://github.com/Flagsmith/flagsmith/blob/main/docs/docs/deployment-self-hosting/enterprise-edition.md); [flagsmith-openshift-operator](https://github.com/Flagsmith/flagsmith-openshift-operator)

### Inferences
- An IDE extension is the highest-signal "plugin" gap. It fits the track criteria ("integrations/plugins, easy for others to reuse") and should accept a self-hosted base URL.
- Webhook flexibility (#5032, #72, #5629) is a real, long-standing gap. It can be met with a self-hostable relay without touching core.
- Cloudflare Workers/edge, Raycast, Home Assistant and Pulumi have no Flagsmith integration. Demand evidence for them is thin: no issues or discussions found requesting them.

### Gaps
- JetBrains Marketplace and VS Code Marketplace were not queried directly (the sandbox network blocked npm/marketplace calls). "No Flagsmith VS Code extension" rests on web plus GitHub searches.
- Could not fetch the live docs.flagsmith.com integrations page (old URL 404s). The GitHub docs source was used instead.
- Unleash's and GrowthBook's full integration marketplaces were not enumerated.

## 3. Flagsmith repos: inventory, activity and gaps

### Takeaway
The org is extremely active (main repo pushed daily, release 2.296.0 pending on 2026-11-23). Experimentation infra (ingestion-server, warehouse-delivery, sql-flag-engine) is brand new (Sep–Nov 2026) with 0–2★. Peripheral integrations (Backstage plugin, MCP server, OpenShift operator) are stale or skeletal. Those stale or skeletal ones are where an outsider can add visible value.

### Cited Findings
All from [github.com/orgs/Flagsmith/repositories](https://github.com/orgs/Flagsmith/repositories) via the GitHub API on 2026-11-26.
- **flagsmith**: 10,155★, 666 forks, 571 open issues+PRs, pushed 2026-11-26. Discussions are enabled.
- **flagsmith-cli** (Go): 14★, pushed 2026-11-25, 22 open issues. Open items include:
  - #70 "Spike: `flagsmith proxy`"
  - #66 "Can't list flags given an environment"
  - #107 "Publish schema to JSON Schema Store"
  - #67 "Spike: `flagsmith skills`"
  
  — [flagsmith-cli issues](https://github.com/Flagsmith/flagsmith-cli/issues)
- **Charts and Terraform**:
  - flagsmith-charts (Helm), 46★, pushed 2026-11-25.
  - terraform-provider-flagsmith, 6★, pushed 2026-11-23.
  - terraform-examples, 7★, last pushed 2025-09-10.
- **Experimentation stack**:
  - **ingestion-server** (Rust): created 2026-10-05, 0★.
  - **warehouse-delivery** (Python): created 2026-09-22, 2★, pushed 2026-11-25.
  - **flagsmith-sql-flag-engine** (Python): created 2026-05-07. It translates segment predicates to SQL WHERE clauses and only has a **ClickHouse dialect** (`dialects/clickhouse.py`). — [flagsmith-sql-flag-engine](https://github.com/Flagsmith/flagsmith-sql-flag-engine)
- **n8n-nodes-flagsmith** (TS): created 2026-06-15, 0★. Supports Get Flags, Get Identity Flags, Set Trait, Update Feature State and a webhook Trigger. Its credentials accept a self-hosted Base URL. — [n8n-nodes-flagsmith](https://github.com/Flagsmith/n8n-nodes-flagsmith)
- **flagsmith-backstage-plugin**: created 2025-11-06, last pushed 2026-02-24, 0★, 2 open issues. Provides a flags tab, an overview card and a usage card. — [flagsmith-backstage-plugin](https://github.com/Flagsmith/flagsmith-backstage-plugin)
- **flagsmith-mcp**: a Speakeasy-generated server, created and last pushed 2026-03-13. Its README still says "not yet ready for production use". Docs also reference an MCP server (`mcp-server.mdx`). Issue #6999 "Enable self-hosted MCP Servers to connect to self-hosted Flagsmith API instances" is closed. — [flagsmith-mcp](https://github.com/Flagsmith/flagsmith-mcp); [#6999](https://github.com/Flagsmith/flagsmith/issues/6999)
- **Other integration and proxy repos**:
  - flagsmith-jira-integration (Forge app), pushed 2026-11-20.
  - edge-proxy (Python, pushed 2026-11-23); edge-proxy-rs (Rust, 15 open issues).
  - flagsmith-openshift-operator, last pushed 2025-08-26.
  - `ci` (last pushed 2026-02-07) and `setup-cli` (GitHub Action, pushed 2026-11-16).
  - audit-log-webhook-examples is **archived**. — [Flagsmith/audit-log-webhook-examples](https://github.com/Flagsmith/audit-log-webhook-examples)
- **SDKs**: JS, Node, Python, Go, Java, .NET, Ruby, PHP, Rust, Elixir, Flutter, iOS, Android/Kotlin. OpenFeature providers exist for Python, Kotlin, Swift and JS (js-sdk-contrib). Issue #5380 "Add OpenFeature Providers for remaining languages" is open. — [#5380](https://github.com/Flagsmith/flagsmith/issues/5380)
- **Community repos**:
  - KirioXX/pg_flagsmith ("Postgres flagsmith extension", 5★).
  - jhoermann/flagsmith-vue (11★).
  - clearlyip/laravel-flagsmith (7★).
  - Dutchie1990/FlagsmithFeatureFlagRemoval (3★).
  
  — [GitHub search "flagsmith"](https://github.com/search?q=flagsmith&type=repositories&s=stars)
- **Open "good first issue" items in flagsmith** (most unassigned):
  - #7995 docs: trait value limit missing from the SDK OpenAPI spec.
  - #7361 API crash on bad URL params.
  - #6617 race conditions returning HTTP 500.
  - #6615 insufficient validation in mv-options.
  - #4324 Track integration health.
  - #4239 permalinks broken past the first page.
  - #2901 null-terminated query params.
  - #72 webhook event types (assigned to dabeeeenster).
  
  — [good first issues](https://github.com/Flagsmith/flagsmith/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22)
- CONTRIBUTING asks contributors to open or find an issue before a PR. Maintainers say they "don't leave PRs unattended" and prioritise PRs linked to issues. — [CONTRIBUTING.md](https://github.com/Flagsmith/flagsmith/blob/main/CONTRIBUTING.md)

### Inferences
- **Upstream contribution targets that suit Yajat** (Django, Go):
  - #4324 integration health (Django + React, good first issue).
  - The stale experimentation-docs line.
  - #8853 one warehouse for all environments (Django; may need maintainer design input).
  - flagsmith-cli issues (Go).
  - A Postgres/DuckDB dialect for flagsmith-sql-flag-engine. This is speculative: only ClickHouse exists, while the self-hosted default warehouse is now Postgres.
- The Backstage plugin and MCP server look under-maintained. Improving them is possible but less "new" for judging.

### Gaps
- Did not check per-repo PR acceptance latency for outside contributors.
- Did not inspect flagsmith-charts' experimentation values in detail.

## 4. What r/selfhosted / homelab users want from a feature-flag tool

### Takeaway
No reliable Reddit or HN evidence was found. Searches surfaced only vendor and aggregator comparison pages. Homelab demand for feature flags appears thin. Arguments for a homelab angle rest on general self-hosting norms (ntfy/Gotify/Home Assistant, one-VM installs, backups, TLS), not on cited Flagsmith-specific demand.

### Cited Findings
- A search for r/selfhosted/homelab feature-flag threads returned no Reddit threads. Results were comparison content (PostHog, GrowthBook, Flagsmith, DeployHQ, openalternative). — [PostHog: best open-source feature flag tools](https://posthog.com/blog/best-open-source-feature-flag-tools); [openalternative Flagsmith vs GrowthBook](https://openalternative.co/compare/flagsmith/vs/growthbook)
- Self-hosting is positioned by vendors as a Flagsmith/Unleash/GrowthBook differentiator. GrowthBook is framed as stronger at experimentation. — [Flagsmith vs GrowthBook](https://flagsmith.com/compare/flagsmith-vs-growthbook); [DeployHQ comparison](https://www.deployhq.com/blog/feature-flag-tools-compared)
- GitHub-side evidence of small and self-hosted operator pains:
  - #9013: a reboot left the install down; `latest` tags.
  - #3967: a single-tenant auto-join org.
  - Discussion #518: "how to disable user registration and manage by admin only".
  - Discussion #4094: "cannot run flagsmith api service in my kubernetes".
  
  — [#9013](https://github.com/Flagsmith/flagsmith/issues/9013); [#3967](https://github.com/Flagsmith/flagsmith/issues/3967); [Discussion #518](https://github.com/Flagsmith/flagsmith/discussions/518); [Discussion #4094](https://github.com/Flagsmith/flagsmith/discussions/4094)

### Inferences
- A "homelab" pitch (Home Assistant, ntfy) is creative but weakly evidenced. If used, frame it as a showcase for the generic integration (for example a webhook relay with ntfy/Gotify/Discord/Google Chat targets) rather than the core value proposition.

### Gaps
- Reddit and HN were not reachable via search results. No first-hand homelab quotes. Treat any homelab demand claim as unverified.

## 5. Precedent: hackathon projects → official integrations; competing Toggle Wars Track 03 entries

### Takeaway
There is no documented case of an external hackathon project becoming an official Flagsmith integration. Flagsmith's own 2026 Lisbon internal hackathon did ship features to production behind flags. The current Toggle Wars field already includes Track 03 entries on **devtools overlay + local stack** and **approval/audit for OSS**. Ideas should avoid those lanes or clearly differentiate.

### Cited Findings
- **Flagsmith's 2026 Lisbon internal hackathon**:
  - Three teams of four built three features in eight hours.
  - All three were "launched directly into production, usually behind feature flags" to gather feedback before productising.
  - The post mentions no community/external projects.
  
  — [Flagsmith blog: 2026 Lisbon offsite and hackathon](https://www.flagsmith.com/blog/2026-lisbon-offsite-and-hackathon)
- **Prior external Flagsmith hackathon "Hack the Flag"** on HackQuest:
  - Ran Jan 20 – Mar 24 2025, with 241+ participants and a $1,000 prize pool.
  - Judging: Innovation 25%, Functionality 25%, Technical Excellence 20%, UX 15%, Relevance 10%, Presentation 5%.
  - No winners or projects are visible on the page.
  
  — [HackQuest: Hack the Flag](https://www.hackquest.io/hackathons/HackTheFlag)
- Official integration repos (n8n node, Backstage plugin, Jira) are authored in the Flagsmith org. No evidence was found that they began as community or hackathon projects. — [n8n-nodes-flagsmith](https://github.com/Flagsmith/n8n-nodes-flagsmith); [flagsmith-backstage-plugin](https://github.com/Flagsmith/flagsmith-backstage-plugin)
- Proposal #9006 (2026-11-18), "[Feature Proposal] Ruphex – Flagsmith Integration for Verified Feature-Flag Experiments", has only a Linear backlink so far (ENG-645). This suggests external proposals do get triaged into Linear. — [#9006](https://github.com/Flagsmith/flagsmith/issues/9006)
- **Competing Toggle Wars repos found on GitHub (created Nov 2026)**:
  - **Track 3, NottieCat/toggle-wars "ToggleDock"**: "drop-in React devtools overlay and 2-command local stack for self-hosted open-source Flagsmith". Includes seeding, variant switching and environment-drift detection. — [NottieCat/toggle-wars](https://github.com/NottieCat/toggle-wars)
  - **Track 3, amanrane28coder/FlagGate**: "Approval + audit for self-hosted Flagsmith flag changes". YAML change files, deterministic gates, human approval and an append-only log. — [FlagGate](https://github.com/amanrane28coder/FlagGate)
  - **Track 2, ArjunAJ7/flag-janitor**: a stale-flag cleanup agent that opens PRs. — [flag-janitor](https://github.com/ArjunAJ7/flag-janitor)
  - Many Track 01 A/B-test apps, e.g. iamAdarshh/experiment-doctor ("Finds the Flagsmith Experimentation setup bugs that make events disappear silently"). — [experiment-doctor](https://github.com/iamAdarshh/experiment-doctor)
  - Found via [GitHub search "toggle wars"](https://github.com/search?q=toggle+wars&type=repositories).
- No public page for "Toggle Wars" was found via web search, so track rules and judging weights could not be independently confirmed. The track details come from the assignment brief.

### Inferences
- Lanes to avoid or differentiate from: devtools overlay/seeding/drift (ToggleDock), approval/audit gating (FlagGate), stale-flag cleanup (flag-janitor, plus the existing community FlagsmithFeatureFlagRemoval). An IDE extension, an experimentation-stack template and a webhook relay appear unclaimed among the visible entries.
- Best route to "becoming official": open a GitHub issue or discussion early (CONTRIBUTING asks for one), link it in the submission, and land at least one small upstream PR (docs fix or good-first-issue). This also builds a GSoC-style contribution record.

### Gaps
- Many competitor repos are private or empty, or not yet created. The field visible on 2026-11-26 is partial.

## 6. Candidate Track 03 ideas, with honest assessment (3.5-day window, solo, intermediate Python/Go/TS)

### Takeaway
The strongest options are:
- **(A) a VS Code extension for self-hosted Flagsmith**: a clear competitor-parity gap, highly reusable and very demoable;
- **(B) "flagsmith-experiment-stack"**: a one-command self-hosted experimentation pipeline starter, paired with an upstream docs PR. It is on-theme, fills a gap Flagsmith created on 2026-11-06, and uses their own new repos.

The best combined pitch is B + a small A, or A + upstream PRs. Avoid OFREP (core team), devtools overlay (ToggleDock) and approval/audit (FlagGate).

### Cited Findings
Evidence per idea is cited in sections 1–5. Below, each idea links its key sources.

**A. Flagsmith VS Code extension (self-hosted-first)**
- What it does:
  - Hover a flag key in code to see enabled/value per environment.
  - Autocomplete flag keys.
  - Toggle from the editor, open in dashboard, and list "flags not referenced in code / code keys not in Flagsmith".
  - Configurable base URL for self-hosted.
- Gap evidence: competitors have one (LaunchDarkly, ConfigCat, DevCycle, GrowthBook and others) and no Flagsmith one was found. — [LaunchDarkly VS Code](https://launchdarkly.com/docs/integrations/vscode); [GrowthBook VS Code](https://docs.growthbook.io/tools/vscode-extension.md)
- Data source: the Admin API, the same API used by n8n/Backstage/CLI. — [n8n-nodes-flagsmith](https://github.com/Flagsmith/n8n-nodes-flagsmith)
- **Impact: high.** **Novelty: high for Flagsmith** (parity elsewhere). **Feasibility: high.** VS Code extension API in TypeScript; MVP in ~2 days.
- **Risk:** it is less obviously "self-hosted". Mitigate by demoing against a docker-compose instance and shipping a devcontainer.

**B. flagsmith-experiment-stack: production-like self-hosted experimentation in one command**
- What it does: a compose/Makefile starter with Flagsmith API + Postgres, Redpanda (Kafka-compatible, single binary), ClickHouse, ingestion-server and warehouse-delivery.
- Pre-wired extras:
  - pinned image tags;
  - health checks;
  - seed script (project, flag, metric, experiment);
  - an event-load generator (Python) that posts exposures and conversions;
  - Grafana dashboard: pipeline lag, events/s, ClickHouse row counts, plus the existing Prometheus metrics.
- Upstream extra: a PR fixing the stale docs sentence, and possibly a docs page "Run the full experimentation pipeline with Docker".
- Gap evidence: PR #8884 removed this stack from compose, yet the docs still claim it exists. The "Flagsmith database" mode is explicitly evaluation-only. — [PR #8884](https://github.com/Flagsmith/flagsmith/pull/8884); [experimentation/self-hosting.md](https://github.com/Flagsmith/flagsmith/blob/main/docs/docs/experimentation/self-hosting.md)
- Building blocks exist: [PR #8752](https://github.com/Flagsmith/flagsmith/pull/8752), [ingestion-server](https://github.com/Flagsmith/ingestion-server), [warehouse-delivery](https://github.com/Flagsmith/warehouse-delivery).
- **Impact: high** for Flagsmith (experimentation is their beta focus and the hackathon theme). **Novelty: medium.** **Feasibility: medium-high.**
- **Risks:**
  - the ingestion-server is built for MSK/ECS, so local auth and config may need tweaks;
  - image availability (unverified);
  - Python 3.14 for warehouse-delivery;
  - compatibility with the current API after #8884;
  - Flagsmith may consider this the Helm path's job.
- Great fit for Yajat's stats background: add a results notebook querying ClickHouse.

**C. Flagsmith Relay: self-hostable webhook transformer/router**
- What it does: a Go service that receives Flagsmith feature-state and audit-log webhooks, verifies the signature, applies user templates (Go templates/JSONPath), and fans out.
- Targets: Google Chat, Discord, MS Teams, Matrix, ntfy, Gotify, generic HTTP. Retries, dead-letter queue and a "last delivery status" page answer #4324-style integration-health needs externally.
- Gap evidence:
  - [Discussion #5032](https://github.com/Flagsmith/flagsmith/discussions/5032) (5↑, the request almost verbatim);
  - [#72](https://github.com/Flagsmith/flagsmith/issues/72) (webhook event types);
  - [#5629](https://github.com/Flagsmith/flagsmith/issues/5629);
  - [#4324](https://github.com/Flagsmith/flagsmith/issues/4324);
  - Flagsmith's own webhook examples repo is archived. — [audit-log-webhook-examples](https://github.com/Flagsmith/audit-log-webhook-examples)
- **Impact: medium.** **Novelty: medium** (n8n can already do some of this, see [n8n-nodes-flagsmith](https://github.com/Flagsmith/n8n-nodes-flagsmith)). **Feasibility: high** in Go, 2 days.
- **Risk:** it may look like "glue".

**D. GitOps flags-as-code reconciler (GitHub Action + CLI plugin)**
- What it does: YAML of flags/segments/env states in the repo. On PR, a plan/diff is posted as a comment. On merge, it applies to self-hosted Flagsmith. It can also export the current state as a bootstrap.
- Gap evidence: [Discussion #3983](https://github.com/Flagsmith/flagsmith/discussions/3983), [#3076](https://github.com/Flagsmith/flagsmith/issues/3076), [#6797](https://github.com/Flagsmith/flagsmith/issues/6797), [#542](https://github.com/Flagsmith/flagsmith/issues/542).
- **Impact: medium-high.** **Novelty: low-medium.** It overlaps the Terraform provider (maintainers already cite it) and FlagGate's YAML approval flow. **Feasibility: medium.**
- **Risk:** a crowded lane.

**E. Self-hosted ops kit for OSS ("prod in a box")**
- What it does: pinned versions, a Caddy auto-TLS reverse proxy, nightly `pg_dump` backup + restore script, an upgrade/rollback script, Prometheus + Grafana with an OSS-adapted version of the Enterprise `flagsmith-api-dashboard.json`, an OTel collector → Tempo, and a written HA/DR reference.
- Gap evidence: [#9013](https://github.com/Flagsmith/flagsmith/issues/9013), [#7428](https://github.com/Flagsmith/flagsmith/issues/7428), [#5065](https://github.com/Flagsmith/flagsmith/issues/5065), [Flagsmith/self-hosted](https://github.com/Flagsmith/self-hosted) (Enterprise-only example).
- **Impact: medium-high** for real self-hosters. **Novelty: low.** **Feasibility: high.**
- **Risk:** it looks like configuration rather than building, and it partially overlaps ToggleDock's "2-command local stack". Best used as a supporting layer under B.

**F. Segment explorer: "who is in this segment / how big is it?" using flagsmith-sql-flag-engine**
- What it does: add a Postgres or DuckDB dialect to [flagsmith-sql-flag-engine](https://github.com/Flagsmith/flagsmith-sql-flag-engine) (currently ClickHouse-only). Then build a small tool that previews segment size and members against an identities/events table before rolling out.
- Gap evidence: [Discussion #5068](https://github.com/Flagsmith/flagsmith/discussions/5068).
- **Impact: medium** (a niche but real upstream contribution). **Novelty: high.** **Feasibility: medium-low.** It means learning the engine's context types and dialect semantics (percentage split, semver) in 3 days.
- **Risk:** unclear maintainer appetite; less flashy demo.

**G. Home Assistant (HACS) custom integration**
- What it does: Flagsmith flags appear as HA switch/sensor entities, and HA automations can toggle flags (e.g. "maintenance mode" when the UPS reports on-battery).
- Gap evidence: no existing repo ([GitHub search](https://github.com/search?q=flagsmith+home+assistant&type=repositories)). No demand evidence found (see Q4).
- **Impact: low-medium.** **Novelty: high / creative.** **Feasibility: high** (Python).
- **Risk:** judges may see it as a gimmick unrelated to Flagsmith's users.

**H. Upstream contribution bundle (pair with any idea above)**
- Candidates:
  - the docs fix for experimentation/self-hosting.md;
  - [#4324](https://github.com/Flagsmith/flagsmith/issues/4324) integration health (good first issue);
  - [#7995](https://github.com/Flagsmith/flagsmith/issues/7995) docs trait-limit;
  - a flagsmith-cli issue such as [#66](https://github.com/Flagsmith/flagsmith-cli/issues/66).
- **Impact on the hackathon: low by itself.** **Value for GSoC profile and credibility: high.** **Feasibility: high** for docs, medium for #4324.

### Inferences
**Recommended ranking** for "win + learn":
1. B + H (experiment stack + docs PR), with an optional thin slice of E.
2. A (VS Code extension), demoed against self-hosted.
3. C (Relay).

D overlaps existing tools and FlagGate. F is the most technically interesting but riskiest. G is the most creative but least impactful.

**Demo video tip:** show a cold `make up` to an experiment result in ClickHouse/Grafana in under ~3 minutes (B), or show hovering a flag key and toggling from the editor against localhost (A).

Whichever idea is chosen, opening an issue or discussion on Flagsmith/flagsmith on day 1 and linking it in the submission addresses "easy for others to reuse" and gives a path to becoming official.

### Gaps
- Exact Toggle Wars judging weights and Track 03 rules could not be verified from a public page.
- Feasibility estimates for B depend on whether the ingestion-server and warehouse-delivery images run locally without AWS-specific config. That should be smoke-tested within the first ~3 hours before committing.
