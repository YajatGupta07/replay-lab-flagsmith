"""Thin Flagsmith management REST client (spec 8.3-8.6, 10.1, 11.1).

Only the endpoints Replay Lab needs. Experiment/metric/warehouse paths are scoped by the
CLIENT-side environment key; features are scoped by project id. Every call sends
`Authorization: Api-Key <key>`. 429 and 5xx responses are retried up to 5 times with
exponential backoff: sleep = 1 s * 2**attempt (1, 2, 4, 8, 16), or the `Retry-After`
header on a 429. Other non-2xx responses raise FlagsmithAPIError immediately.
`refresh_results` is deliberately not retried (the caller handles the 5-minute throttle).
The API key is never put in an error message.
"""
import time
from typing import Callable, Literal

import requests

MAX_RETRIES = 5
BACKOFF_BASE_S = 1.0
EXCERPT_CHARS = 300


class FlagsmithAPIError(RuntimeError):
    """Non-2xx response; carries the HTTP status and a short body excerpt."""

    def __init__(self, status: int, body: str):
        self.status, self.body = status, body[:EXCERPT_CHARS]
        super().__init__(f"Flagsmith API error {status}: {self.body}")


class FlagsmithAPI:
    def __init__(self, api_key: str, base_url: str = "https://api.flagsmith.com/api/v1/",
                 session: requests.Session | None = None,
                 sleep: Callable[[float], None] = time.sleep, timeout: float = 30.0):
        self._headers = {"Authorization": f"Api-Key {api_key}", "Content-Type": "application/json"}
        self._base = base_url.rstrip("/") + "/"
        self._session = session or requests.Session()
        self._sleep, self._timeout = sleep, timeout

    def _send(self, method, path, json=None, params=None, retry=True):
        """One logical request; returns the final response (any status when retry=False)."""
        url = path if path.startswith("https://") or path.startswith("http://") else self._base + path
        for attempt in range(MAX_RETRIES + 1):
            resp = self._session.request(method, url, headers=self._headers, json=json,
                                         params=params, timeout=self._timeout)
            code = resp.status_code
            if not retry or not (code == 429 or code >= 500) or attempt == MAX_RETRIES:
                return resp
            delay = BACKOFF_BASE_S * 2 ** attempt
            if code == 429 and resp.headers.get("Retry-After"):
                try:
                    delay = float(resp.headers["Retry-After"])
                except ValueError:  # HTTP-date form: fall back to backoff
                    pass
            self._sleep(delay)

    def _call(self, method, path, json=None, params=None):
        resp = self._send(method, path, json, params)
        if not 200 <= resp.status_code < 300:
            raise FlagsmithAPIError(resp.status_code, str(resp.text or ""))
        return resp.json() if resp.content else {}

    # --- warehouses (8.3) ---
    def list_warehouses(self, env_key: str) -> list[dict]:
        data = self._call("GET", f"environments/{env_key}/warehouse-connections/")
        return data["results"] if isinstance(data, dict) and "results" in data else data

    def create_flagsmith_warehouse(self, env_key: str) -> dict:
        return self._call("POST", f"environments/{env_key}/warehouse-connections/",
                          {"warehouse_type": "flagsmith"})

    def test_warehouse(self, env_key: str, connection_id: int) -> None:
        self._call("POST", f"environments/{env_key}/warehouse-connections/"
                           f"{connection_id}/test-warehouse-connection/")

    # --- metrics (8.4) ---
    def create_metric(self, env_key: str, name: str, event: str, description: str = "") -> dict:
        return self._call("POST", f"environments/{env_key}/experiment-metrics/", {
            "name": name, "description": description, "aggregation": "occurrence",
            "direction": "up", "definition": {"version": 1, "event": event}})

    # --- experiments (8.5, 8.6) ---
    def create_experiment(self, env_key: str, feature_id: int, name: str, hypothesis: str,
                          metric_id: int, option_id: int, allocation: float = 50.0) -> dict:
        return self._call("POST", f"environments/{env_key}/experiments/", {
            "feature": feature_id, "name": name, "hypothesis": hypothesis,
            "metrics": [{"metric": metric_id, "expected_direction": "increase"}],
            "experiment_rollout": {
                "enabled": True, "rollout_percentage": 100,
                "feature_state_value": {"type": "string", "value": "control"},
                "multivariate_feature_state_values": [
                    {"multivariate_feature_option": option_id, "percentage_allocation": allocation}],
                "audience": {"match": "any", "segment_ids": []}}})

    def list_experiments(self, env_key: str) -> list[dict]:
        data = self._call("GET", f"environments/{env_key}/experiments/")
        return data["results"] if isinstance(data, dict) and "results" in data else data

    def start_experiment(self, env_key: str, experiment_id: int) -> dict:
        return self._call("POST", f"environments/{env_key}/experiments/{experiment_id}/start/")

    def get_experiment(self, env_key: str, experiment_id: int) -> dict:
        return self._call("GET", f"environments/{env_key}/experiments/{experiment_id}/")

    # --- results (10.1) ---
    def refresh_results(self, env_key: str, experiment_id: int) -> int:
        """POST results/refresh/ once. Returns 202 (queued) or 429 (throttled); else raises."""
        resp = self._send("POST", f"environments/{env_key}/experiments/{experiment_id}/results/refresh/",
                          retry=False)
        if resp.status_code not in (202, 429):
            raise FlagsmithAPIError(resp.status_code, str(resp.text or ""))
        return resp.status_code

    def get_results(self, env_key: str, experiment_id: int) -> dict | None:
        body = self._call("GET", f"environments/{env_key}/experiments/{experiment_id}/results/")
        return body.get("results")

    # --- complete (11.1) ---
    def complete_experiment(self, env_key: str, experiment_id: int,
                            decision: Literal["variant", "control", "disable"],
                            option_id: int | None = None) -> dict:
        if decision not in ("variant", "control", "disable"):
            raise ValueError(f"unknown rollout decision {decision!r}")
        body = {"rollout_decision": decision}
        if decision == "variant":
            if option_id is None:
                raise ValueError("decision 'variant' requires option_id")
            body["rollout_variant"] = option_id
        return self._call("POST", f"environments/{env_key}/experiments/{experiment_id}/complete/", body)

    # --- features ---
    def get_feature(self, project_id: int, name: str) -> dict:
        """The feature whose name matches exactly (includes multivariate_options with id, key)."""
        data = self._call("GET", f"projects/{project_id}/features/", params={"search": name})
        for feat in data["results"] if isinstance(data, dict) else data:
            if feat.get("name") == name:
                return feat
        raise LookupError(f"feature {name!r} not found in project {project_id}")

    def set_feature_value(self, env_key: str, feature_id: int, value: str) -> dict:
        """Set a standard flag's environment-default value (and keep it enabled); returns the new state.

        Uses the route the official CLI v2 and Flagsmith's own Complete path use (verified in source):
        PATCH /api/__future__/environments/{client key}/features/{feature id}/ with
        {"environment_default": {"enabled": true, "value": {"type": "string", "value": <str>}}}.
        The classic featurestates route does not apply to environments with v2 feature versioning.
        The response is the flag's full state; it must echo the value, so a silent no-op is impossible.
        """
        url = self._base.replace("/api/v1/", "/api/__future__/") + f"environments/{env_key}/features/{feature_id}/"
        body = {"environment_default": {"enabled": True, "value": {"type": "string", "value": value}}}
        resp = self._call("PATCH", url, body)
        got = ((resp.get("environment_default") or {}).get("value") or {}).get("value")
        if got != value:
            raise RuntimeError(f"flag value write did not take for feature {feature_id} (response lacks the new value)")
        return resp
