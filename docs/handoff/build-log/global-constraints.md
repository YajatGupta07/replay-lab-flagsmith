## Global Constraints

- **Repo** at `~/Desktop/replay-lab`, git, branch `main`. Copy both spec docs and this plan into `docs/superpowers/` in Task 1.
- **Python 3.11 exactly** (`uv venv --python 3.11`). No `obp` dependency.
- **`flagsmith>=6.6.0,<7`.** Local-eval exposures need ≥ 6.5.0; flush-on-close and retries need ≥ 6.6.0.
- **Constants** (spec §4), verbatim:
  - `CAMPAIGNS={"all":80,"men":34,"women":46}`, `POSITIONS=(1,2,3)`;
  - `TRAIN=[2019-11-24, 2019-11-27)`, `REPLAY=[2019-11-27, 2019-12-01)`, `VAL=[2019-11-24, 2019-12-01)` (ALL only), `FIT_INNER_END="2019-11-26"`, all UTC;
  - `BLOCK_MINUTES=10`;
  - features `rec_strategy`, `validation_policy`, `aa_check`; metric event `rec_click`; variant keys `smart`, `bts_replica`, `random_b`; control value `"control"`.
- **Secrets only in `.env`** (gitignored). The spec §2.3 key names are verbatim. No key ever appears in code, logs, artifacts or commits.
- **Prereg guard:** no code path reads `click` for random-policy rows in the replay window unless the git tag `prereg` exists (spec §0.3).
- **Events order:** exposure first, then conversion. Exposures are sent only for accepted rows, with `value=variant`.
- **SDK client:** `max_buffer_items=2000`, `flush_interval_seconds=5.0`, `flush_events()` every 1,000 accepted rows, `close(timeout_seconds=30)`. Never `max_buffer_items=1`.
- **Each experiment is replayed exactly once.** Checkpoints refuse re-runs of a completed run.
- **Flagsmith results are the source of truth.** Local numbers are labelled "cross-check".
- **Items** are displayed as `Item #<id>` plus anonymised features. No invented names or images.
- **Downloads** of dataset files need Yajat's explicit OK at the time they happen.
- **Every module** has a docstring stating its purpose and any formula it implements. Yajat must be able to explain every line.
- **Commit messages** end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.


## Controller rulings that bind implementers
- The repo already exists at <repo> (git, branch build/replay-lab, docs in docs/). Do not re-init or copy docs.
- Research notes live in docs/research/ (flagsmith_sdk_api_cli.md, open_bandit_dataset.md, replay_methodology.md); the spec is docs/superpowers/specs/2026-11-28-replay-lab-build-spec.md.
- Never download dataset files or install system software (brew). Python packages via `uv add`/`uv sync` are fine.
- Never create Flagsmith accounts, call the live Flagsmith API, or need real keys: all Flagsmith interactions are mocked in tests.
- git author is already configured; commit messages end with "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>".

## AMENDMENT 1 (binding, overrides plan/spec/design where they conflict)
Read <repo>/docs/superpowers/specs/2026-11-28-replay-lab-amendment-1.md before implementing or reviewing. Key changes: smart ranker trained on the BTS log full week; main replay = random log full week, all 3 campaigns; prereg guard covers ALL random-log clicks; decision rule = Flagsmith ci_low>0 AND block-bootstrap CI excludes 0; MDE at alpha=0.025 with squared SD-ratio inflation; validation V1 descriptive (absolute CTR), V2/V3 local IPW pooled over 3 campaigns; one A/A definition (block-level permutation); no binomial 5σ abort (offline acceptance check + gross live guard); new remote-config flag `smart_ranker_params` (JSON with sha256, ≤20,000 bytes) read by the replay; timestamps via CAST to TIMESTAMPTZ; Settings repr masks secrets and load_settings(required=...); setup scripts write keys to .env (mode 600) and never print them; checkpoint/mirror advance only after flush; every DuckDB connection pins UTC; eval proof before AND after Complete.
