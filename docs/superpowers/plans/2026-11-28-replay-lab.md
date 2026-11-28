# Replay Lab Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build Replay Lab, a Flagsmith Experimentation A/B test (random vs smart ranker) whose users are recorded real shoppers replayed from the Open Bandit Dataset. It includes a validation against the live BTS algorithm, an A/A check, a pre-registered decision, a shipped winner, an explorer app and the submission docs.

**Architecture:**
- A Python package `replay_lab` does everything:
  - loads OBD into Parquet with DuckDB;
  - fits deterministic policies on the train window;
  - streams replay-window rows through a replay engine that asks Flagsmith (local evaluation) for each identity's variant and sends exposures and conversions only for accepted rows;
  - mirrors every accepted event locally.
- Numbered scripts drive each stage. A thin REST client handles Flagsmith management calls. A Streamlit app reads only the committed result artifacts plus, optionally, the local data.

**Tech Stack:**
- Python 3.11 (uv);
- flagsmith ≥ 6.6.0, < 7;
- duckdb ≥ 1.1, pyarrow, pandas, numpy, scipy, requests, python-dotenv, streamlit, altair, vl-convert-python (PNG export), tqdm, pytest;
- Flagsmith CLI v2 (brew).

**Spec:**
- `docs/superpowers/specs/2026-11-28-replay-lab-build-spec.md` (the how, section numbers cited as "spec §N");
- `docs/superpowers/specs/2026-11-28-replay-lab-design.md` (the what and why, cited as "design §N").

Executors read both. Research notes behind every number: `research_notes/Replay Lab build research/`.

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

## Review Focus

1. **The SDK silently disables events mid-run** (a 401/403 from the events endpoint). The replay must stop with the checkpoint saved, not keep "succeeding" while Flagsmith receives nothing. *Pinned in Task 8 (`test_replay_aborts_when_sink_disabled`).*
2. **A crash and restart in the middle of a replay.** Resuming must not resend exposures or conversions for rows already processed, and a finished run must refuse to run again. *Pinned in Task 8 (`test_resume_skips_processed_rows`, `test_completed_run_refuses`).*
3. **Item-id or position indexing mismatch** (0- vs 1-based). The acceptance rate drifts from 1/K, and the engine must abort instead of producing a biased experiment. *Pinned in Task 8 (`test_acceptance_drift_aborts`).*
4. **Flagsmith results not ready** (`{"results": null}`, `inference: null`, 429 on refresh). Scripts must wait and retry, not crash or treat null as zero. *Pinned in Task 9 (`test_refresh_waits_on_429`, `test_extract_arms_null_results`).*
5. **The explorer app opened from a clean clone without `data/`.** The Results and Validation pages must work from committed artifacts; the Shopper page must show a clear "data not downloaded" message. *Pinned in Task 11 (`test_load_results_without_data`, `test_shopper_data_missing_message`).*

---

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

### Task 3: Statistics library

**Files:**
- Create: `replay_lab/stats.py`, `tests/test_stats.py`

