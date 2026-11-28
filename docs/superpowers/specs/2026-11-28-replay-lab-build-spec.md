# Replay Lab: build specification

**Version:** v1, 2026-11-28
**Implements:** `2026-11-28-replay-lab-design.md` (read it first; this document says *how*, the design says *what and why*)
**Research behind every number here:** `research_notes/Replay Lab build research/flagsmith_sdk_api_cli.md`, `open_bandit_dataset.md`, `replay_methodology.md`

Conventions:
- **MUST** means required for the submission.
- **SHOULD** means strongly recommended.
- **[VERIFY]** marks something research could not confirm. Check it at that step, and the step says what to do if it's wrong.

---

## 0. Ground rules for the build

1. **Yajat must be able to explain every line.** Each module stays small, has a docstring stating its purpose and the formula it implements, and has a test. No code is copied in without explanation.
2. **Secrets never enter git:** API keys, environment keys and the org API key. They live in `.env` (gitignored) and are read through `replay_lab/config.py`.
3. **Pre-registration integrity.**
   - Before tag `prereg`, nothing may read the `click` column for rows in the replay window (Nov 27–30). The data checks in §5.4 query only counts and propensities there.
   - The prereg checker in `replay_lab/guards.py` makes this mechanical: any function that loads replay-window clicks raises an error unless `git tag --list prereg` is non-empty.
4. **Flagsmith is the source of truth for experiment results.** Local numbers are labelled "cross-check" everywhere.
5. **Each experiment is replayed exactly once.** Identities must never be re-sent with a different variant, because Flagsmith quarantines identities seen with more than one variant. A checkpoint file prevents accidental double runs (§9.6).
6. **Downloads need Yajat's explicit OK at the time** (dataset zip, about 413 MB; extracted data is several GB).

## 1. Accounts and manual steps (Yajat does these; Claude cannot)

| # | Step | Where | Output to record in `.env` |
|---|---|---|---|
| M1 | Sign up for Flagsmith Cloud ("Continue with Google" if it asks for a work email) | flagsmith.com | none |
| M2 | Create an **Organisation API key** | Organisation Settings › API Keys | `FLAGSMITH_API_KEY` |
| M3 | Note the organisation id or name | Organisation Settings | `FLAGSMITH_ORG` |
| M4 | Approve the dataset download when asked | chat | none |
| M5 | Enable the managed warehouse in each environment, *if* the API call in §8.3 fails | Environment Settings › Warehouse › Flagsmith › Enable | none |
| M6 | Record the demo video | own machine | none |

## 2. Local environment

### 2.1 Project location and git
- Folder: `~/Desktop/replay-lab` (new git repo). The design and spec docs move into `docs/` inside it.
- Default branch `main`. Commit at the end of each stage. Run `/init` once the skeleton exists so future sessions get a project `CLAUDE.md` (no personal info; the repo is public).

### 2.2 Toolchain
- **Python 3.11.** Not 3.12+: it avoids edge cases in the dependency stack. `obp` isn't used, but 3.11 is the conservative choice. Managed with `uv` (`uv venv --python 3.11`).
- **Flagsmith CLI v2:** `brew install Flagsmith/tap/flagsmith`. Verify with `flagsmith --version` (expect 2.x).
- **Dependencies** (`pyproject.toml`, exact pins resolved by `uv lock`):

| Package | Why |
|---|---|
| `flagsmith>=6.6.0,<7` | SDK. Local-eval exposures need ≥ 6.5.0; flush-on-close and retries need ≥ 6.6.0. |
| `duckdb>=1.1` | Aggregations over multi-GB CSVs without loading them into RAM |
| `pyarrow` | Parquet I/O |
| `pandas`, `numpy`, `scipy` | Analysis, stats (`scipy.stats.norm`, `chi2`) |
| `requests` | Flagsmith REST calls |
| `python-dotenv` | `.env` loading |
| `streamlit`, `altair` | Explorer app and charts |
| `pytest` | Tests |
| `tqdm` | Progress bars for long runs |

### 2.3 `.env` keys (template committed as `.env.example`)
```
FLAGSMITH_API_KEY=            # org API key (management API + CLI)
FLAGSMITH_ORG=
FS_PROJECT_ID=
FS_EXPERIMENT_CLIENT_KEY=     # environment "experiment" client key (used in REST paths)
FS_EXPERIMENT_SERVER_KEY=     # ser.… for local evaluation
FS_VALIDATION_CLIENT_KEY=
FS_VALIDATION_SERVER_KEY=
FS_SANDBOX_CLIENT_KEY=        # plumbing tests only
FS_SANDBOX_SERVER_KEY=
OBD_DIR=./data/obd
```

## 3. Repository layout

