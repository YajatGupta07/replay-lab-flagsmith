### Task 8: Replay engine

**Files:**
- Create: `replay_lab/replay.py`, `scripts/20_replay.py`, `tests/test_replay.py`

**Interfaces:**
- Consumes: `policies.*`, `data.load_window`, `config`, the Flagsmith SDK (`from flagsmith import Flagsmith, EventProcessorConfig`).
- Produces:
  - `@dataclass(frozen=True) ReplayRow(campaign: str, row_id: int, ts: pd.Timestamp, item_id: int, position: int, click: int, affinity: np.ndarray | None)`.
  - `iter_rows(con, campaigns: list[str], start: str, end: str, with_affinity: bool, allow_replay_clicks: bool) -> Iterator[ReplayRow]`: a merge of the campaigns ordered by `(ts, campaign, row_id)`, streamed in DuckDB batches of 100k.
  - `@dataclass RunSpec(name: str, feature: str, variant_key: str, identifier_prefix: str, campaigns: list[str], start: str, end: str)`.
  - `RUN_SPECS: dict[str, RunSpec]` exactly per spec §9.1. The prefixes are `aa-all-`, `val-all-` and `main-{campaign}-`; `sandbox` replays 500 synthetic rows.
  - `class Assigner(Protocol)` with `variant(identifier: str) -> str`.
    - `FlagsmithAssigner(fs, feature)`: local `get_identity_flags(identifier).get_flag(feature)`. It raises `RuntimeError("experiment not live")` if `flag.experiment` is missing or not `in_experiment`, and returns `flag.variant`.
    - `HashAssigner(salt: str, variant_key: str)`: `variant_key` if `stable_seed(identifier, salt) % 2` else `"control"`.
  - `class EventSink(Protocol)` with `exposure(identifier: str, variant: str)`, `conversion(identifier: str)`, `flush()`, `close()` and `healthy() -> bool`.
    - `FlagsmithSink(fs, feature, event)`: wraps `track_exposure_event(feature, identifier=..., value=variant)` and `track_event(event, identifier=...)`. It installs a `logging.Handler` on the `flagsmith` logger; any record containing "dropped" or a 401/403 disable message sets `healthy()` to False.
    - `NullSink()`, plus `RecordingSink()` for tests, which keeps an ordered call list.
  - `MirrorWriter(path: Path)`: CSV columns `identity_sha, campaign, ts_logged, position, item_id, variant, click, sent_at`, with `identity_sha = sha256(identifier).hexdigest()[:16]`.
  - `Checkpoint(path: Path)`: `load() -> dict | None`, `save(last_ts, last_row_key, counters, completed: bool)`.
  - `@dataclass ReplayStats(scanned, rejected_prefilter, evaluated, rejected_assigned, accepted, accepted_by_variant: dict, clicks_by_variant: dict)`.
  - `replay(rows: Iterable[ReplayRow], spec: RunSpec, control: Policy, treatment: Policy, assigner: Assigner, sink: EventSink, mirror: MirrorWriter, checkpoint: Checkpoint, identifiers_path: Path | None = None, flush_every: int = 1000, drift_check_after: int = 100_000, prefilter: bool = True) -> ReplayStats` — `identifiers_path` (gitignored, under `data/derived/`) appends `identifier, identity_sha, variant` per accepted row for the eval proof; `prefilter=False` exists only so tests can prove equivalence. The algorithm is spec §9.3:
    1. Prefilter on `(item_c, item_t)`.
    2. Assign.
    3. Exposure before conversion.
    4. Mirror.
    5. Flush every `flush_every` accepted rows.
    6. After each flush, check `sink.healthy()` and raise `ReplayAborted` if it is false (checkpoint saved).
    7. After `drift_check_after` scanned rows, raise `ReplayAborted` if `|accepted/scanned − 1/K̄| > 5σ`, where K̄ is the harmonic-weighted K over the campaigns seen.
    8. At the end, `sink.close()` and save the checkpoint with `completed=True`.
  - `class ReplayAborted(RuntimeError)`.
  - `make_fs_client(server_key: str) -> Flagsmith` with the Global Constraints config.

- [ ] **Step 1: Write the failing tests** on synthetic uniform logs (K=10, 50k rows).
```python
def test_exposure_before_conversion_and_only_on_accept():
    sink = RecordingSink(); stats = replay(rows, spec, RandomPolicy(10,"A"), RandomPolicy(10,"B"), HashAssigner("s","smart"), sink, mirror, ckpt)
    for i, (kind, ident) in enumerate(sink.calls):
        if kind == "conversion": assert sink.calls[i-1] == ("exposure", ident)
    assert stats.accepted == sum(1 for k, _ in sink.calls if k == "exposure")

def test_prefilter_equivalent_to_no_prefilter():  # replay(..., prefilter=True) and replay(..., prefilter=False) give identical mirror rows

def test_acceptance_rate_close_to_one_over_k(): assert abs(stats.accepted / stats.scanned - 0.1) < 0.01

def test_replay_aborts_when_sink_disabled():       # sink.healthy() flips False after 300 accepts
    with pytest.raises(ReplayAborted): replay(...)
    assert Checkpoint(p).load()["completed"] is False

def test_resume_skips_processed_rows():            # abort mid-run, rerun → no identifier exposed twice across both runs

def test_completed_run_refuses():
    replay(...);  with pytest.raises(ReplayAborted, match="already completed"): replay(...)

def test_acceptance_drift_aborts():                # policies return item_id+1 (off-by-one) → ReplayAborted after drift check

def test_flagsmith_assigner_raises_when_not_live(fake_fs_not_live):
    with pytest.raises(RuntimeError, match="not live"): FlagsmithAssigner(fake_fs_not_live, "rec_strategy").variant("x")
```
- [ ] **Step 2: Run `uv run pytest tests/test_replay.py -v`.** Expected: FAIL.
- [ ] **Step 3: Implement `replay.py`.** Resume skips rows with `(ts, row_key) ≤` the checkpoint.
- [ ] **Step 4: Run the tests.** Expected: PASS.
- [ ] **Step 5: Write `scripts/20_replay.py --experiment {sandbox,aa,validation,main} [--dry-run]`.**
  - It loads the policies for the run (§9.1): smart from `artifacts/smart_ranker.json`, replica from `data/derived/bts_hourly_dist.parquet`.
  - It builds the assigner and sink (`HashAssigner` + `NullSink` on `--dry-run`).
  - It shows tqdm progress and writes the mirror to `results/mirror_{run}.csv`, the identifier list to `data/derived/identifiers_{run}.csv` (via `identifiers_path`) and the checkpoint to `results/checkpoint_{run}.json`.
  - For `main` (non-dry-run) it calls `require_prereg()` and asserts that the prereg tag's commit time is earlier than the experiment's `started_at`.
- [ ] **Step 6: Run `uv run python scripts/20_replay.py --experiment aa --dry-run` on the fixture data.** Expected: finishes, with accepted/scanned ≈ 1/80.
- [ ] **Step 7: Commit** (`feat: replay engine with prefilter, ordered events, mirror, checkpoint and abort guards`).

