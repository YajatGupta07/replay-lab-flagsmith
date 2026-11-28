"""Tests for replay_lab.flagsmith_api using a scripted fake Session (no network)."""
import pytest

from replay_lab.flagsmith_api import FlagsmithAPI, FlagsmithAPIError

KEY = "sekrit-api-key"


class FakeResponse:
    def __init__(self, status=200, body=None, headers=None):
        self.status_code, self._body, self.headers = status, body, headers or {}
        self.text = "" if body is None else str(body)
        self.content = b"" if body is None else b"x"

    def json(self):
        return self._body


class FakeSession:
    """Records every call; replays scripted responses (the last one repeats)."""

    def __init__(self, *responses):
        self.responses = list(responses) or [FakeResponse(200, {})]
        self.calls = []

    def request(self, method, url, headers=None, json=None, params=None, timeout=None):
        self.calls.append({"method": method, "url": url, "headers": headers,
                           "json": json, "params": params})
        return self.responses.pop(0) if len(self.responses) > 1 else self.responses[0]

    @property
    def last(self):
        return self.calls[-1]

    @property
    def last_json(self):
        return self.last["json"]


def make(*responses):
    sess, sleeps = FakeSession(*responses), []
    return FlagsmithAPI(KEY, session=sess, sleep=sleeps.append), sess, sleeps


def test_auth_header_and_url():
    api, s, _ = make(FakeResponse(200, []))
    api.list_warehouses("envkey")
    assert s.last["headers"]["Authorization"] == f"Api-Key {KEY}"
    assert s.last["url"] == "https://api.flagsmith.com/api/v1/environments/envkey/warehouse-connections/"
    assert s.last["method"] == "GET"


def test_create_warehouse_and_test_paths():
    api, s, _ = make(FakeResponse(201, {"id": 7}))
    assert api.create_flagsmith_warehouse("e") == {"id": 7}
    assert s.last_json == {"warehouse_type": "flagsmith"}
    assert api.test_warehouse("e", 7) is None
    assert s.last["url"].endswith("environments/e/warehouse-connections/7/test-warehouse-connection/")
    assert s.last["method"] == "POST"


def test_create_metric_payload():
    api, s, _ = make(FakeResponse(201, {"id": 1}))
    api.create_metric("envkey", "Recommendation click", "rec_click")
    body = s.last_json
    assert body["aggregation"] == "occurrence" and body["direction"] == "up"
    assert body["definition"] == {"version": 1, "event": "rec_click"}
    assert s.last["url"].endswith("environments/envkey/experiment-metrics/")


def test_create_experiment_payload():
    api, s, _ = make(FakeResponse(201, {"id": 1}))
    api.create_experiment("envkey", 11, "n", "h", 22, 33)
    b = s.last_json
    assert b["feature"] == 11 and b["name"] == "n" and b["hypothesis"] == "h"
    assert b["metrics"] == [{"metric": 22, "expected_direction": "increase"}]
    r = b["experiment_rollout"]
    assert r["enabled"] is True and r["rollout_percentage"] == 100
    assert r["feature_state_value"] == {"type": "string", "value": "control"}
    assert r["multivariate_feature_state_values"] == [
        {"multivariate_feature_option": 33, "percentage_allocation": 50.0}]
    assert r["audience"] == {"match": "any", "segment_ids": []}


def test_start_and_get_experiment():
    api, s, _ = make(FakeResponse(200, {"id": 5, "status": "running"}))
    assert api.start_experiment("e", 5)["status"] == "running"
    assert s.last["url"].endswith("experiments/5/start/") and s.last["method"] == "POST"
    api.get_experiment("e", 5)
    assert s.last["url"].endswith("experiments/5/") and s.last["method"] == "GET"


def test_get_results_null_returns_none_and_inner_dict():
    api, _, _ = make(FakeResponse(200, {"results": None}))
    assert api.get_results("envkey", 5) is None
    api, s, _ = make(FakeResponse(200, {"results": {"as_of": "t"}}))
    assert api.get_results("envkey", 5) == {"as_of": "t"}
    assert s.last["url"].endswith("experiments/5/results/")


@pytest.mark.parametrize("status", [202, 429])
def test_refresh_returns_status_without_retry(status):
    api, s, sleeps = make(FakeResponse(status, {}))
    assert api.refresh_results("e", 5) == status
    assert len(s.calls) == 1 and sleeps == []
    assert s.last["url"].endswith("experiments/5/results/refresh/")


def test_refresh_400_raises():
    api, s, _ = make(FakeResponse(400, {"detail": "final"}))
    with pytest.raises(FlagsmithAPIError) as ei:
        api.refresh_results("e", 5)
    assert ei.value.status == 400 and len(s.calls) == 1


