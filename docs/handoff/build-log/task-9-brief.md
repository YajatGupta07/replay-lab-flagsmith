### Task 9: Results, analysis, decision and validation

**Files:**
- Create: `replay_lab/analysis.py`, `scripts/30_refresh_results.py`, `scripts/31_analyse.py`, `tests/test_analysis.py`

**Interfaces:**
- Consumes: `FlagsmithAPI.refresh_results/get_results`, `stats.*`, mirror CSVs, `policies.BTSReplica.prob`, `data.load_window`.
- Produces:
  - `refresh_and_wait(api, env_key, exp_id, poll_s: float = 30, timeout_s: float = 900, sleep=time.sleep) -> dict`: POST refresh; on 429 sleep 60 s and retry; poll `get_results` until it is not None and `as_of` differs from the previous value. Saves `results/flagsmith_results_{run}_{as_of}.json`.
  - `extract_arms(results: dict | None, variant_key: str) -> tuple[ArmStats, ArmStats] | None`: `None` when results or variants are missing.
  - `extract_inference(results: dict, variant_key: str) -> dict | None`.
  - `reconcile(results: dict, mirror: pd.DataFrame, variant_key: str) -> dict`: keys `n_match` (within 0.5%), `clicks_match` (exact or within the duplicate allowance of 0.5%), and the counts.
  - `decide(results: dict, mirror: pd.DataFrame, variant_key: str, block_minutes: int, B: int, seed: int) -> dict`: keys `rule_1, rule_2, ship: bool, flagsmith: {...}, bootstrap_ci, formula_matches_flagsmith: bool` (the `flagsmith_inference` reproduction within 1e-6), `srm_p`, `beta_binomial`, `prereg_sha`. Written to `results/decision.json`.
  - `validation_report(con, results: dict, replica: BTSReplica, B: int, seed: int) -> dict`: keys `ctr_random_live`, `ctr_bts_live` (each with CI), `ratio_live`, `flagsmith_lift` + CI, `ipw_bts` + CI, `V1`, `V2` (`|ipw − live|/live ≤ 0.10`), `V3`. Written to `results/validation.json`, plus `results/validation_chart.png` (altair `chart.save(path, format="png")`, which needs `vl-convert-python`).
  - `aa_rerandomisation(mirror_rows: pd.DataFrame, runs: int = 500, seed: int = 0) -> dict`: keys `share_win_95`, `share_srm_lt_001`, `chance_hist`, `variance_ratio`. Written to `results/aa_study.json`.

- [ ] **Step 1: Write the failing tests.**
```python
def test_refresh_waits_on_429(fake_api_429_then_202, no_sleep):
    out = refresh_and_wait(fake_api_429_then_202, "env", 1, sleep=no_sleep); assert out["payload"]

def test_extract_arms_null_results():
    assert extract_arms(None, "smart") is None and extract_arms({"payload": {"metrics": []}}, "smart") is None

def test_decide_requires_both_rules(results_strong_flagsmith, mirror_wide_bootstrap):
    d = decide(results_strong_flagsmith, mirror_wide_bootstrap, "smart", 10, 200, 0)
    assert d["rule_1"] is True and d["rule_2"] is False and d["ship"] is False

def test_reconcile_flags_mismatch(): ...

def test_validation_v3_fails_when_ipw_ci_includes_random(): ...
```
- [ ] **Step 2: Run `uv run pytest tests/test_analysis.py -v`.** Expected: FAIL.
- [ ] **Step 3: Implement `analysis.py`.**
- [ ] **Step 4: Run the tests.** Expected: PASS.
- [ ] **Step 5: Write `30_refresh_results.py <run>` and `31_analyse.py {main,validation,aa,aa-study}`.** `31_analyse.py` prints the PREREG rule text verbatim above the numbers and ignores Flagsmith's winner banner.
- [ ] **Step 6: Commit** (`feat: results refresh, reconciliation, pre-registered decision, validation and A/A study`).