**Interfaces:**
- Produces:
  - `@dataclass(frozen=True) ArmStats(n: int, sum: float, sum_squares: float)` with the property `mean`.
  - `flagsmith_inference(control: ArmStats, treatment: ArmStats) -> dict[str, float]`: keys `lift, ci_low, ci_high, chance_to_win`. Formula per spec §10.3, using `s² = (sum_squares − sum²/n)/(n−1)` and `Var = s_t²/(n_t m_c²) + m_t² s_c²/(n_c m_c⁴)`.
  - `srm_pvalue(n_c: int, n_t: int, expected_share: float = 0.5) -> float` (chi-squared, df=1).
  - `block_ids(ts: pd.Series, block_minutes: int = 10) -> np.ndarray`.
  - `block_bootstrap_lift(df: pd.DataFrame, block_minutes: int, B: int, seed: int, control: str = "control", treatment: str) -> tuple[float, float]`: `df` has `ts_logged`, `variant`, `click`; returns the 2.5/97.5 percentiles of relative lift with whole blocks resampled.
  - `ipw_value(clicks: np.ndarray, target_probs: np.ndarray, logging_prob: float | np.ndarray) -> float`, computing mean(click·π/μ).
  - `block_bootstrap_mean(values: np.ndarray, ts: pd.Series, block_minutes: int, B: int, seed: int) -> tuple[float, float]`.
  - `required_n_per_arm(p_c: float, r: float, alpha: float = 0.05, power: float = 0.8) -> float`, computing `(z_{1−α}+z_{1−β})²·r(1+r)/(p_c(r−1)²)`.
  - `power_at(n_per_arm: float, p_c: float, r: float, alpha: float = 0.05) -> float`.
  - `mde(n_per_arm: float, p_c: float, alpha: float = 0.05, power: float = 0.8) -> float`: the relative lift r−1, by bisection on `power_at`.
  - `beta_binomial_prob(control: ArmStats, treatment: ArmStats, draws: int = 100_000, seed: int = 0) -> float`.

- [ ] **Step 1: Write the failing tests** with hand-computed values.
```python
def test_flagsmith_inference_matches_hand_calc():
    c, t = ArmStats(512, 61, 61), ArmStats(498, 80, 80)      # occurrence: sum_squares == sum
    out = flagsmith_inference(c, t)
    assert out["lift"] == pytest.approx((80/498 - 61/512) / (61/512), rel=1e-9)
    se = (out["ci_high"] - out["lift"]) / 1.96
    assert out["chance_to_win"] == pytest.approx(norm.cdf(out["lift"] / se), rel=1e-9)

def test_srm_balanced_and_skewed():
    assert srm_pvalue(10_000, 10_050) > 0.5
    assert srm_pvalue(10_000, 11_000) < 1e-3

def test_ipw_uniform_equals_mean():
    clicks = np.array([0, 1, 0, 0, 1]); assert ipw_value(clicks, np.full(5, 1/80), 1/80) == pytest.approx(0.4)

def test_power_round_trip():
    n = required_n_per_arm(0.0043, 1.5)
    assert power_at(n, 0.0043, 1.5) == pytest.approx(0.8, abs=0.01)
    assert mde(n, 0.0043) == pytest.approx(0.5, abs=0.01)

def test_block_bootstrap_wider_than_row_level_on_clustered_data(): ...  # synthetic: clicks clustered within 10-min blocks → CI width ≥ row-level CI width
```
- [ ] **Step 2: Run `uv run pytest tests/test_stats.py -v`.** Expected: FAIL.
- [ ] **Step 3: Implement `stats.py`** with `scipy.stats.norm` and `chi2`. The bootstrap uses `np.random.default_rng(seed)` over unique block ids.
- [ ] **Step 4: Run the tests.** Expected: PASS.
- [ ] **Step 5: Commit** (`feat: stats library reproducing Flagsmith inference plus cross-checks`).

### Task 4: Policies (Random, SmartRanker, BTSReplica)

**Files:**
- Create: `replay_lab/policies.py`, `tests/test_policies.py`

**Interfaces:**
- Consumes: `config.CAMPAIGNS`.
- Produces:
  - `@dataclass(frozen=True) RowContext(campaign: str, row_key: str, ts: pd.Timestamp, position: int, affinity: np.ndarray | None)`.
  - `stable_seed(*parts: str) -> int`: the first 8 bytes of `blake2b("|".join(parts))` as an unsigned int.
  - `class Policy(Protocol)` with `name: str` and `slate(row: RowContext) -> tuple[int, int, int]`.
  - `RandomPolicy(n_items: int, salt: str)`, named `"random"`. Returns 3 distinct uniform items, seeded by `stable_seed(row.row_key, salt)`.
  - `SmartRanker(scores: np.ndarray, m: float, use_affinity: bool)` with `name="smart"` and `from_artifact(d: dict) -> SmartRanker`. `final_i = score_i·(m if affinity[i] > 0 else 1)`; returns the top-3 by `final_i`, ties broken by lower item id.
  - `BTSReplica(freq: dict[tuple[pd.Timestamp, int], np.ndarray], bucket_hours: int)` with `name="bts_replica"`, `from_frame(df: pd.DataFrame, n_items: int, bucket_hours: int) -> BTSReplica` (`df` columns `bucket, position, item_id, freq`), `prob(row: RowContext, item: int) -> float`, and `slate(row)`. The row's own position is sampled from `freq[(bucket(row.ts), row.position)]` with seed `stable_seed(row.row_key, "bts")`; the other slots are distinct fillers.