def test_complete_variant_requires_option():
    api, _, _ = make()
    with pytest.raises(ValueError):
        api.complete_experiment("envkey", 5, "variant")


def test_complete_bodies():
    api, s, _ = make(FakeResponse(200, {}))
    api.complete_experiment("e", 5, "variant", 678)
    assert s.last_json == {"rollout_decision": "variant", "rollout_variant": 678}
    api.complete_experiment("e", 5, "control")
    assert s.last_json == {"rollout_decision": "control"}
    api.complete_experiment("e", 5, "disable")
    assert s.last_json == {"rollout_decision": "disable"}
    assert s.last["url"].endswith("experiments/5/complete/")
    with pytest.raises(ValueError):
        api.complete_experiment("e", 5, "bogus")


def test_get_feature_exact_name_match():
    feats = {"results": [{"id": 1, "name": "rec_strategy_sbx"},
                         {"id": 2, "name": "rec_strategy", "multivariate_options": [{"id": 9, "key": "smart"}]}]}
    api, s, _ = make(FakeResponse(200, feats))
    f = api.get_feature(42, "rec_strategy")
    assert f["id"] == 2 and f["multivariate_options"][0]["key"] == "smart"
    assert s.last["url"].endswith("projects/42/features/")
    assert s.last["params"]["search"] == "rec_strategy"


def test_get_feature_missing_raises():
    api, _, _ = make(FakeResponse(200, {"results": [{"id": 1, "name": "other"}]}))
    with pytest.raises(LookupError):
        api.get_feature(42, "rec_strategy")


def test_retries_on_503_then_succeeds():
    api, s, sleeps = make(FakeResponse(503), FakeResponse(503), FakeResponse(200, {"id": 1}))
    assert api.get_experiment("e", 1) == {"id": 1}
    assert len(s.calls) == 3 and sleeps == [1, 2]


def test_429_honours_retry_after():
    api, _, sleeps = make(FakeResponse(429, headers={"Retry-After": "7"}), FakeResponse(200, {}))
    api.get_experiment("e", 1)
    assert sleeps == [7.0]


def test_gives_up_after_5_retries_and_hides_key():
    api, s, sleeps = make(FakeResponse(500, "boom " * 200))
    with pytest.raises(FlagsmithAPIError) as ei:
        api.get_experiment("e", 1)
    assert len(s.calls) == 6 and sleeps == [1, 2, 4, 8, 16]
    assert ei.value.status == 500 and KEY not in str(ei.value) and len(ei.value.body) <= 300


def test_4xx_not_retried():
    api, s, sleeps = make(FakeResponse(409, {"detail": "exists"}))
    with pytest.raises(FlagsmithAPIError) as ei:
        api.create_metric("e", "n", "ev")
    assert ei.value.status == 409 and len(s.calls) == 1 and sleeps == []


def test_list_experiments_handles_paged_and_plain():
    api, s, _ = make(FakeResponse(200, {"results": [{"id": 1}]}))
    assert api.list_experiments("e") == [{"id": 1}]
    assert s.last["url"].endswith("environments/e/experiments/")
    api, s, _ = make(FakeResponse(200, [{"id": 2}]))
    assert api.list_experiments("e") == [{"id": 2}]


FUTURE_OK = {"environment_default": {"enabled": True, "value": {"type": "string", "value": '{"a":1}'}}}


def test_set_feature_value_patches_future_flag_endpoint():
    """Verified CLI v2 route: PATCH /api/__future__/environments/{client}/features/{id}/ (one call)."""
    api, s, _ = make(FakeResponse(200, FUTURE_OK))
    api.set_feature_value("e", 9, '{"a":1}')
    assert len(s.calls) == 1 and s.last["method"] == "PATCH"
    assert s.last["url"] == "https://api.flagsmith.com/api/__future__/environments/e/features/9/"
    assert s.last_json == {"environment_default": {"enabled": True, "value": {"type": "string", "value": '{"a":1}'}}}
    assert s.last["headers"]["Authorization"] == f"Api-Key {KEY}"


@pytest.mark.parametrize("body", [{}, {"environment_default": {"value": {"type": "string", "value": "old"}}}])
def test_set_feature_value_rejects_response_without_the_value(body):
    api, _, _ = make(FakeResponse(200, body))
    with pytest.raises(RuntimeError, match="did not take"):
        api.set_feature_value("e", 9, '{"a":1}')


def test_set_feature_value_raises_on_http_error():
    api, _, _ = make(FakeResponse(409, {"detail": "change_requests_enabled"}))
    with pytest.raises(FlagsmithAPIError):
        api.set_feature_value("e", 9, "x")
