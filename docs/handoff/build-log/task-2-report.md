# Task 2 report: data download, extraction, Parquet, windows

## Implemented
- `replay_lab/data.py`: download_zip (disk check first, Range resume via `.part`, Content-Length check, SHA-256 to `artifacts/data_manifest.json`), extract_csvs (pattern discovery from namelist, clear error listing found files), csv_to_parquet (explicit types, strptime, sorted by ts,row_id, header-validated, K read from header), item_context_to_parquet, parquet_path, item_context_path, affinity_columns, connect (TimeZone UTC), load_window (guard via `guards.require_prereg()` module attribute so monkeypatch works), update_manifest.
- `scripts/00_download_data.py` (prompt, never run), `scripts/01_build_parquet.py` (smoke-tested on a synthetic zip of all 3 campaigns, 12 files).
- `tests/fixtures/make_obd_fixture.py` (params: K, rows_per_day, ctr scalar/array, affinity_boost, seed, policies, campaigns), `tests/conftest.py` (obd_fixture, con_with_fixture), `tests/test_data.py` (14 tests).

## TDD
RED: `uv run pytest tests/test_data.py` -> ImportError: cannot import name 'data' from 'replay_lab'.
GREEN: 13/14, then fixed my own test regex by making the missing-file error name paths (e.g. `bts/men/men.csv`) -> 14 passed.
Full suite: 19 passed (0.53s).

## Self-review / concerns
- No network used; HTTP tests use fakes, low-disk test fails if requests are touched.
- Fixture ts are strictly increasing, so the "sort by ts then row_id" tie-break is not exercised by a tie.
- Real zip layout still unverified; extractor tolerates any prefix. Real header assumed exactly as research doc 2.1 (validated strictly; fails loudly otherwise).
- bts_all expected count is approximate in the build script (printed only, not enforced; Day-0 D1 checks).
- Tests import `tests.fixtures...` as a namespace package via pythonpath ".".