- [ ] **Step 1: Write the failing tests.**
```python
def test_random_policy_deterministic_and_distinct():
    p = RandomPolicy(80, "M"); r = RowContext("all", "main-all-7", ts0, 2, None)
    assert p.slate(r) == p.slate(r) and len(set(p.slate(r))) == 3

def test_random_policy_uniform_marginal():
    p = RandomPolicy(34, "M")
    picks = [p.slate(RowContext("men", f"k{i}", ts0, 1, None))[0] for i in range(200_000)]
    assert chisquare(np.bincount(picks, minlength=34)).pvalue > 1e-3

def test_smart_ranker_affinity_boost_changes_order():
    s = SmartRanker(np.array([0.010, 0.009, 0.001, 0.0005]), m=3.0, use_affinity=True)
    aff = np.array([0, 0, 1, 0])
    assert s.slate(RowContext("x", "k", ts0, 1, aff)) == (2, 0, 1)
    assert SmartRanker(s.scores, 3.0, False).slate(RowContext("x", "k", ts0, 1, aff)) == (0, 1, 2)

def test_bts_replica_sampling_frequencies():
    # freq for (bucket, pos=1) = [0.7, 0.2, 0.1]; 50k rows → empirical within ±0.01
```
- [ ] **Step 2: Run `uv run pytest tests/test_policies.py -v`.** Expected: FAIL.
- [ ] **Step 3: Implement `policies.py`.** Sampling uses `rng.choice(K, p=freq)`; fillers come from `rng.choice` over the remaining items.
- [ ] **Step 4: Run the tests.** Expected: PASS.
- [ ] **Step 5: Commit** (`feat: random, smart ranker and BTS replica policies`).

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

### Task 6: Flagsmith REST client

**Files:**
- Create: `replay_lab/flagsmith_api.py`, `tests/test_flagsmith_api.py`

**Interfaces:**
- Produces `class FlagsmithAPI(api_key: str, base_url: str = "https://api.flagsmith.com/api/v1/", session: requests.Session | None = None)`. Every call sends `Authorization: Api-Key …` and retries 429/5xx up to 5 times with exponential backoff (1 s base; on 429 it honours `Retry-After`). Methods:
  - `list_warehouses(env_key: str) -> list[dict]`
  - `create_flagsmith_warehouse(env_key: str) -> dict` (POST `{"warehouse_type": "flagsmith"}`)
  - `test_warehouse(env_key: str, connection_id: int) -> None`
  - `create_metric(env_key: str, name: str, event: str, description: str = "") -> dict` (always `aggregation="occurrence"`, `direction="up"`, `definition={"version":1,"event":event}`)
  - `create_experiment(env_key: str, feature_id: int, name: str, hypothesis: str, metric_id: int, option_id: int, allocation: float = 50.0) -> dict` (body exactly as spec §8.5)
  - `start_experiment(env_key: str, experiment_id: int) -> dict`
  - `get_experiment(env_key: str, experiment_id: int) -> dict`
  - `refresh_results(env_key: str, experiment_id: int) -> int` (returns the HTTP status; 202 or 429, **not** retried internally)
  - `get_results(env_key: str, experiment_id: int) -> dict | None` (returns `None` when `{"results": null}`)
  - `complete_experiment(env_key: str, experiment_id: int, decision: Literal["variant", "control", "disable"], option_id: int | None = None) -> dict`
  - `get_feature(project_id: int, name: str) -> dict` (includes `multivariate_options` with `id` and `key`)

