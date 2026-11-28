### Task 2b: Amendment-1 technical fixes to Tasks 1–2 (F1, F2, F5)

Source: docs/superpowers/specs/2026-11-28-replay-lab-amendment-1.md section F items 1, 2, 5 (binding).

**Files:** Modify `replay_lab/data.py`, `replay_lab/config.py`, the scripts that call `load_settings`, and the matching tests (`tests/test_data.py`, `tests/test_config.py`, plus any test touching bucket keys).

1. **F1, timestamp parsing.** `csv_to_parquet` must parse `timestamp` with `CAST(timestamp AS TIMESTAMPTZ)` (or `try_cast` plus an explicit null-count abort) on a UTC-pinned connection, replacing the strict `strptime('%f')`. It must accept `2019-11-24 00:00:00.123456+00:00` **and** `2019-11-24 00:00:01+00:00`. Test: a fixture CSV with one row without fractional seconds converts, with the correct UTC value. A truly malformed timestamp must still abort with a clear error.
2. **F2, config.**
   - `Settings.__repr__` and `__str__` mask every secret field: show `****` plus the last 4 characters; empty fields show `''`. Test: `repr(settings)` doesn't contain the full key.
   - `load_settings(env_file: Path | None = None, required: Iterable[str] | None = None) -> Settings`. When `required` is None, the existing behaviour is kept (all keys except OBD_DIR required). When given, only those keys are enforced and the others may be empty strings. Test both.
   - `FLAGSMITH_ORG` is required by the setup script only.
3. **F5, UTC everywhere.** Every DuckDB connection must come from `data.connect()`, which pins `SET TimeZone='UTC'`. Grep for any other `duckdb.connect(` in `replay_lab/` and `scripts/` and route it through `data.connect()`. Add a test that runs a bucket or `date_trunc('hour', ts)` computation with the process environment `TZ=Asia/Kolkata` (monkeypatch env plus `time.tzset()`, restored afterwards) and asserts hour-aligned UTC bucket keys.

**Interfaces:** `load_settings` gains `required`. Nothing else changes signature.
