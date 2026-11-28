# Track 04: Flagsmith Agent Skills (Toggle Wars, Nov 26–29 2026)

Research date: 2026-11-26 (day 1 of hacking). GitHub facts were pulled live with `gh api`/`gh search` on that date.

## Q0. What the track actually asks for (official wording and scoring)

### Takeaway
Track 04 pays $500 and the winning skill gets merged into the official Flagsmith skills repo. It is judged on four track-specific lines: finishing the whole job, token efficiency, creative use of the CLI, and safety around production. The general scorecard also applies, and the demo video is 25% of it. Organisers say outright that token count is judged and that you should record it for the demo run.

### Cited Findings
- Track 04 wording: "Build an Agent Skill that takes an agent through a whole Flagsmith job with the Flagsmith CLI." Prize: $500 cash. Winning skills are merged into the official Flagsmith skills repo. — [WeMakeDevs hackathon page](https://www.wemakedevs.org/hackathons/flagsmith)
- Starter ideas on the official page: (1) ship a code change as a gradual, rollback-ready rollout; (2) clean up stale flags and open the PR; (3) trace a broken feature to its flag and kill it; (4) set up an experiment and roll out the winner; (5) migrate a homegrown or competitor flag setup to Flagsmith. — [WeMakeDevs hackathon page](https://www.wemakedevs.org/hackathons/flagsmith)
- Official tip: the CLI chains with git, gh, grep and CI, and `--json` with `--jq` fetches only what the agent needs. "Token count is judged, so keep output small and record the count for your demo run." — [WeMakeDevs hackathon page](https://www.wemakedevs.org/hackathons/flagsmith)
- Track 04 criteria: completes the whole job; token efficiency; creative use of the CLI; safety around production changes. — [WeMakeDevs hackathon page](https://www.wemakedevs.org/hackathons/flagsmith)
- The general scorecard has four lines. **Use of Flagsmith**: "delete Flagsmith from your submission, and if it behaves identically you have not scored". **Impact**: "a small tool that solves one annoyance completely reads better than a platform that solves five things halfway". **Creativity**. **Demo video**: "a quarter of the scorecard"; 2–3 minutes is plenty, and you should not record it in the last hour. — [How to Win Toggle Wars (WeMakeDevs blog, 2026-11-20)](https://github.com/WeMakeDevs/blogs/blob/main/posts/how-to-win-toggle-wars.md)
- The blog also says the README cannot assume your laptop (list env vars, give a real run command, say what success looks like), and that keys do not belong in the repo. — [How to Win Toggle Wars](https://github.com/WeMakeDevs/blogs/blob/main/posts/how-to-win-toggle-wars.md)
- Track 02's criteria list human approval explicitly: "An agent that changes production flags without a human saying yes is the thing nobody will deploy." This is the closest official statement of the organisers' safety attitude, and it is likely to carry over to Track 04's "safety around production" line. — [Toggle Wars project ideas](https://www.wemakedevs.org/blogs/toggle-wars-project-ideas-and-getting-started)
- Logistics: Nov 26–29, online and free. Hacking starts 8 AM IST on Nov 26 and submissions close 8 PM IST on Nov 29. Solo or teams of up to 4. The total pool is about $5K: Track 01 $2,000, Track 02 $1,000, Track 03 a PS5 + GTA 6 bundle, Track 04 $500. — [WeMakeDevs hackathon page](https://www.wemakedevs.org/hackathons/flagsmith); [Luma](https://luma.com/toggle-wars)
- The "How to Win" blog (Nov 20) and the "project ideas" blog list only Tracks 01–03. Track 04 shows up on Luma and the hackathon page, so it seems to have been added later. — [project ideas blog](https://www.wemakedevs.org/blogs/toggle-wars-project-ideas-and-getting-started); [Luma](https://luma.com/toggle-wars)
- Luma showed 778 people "going" across all tracks. — [Luma](https://luma.com/toggle-wars)

### Inferences
- The track criteria map onto concrete design choices. "Whole job" means end-to-end, including verification and the PR or rollback. "Token efficiency" means scripts plus `--jq` and compact output, plus a measured number in the README and video. "Creative CLI use" means chaining CLI commands with git, gh and CI, and using `eval --test` or `flagsmith api` in non-obvious ways. "Safety" means plan → human approval → apply → verify → printed undo.
- The prize is the smallest of the four, but the merge into the official repo carries more career value than $500, especially for someone aiming at OSS work like GSoC.

### Gaps
- No submission format (video length cap, license, repo layout) is specified for Track 04 on the pages I could read. The hackathon page refers to a "Resources" tab that links the spec and CLI docs, but the fetched content had no URLs.
- There is no official per-track entrant count.

## Q1. The Agent Skills spec: structure, frontmatter, progressive disclosure, token efficiency

### Takeaway
A skill is a folder holding `SKILL.md` (YAML frontmatter plus a Markdown body) and optional `scripts/`, `references/` and `assets/`. Only `name` and `description` (about 100 tokens) load at startup. The body (under 5,000 tokens and 500 lines recommended) loads when the skill activates, and other files load only on demand. Token efficiency mostly comes from pushing deterministic work into scripts, whose output is the only thing that costs tokens, and from keeping reference files focused and one level deep.

### Cited Findings
- Directory: `skill-name/SKILL.md` is required. `scripts/`, `references/` and `assets/` are optional, and any other files are allowed. — [agentskills.io spec](https://agentskills.io/specification)
- Frontmatter fields:
  - `name` (required): 1–64 chars, lowercase a-z, 0-9 and `-`; must not start or end with `-`; no `--`; must match the parent directory name.
  - `description` (required): 1–1024 chars; says what the skill does and when to use it.
  - `license` (optional).
  - `compatibility` (optional, ≤500 chars; environment requirements such as "Requires git, docker, jq").
  - `metadata` (optional string→string map).
  - `allowed-tools` (optional, space-separated, **experimental**; e.g. `Bash(git:*) Bash(jq:*) Read`).
  — [agentskills.io spec](https://agentskills.io/specification)
- Progressive disclosure has three levels: metadata (about 100 tokens, loaded at startup for all skills), instructions (under 5,000 tokens recommended, loaded on activation), and resources (loaded only when needed). "Keep your main `SKILL.md` under 500 lines." File references should be relative and "one level deep from SKILL.md". — [agentskills.io spec](https://agentskills.io/specification)
- Validator: `skills-ref validate ./my-skill` checks the frontmatter and naming. — [agentskills.io spec](https://agentskills.io/specification) (tool at github.com/agentskills/agentskills/tree/main/skills-ref)
- Anthropic's platform also bans XML tags in name and description and the reserved words `anthropic` and `claude` in `name`. — [Anthropic skill best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)
- "The context window is a public good." "Default assumption: Claude is already very smart". Challenge each paragraph with "Does this paragraph justify its token cost?" — [Anthropic best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)
- Degrees of freedom: use low freedom (exact scripts, "Do not modify the command") when "operations are fragile and error-prone… a specific sequence must be followed". The guide's analogy is a "narrow bridge with cliffs on both sides". Production flag changes fit this case. — [Anthropic best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)
- Descriptions: always third person, and include both what the skill does and when to use it, with specific trigger terms. Claude picks from "potentially 100+ available Skills" based on the description. Gerund names such as `processing-pdfs` are recommended, and noun phrases are acceptable. — [Anthropic best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)
- Reference files longer than 100 lines should start with a table of contents, because Claude may preview them with `head -100`. — [Anthropic best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)
- Workflows: give a copyable checklist, plus a feedback loop of "Run validator → fix errors → repeat". — [Anthropic best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)
- Scripts: "Solve, don't defer". Handle errors inside the script, and document every constant rather than leaving "voodoo constants". Utility scripts "save tokens (no need to include code in context)" because "only the script's output consumes tokens". Say clearly whether Claude should run a script or read it. — [Anthropic best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)
- Plan-validate-execute: "analyze → create plan file → validate plan → execute → verify", recommended for "batch operations, destructive changes… high-stakes operations". Use verbose validator errors that list the valid alternatives. — [Anthropic best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)
- Evaluation-driven development: run without the skill first, write 3 eval scenarios, measure the baseline, write minimal instructions, and iterate. Test with Haiku, Sonnet and Opus. Avoid time-sensitive information and offering too many options; give a default plus an escape hatch. — [Anthropic best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)
- Example of a production-grade pattern (Unleash `featureops` skill): it uses `allowed-tools` to pre-approve read-only MCP tools, inline shell injection (`` !`cat ...` ``) to load project or user policy overrides, `${CLAUDE_SKILL_DIR}`/`${CLAUDE_PROJECT_DIR}` paths, and a step→reference router table. It also includes the line "Present the plan and wait for the user's confirmation before any write". — [Unleash/unleash-claude-skills featureops SKILL.md](https://github.com/Unleash/unleash-claude-skills/blob/main/skills/featureops/SKILL.md)
- Example of the router pattern (GrowthBook `feature-flags`): a short SKILL.md that says "Read exactly one of these" and points to per-workflow references (`flag-toggle.md`, `flag-targeting.md`, ...). All API calls go through a bundled `scripts/gb-call` helper, pre-approved via `allowed-tools: Bash(${CLAUDE_PLUGIN_ROOT}/scripts/gb-call *)`. — [growthbook/skills feature-flags SKILL.md](https://github.com/growthbook/skills/blob/main/skills/feature-flags/SKILL.md)

### Inferences
- The ideal Track 04 shape is a SKILL.md of roughly 60–150 lines: a checklist, the safety rules, and a router to 2–4 references. Add 1–3 scripts that wrap multi-call CLI sequences and print compact, decision-ready summaries. Pre-approve read-only commands via `allowed-tools: Bash(flagsmith * --json*) ...` but **not** writes, so every write goes through the harness's permission prompt as a second safety layer. Keep a portable fallback, since `allowed-tools` is experimental.
- `compatibility: Requires flagsmith CLI >= 2.0.0, jq, git; Flagsmith >= 2.263.0 for flag writes` is a legitimate and useful use of the field (see the CLI version note in Q2).

### Gaps
- Whether the merged official Flagsmith repo will impose its own layout (for example, Claude plugin `marketplace.json` plus `skills/`) is unknown, because the repo does not exist yet (see Q3).

## Q2. Flagsmith CLI v2: commands, flags, auth, output, gaps

### Takeaway
CLI v2 is a Go rewrite (v2.0.0 stable since 2026-08-21) with full CRUD over orgs, projects, environments, features, variants, segments, flags and overrides. It also has `evaluate` with `--test` as a CI gate, `environment document` (full local-eval JSON), `environment clone`, and an `api` passthrough for any endpoint. Agent-friendly conventions are built in: `--json`/`--jq`, `--no-input`, `--yes`, env-var credentials and `flagsmith.json`. Known gaps that create painful multi-step jobs: no dry-run or diff, no undo hints, no env-vs-env compare, no first-class percentage-rollout or experiment commands (both go through `flagsmith api`), no metadata on create, and no audit-log or stale-flag command.

### Cited Findings
**Install, versions, auth**
- Install with `brew install Flagsmith/tap/flagsmith`, `curl -fsSL https://get.flagsmith.com | sh` (to `$HOME/.local/bin`, with flags `--version`, `--bin-dir` and `--no-modify-path`), `npm install -g @flagsmith/cli`, `go install github.com/Flagsmith/flagsmith-cli/v2@v2.0.0`, or Docker `ghcr.io/flagsmith/flagsmith-cli`. A container has no keyring, so pass `FLAGSMITH_API_KEY`/`FLAGSMITH_ENVIRONMENT_KEY`. — [flagsmith-cli README](https://github.com/Flagsmith/flagsmith-cli)
- Reads work against any Flagsmith instance. **Writes (`flag update/enable/disable/reorder/delete`) need Flagsmith 2.263.0 or newer.** — [README](https://github.com/Flagsmith/flagsmith-cli)
- Release history: v2.0.0-beta.1 on 2026-07-30 (the breaking "CLI v2" rewrite), `eval` added in beta.2, v2.0.0 on 2026-08-21 (adds reason and variant to `eval` output and the new update-flag contract with `flag update --weight`). There have been no releases since, and later commits are fixes and dependency bumps, the last on 2026-11-25. The repo has 14 stars. — [CHANGELOG](https://github.com/Flagsmith/flagsmith-cli/blob/main/CHANGELOG.md); [commits](https://github.com/Flagsmith/flagsmith-cli/commits/main)
- Auth: `flagsmith login`/`logout` (browser OAuth, PKCE loopback; also `auth login`/`auth logout`). `auth status` shows identity, orgs, credential source and token expiry. `auth token` prints the active Admin API credential for curl and scripts. Static credentials: `FLAGSMITH_API_KEY` (Admin API) and `FLAGSMITH_ENVIRONMENT_KEY` (SDK). For self-hosted instances, the env var name carries a host-and-port suffix (e.g. `FLAGSMITH_API_KEY_flagsmith__staging_com_8000`). — [README](https://github.com/Flagsmith/flagsmith-cli)
- `flagsmith init` logs in, picks a project and environment, and writes `flagsmith.json`. That file holds `project`, `organisation`, `environment`, `apiUrl` and `sdkApiUrl`. The schema **rejects server-side keys (`ser.*`)** because they are secrets. Client-side keys are "safe to commit". — [schema/flagsmith.json](https://github.com/Flagsmith/flagsmith-cli/blob/main/schema/flagsmith.json)
- `flagsmith config` shows the resolved context and where each value comes from. — [README](https://github.com/Flagsmith/flagsmith-cli)

**Global flags (verbatim from the command reference)**
- `--api-url` (env `FLAGSMITH_API_URL`), `-c/--config-path` (env `FLAGSMITH_CONFIG_PATH`), `-e/--environment` ("environment as its client-side SDK key", env `FLAGSMITH_ENVIRONMENT`), `--jq` ("filter JSON output through a jq expression (implies --json)"), `--json` (env `FLAGSMITH_JSON_OUTPUT`), `--no-input` ("never prompt or open a browser; fail if required input is missing", env `FLAGSMITH_NO_INPUT`), `--organisation`, `-p/--project`, `--sdk-api-url`, `--yes` ("answer confirmations affirmatively"). — [CLI command reference](https://flagsmith.github.io/flagsmith-cli/)

**Commands (from README and source `internal/cmd/*.go`)**
- `flag list` (`--segment`, `--feature` to list a feature's segment overrides in priority order, `--identities` with `--feature`). `flag get <feature>` (`--segment`, `-i/--identifier`). — [README](https://github.com/Flagsmith/flagsmith-cli); [flags.go](https://github.com/Flagsmith/flagsmith-cli/blob/main/internal/cmd/flags.go)
- `flag update <feature>`: `--enable`/`--disable`, `--value`, `--type string|integer|boolean`, `--segment <id|name>`, `-i/--identifier`, `--priority N` ("0 is evaluated first"), `--weight key=pct` (repeatable, re-weights multivariate variants, can be combined with `--segment`). `flag enable|disable` are shorthands. `flag delete <feature> --segment|--identifier` deletes an override. `flag reorder <feature> <segment>...` re-permutes segment override priorities. — [flag_update.go](https://github.com/Flagsmith/flagsmith-cli/blob/main/internal/cmd/flag_update.go); [README](https://github.com/Flagsmith/flagsmith-cli)
- There is no `flag create`. A hidden command intercepts it with "flags can only be changed, not created" and a hint to use `feature create` or `flag update --enable`. Commit 2026-11-25 is "Clarify flag create command guidance (#118)". — [flag_update.go](https://github.com/Flagsmith/flagsmith-cli/blob/main/internal/cmd/flag_update.go); [commits](https://github.com/Flagsmith/flagsmith-cli/commits/main)
- `feature list` (`--include-archived`), `feature get`, `feature create <name>` (`--value`/`--default-value`, `--enabled`, `--description`, `--variants @file|-|inline JSON`), `feature update` (`--description`, `--archive`/`--unarchive`), `feature delete`, and `feature variant list|add|update|delete` (`--value`, `--key`, `--type`). — [feature.go](https://github.com/Flagsmith/flagsmith-cli/blob/main/internal/cmd/feature.go)
- `segment list` (`--include-feature-specific`), `segment get` (shows the rule tree), `segment create <name> --rules @file|-|inline` (`--description`, `--feature` to make it feature-specific), `segment update`, `segment delete`. — [segment.go](https://github.com/Flagsmith/flagsmith-cli/blob/main/internal/cmd/segment.go)
- `environment list|get|create|update|delete|clone|document` (alias `env`). Create and update take `--description`, `--hide-disabled-flags`, `--allow-client-traits`, `--banner-text`, and `--name` on update. Example: `flagsmith environment clone Production "Production Copy"`. `environment document [env]` outputs the local-evaluation JSON, e.g. `flagsmith environment document Production --jq '.feature_states | length'`. `environment key list|create|delete` manages server-side keys, and a key's value "is shown once". — [environment.go](https://github.com/Flagsmith/flagsmith-cli/blob/main/internal/cmd/environment.go)
- `evaluate [feature]` (alias `eval`) shows the flags an SDK resolves for the current environment. It takes `--identity`, repeatable `--trait key=value` ("a what-if: overlay traits without persisting the identity"), and `--persist`. `--js` writes the state a frontend SDK hydrates from. `--test` "fails when a named flag is disabled", e.g. `flagsmith eval new-pipeline --test && ./deploy.sh`. Output includes reason and variant (since v2.0.0). — [evaluate.go](https://github.com/Flagsmith/flagsmith-cli/blob/main/internal/cmd/evaluate.go); [CHANGELOG](https://github.com/Flagsmith/flagsmith-cli/blob/main/CHANGELOG.md)
- `flagsmith api <path>` is curl-like with the CLI's credentials applied. `-F`/`-f` typed fields build a JSON body (POST is implied), `-X` sets the method, `--input` passes a body (cannot be combined with `-F/-f`), and `--sdk` targets the SDK API (e.g. `flagsmith api --sdk api/v1/flags/`). — [api.go](https://github.com/Flagsmith/flagsmith-cli/blob/main/internal/cmd/api.go)
- `organisation` (alias `org`) and `project` support list, get, create, update and delete. — [README](https://github.com/Flagsmith/flagsmith-cli)
- Confirmations: destructive and mutating commands call `confirmed(...)` with prompts such as "Update %s %s?" or "delete environment %s", and print "Aborted; nothing changed/deleted." on refusal. `--yes` skips the prompt. — [prompts.go](https://github.com/Flagsmith/flagsmith-cli/blob/main/internal/cmd/prompts.go); [flag_update.go](https://github.com/Flagsmith/flagsmith-cli/blob/main/internal/cmd/flag_update.go)
- The name cache is "strictly cosmetic — never consulted for authorisation or resolution". — [cache.go](https://github.com/Flagsmith/flagsmith-cli/blob/main/internal/cache/cache.go)
- GitHub Action `Flagsmith/setup-cli` ("GitHub Action to download and install the Flagsmith CLI") exists and was last pushed 2026-11-16. — [Flagsmith org repo list via GitHub API](https://github.com/Flagsmith/setup-cli)

**Open issues that name the missing pieces (painful jobs)**
- #65 "Improve confirmations and hints for mutations": "When confirming --yes via tty, show the diff" and "Hint an undo command upon a successful mutation." Still open. — [issue #65](https://github.com/Flagsmith/flagsmith-cli/issues/65)
- #66 "Can't list flags given an environment": `flag list --environment <key>` fails with "no project" unless the project is also set. A maintainer (khvn26) posted a fix design, and it affects `environment get|update|delete|clone` too. Still open. — [issue #66](https://github.com/Flagsmith/flagsmith-cli/issues/66)
- #93 "Support for required metadata": in projects with required metadata fields, `feature create` always fails (400 "Missing required metadata field"), and there is no way to send metadata. — [issue #93](https://github.com/Flagsmith/flagsmith-cli/issues/93)
- #87 "Spike: TOON": the maintainers want to "prove substantial token savings on our CLI outputs" with the TOON format. This shows that token efficiency of CLI output is on Flagsmith's own radar. — [issue #87](https://github.com/Flagsmith/flagsmith-cli/issues/87)
- #78 "`--jq` doesn't pretty-print the results" and #70 "Spike: `flagsmith proxy`" are both open. — [issue list](https://github.com/Flagsmith/flagsmith-cli/issues)
- Percentage rollouts: Flagsmith implements them as a segment with a "% Split" (`PERCENTAGE_SPLIT`) rule plus a segment override. Bucketing is deterministic per identity ID. Raising the % keeps existing members in, while lowering it removes some. — [Segment rule operators](https://docs.flagsmith.com/flagsmith-concepts/segments/segment-rule-operators); [Staged feature rollouts](https://docs.flagsmith.com/staged-feature-rollouts/)
- **Unverified third-party claim (important if true):** a competing Track 04 entry reports that `flagsmith segment create --rules` cannot create a PERCENTAGE_SPLIT segment. Per that report, the CLI omits an empty `property`, the API then returns 500, `"property": null` works and `""` returns 400. The entry works around it with `flagsmith api`. — [0xvikram/ship-safely README](https://github.com/0xvikram/ship-safely)
- Experiments: Flagsmith's own coding-agent prompt creates multivariate flags with `feature create`/`feature variant add`. It handles metrics, experiments, start and results through `flagsmith api` (e.g. `POST api/v1/environments/<env key>/experiments/` and `.../experiments/<id>/start/`), and says "Don't use the Flagsmith MCP server: it can't start experiments." Results refresh at most once every 5 minutes. — [Set up an experiment with a coding agent](https://docs.flagsmith.com/experimentation/set-up-with-a-coding-agent)
- Stale flags and code references: Stale Flag Detection is a Scale-up/Enterprise feature (default 30 days, with a `permanent` tag to exempt kill switches). Code References come from a reusable GitHub workflow in `Flagsmith/ci` that fetches feature names, scans the repo and uploads the results. The docs' cleanup flow is: filter by the Stale tag, use code references to find call sites, remove the code, then delete the flag. — [Stale flags docs](https://docs.flagsmith.com/managing-flags/stale-flags); [Code references docs](https://docs.flagsmith.com/managing-flags/code-references)

### Inferences
- The "jobs" that hurt today are those that need several CLI calls plus reasoning across them:
  - **Env diff and promotion**: there is no compare command, so you need two `environment document` calls and a structured diff of feature_states and segment and identity overrides.
  - **Staged rollout**: segment creation with a `PERCENTAGE_SPLIT` rule (possibly via `api`), then an override, then priority, then repeated widening.
  - **Experiments**: mostly `api` calls.
  - **Stale cleanup**: no last-evaluated data in the CLI, and the stale tag is plan-gated.
  - **Any mutation**: there is no diff or undo, which is exactly issue #65.

  A skill whose scripts give the agent a "diff before write" and a "printed undo command" closes a gap the maintainers have already asked for. That is a strong merge argument.
- Agent-safe invocation pattern: always pass `--no-input` (never block on a prompt or open a browser) and `--json --jq '<minimal projection>'`. Pass `--yes` only in the apply step after human approval.
- `eval --test` and `eval --identity --trait` work as a cheap verification oracle. After a change, assert the expected resolved state for representative identities, which closes the feedback loop the Anthropic guide recommends.
- `environment clone` makes a "rehearse on a throwaway clone of prod, then apply to prod" pattern possible. One competitor already uses it, which shows it is feasible.

### Gaps
- I did not verify how CLI writes behave in environments that require **change requests / 4-eyes approval**: whether the CLI creates a change request, fails, or bypasses it. This matters for "safety around production".
- I did not confirm exit codes for each failure type, beyond `--test` failing when a flag is disabled.
- I did not verify whether the environment object exposes a "production" marker that a skill could key off. A skill may need to treat names like `prod`/`production` heuristically, or ask the user.
- I did not verify that the PERCENTAGE_SPLIT bug claim above is real. It is worth reproducing in a scratch project on day 1.

## Q3. Does an official Flagsmith skills repo exist? What exists to compare against?

### Takeaway
No official Flagsmith skills repo exists yet. The Flagsmith GitHub org has `AGENTS.md` (coding rules for LLMs), `flagsmith-mcp` (a Speakeasy-generated MCP server marked not production-ready) and `setup-cli`, but nothing named skills. The CLI issue tracker has an open "Spike: `flagsmith skills`" (#67, linked to Linear ENG-642) to build a skills installer and to decide "what basic set of skills we'd like to ship with". Competitors already ship skill repos: PostHog, GrowthBook, Unleash, Statsig and LaunchDarkly (experimental, with evals).

### Cited Findings
- The Flagsmith org repo list (all repos, filtered for skill/agent/mcp/claude/ai/plugin) returned only `AGENTS.md`, `flagsmith-mcp`, `flagsmith-backstage-plugin` and `serverless-plugin-canary-deployments`. There is no skills repo. — [github.com/Flagsmith](https://github.com/Flagsmith)
- `Flagsmith/AGENTS.md` describes itself as "Artefacts for LLM agents used in Flagsmith". Its rules include HO02 "Never guess", HO03 "Never make any decision based on likelihood. You're encouraged to stop for help", DC02 "Write minimal documentation. If some content is optional, it should not exist", TE03 Given/When/Then tests, and Conventional Commits PR titles (PR002). — [Flagsmith/AGENTS.md](https://github.com/Flagsmith/AGENTS.md)
- CLI issue #67 "Spike: `flagsmith skills`" (opened 2026-07-31 by khvn26) says: "We'd like to add a skills installer for all popular LLM harnesses, but first we need to understand what basic set of skills we'd like to ship with." It was linked to Linear ENG-642 on 2026-11-17. — [issue #67](https://github.com/Flagsmith/flagsmith-cli/issues/67)
- `Flagsmith/flagsmith-mcp` is a Speakeasy-generated MCP server for the Core and SDK APIs, with the notice "This MCP Server is not yet ready for production use". Last push 2026-03-13, 0 stars. — [Flagsmith/flagsmith-mcp](https://github.com/Flagsmith/flagsmith-mcp)
- **PostHog/skills** (80★, active 2026-11-26) has a Claude marketplace and dozens of skills. Flag-related ones include `cleaning-up-stale-feature-flags`, `configuring-experiment-rollout`, `copying-flags-across-projects`, `auditing-experiments-flags`, `finding-deleted-feature-flags`, and per-SDK `feature-flags-<lang>`. The stale-flag skill enforces the order "clean up the code, wait for that cleanup to deploy, and only then change the flag in PostHog". It separates assessment (read-only) from cleanup (needs an explicit request) and says "Stale means cleanup candidate, never proof that removal is safe." — [PostHog/skills](https://github.com/PostHog/skills); [cleaning-up-stale-feature-flags](https://github.com/PostHog/skills/blob/main/skills/omnibus/cleaning-up-stale-feature-flags/SKILL.md)
- **growthbook/skills** (31★) has a Claude and Cursor plugin with skills `feature-flags`, `experiments`, `analytics` and `gb-setup`. It routes through a bundled `gb-call` script. — [growthbook/skills](https://github.com/growthbook/skills)
- **Unleash/unleash-claude-skills** (2★) has a `featureops` skill (evaluate → find → wrap → roll out → remove → audit, a policy-override file, and a plan-then-confirm rule before any write) and `migrate-gitlab-flags`. Its evals README describes isolated runs, a grader checking each `expected_behavior` with evidence, and PASS/FAIL per item. — [Unleash/unleash-claude-skills](https://github.com/Unleash/unleash-claude-skills)
- **launchdarkly/experimental-agent-skills** has an onboarding skill with sub-skills (`sdk-install/detect`, `apply`, `mcp-configure`). Its eval harness uses promptfoo with a Claude Agent SDK provider, mocked tool responses, multi-model runs, `eval-scores.json`, and SKILL variants compared for verbosity (`SKILL.m1-quiet.md`, `SKILL.m3-defaults.md`). — [launchdarkly/experimental-agent-skills](https://github.com/launchdarkly/experimental-agent-skills)
- **statsig-io/agent-skills** has `statsig`, `statsig-dashboard` and `statsig-create-cloud-metric`. — [statsig-io/agent-skills](https://github.com/statsig-io/agent-skills)
- Third-party Flagsmith skills exist in aggregator repos, e.g. `membranedev/application-skills/skills/flagsmith`, `hookdeck/webhook-skills/skills/flagsmith-webhooks`, and `cloudthinker-ai/CloudSkills/.../managing-flagsmith`. None are official, and I did not inspect them in depth. — [GitHub code search, filename:SKILL.md "flagsmith"](https://github.com/search?q=flagsmith+path%3ASKILL.md&type=code)

### Inferences
- Flagsmith is building its "basic set" (ENG-642) now, so Track 04 winners are likely to seed it. A submission that fits the shape of an official repo has a better merge story: Agent Skills spec-compliant, gerund or noun-phrase name, Claude plugin `marketplace.json` optional, an evals folder, minimal docs per DC02, and Given/When/Then-style eval cases.
- Competitor patterns worth borrowing: PostHog's code-first ordering and read-vs-write authority split, Unleash's policy override file and plan-confirm gate, GrowthBook's single helper script plus router, and LaunchDarkly's verbosity variants measured by evals.

### Gaps
- The name or org of the future "official Flagsmith skills repo" was not published as of 2026-11-26.

## Q4. How to measure and benchmark a skill's token efficiency for the demo

### Takeaway
Use Anthropic's skill-creator benchmark flow or `claude plugin eval` to run the same task with and without the skill and report pass rate, tokens and time (mean ± stddev). Competing Track 04 entries already publish with-vs-without token tables, so a measured number is close to table stakes.

### Cited Findings
- skill-creator benchmark mode "tracks eval pass rate, elapsed time, and token usage". Evals run in parallel, each in a clean context with its own token and timing metrics. Blind comparator agents compare skill versions, or skill vs no skill. A description optimizer improved triggering on 5 of 6 public Anthropic skills. — [Anthropic: Improving skill-creator](https://claude.com/blog/improving-skill-creator-test-measure-and-refine-agent-skills)
- In the skill-creator skill itself, each subagent run reports `total_tokens` and `duration_ms` into `timing.json`. Aggregation produces `benchmark.json`/`benchmark.md` "with pass_rate, time, and tokens for each configuration, with mean ± stddev and the delta". An analyst pass flags non-discriminating assertions and time/token tradeoffs. — skill-creator SKILL.md (local install of Anthropic's skill-creator; same content as [anthropics/skills](https://github.com/anthropics/skills))
- skill-creator's schema notes say a CLI path exists: `claude plugin eval . --allow-tools Write,Edit,Bash` (Claude Code v2.1.269 or later, `--scaffold` for cases with input files). It "runs each case folder with and without the skill" and writes a report under `evals/results/`. These are real, billed model runs. The legacy format `evals/evals.json` has `{skill_name, evals:[{id, prompt, expected_output, files, expectations}]}`. — skill-creator `references/schemas.md` (local copy of Anthropic's skill-creator)
- A DZone article shows `claude plugin eval . -j 3 --no-publish --max-cost-usd 5`. I did not verify this against official docs. — [DZone: Claude Code skill evaluation](https://dzone.com/articles/claude-code-skill-evaluation)
- Anthropic's own guidance says "There is not currently a built-in way to run these evaluations" on the API platform, and recommends at least three evals and a baseline without the skill. — [Anthropic best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)
- Competitor benchmark examples:
  - `janitestkr-collab/flagsmith-incident-triage` reports "SKILL.md is 34 lines (~750 tokens). Each step prints ≤ 25 lines. The whole job took 9 turns and 1,679 output tokens, against 10 turns and 1,930 output tokens… without the skill, which only got as far as a proposal." — [README](https://github.com/janitestkr-collab/flagsmith-incident-triage)
  - `0xvikram/ship-safely` reports output tokens 1,638 vs 5,127 (3.1×) and input tokens (including cache reads) 379k vs 1.03M (2.7×), with "SKILL.md ≈ 1,285 tokens + all 8 script outputs ≈ 630 tokens". — [README](https://github.com/0xvikram/ship-safely)
- LaunchDarkly benchmarks SKILL.md verbosity variants with promptfoo across models. — [launchdarkly/experimental-agent-skills](https://github.com/launchdarkly/experimental-agent-skills)

### Inferences
- Demo-ready metric set:
  1. Static footprint: description tokens, SKILL.md tokens, and the largest reference file.
  2. Per-run figures: total input, output and cache tokens, turns, wall time, and task success. Compare with skill, without skill, and against a naive "dump `flag list --json`" baseline.
  3. Bytes of CLI output piped into context (with `--jq` vs without).

  Report median over 3+ runs, since single runs vary.
- A useful demo framing is "completes the job without the skill? No. With the skill: N tokens, M turns, 0 unapproved prod writes". It covers three criteria at once.
- Claude Code's per-session `/cost` (or the SDK's usage fields) can supply raw numbers for a single demo run. I did not verify `/cost` output fields in this research.

### Gaps
- I could not confirm `claude plugin eval` flags beyond what skill-creator's schema notes and the DZone article state. Check `claude plugin eval --help` locally before relying on it.

## Q5. Candidate jobs and 5–8 concrete skill ideas, with honest assessment

### Takeaway
Every one of the five official starter ideas already had at least one public Track 04 repo within the first ~8 hours of hacking: rollout (×2), cleanup, trace-and-kill (×2), experiment, and migration. The least-claimed, highest-fit gaps found are **environment diff/promotion (dev→staging→prod)** and **migrating hardcoded config/env vars to Flagsmith remote config**. Both map directly onto CLI capabilities (`environment document`, `eval --trait`) and onto the maintainers' open asks (diff and undo, #65).

### Cited Findings (competitive landscape on day 1, via `gh search repos`, 2026-11-26)
- Track 04 repos found, with creation times in UTC on Nov 26:
  - `janitestkr-collab/flagsmith-incident-triage` (03:50): trace and kill; rehearses on throwaway clones of prod; approval token bound to the exact commands. — [repo](https://github.com/janitestkr-collab/flagsmith-incident-triage)
  - `0xvikram/ship-safely` (02:52): staged rollout with health gates and kill on failure. — [repo](https://github.com/0xvikram/ship-safely)
  - `ULLAS-7/flagsmith-why` (04:58): explain, compare, code-gated safe fix; 5 Python scripts. — [repo](https://github.com/ULLAS-7/flagsmith-why)
  - `vanshwadhwa24/flagsmith-migrate-parity` (05:14): migrate flags to Flagsmith with a per-user parity check. — [repo](https://github.com/vanshwadhwa24/flagsmith-migrate-parity)
  - `rushibhosalepro/FlagSmithOps` (06:33): "safe flag cleanup and incident response"; 100 files. — [repo](https://github.com/rushibhosalepro/FlagSmithOps)
  - `Gaurav2212007/flagsmith-safe-rollout` (08:08). — [repo](https://github.com/Gaurav2212007/flagsmith-safe-rollout)
  - `dunoil/flagsmith-prove-it-skill` (09:57): experiment, then roll out the winner. — [repo](https://github.com/dunoil/flagsmith-prove-it-skill)
  - `robotxelliot/flagsmith-release-preflight` (10:16). — [repo](https://github.com/robotxelliot/flagsmith-release-preflight)
- Track 02 entries in the same space include `ArjunAJ7/flag-janitor` (stale flags with approved cleanup PRs) and `Bhavya-Dhanwani/flagsmith-sweeper` (stale flags plus a GitHub Action). Flagsmith's own coding-agent experiment prompt already covers "experiment setup". — [flag-janitor](https://github.com/ArjunAJ7/flag-janitor); [flagsmith-sweeper](https://github.com/Bhavya-Dhanwani/flagsmith-sweeper); [Flagsmith docs](https://docs.flagsmith.com/experimentation/set-up-with-a-coding-agent)
- WeMakeDevs listed a "config diff tool" as a Track 03 idea, so environment diffing is recognised as useful but was not framed as a skill. — [project ideas blog](https://www.wemakedevs.org/blogs/toggle-wars-project-ideas-and-getting-started)

### Ideas (ranked by my estimate of win probability given the landscape)

**1. `promoting-flag-changes` (environment diff and promotion, dev → staging → prod). Recommended.**
- Job: "Make staging match dev for features X, Y (or all), then promote to prod with approval."
- Flow:
  1. A script pulls `flagsmith environment document <src>` and `<dst>` with `--jq` projections and emits a compact diff table (enabled, value, multivariate weights, segment overrides and priority; identity overrides listed but not promoted by default).
  2. It writes a `plan.json` of exact CLI commands, each with its inverse (an undo script), and validates it: features exist, segments exist in the target, and the Flagsmith version is at least 2.263.0.
  3. Human approval.
  4. Apply with `--yes --no-input`.
  5. Re-diff, which must be empty, plus `eval --identity --trait` spot checks.
  6. Print the rollback command.
  - Optional: rehearse on an `environment clone` of prod first.
- Strengths: not claimed by any Track 04 repo found. Directly implements issue #65's "show the diff" and "hint an undo". Very token-efficient, because the agent sees only the diff, never full documents. Creative CLI use (document + jq + eval as oracle). Natural CI hook via `setup-cli`.
- Risks:
  - Segment overrides reference segment IDs. Project-level segments are shared across environments, but override presence and priority differ, so mapping needs care.
  - Multivariate weights need `--weight`.
  - Change-request environments are unverified.
  - The document format is the SDK's local-eval schema. Verify which fields to compare.
- Effort: about 1.5–2 days for a solid version. Feasible for an intermediate Python/Go developer.

**2. `migrating-config-to-flagsmith` (hardcoded config and env vars → remote config).**
- Job: find non-secret runtime config (timeouts, limits, copy strings, toggles in `.env`, settings files and constants), propose features, create them with `feature create --value`, set per-environment values with `flag update --value --type`, rewrite code to read via the SDK with the current value as the default, then prove parity with `eval --json` against the old values.
- Strengths: not claimed. High "impact" (common real-world migration). Strong use of Flagsmith (it becomes the config source). The parity check is a clean, demonstrable verification loop.
- Risks:
  - Must hard-refuse secrets (keys, passwords, DSNs). Needs a clear rule plus a script-based denylist.
  - Code rewrite is language-specific, so scope to Python/Django or Node for the demo.
  - Issue #93: projects with required metadata will fail `feature create`.
- Effort: about 2 days. Overlaps with Yajat's Django skills.

**3. `rolling-out-safely` (gradual rollout with health gates and rollback). Crowded.**
- Mechanics: feature-specific segment with a `PERCENTAGE_SPLIT` rule (possibly via `flagsmith api` with `"property": null`, per the unverified bug report), then a segment override, then stepping 1→10→50→100% with a user-supplied health command between steps, then rollback by disabling the override.
- Assessment: it is the first official starter idea and at least 2–3 entries already do it. You would need a distinct twist to stand out, e.g. git-driven rollouts where the PR merge triggers step 1 via `setup-cli` in CI, or using `eval --identity` sampling to prove the cohort size.

**4. `cleaning-up-stale-flags` (code + Flagsmith + PR). Crowded.**
- Assessment: an official starter idea, already taken by FlagSmithOps plus several Track 02 janitors, and PostHog ships a mature equivalent.
- Constraints: Stale Flag Detection is plan-gated (Scale-up/Enterprise), and the CLI has no last-evaluated data. A free-tier heuristic is "same state and value in every environment's document, no overrides, older than N days".
- Order: code-first, then a PR via `gh`, then `feature update --archive` only after deploy.
- Good learning value, low differentiation.

**5. `killing-a-broken-feature` (incident runbook). Crowded.**
- Assessment: two strong entries already exist (incident-triage with clone rehearsal and approval tokens, and flagsmith-why). Hard to beat on day 1 polish.

**6. `running-an-experiment` (experiment setup → roll out the winner). Low novelty.**
- Assessment: Flagsmith already publishes an official coding-agent prompt for this, and a Track 04 entry (prove-it) exists. Experiments need `flagsmith api`, results refresh at most every 5 minutes, and reading results honestly (credible interval crossing zero) is subtle. Overlaps heavily with Track 01.

**7. `migrating-from-launchdarkly` / Unleash / GitLab → Flagsmith. Partially taken, heavy.**
- Assessment: migrate-parity exists. A real migration needs source-platform credentials and data, and segment and rule semantics differ across vendors. Hard to finish end-to-end in 3 days, and the demo needs a source account.

**8. `bootstrapping-flagsmith` (install CLI → init → wrap the first change in a flag → `eval --test` CI gate). Safe merge candidate, low creativity.**
- Assessment: this is what an official "basic set" (#67) would need first, and LaunchDarkly and PostHog both ship onboarding skills. It is likely mergeable but scores weakly on creativity.

**Other candidates assessed briefly**
- Segment creation from analytics: weak fit. The CLI cannot read analytics, so the work happens outside Flagsmith.
- Override hygiene (stale identity and segment overrides): a niche variant of idea 1 or 4.

### Inferences
- The best expected-value choice is **idea 1 (environment promotion/diff)**, optionally combined with the safety spine every idea needs: read-only by default, `plan.json` with inverse commands, explicit approval, apply with `--yes --no-input`, re-verify via diff and `eval`, and print the undo. It is unclaimed, needs no external accounts, demos well in 2–3 minutes (show the diff, the approval, the prod change, the verify, and a one-command rollback), and gives the maintainers what they asked for in issue #65.
- If Yajat wants a bigger "impact" story, idea 2 is the runner-up. Combining 1 and 2 into a small two-skill pack is possible but risks "five things halfway".
- Whatever is chosen:
  - Include evals: 3+ cases, with and without the skill, and a token table in the README.
  - Reproduce the PERCENTAGE_SPLIT and change-request behaviour on day 1.
  - Use `--no-input` everywhere.
  - Never print server-side keys or `auth token` output into the transcript.

### Gaps
- Day-1 GitHub search undercounts entries, since many repos are private until submission or lack descriptive names. Treat the competitor list as a lower bound.
- I did not deeply read competitor SKILL.md contents beyond README excerpts, so their exact safety designs are only partly known.

## Q6. How crowded is Track 04 compared with the other tracks?

### Takeaway
Track 04 is moderately crowded rather than empty: at least 8 public, self-identified Track 04 skill repos within about 8 hours of the start. It is still probably less crowded than Track 01 and on par with Track 02. The lowest prize ($500), the late addition (absent from the pre-event blog posts) and the niche skill format should keep the absolute count lower. But entrants are already sophisticated (measured token tables, clone rehearsal, approval tokens), so the quality bar is high.

### Cited Findings
- 778 registrants on Luma across all tracks. — [Luma](https://luma.com/toggle-wars)
- In a GitHub search on 2026-11-26 for "toggle wars" and Flagsmith repos created on or after 2026-11-20, Track 01 was the most common self-label (≥12 repos, e.g. `iamAdarshh/experiment-doctor`, `milkandvodka/understudy`, `Athiban-32/install-ab`). Track 02 had about 8 (e.g. `muimuiYoHo/experiment-steward`, `ArjunAJ7/flag-janitor`, `Jaw1jennaira/flagpilot`, `kcprabin/Flagsmith_Agent`). Track 03 had about 2–3 (e.g. `amanrane28coder/FlagGate`, `NottieCat/toggle-wars`). Track 04 had ≥8 (see the Q5 list). — [GitHub search "toggle wars"](https://github.com/search?q=toggle+wars&type=repositories); [GitHub search flagsmith created≥2026-11-20](https://github.com/search?q=flagsmith+created%3A%3E%3D2026-11-20&type=repositories)
- The prize ranking is Track 01 $2,000 > Track 02 $1,000 > Track 03 PS5 bundle > Track 04 $500. — [WeMakeDevs hackathon page](https://www.wemakedevs.org/hackathons/flagsmith)
- The pre-event guidance blogs (Nov 19–20) covered only Tracks 01–03, so most participants prepared without Track 04 in mind. — [How to Win Toggle Wars](https://github.com/WeMakeDevs/blogs/blob/main/posts/how-to-win-toggle-wars.md); [project ideas](https://www.wemakedevs.org/blogs/toggle-wars-project-ideas-and-getting-started)

### Inferences
- Rough final-count guess, with low confidence: Track 04 might end with roughly 20–50 submissions against several times that for Track 01. That is a guess extrapolated from day-1 public repos and the registrant count, not a sourced figure.
- Because the five starter ideas are already taken, picking an unclaimed job (env promotion, config migration) is the main lever on "creativity". Measured token numbers and visible human approval are now baseline expectations, not differentiators.
- A Track 04 skill can also be packaged with a thin agent wrapper for Track 02. Check whether the rules allow multi-track submissions; that was not found.

### Gaps
- There is no official per-track registration or submission data. Public GitHub repos are an incomplete, biased sample.
- I found no rule on whether one project can be submitted to multiple tracks.
