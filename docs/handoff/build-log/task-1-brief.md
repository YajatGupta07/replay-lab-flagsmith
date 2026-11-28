### Task 1: Repository scaffold, config and prereg guard

**Files:**
- Create: `pyproject.toml`, `.gitignore`, `.env.example`, `README.md` (placeholder title only), `LICENSE` (MIT), `replay_lab/__init__.py`, `replay_lab/config.py`, `replay_lab/guards.py`, `tests/test_config.py`, `tests/test_guards.py`
- Copy: the two spec docs to `docs/superpowers/specs/`, and this plan to `docs/superpowers/plans/`

**Interfaces:**
- Produces:
  - `replay_lab.config`: constants exactly as in Global Constraints. Also `ROOT: Path`, `DATA_DIR`, `RAW_DIR`, `PARQUET_DIR`, `DERIVED_DIR`, `ARTIFACTS_DIR`, `RESULTS_DIR` (all `Path`).
  - `@dataclass(frozen=True) Settings` with one `str` field per spec §2.3 key (lower-case names, e.g. `flagsmith_api_key`, `fs_experiment_server_key`), plus `load_settings(env_file: Path | None = None) -> Settings`. It raises `KeyError` naming the missing key when a required key is empty; `OBD_DIR` is optional.
  - `replay_lab.guards`: `class PreregRequired(RuntimeError)`, `prereg_tagged(repo: Path = ROOT) -> bool` (`git tag --list prereg` is non-empty), `require_prereg() -> None`.

- [ ] **Step 1: Create `~/Desktop/replay-lab`, `git init -b main`, `uv venv --python 3.11`, and write `pyproject.toml` with the Tech Stack deps (pytest in a `dev` group).**
  Run `uv sync` and `uv run python -c "import flagsmith, duckdb; print(flagsmith.__version__ if hasattr(flagsmith,'__version__') else 'ok')"`. Expected: no error.
- [ ] **Step 2: Write the `.gitignore` entries `.env`, `data/`, `*.parquet`, `.venv/`, `__pycache__/`, and `.env.example` with the spec §2.3 keys.**
- [ ] **Step 3: Write the failing tests.**
```python
def test_campaign_constants():
    from replay_lab import config as c
    assert c.CAMPAIGNS == {"all": 80, "men": 34, "women": 46}
    assert (c.REPLAY_START, c.REPLAY_END) == ("2019-11-27", "2019-12-01")
    assert c.METRIC_EVENT == "rec_click" and c.CONTROL == "control"

def test_load_settings_missing_key(tmp_path):
    (tmp_path / ".env").write_text("FLAGSMITH_API_KEY=\n")
    with pytest.raises(KeyError, match="FLAGSMITH_API_KEY"):
        load_settings(tmp_path / ".env")

def test_prereg_guard(tmp_path):      # init a throwaway git repo in tmp_path
    assert prereg_tagged(tmp_path) is False
    # commit + `git tag prereg`
    assert prereg_tagged(tmp_path) is True
```
- [ ] **Step 4: Run `uv run pytest tests/test_config.py tests/test_guards.py -v`.** Expected: FAIL (module not found).
- [ ] **Step 5: Implement `config.py` and `guards.py`.** `load_settings` uses `dotenv_values`.
- [ ] **Step 6: Run the tests.** Expected: PASS.
- [ ] **Step 7: Commit** (`chore: scaffold replay-lab package, config and prereg guard`). Then run `/init` to generate the project `CLAUDE.md`: project facts only, no personal info.