- [ ] **Step 1: Write the failing tests** with `requests_mock`-style fakes (a custom `Session` stub; no new dependency).
```python
def test_create_metric_payload(fake_session):
    api.create_metric("envkey", "Recommendation click", "rec_click")
    body = fake_session.last_json
    assert body["aggregation"] == "occurrence" and body["definition"] == {"version": 1, "event": "rec_click"}

def test_create_experiment_payload(fake_session):
    api.create_experiment("envkey", 11, "n", "h", 22, 33)
    r = fake_session.last_json["experiment_rollout"]
    assert r["rollout_percentage"] == 100 and r["feature_state_value"] == {"type": "string", "value": "control"}
    assert r["multivariate_feature_state_values"] == [{"multivariate_feature_option": 33, "percentage_allocation": 50.0}]

def test_get_results_null_returns_none(fake_session):  # response {"results": null}
    assert api.get_results("envkey", 5) is None

def test_complete_variant_requires_option():
    with pytest.raises(ValueError): api.complete_experiment("envkey", 5, "variant")

def test_retries_on_503_then_succeeds(fake_session): ...
```
- [ ] **Step 2: Run `uv run pytest tests/test_flagsmith_api.py -v`.** Expected: FAIL.
- [ ] **Step 3: Implement `flagsmith_api.py`.**
- [ ] **Step 4: Run the tests.** Expected: PASS.
- [ ] **Step 5: Commit** (`feat: thin Flagsmith management REST client`).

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

### Task 10: Complete, ship and eval proof

**Files:**
- Create: `scripts/40_complete_and_ship.py`, `scripts/41_eval_proof.py`, `tests/test_ship.py`

