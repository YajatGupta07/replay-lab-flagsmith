# Agent instructions (any AI agent)

Read `docs/handoff/START-HERE.md` first (current state and exact next steps), then `docs/handoff/HANDOFF.md`. It has the full project context, every decision, the current status and the next steps. Then read `CLAUDE.md` for commands and rules.

Binding precedence: `docs/superpowers/specs/2026-11-28-replay-lab-amendment-1.md` > design (`...-design.md`) > build spec (`...-build-spec.md`) > plan (`docs/superpowers/plans/2026-11-28-replay-lab.md`).

Non-negotiables:
- The builder must be able to explain every line. Keep modules small, give each a docstring stating its formulas, and test-drive changes.
- No random-log `click` reads before the `prereg` git tag. Never change the hypothesis, metric, windows or decision rule after the tag.
- Secrets only in `.env`. Never print or commit keys. Mock Flagsmith in tests.
- Ask the human before downloads, account creation, pushes, tags, making the repo public, or merging into `main`.
