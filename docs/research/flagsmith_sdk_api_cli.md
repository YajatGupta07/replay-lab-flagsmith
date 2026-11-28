# Flagsmith: SDK, REST API, CLI and warehouse facts for "Replay Lab"

Researched 2026-11-28 from source. Commits read:

| Repo | Commit | Date |
|---|---|---|
| Flagsmith/flagsmith-python-client (v6.7.0) | `b2e541d0` | 2026-11-23 |
| Flagsmith/flagsmith (main, API + docs + openapi.yaml) | `9f128730` | 2026-11-27 |
| Flagsmith/flagsmith-engine (v11.1.2, the Python SDK's evaluation engine) | `17d933ea` | 2026-11-04 |
| Flagsmith/flagsmith-cli (v2.0.0) | `463b611c` | 2026-11-25 |
| Flagsmith/ingestion-server (the Rust service behind `events.api.flagsmith.com`) | `d48872bc` | 2026-11-04 |

Link convention: `PY` = https://github.com/Flagsmith/flagsmith-python-client/blob/main/, `FS` = https://github.com/Flagsmith/flagsmith/blob/main/,
`ENG` = https://github.com/Flagsmith/flagsmith-engine/blob/main/, `CLI` = https://github.com/Flagsmith/flagsmith-cli/blob/main/,
`ING` = https://github.com/Flagsmith/ingestion-server/blob/main/. Line numbers are for the commits above.

Items marked **[UNVERIFIED]** are inferences I could not confirm from source or docs.

---

## 1. Python SDK (`flagsmith` on PyPI, current 6.7.0)

### Version history that matters (`PY/CHANGELOG.md`)
- 6.3.0 (2026-09-23): `Flag.experiment`; exposure only sent when `in_experiment`; exposure skipped when the flag has no variant.
- 6.5.0 (2026-11-06): **exposures recorded under local evaluation** (#276). On 6.3.0 or 6.4.x, local evaluation does not record exposures. **Use ≥ 6.6.0.**
- 6.6.0 (2026-11-16): retry event delivery, **flush on close** (#283). Adds `flush_events()` / `close()` semantics described below.
- 6.7.0 (2026-11-20): `reason` on flags.

### Constructor (`PY/flagsmith/flagsmith.py` L60-82)
```python
Flagsmith(
    environment_key: str | None = None,
    api_url: str | None = None,                  # default "https://edge.api.flagsmith.com/api/v1/" (L41)
    realtime_api_url=None, analytics_url=None, custom_headers=None,
    request_timeout_seconds: int | None = 10,
    enable_local_evaluation: bool = False,       # requires a key starting with "ser." (L188-193)
    environment_refresh_interval_seconds: int | float = 60,
    retries: urllib3.Retry | None = None,        # default Retry(total=3, backoff_factor=0.1)
    enable_analytics: bool = False,              # flag-analytics counters; not experimentation
    enable_events: bool = False,                 # REQUIRED for experimentation events
    event_processor_config: EventProcessorConfig | None = None,  # only valid with enable_events=True, else ValueError (L148-151)
    default_flag_handler=None, proxies=None, offline_mode=False, offline_handler=None,
    enable_realtime_updates=False, application_metadata=None,
)
```

### `EventProcessorConfig` (`PY/flagsmith/analytics.py` L106-110), importable as `from flagsmith import EventProcessorConfig, Flagsmith`
```python
@dataclass
class EventProcessorConfig:
    events_api_url: str = "https://events.api.flagsmith.com/"   # posts to f"{url}v1/events"
    max_buffer_items: int = 1000
    flush_interval_seconds: float = 10.0
```
Other constants (L28-36): request timeout 3 s, 3 attempts with full-jitter backoff (base 1 s), default close timeout 5 s, retried statuses {408, 429, 500, 502, 503, 504}.

### Exposure and event methods (`PY/flagsmith/flagsmith.py`)
```python
def get_experiment_flag(self, feature_name: str, identifier: str,
                        traits: TraitMapping | None = None) -> DefaultFlag | Flag      # L354-406
def track_event(self, event: str, identifier: str | None = None,
                value: str | int | float | bool | None = None,
                traits: TraitMapping | None = None,
                metadata: dict[str, Any] | None = None) -> None                         # L408-429
def track_exposure_event(self, feature_name: str, identifier: str | None = None,
                         value: str | int | float | bool | None = None,
                         traits: TraitMapping | None = None,
                         metadata: dict[str, Any] | None = None) -> None                # L431-455
def flush_events(self) -> None                                                          # L457-466
def close(self, timeout_seconds: float = 5) -> None                                     # L468-483
```
- `get_experiment_flag` raises `ValueError("Events must be enabled to use experiment flags.")` without `enable_events=True`. It calls `get_identity_flags(identifier, traits)` (no `transient` argument, so **remote evaluation persists the identity**), then sends an exposure **only if** the flag is a real `Flag`, is `enabled`, has `flag.experiment.in_experiment == True`, and has `flag.variant is not None`. The exposure is `track_exposure_event(feature_name, identifier, value=flag.variant, traits, metadata={"experiment_id": flag.experiment.id})`. Every skip is logged at DEBUG only.
- `track_exposure_event` with no identifier logs a warning and drops the event.
- `track_event` rejects names starting with `$` (other than `$flag_exposure`) with `ValueError`.
- Manual alternative from the docs (`FS/docs/docs/experimentation/run-an-experiment.mdx` ~L419-433):
  ```python
  flag = flagsmith.get_identity_flags("user_42").get_flag("checkout_button")
  if flag.experiment and flag.experiment.in_experiment:
      flagsmith.track_exposure_event("checkout_button", identifier="user_42", value=flag.variant)
  ```
- `Flag` fields (`PY/flagsmith/models.py` L111-118): `enabled, value, feature_id, feature_name, variant: str|None, reason, is_default, experiment: ExperimentMetadata|None`. `ExperimentMetadata(id: int, name: str, in_experiment: bool)` (L78-97).

### Wire format the SDK sends (`analytics.py` L228-239, L391-441)
`POST https://events.api.flagsmith.com/v1/events` with headers `Content-Type: application/json; charset=utf-8`, `X-Environment-Key: <the key the client was built with>`, `Flagsmith-SDK-User-Agent`. Body:
```json
{"events": [{"event": "$flag_exposure", "feature_name": "rec_layout", "identifier": "u1",
             "value": "variant_b", "traits": null,
             "metadata": {"experiment_id": 42, "sdk_version": "6.7.0"},
             "timestamp": 1795000000000}]}
```
- **`value` is always stringified** (`str(value)`).
- **`timestamp` is always `int(datetime.now().timestamp()*1000)`.** The SDK has no parameter for a client timestamp, so you cannot backdate through the SDK.
- Custom events have `"feature_name": null`.

### Batching, flush, buffer and loss behaviour (`analytics.py` L125-462)
- A single worker thread sends the whole buffer (a) every `flush_interval_seconds`, (b) once `max_buffer_items` *new* events have been tracked since the last send, (c) on `flush()`, (d) once more on `close()`.
- **Buffer overflow drops the OLDEST events** (`_drop_oldest_events`, L385-389), logging "Event buffer was full: dropped the N oldest events". If you track faster than the worker posts (each POST is a blocking `requests` call, 3 s timeout), events tracked during a send pile up and anything beyond `max_buffer_items` is dropped.
- **Exposure dedupe in the SDK**: an identical `(feature_name, identifier, value)` exposure is skipped while one is still buffered, i.e. within a flush interval (L249-267). The server dedupes again (see §6).
- The whole buffer goes out as one POST: `{"events": [ ...all buffered... ]}` (L392). Because of the 2 MiB body cap (§6), keep `max_buffer_items × average event size` well below 2 MiB. Events are about 250-400 bytes without traits, so ~2,000-4,000 is safe. **[UNVERIFIED: exact per-event size; measure it]**
- Status handling (`_outcome_of`, L443-462): <400 delivered. **401/403 → `REFUSED`: the buffer is cleared and event tracking stops for the rest of this client's life** (L369-372). Retryable codes are retried 3×; if the last attempt is still failing, the batch is kept for the next send, except after a 500, which drops it. Any other 4xx (400, 413, 422) drops the batch.
- `flush_events()` blocks until the batch is delivered, dropped or kept. `close(timeout_seconds=5)` stops polling and the worker and sends the remainder. The client does **not** close itself at exit: "events still buffered at exit are lost."
- Docs advice for short scripts: `EventProcessorConfig(max_buffer_items=1)` (`run-an-experiment.mdx` ~L208-209; also the agent prompt). **For a high-volume replay that is a trap:** with a buffer of 1, every event that arrives while a POST is in flight evicts the previous one. Better: a moderate `max_buffer_items` (e.g. 1000-2000), call `flush_events()` every N identities, and `close(timeout_seconds=30)` at the end. Or watch for the "dropped the N oldest" warning.

### Local evaluation (`enable_local_evaluation=True`, `ser.` key)
- **Works with events:** `get_experiment_flag` uses `_get_identity_flags_from_document` (L313-316, L540-561). The SDK tests prove the enrolled case sends an exposure with `metadata={"experiment_id": 42}` (`PY/tests/test_flagsmith.py` L1582-1610), and that not-enrolled, identity-override and no-experiment cases send none (L1612-1666).
- Environment flags (no identity) never carry an experiment (`PY/flagsmith/local_evaluation.py` L76-98).
- The environment document carries `feature_states[].metadata.experiment = {id, name, in_experiment}`. The mapper copies it into the feature context (`PY/flagsmith/mappers.py` L197-203). The server adds it only for experiments with status `running`, and only to non-identity feature states (`FS/api/experimentation/feature_state_metadata.py` L12-47). `in_experiment=True` **only on the experiment's rollout-segment override**. The environment default for the same feature gets `in_experiment=False`.
- The events endpoint accepts the server key: the ingestion server's key view includes `environments_environmentapikey` rows and maps them to the client key (`FS/api/experimentation/migrations/sql/0015_create_environment_keys_db_view.sql`). Events are stored under the **client** environment key.
- Plan usage: local evaluation costs one "Get Environment Document" request per refresh (default every 60 s), instead of one request per identity (`FS/docs/docs/administration-and-security/governance-and-compliance/api-usage.md`). That matters on the 50k requests/month free plan.
- After `POST .../start/`, the status change triggers an async environment-document rebuild (`FS/api/experimentation/models.py` L220-229). The SDK picks it up on its next poll (≤60 s by default). **Wait at least one refresh interval after starting**, or call `flagsmith.update_environment()`, before replaying. Otherwise `in_experiment` is missing and no exposures are sent. **[UNVERIFIED: Edge CDN caching delay of the environment document]**

### How the experiment split is implemented (it is NOT an identity override)
Server side (`FS/api/experimentation/services.py`):
- `apply_experiment_rollout` (L1130-1198) creates a **system segment** `experiment-<id>-rollout` (L1034-1046). Its first rule is a `PERCENTAGE_SPLIT` on `$.identity.key` with value `rollout_percentage` (L859-877), followed by any audience rules (at most one audience segment, `constants.py` L18).
- It writes a **segment override** for that segment on the feature, carrying the variant weights (`multivariate_feature_state_values`). Control gets the unallocated remainder.
- On the first rollout it **resets the environment-default allocations of every variant to 0** (`_reset_default_allocations_to_control`, L1102-1127). So identities outside the rollout get control, with `in_experiment=False`.
- `start` → `enable_experiment_rollout` turns the override on if it was created disabled (L1272-1289).

Engine hashing (flagsmith-engine 11.1.2):
- Identity key = `f"{environment_key}_{identifier}"` (`ENG/flag_engine/segments/evaluator.py` L121-141; the Python SDK leaves `key` unset, `PY/flagsmith/mappers.py` L80-91).
- Hash = `((int(md5(",".join(ids)).hexdigest(),16) % 9999) / 9998) * 100`, in [0, 100) (`ENG/flag_engine/utils/hashing.py` L7-33).
- Rollout segment membership: `hash([segment_id, identity_key]) <= rollout_percentage` (`evaluator.py` L506-516).
- Variant pick: `hash([feature_context.key, identity_key])`, walking the variants sorted by `priority` with cumulative weights. **Default is `"control"`** if no band matches; a matched variant returns its option `key` (`evaluator.py` L391-424). `feature_context.key` is `str(feature_state.django_id or featurestate_uuid)`, i.e. the **feature-state id of the segment override, not the feature id** (`PY/flagsmith/mappers.py` L204-207). Variant priority is the multivariate_feature_state_value id (L223-228).
- So bucketing is deterministic and identical between remote (Edge) and local evaluation, since both use the same engine and composite key. **[UNVERIFIED: Edge API source is not public; inferred because it serves the same engine/environment document]**. Editing the rollout can create a new override feature state, which changes `feature_context.key` and reshuffles variants. The docs warn that mid-run rollout edits affect validity. **[UNVERIFIED: whether the id actually changes on every edit]**
- **A variant with no `key` returns `variant=None` → no exposure** (`get_experiment_flag` L392-397). Docs troubleshooting says the same (`run-an-experiment.mdx` ~L591-593). `control` is reserved for the flag's own value.

### Remote evaluation and identity persistence
- `get_identity_flags(identifier, traits, *, transient=False)` → `POST {api_url}identities/` (L580-610). Non-transient by default, and `get_experiment_flag` has **no `transient` option**, so every synthetic identity evaluated remotely is persisted in Flagsmith and costs one API request.
- Local evaluation: "Identities and their Traits are **not** read from or written to the Flagsmith API, and so are not persisted" (`FS/docs/docs/integrating-with-flagsmith/sdks/index.md` ~L354-356).
- Free plan: "Up to 50,000" requests/month, "Users in Experiments: Up to 100,000" (https://www.flagsmith.com/pricing, fetched 2026-11-28). Over the free limit, Flagsmith "will stop answering requests from our API", with a warning email 7 days before (`FS/docs/docs/administration-and-security/governance-and-compliance/system-limits.md`). **[UNVERIFIED: how "users in experiments" is counted. Most likely distinct identifiers with exposures; nothing in the open-source API code computes it.]**

### Rate limits
- SDK endpoints: "Requests made by our SDKs are _not_ rate limited, by design", but plan limits apply (`system-limits.md` L51-58).
- Management (Admin) API: 500 requests/minute on Cloud (`system-limits.md` L81-87). Scoped throttles: warehouse-connection write 10/min, read 60/min (`FS/api/app/settings/common.py` L394-395, applied in `FS/api/experimentation/views.py` L118-131).
- Events: no rate limiter in the ingestion server (no throttle/rate-limit layer in `ING/src/routes/mod.rs`). The self-hosted Django events view sets `throttle_classes = []` (`FS/api/experimentation/views.py` L853-857). The pricing page does not state an events quota. **[UNVERIFIED: whether events count toward the 50k request quota; `ING` has no usage-recording code]**

---

## 2. REST API for experiments, metrics, warehouse

Base URL `https://api.flagsmith.com`. Auth: `Authorization: Api-Key <organisation API key>`, a JWT, or a CLI OAuth bearer. Routes from `FS/api/environments/urls.py` L192-211, the viewsets in `FS/api/experimentation/views.py`, and `FS/openapi.yaml` L3108-4019, L7541-7806. `{env}` is the **client-side environment key**.

| Purpose | Method + path |
|---|---|
| List/create metrics | `GET/POST /api/v1/environments/{env}/experiment-metrics/` |
| Metric detail | `GET/PATCH/DELETE /api/v1/environments/{env}/experiment-metrics/{id}/` |
| List/create experiments | `GET/POST /api/v1/environments/{env}/experiments/` (list filters `?status=running&q=`) |
| Experiment detail | `GET/PATCH/DELETE .../experiments/{id}/` (use PATCH; PUT fails, issue #9136) |
| Start / pause | `POST .../experiments/{id}/start/`, `POST .../experiments/{id}/pause/` (no body) |
| Complete (end) | `POST .../experiments/{id}/complete/` body below |
| Change rollout | `PATCH .../experiments/{id}/rollout/` (same shape as `experiment_rollout`) |
| Exposures | `GET .../experiments/{id}/exposures/`, `POST .../experiments/{id}/exposures/refresh/` |
| Results | `GET .../experiments/{id}/results/`, `POST .../experiments/{id}/results/refresh/` |
| Attach/detach metric | `GET/POST .../experiments/{id}/metrics/`, `DELETE .../experiments/{id}/metrics/{em_id}/` |
| Warehouse connections | `GET/POST /api/v1/environments/{env}/warehouse-connections/`, `GET/PATCH/DELETE .../{connection_id}/` |
| Warehouse test / first event | `POST .../warehouse-connections/{connection_id}/test-warehouse-connection/` |
| Warehouse event names | `GET .../warehouse-connections/{connection_id}/events/` |
| (Legacy, unrelated) trait-based results | `GET /api/v1/environments/{env}/experiments/results/?feature=` (uses `exp_{feature}_variant` traits; NOT the Experimentation product) |

### Create metric (`MetricSerializer`, `FS/api/experimentation/serializers.py` L164-201; validator `metric_definitions.py`)
```json
POST /api/v1/environments/{env}/experiment-metrics/
{"name": "Rec click rate", "description": "", "aggregation": "occurrence",
 "direction": "up", "definition": {"version": 1, "event": "rec_click"}}
```
- `aggregation`: `count | sum | mean | occurrence` (model default `mean`, so **always pass it**) (`models.py` L290-294).
- `direction`: `up | down | informational`.
- `definition`: must be `{"version": 1, "event": "<non-empty str>"}`. The event name is case-sensitive.
- Response adds `id`, `experiments: [{id, name, status}]`, `created_at`, `updated_at`.

### Create experiment (`ExperimentSerializer` L351-452, `ExperimentRolloutSerializer` L277-315)
```json
POST /api/v1/environments/{env}/experiments/
{"feature": 123, "name": "Replay: rec layout", "hypothesis": "...",
 "metrics": [{"metric": 45, "expected_direction": "increase"}],
 "experiment_rollout": {
   "enabled": true,
   "rollout_percentage": 100,
   "feature_state_value": {"type": "string", "value": "control"},
   "multivariate_feature_state_values": [
     {"multivariate_feature_option": 678, "percentage_allocation": 50}
   ],
   "audience": {"match": "any", "segment_ids": []}
 }}
```
- `experiment_rollout` is **required on create** and forbidden on PATCH (use `/rollout/`). `feature` must be a MULTIVARIATE feature in the env's project. Metrics are only settable at create time.
- `feature_state_value.type` is `integer | string | boolean`, and `value` is always a string. `percentage_allocation` and `rollout_percentage` are 0-100 floats. `audience` is optional (omitted = unchanged; empty `segment_ids` = everyone); `match` is `any|all`; at most 1 segment.
- `expected_direction`: `increase | decrease | not_increase | not_decrease`.
- Created with status `created`. Statuses: `created → running → paused ↔ running → completed`. `completed` is terminal (`models.py` L136-159). Invalid transitions return 400 `{"detail": "Unable to transition experiment status."}`.
- Response (`ExperimentListSerializer` for start/pause/complete; `ExperimentDetailSerializer` for GET) includes `id, feature{id,name,type,initial_value,multivariate_options[...]}, name, hypothesis, status, metrics[{id, metric, metric_name, aggregation, direction, expected_direction, created_at}], created_at, updated_at, started_at, ended_at, rollout_decision, rollout_variant`. Detail also has `experiment_rollout{enabled, rollout_percentage, feature_state_value, multivariate_feature_state_values, audience{match, segments[...]}}` (`services.py` L1213-1246).

### Complete (`ExperimentRolloutDecisionSerializer` L318-348)
```json
POST .../experiments/{id}/complete/
{"rollout_decision": "variant", "rollout_variant": 678}     // or {"rollout_decision": "control"} / {"rollout_decision": "disable"}
```
Rewrites the environment default (winner 100%, or disabled), **deletes the rollout override** and queues the final results and exposures computations (`services.py` L607-667, L682-731).

### Results and exposures payloads
`GET .../results/` → `{"results": null}` until computed, else (`ExperimentResultsSerializer` L538-549; `dataclasses.py` L77-138; `stats.py`):
```json
{"results": {
  "as_of": "2026-11-28T10:00:00Z", "last_error_at": null, "refresh_requested_at": "...", "is_final": false,
  "payload": {
    "srm_p_value": null,
    "metrics": [{
      "metric_id": 45,
      "variants":  {"control": {"n": 512, "sum": 61.0, "sum_squares": 61.0},
                    "variant_b": {"n": 498, "sum": 80.0, "sum_squares": 80.0}},
      "inference": {"variant_b": {"lift": 0.34, "ci_low": 0.05, "ci_high": 0.63, "chance_to_win": 0.98}},
      "conversions_timeseries": {"granularity": "hour",
                                 "points": [{"bucket": "...", "converted_identities": {"control": 10, "variant_b": 14}}]}
    }],
    "exposures_timeseries": {"granularity": "hour",
                             "points": [{"bucket": "...", "new_identities": {"control": 100, "variant_b": 97}}]}
  }}}
```
- Per-variant counts: `variants[key].n` = exposed (non-quarantined) identities; `sum` = conversions for occurrence metrics. Mean = sum/n.
- `inference[key]` is `null` while either arm has `n < 50`, or for occurrence metrics `sum < 5` (`constants.py` L22-23; `services.py` L486-509). Also null if control mean ≤ 0 or n < 2 (`stats.py` L60-61).
- `lift` is relative to control (0.12 = +12%). `ci_low` and `ci_high` are the 95% interval on lift. `chance_to_win` is in 0-1, inverted for `direction: down` metrics. The model is Normal on lift via the delta method (`stats.py` L53-84).
- `conversions_timeseries` is null for non-occurrence metrics. Granularity is `hour` up to a 72 h window, otherwise `day` (`constants.py` L9).
- `srm_p_value` needs ≥100 identities (`constants.py` L24). **It is effectively always `null` today**: expected shares come from the environment default, which experiment creation sets to 0, and `srm_p_value` returns None when any share ≤ 0 (`services.py` L421-471; `stats.py` L98-100). Open issue #9128.

`GET .../exposures/` → `{"exposures": null | {"as_of","last_error_at","refresh_requested_at","is_final","payload": {"excluded_identities": int, "timeseries": {...}}}}`.

Refresh: `POST .../results/refresh/` → 202. Returns 400 before start or once final. Returns **429 Throttled** if requested within 5 min of the last request (`RESULTS_REFRESH_MIN_INTERVAL`, same for exposures, `constants.py` L11-12; `views.py` L605-643). The computation window is `[started_at, ended_at or now)` (`tasks.py` L86-92). **No periodic recompute exists**: results only update on refresh or on complete.

---

## 3. Flagsmith CLI v2 (`CLI/internal/cmd/*.go`; reference https://flagsmith.github.io/flagsmith-cli/)

Install: `brew install Flagsmith/tap/flagsmith`, `curl -fsSL https://get.flagsmith.com | sh`, or `npm install -g @flagsmith/cli` (`CLI/README.md`).

Auth:
- `flagsmith login [--no-browser]`: browser OAuth (PKCE). There is **no `--api-key` flag**.
- API key: `export FLAGSMITH_API_KEY=<Organisation API key>`. It is sent as `Authorization: Api-Key ...` (`CLI/internal/cmd/auth.go` L22, L83-98). There is also `FLAGSMITH_ACCESS_TOKEN` (bearer).
- SDK key for `eval` and `api --sdk`: `FLAGSMITH_ENVIRONMENT_KEY`.
- `flagsmith auth status` shows the identity; `flagsmith auth token` prints the credential.
- In containers there is no keyring: use the environment variables.

Global flags (`root.go` L246-266): `--api-url` (default `https://api.flagsmith.com`), `--sdk-api-url` (default `https://edge.api.flagsmith.com`), `-p/--project`, `--organisation`, `-e/--environment` (**client-side key**), `-c/--config-path`, `--yes`, `--no-input`, `--json` (env `FLAGSMITH_JSON_OUTPUT`), `--jq <expr>` (implies `--json`).

Commands:
```sh
flagsmith project create replay-lab --organisation <org id|name>
flagsmith environment create Staging --project replay-lab [--description ...]   # mints client key
flagsmith environment key create <environment> --name replay                     # server-side (ser.) key
flagsmith init --project <project> --environment <client env key>                # writes flagsmith.json (also --create-project/--create-environment)
flagsmith feature create rec_layout --value control --enabled
flagsmith feature variant add rec_layout --value grid --key grid --weight 0      # --type string|integer|boolean
flagsmith feature variant add rec_layout --value carousel --key carousel --weight 0
flagsmith feature get rec_layout --json                                          # read feature id + option ids
flagsmith eval rec_layout --identity user-123 --json                             # transient by default; --persist to store; --trait k=v
flagsmith api api/v1/environments/<env>/experiment-metrics/ --input metric.json   # POST implied by body
cat exp.json | flagsmith api api/v1/environments/<env>/experiments/ --input -
flagsmith api api/v1/environments/<env>/experiments/<id>/start/ -X POST
flagsmith api api/v1/projects/ -F name="Acme" -F organisation=13                  # -F typed, -f raw string fields
flagsmith api --sdk api/v1/flags/                                                 # SDK API with env key
```
- `api` flags (`api.go` L281-290): `-X/--method` (default GET; POST implied when `--input` or `-F/-f` is given), `-F/--field k=v` (typed: bool/null/number/string), `-f/--raw-field`, `--input <file>|-` (**a file path, not `@file`**), `-H/--header`, `-i/--include`, `--sdk`. `--input` cannot be combined with `-F/-f`.
- `eval` output with `--json`: `{"$schema": ".../sdk/evaluation-result.json", "flags": {name: {name, enabled, value, reason, variant}}}`. For a single feature it prints **only the bare flag object** `{name, enabled, value, reason, variant}` (verified live with CLI v2.0.0, 2026-11-28) (`evaluate.go` L39-70, L104-170, L266-276, L358-365). It is evaluated through the Go SDK against Edge with `Transient: !persist`.
- Variant keys: the agent prompt says `--variants` on `feature create` "can't set keys"; use `feature variant add --key`. Related bug #9154: the API drops `key` when creating a feature with `multivariate_options`.

---

## 4. Managed warehouse on Cloud (free plan)

Docs: `FS/docs/docs/experimentation/connect-a-warehouse/index.md` L14-61.
- "Each environment has one warehouse connection, and it must be in place before you can create experiments." It is **per environment**: a unique constraint applies (`models.py` L72-79) and a second create returns 409.
- Managed "Flagsmith" warehouse: **Environment Settings › Warehouse → Flagsmith → Enable → confirm.** BYO ClickHouse/Databricks/Postgres needs Scale-Up or Enterprise on Cloud; managed is available on all plans (the availability gate defaults to FREE, `services.py` L138-151).
- API equivalent **[UNVERIFIED as the dashboard's exact call]**: `POST /api/v1/environments/{env}/warehouse-connections/ {"warehouse_type": "flagsmith"}`. The status starts as `created`. Write throttle is 10/min.
- New environments may get a managed connection automatically when the org's `experimentation_warehouses` feature config has `auto_connect_flagsmith` (`FS/api/environments/models.py` ~L188-191; `services.py` L154-179). That is a server-side Flagsmith flag; **[UNVERIFIED whether it is on for Cloud free orgs]**. Check with `GET .../warehouse-connections/`.
- Statuses: `created → pending_connection → connected` (or `errored`). "Send your first event" calls `POST .../{id}/test-warehouse-connection/`. For flagsmith-type connections this moves `created → pending_connection` (`mark_warehouse_pending_connection`, `services.py` L1292-1307). It then reads event stats from the managed ClickHouse; if `total_events_received > 0`, it sets `connected` (`refresh_warehouse_connection_status`, L1347-1364; `views.py` L189-208). **Pending → Connected = at least one event for that environment key is present in ClickHouse**, and an event from your own app counts too. Docs: "Processing the first event can take up to a few hours. The status refreshes about once a minute while you keep the Warehouse tab open." Plain GET/list is "read-only: never changes status" (`services.py` L1389-1404), so status only advances via test-warehouse-connection calls (which the open tab makes).
- **Hard requirement for ingestion:** the ingestion server only knows keys of environments that have a (non-deleted) warehouse connection (`0015_create_environment_keys_db_view.sql` JOIN). Unknown key → **403 "Unknown environment key"** (`ING/src/auth/middleware.rs` ~L52). The Python SDK treats 403 as REFUSED and **permanently stops tracking for that client instance**. The ingestion server also caches lookups, NotFound included, refreshing after 300 s (`ING/src/main.rs` L26; `ING/src/environment_keys.rs` L89-153). So if you send events before enabling the warehouse, you may keep getting 403 for about 5 minutes after enabling it. **Enable the warehouse first, then construct a fresh client.**
- The connection does not have to be `connected` for ingestion; only its existence matters. **[Inference from the view SQL]**
- Results without a connection fall back to the managed ClickHouse (`services.py` L395-401), but events could not be ingested without one anyway.

---

## 5. GitHub issues

- **#9120** (CLOSED 2026-11-27) "after an experiment is completed, its rollout override keeps splitting identities, so the documented 'end it, then update the flag' doesn't reach them" (https://github.com/Flagsmith/flagsmith/issues/9120). Reported on self-hosted 2.291.0: Complete set `ended_at` but left the `experiment-<id>-rollout` override. The reporter's workaround: "Pause → set the default to the winner → set the rollout to 0% with the winner's weights → Complete." Resolution: 2.295.2 lets Complete choose the rollout decision and removes the override (#9018, #9021); docs updated in #9141. Current main confirms this (`_apply_rollout_decision` deletes the override, `services.py` L682-731). **Workaround for Replay Lab: always complete via the API with a `rollout_decision`.**
- **#8766** (OPEN since 2026-10-14) "Edits to multivariate features in live experiments are not fully restricted" (https://github.com/Flagsmith/flagsmith/issues/8766). Option validation is frontend-only, so the API lets you add, edit or remove multivariate options (including the variant `key`) on a feature in a running experiment. A comment asks to lock allocation weights too. There is no fix yet. **Workaround: don't touch variants or keys via API/CLI while the experiment runs; create a new experiment instead.**
- Other open experimentation issues relevant to a high-volume SDK replay:
  - **#9128** `srm_p_value` is null when default variant weights are 0, including all final results. Independently reproduced on Cloud with 16 experiments created via the CLI with `--weight 0`. Don't rely on SRM. Its only workaround, writing the defaults back to the split after start, changes what out-of-rollout identities get. Draft PR #8798.
  - **#9154** creating a feature with `multivariate_options` drops each option's `key` → unlabelled variants → no exposures. Use `feature variant add --key`, or set the key afterwards.
  - **#9133** the results banner declares a winner at any probability. Read `chance_to_win` yourself (95% / 5% rule).
  - **#9136** the MCP `update_experiment` tool uses PUT, which always fails. Use PATCH.
  - **#9143** proposal: detect exposures whose rendered variant differs from the assigned one (shared caches). Not relevant to a script.
  - **#9135** docs: peeking claim. **#9153** guardrail metrics UI.
  - **#9129** (CLOSED) completing didn't compute final results. Current main queues the computation on complete (`services.py` L653-665).
- There is no GitHub label named "experimentation" (`gh label list --search experiment` returned nothing). I searched by title and keyword instead.

---

## 6. Event ingestion limits and semantics

Sources: `ING/src/routes/ingest.rs` L40-260, `ING/README.md` L14-47, `FS/api/experimentation/constants.py` L28-40, `run-an-experiment.mdx` ~L584-597, `create-metrics.md`.
- Endpoint: `POST https://events.api.flagsmith.com/v1/events`, header `X-Environment-Key` (client or server key), `Content-Type: application/json`. gzip request bodies are accepted (`RequestDecompressionLayer`).
- **Body limit 2 MiB (2,097,152 bytes)**: axum's default; 413 "Failed to buffer the request body: length limit exceeded". "A batch over 2 MiB is rejected whole." The SDK drops a batch that gets 413.
- No max event count per batch beyond the body size. Each event is validated independently.
- Per-event: `event` ≤256 chars (required, non-blank, `$` prefix reserved except `$flag_exposure`). `feature_name` is required for `$flag_exposure`, ≤2000 chars (Django mirror: FEATURE_NAME_MAX_LENGTH). `identifier` ≤2000. Serialized `value` ≤128 KiB, `traits` ≤32 KiB (object; keys ≤200 chars; string values ≤2000), `metadata` ≤8 KiB.
- **Timestamp:** required epoch milliseconds, > 2020-01-01, **≤ now + 24 h, ≥ now − 10 days**. Events outside are rejected individually.
- **Client timestamps:** the wire format carries a client timestamp and the server stores it as `timestamp` (it also stores `collected_at` = server time). **The Python SDK always stamps `now`.** To backdate you must POST raw HTTP yourself. Results only count events in `[experiment.started_at, now)`, so backdated events before the start are ignored.
- Responses: 202 if ≥1 event accepted (body `{"accepted": n, "rejected": [{"index", "error"}]}`). 400 if none accepted. 401 missing key, 403 unknown key. 415 wrong content type. 422 schema mismatch. 503 sink failure (retry; duplicates are possible).
- **Exposure dedupe (server, at query time):** exposures are grouped per identifier for the feature *name* (not experiment id) within the window. Variant = the single distinct `value`. **Identities with more than one distinct value (null counted as '') are quarantined**, excluded from results and reported as `excluded_identities`. `first_exposure = min(timestamp)` (`FS/api/experimentation/results_query.py` L29-51). Docs say "each identity is counted once ... so recording an exposure more than once is safe." Delivery is at-least-once; occurrence metrics and exposures aren't inflated, but count/sum/mean can be slightly inflated by duplicates (`create-metrics.md`).
- **Conversion attribution:** only metric events with `m.timestamp >= e.first_exposure` count, matched on the same `identifier` and the exact event name (`results_query.py` L72-118). **Track the exposure before the conversion.** With SDK `now` timestamps in ms, same-ms counts. Note exposure matching uses `feature_name`, so exposures from manual `track_exposure_event` calls with any value count as variants.
- Latency: the ingestion server batches to its sink every 1 s or 5000 events (`ING/src/config.rs` L113-114). On Cloud it goes Kafka → ClickHouse (`ING/README.md`). The agent prompt says "About a minute later, call ... results/refresh". The warehouse docs warn the first event can take up to a few hours. Results update **only on explicit refresh (once per 5 min) or on complete**, and are computed by an async task with a 3 min timeout (`tasks.py` L19). Poll `GET .../results/` until `as_of` changes.

---

## 7. One active experiment per flag; scope

- DB constraint `unique_active_experiment_per_feature_env`: one non-completed (created, running or paused), non-deleted experiment per **(feature, environment)** (`FS/api/experimentation/models.py` L211-218). Create returns 409 "An active experiment already exists for this feature." (`views.py` L430-456).
- Experiments, metrics and warehouse connections are all **per environment** (FKs to `Environment`; docs "Experiments are scoped to an environment", `experimentation/index.md` L18; "Metrics are defined per environment", `create-metrics.md`). The same feature can run concurrent experiments in different environments.
- Starting a new experiment removes superseded rollout overrides of earlier experiments on the flag (`_remove_superseded_experiment_rollouts`, `services.py` L630-633).
- A running experiment can't be deleted (pause or complete first). A metric attached to an active experiment can't be deleted (409).

---

## Practical recipe implied by the above (for Replay Lab)

1. Enable the managed warehouse for the environment (UI, or POST `{"warehouse_type":"flagsmith"}`) **before** creating any SDK client.
2. Create the feature with `--value control --enabled`, add keyed variants (`--key`, `--weight 0`), create the metric (`occurrence`, event `rec_click`), create the experiment with `experiment_rollout`, then `POST .../start/`.
3. Script: `pip install "flagsmith>=6.6.0"`. Use `Flagsmith(environment_key="ser.…", enable_local_evaluation=True, enable_events=True, event_processor_config=EventProcessorConfig(max_buffer_items=1000))`. Wait about 60 s after start, or call `update_environment()`. Then for each identity call `get_experiment_flag(feature, id)`, and for converters `track_event("rec_click", identifier=id)`. Call `flush_events()` periodically and `close(timeout_seconds=30)` at the end.
4. Wait a minute or more, then `POST .../results/refresh/` (≤1 per 5 min) and poll `GET .../results/`. You need ≥50 identities per arm and ≥5 conversions per arm before inference appears.
5. End with `POST .../complete/` and a `rollout_decision`.