**Interfaces:**
- Consumes: `FlagsmithAPI.complete_experiment`, `results/decision.json`, `flagsmith_ids.json`, the local identifier list `data/derived/identifiers_main.csv` (gitignored; written by Task 8's `identifiers_path`; columns `identifier, identity_sha, variant`).
- Produces:
  - `results/flagsmith_results_{run}_final.json`;
  - `results/eval_proof.txt`: 25 identifiers per arm × `flagsmith eval rec_strategy --identity <id> --json` value, ending with a summary line `N/N returned <value>`.
  - `ship_payload(decision: dict, option_id: int) -> tuple[str, int | None]`: `("variant", option_id)` if `decision["ship"]`, else `("control", None)`.

- [ ] **Step 1: Write the failing test.**
```python
def test_ship_payload():
    assert ship_payload({"ship": True}, 33) == ("variant", 33)
    assert ship_payload({"ship": False}, 33) == ("control", None)
```
- [ ] **Step 2: Run `uv run pytest tests/test_ship.py -v`.** Expected: FAIL. Implement `ship_payload` in `scripts/40_complete_and_ship.py` (importable). Run again. Expected: PASS.
- [ ] **Step 3: Complete the run scripts.**
  - `40_complete_and_ship.py`: completes `main` with `ship_payload`, then `validation` and `aa` with `"control"`, then waits and re-pulls the final results (`is_final`).
  - `41_eval_proof.py`: runs the CLI via `subprocess` with `-e $FS_EXPERIMENT_CLIENT_KEY`; it is transient, never uses `--persist`, and exits non-zero unless all 50 match.
- [ ] **Step 4: Commit** (`feat: complete with rollout decision and eval proof`).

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

### Task 12: Submission documents

**Files:**
- Create/Modify: `README.md`, `LIMITATIONS.md`, `CITATION.md`, `docs/replay_diagram.png` (or `.svg`), `Makefile` (target `all-dry`)

**Interfaces:**
- Consumes: every `results/*` and `artifacts/*` output; `PREREG.md`.
- Produces: a README with the spec §13 sections in that order. The honesty box text is verbatim: "Users are recorded impressions replayed from the Open Bandit Dataset (Nov 2019); not live traffic." `make all-dry` runs the dry-run pipeline on the GitHub 10k sample.

- [ ] **Step 1: Write `Makefile` `all-dry`:** download the GitHub `obd/` sample CSVs (small; ask before downloading), build Parquet, Day-0, fit, then a dry-run replay of all runs. Run `make all-dry`. Expected: completes, writes dry-run mirrors.
- [ ] **Step 2: Write `LIMITATIONS.md`** (design §11, using the wording in `research_notes/.../replay_methodology.md` §7) **and `CITATION.md`** (Saito et al. 2021, OBD, CC BY 4.0; Li et al. 2011).
- [ ] **Step 3: Write the README.** Results sections are filled from `decision.json` and `validation.json` after the real runs.
- [ ] **Step 4: Verify that no secrets are in history.** Run `git log -p | grep -E "ser\.[A-Za-z0-9]|Api-Key [A-Za-z0-9]"`. Expected: no output.
- [ ] **Step 5: Commit** (`docs: README, limitations, citation, dry-run pipeline`).

### Task 13: Live run (operational, in order; stop at any failure and use spec §17)

**Files:**
- Modify: `PREREG.md` (fill and tag), `artifacts/*`, `results/*`, README results section

**Interfaces:**
- Consumes: every script from Tasks 2–10.

- [ ] **Step 1: Manual steps M1–M3 (spec §1).** Fill `.env` from `.env.example`.
- [ ] **Step 2: Data.** Ask Yajat to approve the download (413 MB zip, ~12 GB extracted), then run `scripts/00_download_data.py` and `scripts/01_build_parquet.py`. Expected: manifest row counts within 3% of spec §5.2.
- [ ] **Step 3: Run `scripts/02_day0_checks.py`.** Expected: D1–D8 printed; act on any FAIL per spec §5.4 before continuing.
- [ ] **Step 4: Run `scripts/03_fit_smart.py`, then `scripts/04_power_and_prereg.py`.** Review `PREREG.md` with Yajat, then commit and run `git tag prereg && git push --tags` (if a remote exists).
- [ ] **Step 5: Run `scripts/10_flagsmith_setup.py`.** Paste the keys into `.env` and wait ≥ 5 minutes. Expected: `flagsmith_ids.json` has all ids, and every option key is non-empty.
- [ ] **Step 6: Sandbox.**
  - Run `11_start_experiment.py sandbox`, then `20_replay.py --experiment sandbox`, wait 2 minutes, then `30_refresh_results.py sandbox`.
  - Expected: `reconcile` passes and inference is present.
  - Also resolve the spec §9.3 [VERIFY]: the exposure metadata carries `experiment_id`.
- [ ] **Step 7: A/A.** Run `11_start_experiment.py aa`, `20_replay.py --experiment aa`, `30_refresh_results.py aa`, then `31_analyse.py aa` and `31_analyse.py aa-study`. Expected: the A/A interval spans 0, and about 5% of re-randomisations "win".
- [ ] **Step 8: Validation.** Same sequence for `validation`, then `31_analyse.py validation`. Expected: `validation.json` with V1–V3 reported, whatever the outcome.
- [ ] **Step 9: Main.** Same sequence for `main`, then `31_analyse.py main`. Expected: `decision.json` with `formula_matches_flagsmith: true` and reconciliation passing.
- [ ] **Step 10: Run `40_complete_and_ship.py`, then `41_eval_proof.py`.** Expected: `N/N returned <shipped value>` for N=50.
- [ ] **Step 11: Fill the README results.** Run the app over the real results, then commit (`results: replay lab live run`).
- [ ] **Step 12: Video (Yajat records; spec §14 shot list).** Add the link to the README and commit.
