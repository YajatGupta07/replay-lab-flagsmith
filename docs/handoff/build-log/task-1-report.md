# Task 1 report

Commit: fa88d58 chore: scaffold replay-lab package, config and prereg guard

## Implemented
pyproject.toml (deps per spec 2.3, pytest in dev group, `package=false`, pytest `pythonpath=["."]`), .gitignore additions, .env.example, README placeholder, MIT LICENSE, CLAUDE.md (hand-written, project facts only), replay_lab/{__init__,config,guards}.py, tests/{test_config,test_guards}.py, uv.lock. Venv Python 3.11.18.

## TDD
RED: `uv run pytest tests/test_config.py tests/test_guards.py -v` -> 2 collection errors (ImportError: cannot import name 'guards' from 'replay_lab').
GREEN: same command -> 5 passed. Full `uv run pytest` -> 5 passed. `import flagsmith, duckdb` ok.

## Self-review
- Tests: brief's 3 tests plus settings-ok/OBD_DIR-optional and require_prereg-raises.
- load_settings reads the .env file only (no os.environ fallback), YAGNI.
- First commit accidentally swept in pre-existing untracked `reports/` and `research_notes/` via `git add -A`; fixed by soft reset and recommit without them. They remain untracked (not mine; controller may decide).

## Concerns
- Commit trailer: global-constraints says "Claude Opus 5.5", the session attribution reminder says "Claude Sonnet 5.5"; I used the latter.