```
replay-lab/
  README.md                 PREREG.md            LIMITATIONS.md
  LICENSE (MIT, code)       CITATION.md (dataset + papers)
  .env.example  .gitignore  pyproject.toml  uv.lock
  docs/                     design + this spec, diagrams
  replay_lab/
    __init__.py
    config.py               # env loading, paths, constants (campaign K, windows)
    guards.py               # prereg guard
    data.py                 # download, extract, validate, to_parquet, windows
    policies.py             # RandomPolicy, SmartRanker, BTSReplica (+ fit functions)
    stats.py                # Flagsmith-formula lift/SE/chance, SRM, block bootstrap, IPW, power
    flagsmith_api.py        # thin REST client (metrics, experiments, results, warehouse)
    replay.py               # replay engine (streaming, prefilter, events, mirror, checkpoint)
    analysis.py             # pull results, reconcile, decision, validation report
  scripts/
    00_download_data.py     01_build_parquet.py   02_day0_checks.py
    03_fit_smart.py         04_power_and_prereg.py
    10_flagsmith_setup.py   11_start_experiment.py
    20_replay.py            30_refresh_results.py  31_analyse.py
    40_complete_and_ship.py 41_eval_proof.py
  app/
    Home.py  pages/1_Shopper.py  pages/2_Replay.py  pages/3_Results.py  pages/4_Validation.py
  artifacts/                # committed: smart_ranker.json, bts_replica_meta.json, flagsmith_ids.json (ids only, no keys), power.json
  results/                  # committed: mirrors (anonymised), results_*.json, decision.json, validation.json, charts
  data/                     # gitignored
  tests/
```

## 4. Constants (`replay_lab/config.py`)

```python
CAMPAIGNS = {"all": 80, "men": 34, "women": 46}        # K = number of items
POSITIONS = (1, 2, 3)
TRAIN_START, TRAIN_END   = "2019-11-24", "2019-11-27"   # [start, end) UTC
REPLAY_START, REPLAY_END = "2019-11-27", "2019-12-01"
VAL_START, VAL_END       = "2019-11-24", "2019-12-01"   # ALL campaign only
FIT_INNER_END            = "2019-11-26"                 # inner split for the power estimate (fit 24–25, evaluate 26)
BLOCK_MINUTES = 10
FEATURE_MAIN, FEATURE_VAL, FEATURE_AA = "rec_strategy", "validation_policy", "aa_check"
METRIC_EVENT = "rec_click"
VARIANT_SMART, VARIANT_BTS, VARIANT_AA_B = "smart", "bts_replica", "random_b"
CONTROL = "control"
```

## 5. Stage 0: data

### 5.1 Download (`scripts/00_download_data.py`)
- **Source:** `https://research.zozo.com/data_release/open_bandit_dataset.zip`. It is 412,931,917 bytes, last modified 2020-08-20.
- **Fallback source:** HF mirror `huggingface.co/datasets/zozonext/open-bandit` (per-file CSVs).
- Stream to `data/raw/open_bandit_dataset.zip` with resume support (HTTP Range). Verify `Content-Length` and record the SHA-256 in `artifacts/data_manifest.json`.
- **[VERIFY]** the internal paths with `zipfile.ZipFile.namelist()`. Expected `open_bandit_dataset/{random,bts}/{all,men,women}/{campaign}.csv` and `item_context.csv`, the same layout as the GitHub `obd/` sample. Adapt the extractor to what is really there.
- **Disk:** extracted data is about 11.75 GB in total (bts/all alone is about 6.3 GB). Check free space first (`shutil.disk_usage`) and abort with a message if below 20 GB.

### 5.2 Extraction and Parquet (`scripts/01_build_parquet.py`)
- Extract only the CSVs. Then, with DuckDB, read each CSV with explicit columns and write `data/parquet/{policy}_{campaign}.parquet`. Columns:

| Column | Type | Source |
|---|---|---|
| `row_id` | BIGINT | 0-based row order within the file (the unnamed index column) |
| `ts` | TIMESTAMPTZ | `timestamp` (UTC string with microseconds) |
| `item_id` | SMALLINT | |
| `position` | TINYINT | 1–3 |
| `click` | TINYINT | 0/1 |
| `propensity` | DOUBLE | `propensity_score` (the README wrongly calls it `action_prob`) |
| `uf0..uf3` | VARCHAR | `user_feature_0..3` (32-hex hashes) |
| `aff_0..aff_{K-1}` | REAL | `user-item_affinity_*` |
| `campaign` | VARCHAR | constant per file |
| `policy` | VARCHAR | `random` / `bts` |

- Also `data/parquet/item_context_{policy}_{campaign}.parquet`. Never join item-feature hashes across folders, because they differ; join on `item_id`.
- Sort by `ts`, then `row_id`. Write `row_count` per file to the manifest.
- **Expected rows** (paper):
  - random: all 1,374,327, men 452,949, women 864,585;
  - bts: all ≈ 12.17M (a third party reports 12,357,200 [VERIFY]), men 4,077,727, women 7,765,497.
- Rows that fail type parsing abort the build. Never drop them silently.

### 5.3 Windows (`replay_lab/data.py`)
`load_window(policy, campaign, start, end, columns, allow_replay_clicks=False)` returns a DuckDB relation. If `click` is requested for any row in `[REPLAY_START, REPLAY_END)` (random policy) and `allow_replay_clicks` is false, it calls `guards.require_prereg()`.

