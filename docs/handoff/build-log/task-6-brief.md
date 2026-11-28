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

