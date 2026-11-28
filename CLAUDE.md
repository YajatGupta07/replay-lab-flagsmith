# Replay Lab

> **New agent? Start with `docs/handoff/START-HERE.md`** (current state + exact next steps), then `docs/handoff/HANDOFF.md` (full context, decisions, status, next steps). `docs/superpowers/specs/2026-11-28-replay-lab-amendment-1.md` is binding and overrides the design/spec/plan.

Python 3.11 project (uv) that replays recorded shoppers from the Open Bandit Dataset
through a Flagsmith A/B experiment and compares Flagsmith's results with a local cross-check.

## Layout
- `replay_lab/` package: `config.py`, `guards.py`, `data.py`, `stats.py`, `policies.py`, `day0.py`, `fitting.py`, `artifacts.py`, `flagsmith_api.py`, `flagsmith_setup.py`, `probe.py`, `replay.py`, `replay_io.py`, `analysis.py`, `ship.py` (all exist).
- `scripts/` numbered pipeline steps; `app/` Streamlit explorer; `tests/`; `artifacts/` and `results/` (committed); `data/` (gitignored).
- Spec: `docs/superpowers/specs/2026-11-28-replay-lab-build-spec.md`; plan: `docs/superpowers/plans/`.

## Commands
- Setup: `uv sync`
- Tests: `uv run pytest`

## Rules
- Prereg guard: no code path reads `click` for ANY random-policy row (the whole random log is replay data) unless the git tag `prereg` exists (`replay_lab.guards.require_prereg`).
- Secrets live only in `.env` (gitignored; template in `.env.example`). Never put keys in code, logs, artifacts or commits.
- Flagsmith tests are mocked; never call the live API from tests.
- Every module has a docstring stating its purpose and any formula it implements.