### 5.4 Day-0 checks (`scripts/02_day0_checks.py`). These write `artifacts/day0.json` and print PASS/FAIL.

| # | Check | Query / rule | If it fails |
|---|---|---|---|
| D1 | Row counts match §5.2 within 3% | count per file | Investigate the extraction before going on |
| D2 | Random propensity is constant 1/K per position, per campaign | `min/max(propensity)` grouped by campaign and position on the random files (all windows; no clicks read) | If not constant: switch to rejection sampling with acceptance `(1/K)/propensity` capped at 1 (design §4.2), and update tests |
| D3 | Time coverage is Nov 24 00:00 to Nov 30 23:59 UTC for every file | `min/max(ts)` | Adjust the windows in `config.py` before prereg |
| D4 | Replay-window row counts per campaign (random) | count only | Feeds the power calculation |
| D5 | Affinity sparsity | share of rows with any `aff_* > 0`, train window | Report it; the boost will matter little if under 2% |
| D6 | Affinity leakage trend | daily mean of `aff_{item_id}` (the shown item's affinity), train window, random log | If it trends upward day over day (Spearman ρ > 0.8 over 3 days **and** a >20% rise), set `USE_AFFINITY=False` |
| D7 | Train-window CTR per campaign (random) | mean click | Sanity check against the paper's CTRs (0.35/0.51/0.48%) |
| D8 | BTS per-hour item coverage, ALL | count of distinct items per (hour, position) and the minimum rows per bucket | If any bucket has under 1,000 rows, merge to 2-hour buckets |

## 6. Stage 1: policies (`replay_lab/policies.py`)

### 6.1 Interface
```python
class Policy(Protocol):
    name: str
    def slate(self, row: RowContext) -> tuple[int, int, int]: ...   # items for positions 1,2,3

@dataclass(frozen=True)
class RowContext:
    campaign: str; row_key: str; ts: datetime; position: int
    affinity: np.ndarray | None   # length K, or None
```
Acceptance is always `policy.slate(row)[row.position - 1] == logged_item_id`.

### 6.2 `RandomPolicy`
- `slate` draws 3 distinct items uniformly from `range(K)`, using `np.random.default_rng(seed=stable_hash(row_key, policy_salt))`. `stable_hash` is the first 8 bytes of `blake2b`.
- **Property tested:** acceptance rate over 1M synthetic uniform rows is within 1/K ± 3σ.
- Why distinct items: a realistic slate. Per-position marginals remain uniform 1/K.

### 6.3 `SmartRanker` (fitted by `scripts/03_fit_smart.py` → `artifacts/smart_ranker.json`)
Fit per campaign on the **train window only** (`[TRAIN_START, TRAIN_END)`), random and BTS logs pooled:
1. **Position effects.** From the random log in the train window, compute `pos_mult[p] = CTR(position=p) / CTR(all positions)`. Under uniform logging this is unbiased.
2. **Item clicks and exposure-adjusted impressions.** From both logs, for each item:
   - `clicks_i = Σ click`;
   - `eff_imp_i = Σ pos_mult[position]` over the item's rows.

   Position adjustment means an item shown mostly at a strong position isn't over-credited. BTS's item choice ignores user features, so pooling is not confounded by users.
3. **Empirical-Bayes shrinkage.** Fit Beta(α, β) to the raw rates `clicks_i / eff_imp_i` by method of moments, weighted by `eff_imp_i`. Then `score_i = (clicks_i + α) / (eff_imp_i + α + β)`.
4. **Affinity multiplier** (if `USE_AFFINITY`). From the random log in the train window:
   - `m_aff = CTR(aff_{shown} > 0) / CTR(aff_{shown} = 0)`;
   - shrink toward 1 with `m = 1 + (m_aff − 1) · n_aff / (n_aff + 2000)`, where `n_aff` is the number of rows with affinity > 0 (2000 is a pseudo-count chosen before seeing replay data);
   - record `m` with its bootstrap CI.
5. **Slate.** For a row, `final_i = score_i · (m if affinity[i] > 0 else 1)`. Return the top-3 item ids by `final_i`, with ties broken by item id.

The artifact stores, per campaign: `pos_mult`, `alpha`, `beta`, `scores` (list of K), `m`, `use_affinity`, `train_rows`, `train_clicks`.

**Out-of-sample estimate for power** (used in §7): refit on `[TRAIN_START, FIT_INNER_END)` and evaluate on Nov 26 random rows by IPW, `V̂ = mean(click · 1[slate_pos == item] · K)`, for `smart` and for `random`. Record the lift and its block-bootstrap CI.

### 6.4 `BTSReplica` (`artifacts/bts_replica_meta.json` + `data/derived/bts_hourly_dist.parquet`)
- From `bts_all` over the validation window, build `freq[hour, position, item] = count / Σ_items count`, with `hour = date_trunc('hour', ts)` (168 buckets; merge to 2-hour buckets if D8 fails).
- `slate(row)` samples, for the row's own position only, an item from `freq[hour(row.ts), row.position, :]`, with the RNG seeded by `row_key`. Other positions are filled with distinct samples. Only the row's own position matters for acceptance.
- `prob(row, item)` returns `freq[...]` and is used for IPW.

### 6.5 Tests (`tests/test_policies.py`)
- Determinism: same `row_key` gives the same slate.
- `RandomPolicy`: distinct items, uniform marginals (chi-squared p > 0.001 over 200k draws).
- `SmartRanker` on a toy fixture with known CTRs ranks correctly, and shrinkage pulls a 1-click/10-impression item below a 100/10k item.
- `BTSReplica`: on a toy frequency table, empirical sampling frequencies match within tolerance.

## 7. Stage 2: power and pre-registration

### 7.1 Power (`replay_lab/stats.py::power_report`)
Flagsmith's delta-method z-test needs accepted identities per arm of about
`n ≈ (z_{1−α} + z_{1−β})² · r(1 + r) / (p_c (r − 1)²)`, with r = p_t/p_c, one-sided α = 0.05, power 0.8 (constant ≈ 6.18).
- Compute the expected accepted rows per arm: `Σ_campaign rows_replay(c) / K_c / 2`.
- Compute the MDE (smallest r with power ≥ 0.8) at `p_c` = train-window random CTR, pooled and weighted by the replay share per campaign.
- Inflate the required n by the A/A-measured variance factor (expected 1.3–1.5×). Report both raw and inflated values.
- Write `artifacts/power.json`: `expected_n_per_arm`, `p_c`, `mde_raw`, `mde_inflated`, `oos_lift_estimate`, `oos_lift_ci`, `prob_decisive` (power at the out-of-sample lift estimate).

### 7.2 `PREREG.md` (template; filled by `scripts/04_power_and_prereg.py`, then hand-edited and committed)
Sections:
1. Question and hypotheses (design §7.1).
2. Data and windows (exact UTC bounds, campaigns, row counts).
3. Variants (exact algorithm, artifact SHA-256 of `smart_ranker.json`).
4. Primary metric.
5. Sample: every accepted replay-window row, read once at exhaustion.
6. Decision rule: both conditions from design §7.3, with the block length.
7. Power: MDE, out-of-sample estimate, `prob_decisive`.
8. Validation criteria V1–V3 (design §8.2) and the A/A expectation.
9. Diagnostics and exploratory analyses (labelled exploratory).
10. Deviations policy: any deviation is logged in `PREREG.md` §11 with the reason.

**Then:** `git commit`, `git tag prereg`, `git push --tags`. The guard unlocks replay-window clicks only after this.

## 8. Stage 3: Flagsmith setup (`scripts/10_flagsmith_setup.py`, idempotent; writes `artifacts/flagsmith_ids.json`)

All REST calls go through `replay_lab/flagsmith_api.py`:
- base `https://api.flagsmith.com/api/v1/`, header `Authorization: Api-Key $FLAGSMITH_API_KEY`;
- retry on 429 and 5xx with backoff;
- the management API is limited to 500 requests/min, and warehouse writes to 10/min.

### 8.1 Project and environments (CLI)
```sh
flagsmith project create replay-lab --organisation "$FLAGSMITH_ORG"
flagsmith environment create experiment --project replay-lab
flagsmith environment create validation --project replay-lab
flagsmith environment create sandbox    --project replay-lab
flagsmith environment key create experiment --name replay   # ser.… key → .env
flagsmith environment key create validation --name replay
flagsmith environment key create sandbox    --name replay
flagsmith init --project replay-lab --environment "$FS_EXPERIMENT_CLIENT_KEY"
```
Write the client keys printed by `environment create` to `.env`. **[VERIFY]** the exact output fields with `--json`.

### 8.2 Features with keyed variants (CLI; never `--variants`, because of bug #9154)
Features are project-wide, so create them once:
```sh
flagsmith feature create rec_strategy      --value control --enabled
flagsmith feature variant add rec_strategy      --value smart       --key smart       --weight 0
flagsmith feature create validation_policy --value control --enabled
flagsmith feature variant add validation_policy --value bts_replica --key bts_replica --weight 0
flagsmith feature create aa_check          --value control --enabled
flagsmith feature variant add aa_check          --value random_b    --key random_b    --weight 0
flagsmith feature get rec_strategy --json   # record feature id + multivariate option id
```
- **Assert** every option has a non-empty `key`. Without one, no exposures are sent.
- `--weight 0` means the experiment's rollout override carries the split. Side effect: SRM is null in Flagsmith (#9128), so we compute it locally.

### 8.3 Warehouses (one per environment; required before experiments and before events are accepted)
1. `GET environments/{client_key}/warehouse-connections/`. A managed connection may already exist via auto-connect.
2. If none exists: `POST environments/{client_key}/warehouse-connections/ {"warehouse_type": "flagsmith"}` **[VERIFY]**. If this errors, Yajat enables it in the UI (step M5).
3. `POST .../warehouse-connections/{id}/test-warehouse-connection/` moves it from created to pending.
4. Send one identified test event per environment with the SDK: `track_event("rec_click", identifier="setup-probe")`. It becomes `connected` when ClickHouse holds an event, which can take hours. **Ingestion works once the connection exists**, so the replay need not wait for `connected`.
5. **Wait at least 5 minutes after creating the connection before building any SDK client.** The ingestion server caches unknown keys for 300 s, and the SDK permanently disables events after a 401/403.

### 8.4 Metrics (per environment)
`POST environments/{client_key}/experiment-metrics/`:
```json
{"name": "Recommendation click", "description": "Recorded shopper clicked the recommended item",
 "aggregation": "occurrence", "direction": "up",
 "definition": {"version": 1, "event": "rec_click"}}
```
Always pass `aggregation`; the default is `mean`.

### 8.5 Experiments (created now, started in §8.6)
`POST environments/{client_key}/experiments/`. Main experiment:
```json
{"feature": <rec_strategy id>, "name": "Smart ranker vs random (replay)",
 "hypothesis": "<copied verbatim from PREREG.md §1>",
 "metrics": [{"metric": <metric id>, "expected_direction": "increase"}],
 "experiment_rollout": {"enabled": true, "rollout_percentage": 100,
   "feature_state_value": {"type": "string", "value": "control"},
   "multivariate_feature_state_values": [
     {"multivariate_feature_option": <smart option id>, "percentage_allocation": 50}],
   "audience": {"match": "any", "segment_ids": []}}}
```
The validation experiment (`validation_policy`, option `bts_replica`) and the A/A experiment (`aa_check`, option `random_b`) are the same with 50/50, both in `validation`.
- Rules: one active experiment per (feature, environment), so a second create returns 409. Metrics can only be set at create time.

### 8.6 Start (`scripts/11_start_experiment.py <name>`), one experiment at a time, right before its replay
1. `POST .../experiments/{id}/start/`.
2. The environment document is rebuilt asynchronously. The script builds the SDK client, calls `update_environment()` in a loop (every 15 s, up to 5 min) until the probe below passes.
3. **Probe:** among 200 probe identifiers (`probe-0..199`, which are **not** sent as events), local evaluation returns `flag.experiment.in_experiment == True` for all and a variant split within 50% ± 12%.
4. Record `started_at`.

### 8.7 Sandbox plumbing test (before any real experiment)
In `sandbox`, create `rec_strategy_sbx` with one keyed variant, a metric and an experiment. Start it, replay 500 synthetic identities with a known 20%/30% conversion pattern, refresh, and confirm:
- Flagsmith's `n` and `sum` match the local mirror exactly (±1 for duplicates);
- `inference` appears.

Uses about 500 identities of the quota.

## 9. Stage 4: replay engine (`replay_lab/replay.py`, CLI `scripts/20_replay.py --experiment main|validation|aa [--dry-run]`)

### 9.1 Inputs per run

| Run | Env | Feature | Rows | Policies (control, variant) | Identifier prefix |
|---|---|---|---|---|---|
| `aa` | validation | `aa_check` | random ALL, train window | RandomPolicy(salt="A"), RandomPolicy(salt="B") | `aa-all-` |
| `validation` | validation | `validation_policy` | random ALL, validation window | RandomPolicy(salt="V"), BTSReplica | `val-all-` |
| `main` | experiment | `rec_strategy` | random all+men+women, replay window | RandomPolicy(salt="M"), SmartRanker | `main-{campaign}-` |

The identifier is `prefix + str(row_id)`. Run order: **sandbox → aa → validation → main.**

### 9.2 SDK client
```python
from flagsmith import Flagsmith, EventProcessorConfig
fs = Flagsmith(environment_key=SERVER_KEY, enable_local_evaluation=True,
               environment_refresh_interval_seconds=60, enable_events=True,
               event_processor_config=EventProcessorConfig(max_buffer_items=2000,
                                                           flush_interval_seconds=5.0))
```
Do **not** use `max_buffer_items=1`, even though the docs suggest it for scripts. At volume it evicts events that arrive while a POST is in flight.

### 9.3 Algorithm (per row, in `ts` then `row_id` order)
```
item_c = control_policy.slate(row)[pos-1]
item_t = variant_policy.slate(row)[pos-1]
if logged_item not in (item_c, item_t):   # rejected under every variant → skip without touching Flagsmith
    stats.rejected_prefilter += 1; continue
flag = fs.get_identity_flags(identifier).get_flag(FEATURE)          # local evaluation, no network
assert flag.experiment and flag.experiment.in_experiment            # else abort: experiment not live in env doc
variant = flag.variant              # "control" or the option key
chosen = item_c if variant == CONTROL else item_t
if chosen != logged_item:
    stats.rejected_assigned += 1; continue
fs.track_exposure_event(FEATURE, identifier=identifier, value=variant)   # exposure FIRST
if click == 1:
    fs.track_event(METRIC_EVENT, identifier=identifier)                  # conversion SECOND (timestamp ≥ exposure)
mirror.write(identifier_hash, campaign, ts_logged, position, logged_item, variant, click)
```
- **Why the prefilter is valid:** a row that neither policy would accept is rejected whatever variant Flagsmith assigns. Skipping its evaluation changes no outcome and cuts Flagsmith evaluations to about 2/K of rows.
- **Why exposures happen on acceptance only:** each arm's denominator is then exactly its accepted impressions, so Flagsmith's absolute CTR is meaningful (design §4.2).
- `value=variant` matches what `get_experiment_flag` would send. One value per identity means no quarantine.
- **[VERIFY]** in the sandbox run that `track_exposure_event` under local evaluation attaches `metadata.experiment_id`. If it doesn't, use `fs.get_experiment_flag(FEATURE, identifier)`. That sends the exposure itself, but only call it for rows where the assigned item is already known to match. To find out without sending, evaluate with `get_identity_flags` first.

### 9.4 Flushing, health and abort conditions
- `fs.flush_events()` every 1,000 accepted rows, and `fs.close(timeout_seconds=30)` at the end.
- Count events queued vs flushed through a wrapper. Listen for SDK log warnings: any "dropped the N oldest" or a 401/403-disable warning **aborts** the run, with the checkpoint saved.
- Batch size: 2,000 small events are well under the 2 MiB cap. Assert this with an estimated byte size.
- Abort if accepted/(scanned) deviates from 1/K by more than 5σ after 100k scanned rows.

### 9.5 Local mirror (`results/mirror_{run}.csv`, committed)
Columns:
- `identity_sha` (SHA-256 of the identifier, first 16 hex);
- `campaign`, `ts_logged`, `position`, `item_id`, `variant`, `click`, `sent_at`.

No user features. Anonymised, but enough to re-run every statistic.

### 9.6 Checkpoint and idempotency
- `results/checkpoint_{run}.json` holds the last processed `(ts, row_id)`, counters and `started_at`.
- On restart, resume after the checkpoint. On a *completed* run, refuse unless `--i-know-this-resends` is passed (never in normal use).
- Rationale: re-sending is mostly harmless for Occurrence metrics, but it wastes quota and risks confusion.

### 9.7 Dry-run mode
`--dry-run` replaces the Flagsmith client with a local deterministic assigner (`blake2b(identifier) % 2`) and sends nothing. It is used for performance testing, the A/A re-randomisation study (§10.4) and app development.

### 9.8 Expected volumes (planning; recomputed on Day 0)

| Run | Rows scanned | Flagsmith evaluations (~2/K) | Accepted identities |
|---|---|---|---|
| aa | ~589k | ~14.7k | ~7.4k |
| validation | ~1.37M | ~34k | ~17k |
| main | ~1.54M | ~56k | ~28k |

Total about 52k identities, within the free plan's 100k [VERIFY how Flagsmith counts "users in experiments"].

## 10. Stage 5: results and analysis

### 10.1 Pulling results (`scripts/30_refresh_results.py <run>`)
1. Wait at least 2 minutes after the replay finishes.
2. `POST .../experiments/{id}/results/refresh/` returns 202, or 429 within 5 minutes of the last refresh; on 429, sleep and retry.
3. Poll `GET .../results/` every 30 s until `as_of` changes (the async task has a 3-minute timeout).
4. Save the raw JSON to `results/flagsmith_results_{run}_{as_of}.json`.

Fields used:
- `payload.metrics[0].variants[key].{n, sum, sum_squares}`;
- `payload.metrics[0].inference[variant_key].{lift, ci_low, ci_high, chance_to_win}`;
- `payload.exposures_timeseries`;
- `excluded_identities`, if present.

### 10.2 Reconciliation (`analysis.reconcile`)
The mirror's per-variant identities and clicks must match Flagsmith's `n` and `sum`:
- identities within 0.5% (allowing for ingestion duplicates; exposures are deduplicated server-side);
- clicks exactly equal or within the duplicate allowance.

If they don't match, refresh again after 10 minutes. A persistent mismatch is documented and the mirror is investigated **before** any decision.

### 10.3 Statistics (`replay_lab/stats.py`), each with a test against hand-computed values
- **Flagsmith-formula lift**, to reproduce Flagsmith's own numbers:
  - `m = sum/n`, `s² = (sum_squares − sum²/n)/(n−1)`;
  - `Var = s_t²/(n_t m_c²) + m_t² s_c²/(n_c m_c⁴)`;
  - `lift = (m_t − m_c)/m_c`;
  - CI = `lift ± 1.96·√Var`;
  - `chance = Φ(lift/√Var)`.
  - Must match Flagsmith's returned values to 1e-6. This proves we understand Flagsmith's engine.
- **SRM:** chi-squared test of `n_c, n_t` against 50/50. Flag at p < 0.001.
- **Time-block bootstrap** of relative lift:
  1. Assign mirror rows to 10-minute blocks by `ts_logged`.
  2. Resample blocks with replacement (B = 2,000, seed fixed in PREREG).
  3. Recompute the lift; take the 2.5/97.5 percentiles.
- **IPW** (validation): `V̂ = (1/N) Σ click_i · K · π(item_i | row_i)` over every random-ALL row in the validation window, plus a block-bootstrap CI. Also IPW for `random` as a check (π = 1/K, so V̂ = mean click).
- **Exact Beta-Binomial cross-check:** P(p_t > p_c) with Beta(1,1) priors, 100k Monte Carlo draws. Reported only.

### 10.4 A/A re-randomisation study (dry-run, local)
- 500 runs of the main replay logic with fresh assignment salts, scored with the Flagsmith-formula code.
- Report:
  - the chance-to-win distribution (histogram);
  - the share of runs with chance ≥ 0.95 (expected ~5%);
  - the share with SRM p < 0.001.
- The variance ratio (block-bootstrap SE ÷ formula SE) feeds the "inflated" MDE in the README.

### 10.5 Decision (`scripts/31_analyse.py main` → `results/decision.json`)
Apply the PREREG rule mechanically:
1. `chance_to_win ≥ 0.95` and `ci_low > 0` (Flagsmith).
2. The block-bootstrap CI excludes 0.

Output `ship_smart: bool`, all numbers, and the PREREG commit SHA. The rule is printed next to the numbers. Ignore Flagsmith's winner banner (#9133).

### 10.6 Validation report (`scripts/31_analyse.py validation` → `results/validation.json`, `results/validation_chart.png`)
- **Ground truth:** BTS CTR in the BTS ALL log and random CTR in the random ALL log (validation window), each with a block-bootstrap CI. Plus their ratio.
- **V1:** is the ground-truth ratio inside Flagsmith's CI for the `bts_replica` lift?
- **V2:** |IPW_BTS − CTR_BTS_live| / CTR_BTS_live ≤ 0.10?
- **V3:** does the IPW_BTS CI exclude CTR_random?
- **Chart:** three bars with intervals (random live, BTS live, BTS predicted by Flagsmith replay, BTS predicted by IPW) and a ±10% band.

## 11. Stage 6: complete and ship

### 11.1 Complete (`scripts/40_complete_and_ship.py`)
- Main: `POST .../experiments/{id}/complete/` with `{"rollout_decision": "variant", "rollout_variant": <smart option id>}` if `ship_smart`, else `{"rollout_decision": "control"}`. This deletes the rollout override (since 2.295.2, which fixed #9120) and queues the final results.
- Validation and A/A: complete with `"control"` after their reports. They are measurement experiments; nothing ships.
- Then re-pull the final results (`is_final: true`) and archive them.

### 11.2 Proof (`scripts/41_eval_proof.py`)
- Pick 25 identifiers that were in each arm during the experiment, taken from the mirror (the hashes map back via the local identifier list kept in `data/`, which is gitignored).
- Run `flagsmith eval rec_strategy --identity <id> --json -e $FS_EXPERIMENT_CLIENT_KEY` for each. All must return the shipped value. `eval` is transient by default, so no new identities are created.
- Save the output table to `results/eval_proof.txt` and show it in the video.

## 12. Stage 7: explorer app (`app/`, `streamlit run app/Home.py`)

| Page | Contents | Data source |
|---|---|---|
| Home | One-paragraph explanation, replay diagram, honesty box, links | static |
| 1 Shopper | Select campaign and row (or "random accepted row"). Shows features, the affinity summary, the **live Flagsmith variant** (local eval with the server key, read-only, no events), each policy's slate, the logged item, click, and accept/reject with the reason | Parquet + `artifacts/*` + SDK (`enable_events=False`) |
| 2 Replay | Live counters from `results/checkpoint_*.json` while a run is active; final counters otherwise; accepted ≈ 1/K gauge | checkpoint + mirror |
| 3 Results | Flagsmith numbers (n, CTR, lift, CI, chance) from the saved results JSON; Flagsmith dashboard link; reconciliation status; SRM; block-bootstrap CI; A/A histogram; the PREREG rule and the decision | `results/*.json` |
| 4 Validation | Hero chart, V1–V3 pass/fail with numbers, explanatory text | `results/validation.json` |

The app never sends events (`enable_events=False`) and never writes to Flagsmith. Items are shown as `Item #id` plus `item_feature_0`; no invented names or images.

## 13. Stage 8: documentation

- **README.md**, in order:
  1. One-line pitch.
  2. A 30-second explanation with a diagram.
  3. Honesty box: "Users are recorded impressions replayed from the Open Bandit Dataset (Nov 2019); not live traffic."
  4. How Flagsmith is used (assignment, exposures, conversions, inference, rollout, eval proof), with links to the code lines.
  5. Results: main decision plus validation, with chart images.
  6. Reproduce: commands per stage.
  7. Pre-registration (link, tag).
  8. Limitations (link).
  9. Dataset licence (CC BY 4.0) and citation.
  10. Built-with.
- **LIMITATIONS.md:** design §11, expanded, using the wording from `replay_methodology.md` §7.
- **CITATION.md:** Saito et al. 2021 (OBD), Li et al. 2011 (replay).
- **LICENSE:** MIT for code. The data is not redistributed; the README links the official source.

## 14. Stage 9: demo video (2–3 min)

**Shot list** (narration in design §9):
1. Title card, then the problem.
2. Animated replay diagram.
3. Flagsmith dashboard: feature with variants, experiment page.
4. Terminal: `20_replay.py --experiment main` running (sped up), with counters.
5. Flagsmith results page after refresh.
6. App Validation page (hero).
7. Decision panel.
8. Terminal: `40_complete_and_ship.py` + `41_eval_proof.py`, showing 25/25.
9. Honesty and limits card.
10. Repo URL.

Record at 1080p. Keep the raw recordings of the Flagsmith pages as evidence.

## 15. Testing strategy
- **Unit** (`pytest`): policies (§6.5), stats formulas against hand-computed fixtures (§10.3), prereg guard, the replay algorithm on a 1,000-row fixture with a fake Flagsmith client (asserts exposure-before-conversion order, the prefilter is equivalent to no prefilter, accept counts), mirror schema, checkpoint resume.
- **Property:** acceptance rate is 1/K for both policies on synthetic uniform logs, and the prefilter never changes outcomes (compared over 100k rows).
- **Integration:** the sandbox plumbing test (§8.7) against real Flagsmith.
- **Reproducibility:** `make all-dry` runs the whole pipeline in dry-run on the GitHub `obd/` 10k sample (bundled download script) for judges without the full data.

## 16. Acceptance criteria (definition of done)
- [ ] Day-0 checks pass or are documented. `PREREG.md` is committed and tagged **before** the main replay (tag time < main `started_at`).
- [ ] Sandbox plumbing test passes: Flagsmith `n`/`sum` equal the mirror.
- [ ] A/A, validation and main replays completed once each, with checkpoints showing completion.
- [ ] Flagsmith inference present for all three experiments. The Flagsmith-formula reproduction matches to 1e-6.
- [ ] Reconciliation passes for all three.
- [ ] `decision.json` and `validation.json` are produced, and V1–V3 are reported whatever the outcome.
- [ ] Main experiment completed with `rollout_decision`. Eval proof is 25/25.
- [ ] Explorer app runs from a clean clone with only the result artifacts (no full data needed for pages 3–4).
- [ ] README has every section in §13. The honesty box is visible above the fold.
- [ ] Video is 2–3 minutes and covers the §14 shots.
- [ ] No secrets in git (`git log -p | grep -E "ser\.|Api-Key"` is empty).

## 17. Failure playbook

| Symptom | Likely cause | Action |
|---|---|---|
| SDK logs a 403 on events | Warehouse missing, or key cached as unknown | Check `warehouse-connections/`, wait 5 min, **new client**, resume from checkpoint |
| Probe shows `in_experiment` false | Env document not rebuilt yet / experiment not started | `update_environment()` loop; check status is `running` |
| `variant` is None | Option missing a key (#9154) | Stop. Pause the experiment, fix the key **only if no events were sent**, otherwise create a new experiment |
| Flagsmith `n` ≪ mirror | Events dropped or not yet ingested | Wait, refresh, check SDK warnings; if dropped, document it and resend only the missing identities (same variant) |
| `inference` null | Fewer than 50 identities or 5 conversions in an arm | Expected for tiny runs; for real runs check reconciliation |
| 409 creating an experiment | An active one already exists on that feature/env | Use the existing one, or complete it first |
| 429 on refresh | 5-minute cooldown | Wait |
| Accept rate ≠ 1/K | Wrong item id mapping or position indexing | Abort; unit-test with the fixture; check 0- vs 1-based `item_id` |
| D2 fails (non-uniform propensity) | Logging not uniform | Switch to rejection sampling (§5.4 D2) before prereg |
| D6 trend detected | Affinity leakage | `USE_AFFINITY=False`, note it in PREREG |

## 18. Build order (dependency graph; no schedule)

```
M1–M3 accounts ─┐
2 env setup ────┼─> 8.1–8.4 Flagsmith setup ─> 8.7 sandbox test ──────────────┐
M4 → 5.1–5.3 data ─> 5.4 Day-0 ─> 6 policies ─> 7 power + PREREG (tag) ───────┼─> 9 replay aa → validation → main
                                                                              │        │
                                                       12 app (dry-run data) ─┘        v
                                                     10 results/analysis ─> 11 complete & ship ─> 13 docs ─> 14 video
```
Parallelisable: the app (12) and docs scaffolding (13) can be built against dry-run outputs while replays run.

## 19. Security and privacy
- Keys live only in `.env`. `.gitignore` covers `.env`, `data/` and `*.parquet`.
- Mirrors contain only hashed identifiers and dataset fields that are already public. No personal data exists (the dataset is anonymised).
- `flagsmith_ids.json` holds numeric ids only, no keys.
