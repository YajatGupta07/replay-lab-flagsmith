### Task 2: Data download, extraction, Parquet and windows

**Files:**
- Create: `replay_lab/data.py`, `scripts/00_download_data.py`, `scripts/01_build_parquet.py`, `tests/fixtures/make_obd_fixture.py`, `tests/test_data.py`

**Interfaces:**
- Consumes: `config` paths and constants; `guards.require_prereg`.
- Produces (in `replay_lab.data`):
  - `download_zip(url: str, dest: Path, min_free_gb: float = 20.0) -> Path`: streams with HTTP Range resume, checks `Content-Length`, writes the SHA-256 into `artifacts/data_manifest.json`, raises `RuntimeError` if free disk < `min_free_gb`.
  - `extract_csvs(zip_path: Path, out_dir: Path) -> dict[tuple[str, str], Path]`: keys `(policy, campaign)` plus `("item_context", f"{policy}_{campaign}")`. Discovers the paths from `namelist()` (spec §5.1 [VERIFY]).
  - `csv_to_parquet(csv_path: Path, out_path: Path, policy: str, campaign: str) -> int`: returns the row count, uses the column mapping of spec §5.2, sorts by `ts, row_id`, and raises on any parse failure.
  - `parquet_path(policy: str, campaign: str) -> Path`.
  - `affinity_columns(campaign: str) -> list[str]`, returning `aff_0..aff_{K-1}`.
  - `connect() -> duckdb.DuckDBPyConnection`.
  - `load_window(con, policy: str, campaign: str, start: str, end: str, columns: list[str], allow_replay_clicks: bool = False) -> duckdb.DuckDBPyRelation`: calls `require_prereg()` when `policy=="random"`, `"click" in columns`, the window overlaps `[REPLAY_START, REPLAY_END)` and `allow_replay_clicks` is false.

- [ ] **Step 1: Write the fixture generator.** `make_obd_fixture.py` writes a tiny CSV in the real OBD schema: unnamed index, `timestamp` with `+00:00`, `item_id`, `position`, `click`, `propensity_score`, `user_feature_0..3` (hex strings), `user-item_affinity_0..K-1`. It takes a parameter for rows per day across Nov 24–30, and also writes `item_context.csv`. It is used by every data test.
- [ ] **Step 2: Write the failing tests.**
```python
def test_csv_to_parquet_schema_and_order(obd_fixture):
    n = csv_to_parquet(obd_fixture.random_all, tmp_out, "random", "all")
    df = pd.read_parquet(tmp_out)
    assert n == len(df) == obd_fixture.rows
    assert {"row_id","ts","item_id","position","click","propensity","uf0","aff_0","campaign","policy"} <= set(df.columns)
    assert df["ts"].is_monotonic_increasing and str(df["ts"].dt.tz) == "UTC"

def test_load_window_blocks_replay_clicks_before_prereg(con_with_fixture, monkeypatch):
    monkeypatch.setattr("replay_lab.guards.prereg_tagged", lambda *_: False)
    with pytest.raises(PreregRequired):
        load_window(con_with_fixture, "random", "all", "2019-11-27", "2019-12-01", ["click"])
    load_window(con_with_fixture, "random", "all", "2019-11-27", "2019-12-01", ["item_id", "propensity"])  # allowed

def test_download_refuses_low_disk(monkeypatch, tmp_path):
    monkeypatch.setattr("shutil.disk_usage", lambda p: (100, 99, 1))
    with pytest.raises(RuntimeError, match="disk"):
        download_zip("https://example.invalid/x.zip", tmp_path / "x.zip")
```
- [ ] **Step 3: Run `uv run pytest tests/test_data.py -v`.** Expected: FAIL.
- [ ] **Step 4: Implement `data.py`.** Use DuckDB `read_csv` with explicit `columns`/types, `strptime` for timestamps, then `COPY ... TO ... (FORMAT parquet)`.
- [ ] **Step 5: Run the tests.** Expected: PASS.
- [ ] **Step 6: Write `scripts/00_download_data.py`** (prints size and destination, asks `Proceed? [y/N]`, downloads) **and `scripts/01_build_parquet.py`** (extracts the needed CSVs, converts all six files plus item context, writes row counts to the manifest).
- [ ] **Step 7: Commit** (`feat: OBD download, parquet conversion and prereg-guarded windows`).

