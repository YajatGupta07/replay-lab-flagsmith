### Task 11: Explorer app

**Files:**
- Create: `app/Home.py`, `app/pages/1_Shopper.py`, `app/pages/2_Replay.py`, `app/pages/3_Results.py`, `app/pages/4_Validation.py`, `app/loaders.py`, `tests/test_app_loaders.py`

**Interfaces:**
- Consumes: the committed `results/*.json`, `results/mirror_*.csv`, `results/checkpoint_*.json`, `artifacts/*`; optionally Parquet and the SDK.
- Produces (in `app/loaders.py`, pure functions tested without Streamlit):
  - `load_results(results_dir: Path) -> dict`: keys `decision`, `validation`, `aa_study`, `flagsmith_main`. Missing files map to `None`.
  - `shopper_data_status(parquet_dir: Path) -> tuple[bool, str]`: `(False, "Dataset not downloaded — run scripts/00_download_data.py and 01_build_parquet.py to explore individual shoppers.")` when the Parquet files are absent.
  - `explain_row(row: ReplayRow, control: Policy, treatment: Policy, variant: str | None) -> dict`: keys `slate_control, slate_treatment, logged_item, accepted_under, click`.
  - `item_label(item_id: int, item_feature_0: float | None) -> str`, e.g. `"Item #23 (feature 0: 0.41)"`.

- [ ] **Step 1: Write the failing tests.**
```python
def test_load_results_without_data(tmp_path):     # only results/ present, no data/
    (tmp_path / "decision.json").write_text('{"ship": false}')
    out = load_results(tmp_path); assert out["decision"] == {"ship": False} and out["validation"] is None

def test_shopper_data_missing_message(tmp_path):
    ok, msg = shopper_data_status(tmp_path); assert not ok and "not downloaded" in msg

def test_item_label_no_invented_names(): assert item_label(23, 0.41) == "Item #23 (feature 0: 0.41)"
```
- [ ] **Step 2: Run `uv run pytest tests/test_app_loaders.py -v`.** Expected: FAIL. Implement `loaders.py`. Run again. Expected: PASS.
- [ ] **Step 3: Build the pages per spec §12.**
  - The Shopper page creates its SDK client with `enable_events=False` (read-only) and only if `.env` has the server key; otherwise it shows the variant from the mirror.
  - The Validation page renders `validation_chart.png` and V1–V3 with numbers. Home carries the honesty box text from spec §13.
- [ ] **Step 4: Run `uv run streamlit run app/Home.py`** and open each page against the dry-run outputs. Expected: no exceptions. Pages 3–4 render from `results/`; page 1 shows the data message when `data/` is absent.
- [ ] **Step 5: Commit** (`feat: Streamlit explorer app`).

