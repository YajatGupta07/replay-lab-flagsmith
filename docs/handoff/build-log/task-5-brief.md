### Task 5: Day-0 checks, fitting, power and PREREG

**Files:**
- Create: `replay_lab/fitting.py`, `replay_lab/day0.py`, `scripts/02_day0_checks.py`, `scripts/03_fit_smart.py`, `scripts/04_power_and_prereg.py`, `PREREG.md` (template), `tests/test_fitting.py`, `tests/test_day0.py`

**Interfaces:**
- Consumes: `data.load_window`, `data.connect`, `stats.*`, `policies.*`.
- Produces:
  - `day0.run_day0(con) -> list[dict]`: one dict per check D1–D8 (spec §5.4), keys `id, passed, detail`. Never reads `click` in the replay window. It sets `use_affinity` and `bucket_hours` recommendations from D6 and D8.
  - `fitting.position_multipliers(con, campaign, start, end) -> dict[int, float]`.
  - `fitting.fit_smart(con, campaign: str, start: str, end: str, use_affinity: bool) -> dict`: artifact keys `pos_mult, alpha, beta, scores, m, m_ci, use_affinity, train_rows, train_clicks`. Implements spec §6.3 steps 1–4: shrinkage pseudo-count 2000 for `m`, Beta prior by weighted method of moments.
  - `fitting.fit_bts_replica(con, start: str, end: str, bucket_hours: int) -> pd.DataFrame`, written to `data/derived/bts_hourly_dist.parquet`.
  - `fitting.oos_lift(con, campaign: str, use_affinity: bool) -> dict`: fit on `[TRAIN_START, FIT_INNER_END)`, IPW-evaluate on Nov 26; keys `v_smart, v_random, lift, lift_ci`.
  - Artifacts:
    - `artifacts/day0.json`;
    - `artifacts/smart_ranker.json` (per campaign);
    - `artifacts/bts_replica_meta.json` (`bucket_hours`, row counts);
    - `artifacts/power.json` (keys of spec §7.1).

- [ ] **Step 1: Write the failing tests** on the Task 2 fixture with planted structure (item 3 has 5× CTR; affinity rows click 2×).
```python
def test_fit_smart_ranks_planted_item_first(con_planted):
    art = fit_smart(con_planted, "all", "2019-11-24", "2019-11-27", use_affinity=True)
    assert int(np.argmax(art["scores"])) == 3 and art["m"] > 1.0

def test_shrinkage_pulls_sparse_item_down(): ...   # 1/10 item scores below 100/10_000 item

def test_day0_never_reads_replay_clicks(con_with_fixture, monkeypatch):
    monkeypatch.setattr("replay_lab.guards.prereg_tagged", lambda *_: False)
    results = run_day0(con_with_fixture)            # must not raise PreregRequired
    assert {r["id"] for r in results} == {f"D{i}" for i in range(1, 9)}
```
- [ ] **Step 2: Run `uv run pytest tests/test_fitting.py tests/test_day0.py -v`.** Expected: FAIL.
- [ ] **Step 3: Implement `day0.py` and `fitting.py`.** All aggregation runs in DuckDB SQL.
- [ ] **Step 4: Run the tests.** Expected: PASS.
- [ ] **Step 5: Write the three scripts.**
  - `04_power_and_prereg.py` fills the `PREREG.md` template sections 1–10 (spec §7.2), including the SHA-256 of `smart_ranker.json`, the MDE (raw), `oos_lift`, `prob_decisive`, bootstrap B=2000 and seed.
  - The inflated MDE is added after the Task 9 A/A study as a logged deviation-free addendum (a diagnostic, not a decision input).
- [ ] **Step 6: Commit** (`feat: day-0 checks, smart ranker and BTS replica fitting, power and prereg template`).

