### Task 7: Flagsmith setup and start scripts (with sandbox)

**Files:**
- Create: `scripts/10_flagsmith_setup.py`, `scripts/11_start_experiment.py`, `replay_lab/probe.py`, `tests/test_probe.py`

**Interfaces:**
- Consumes: `FlagsmithAPI`, `load_settings`, `config` feature/variant names.
- Produces:
  - `artifacts/flagsmith_ids.json` with shape `{"project_id": int, "environments": {"experiment": {...}, "validation": {...}, "sandbox": {...}}}`. Each environment has `warehouse_id`, `metric_id` and `experiments: {run_name: {"id", "feature_id", "option_id", "variant_key"}}`. Run names: `main`, `validation`, `aa`, `sandbox`. Ids only, never keys.
  - `probe.check_experiment_live(fs_client, feature: str, n: int = 200) -> dict`: keys `in_experiment_all: bool`, `variant_share: float`, `ok: bool` (ok when all are in the experiment and the share is in [0.38, 0.62]).

- [ ] **Step 1: Write the failing test** for the probe, with a fake client whose flags expose `experiment.in_experiment` and `variant`.
```python
def test_probe_detects_not_live(fake_fs_not_live):
    assert check_experiment_live(fake_fs_not_live, "rec_strategy")["ok"] is False
def test_probe_ok_balanced(fake_fs_live_50_50):
    out = check_experiment_live(fake_fs_live_50_50, "rec_strategy"); assert out["ok"] and 0.38 <= out["variant_share"] <= 0.62
```
- [ ] **Step 2: Run `uv run pytest tests/test_probe.py -v`.** Expected: FAIL. Then implement `probe.py`. Run again. Expected: PASS.
- [ ] **Step 3: Write `10_flagsmith_setup.py`.** It is idempotent: it reads existing ids first and skips what exists. It shells out to the CLI for spec §8.1–8.2 (project, environments `experiment`/`validation`/`sandbox`, server keys, features with `feature variant add --key`, including the sandbox feature `rec_strategy_sbx` with variant key `smart`). It asserts every option has a non-empty `key`. Then it uses `FlagsmithAPI` for §8.3–8.5 (warehouses, test connection, metrics, experiments for `main`, `validation`, `aa`, `sandbox`, created but not started). It prints the client and server keys **once** for Yajat to paste into `.env`, never writing them to disk itself. It ends by printing "wait ≥ 5 minutes before any SDK client".
- [ ] **Step 4: Write `11_start_experiment.py <run>`.** It starts the experiment, builds an SDK client (`enable_local_evaluation=True`, `enable_events=False` for the probe), loops `update_environment()` every 15 s up to 5 min until `check_experiment_live` is ok, and records `started_at` in `flagsmith_ids.json`.
- [ ] **Step 5: Commit** (`feat: scripted Flagsmith setup, experiment start and live probe`).

