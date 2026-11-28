"""Hand-built Parquet logs with exactly known counts (complements the random OBD fixture).

`write_log(policy, campaign, df)` writes `data.parquet_path(policy, campaign)` in the spec 5.2
schema. `df` needs ts, item_id, position, click and optionally propensity (default 1/K) and
`shown_aff` (affinity of the shown item; every other affinity cell is 0). The caller must have
redirected `config.PARQUET_DIR` (e.g. with monkeypatch) and set `config.CAMPAIGNS[campaign]`.
"""
import numpy as np
import pandas as pd

from replay_lab import config, data


def write_log(policy: str, campaign: str, df: pd.DataFrame) -> None:
    k = config.CAMPAIGNS[campaign]
    n = len(df)
    out = pd.DataFrame({
        "row_id": df["row_id"].to_numpy(dtype="int64") if "row_id" in df else np.arange(n, dtype="int64"),
        "ts": pd.to_datetime(df["ts"], utc=True).astype("datetime64[us, UTC]"),
        "item_id": df["item_id"].to_numpy(dtype="int16"),
        "position": df["position"].to_numpy(dtype="int8"),
        "click": df["click"].to_numpy(dtype="int8"),
        "propensity": df["propensity"].to_numpy(dtype="float64") if "propensity" in df
        else np.full(n, 1.0 / k),
        **{f"uf{j}": "x" for j in range(4)},
    })
    aff = np.zeros((n, k), dtype="float32")
    if "shown_aff" in df:
        aff[np.arange(n), df["item_id"].to_numpy(dtype=int)] = df["shown_aff"].to_numpy(dtype="float32")
    for i in range(k):
        out[f"aff_{i}"] = aff[:, i]
    out["campaign"], out["policy"] = campaign, policy
    out = out.sort_values(["ts", "row_id"], kind="stable")
    path = data.parquet_path(policy, campaign)
    path.parent.mkdir(parents=True, exist_ok=True)
    out.to_parquet(path, index=False)
