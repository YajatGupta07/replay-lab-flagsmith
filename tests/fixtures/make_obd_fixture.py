"""Generator for tiny Open-Bandit-shaped CSV fixtures (real OBD schema, synthetic content).

Reused by every data test, and later by Task 5 with planted effects:
  * `ctr`            per-item click probability (array of length K, or a scalar)
  * `affinity_boost` click probability is multiplied by (1 + boost * affinity of the shown item)
  * `aff_density`    share of non-zero cells in each user's affinity vector (default 0.05)
  * `K`, `rows_per_day`, `seed` control size and reproducibility.

Layout written under `root` (mirrors the real zip's inner layout):
    {policy}/{campaign}/{campaign}.csv  and  {policy}/{campaign}/item_context.csv

Real-schema facts reproduced here (docs/research/open_bandit_dataset.md section 2):
unnamed leading index column, `timestamp` like '2019-11-24 00:00:34.762830+00:00',
`propensity_score` (constant 1/K for the random policy), 4 hex-hash user features,
`user-item_affinity_<i>` columns. One slate = 3 consecutive rows with the same user
features, positions {1,2,3}, 3 distinct items, timestamps microseconds apart.
"""
from dataclasses import dataclass, field
from hashlib import md5
from pathlib import Path

import numpy as np
import pandas as pd

from replay_lab.config import CAMPAIGNS

FIRST_DAY = pd.Timestamp("2019-11-24", tz="UTC")
N_DAYS = 7  # Nov 24 .. Nov 30 inclusive


def _hash(prefix: str, i: int) -> str:
    """32-hex-char anonymised category value, like the real data."""
    return md5(f"{prefix}{i}".encode()).hexdigest()


def make_frame(policy: str, K: int, rows_per_day: int = 30, ctr=0.2,
               affinity_boost: float = 0.0, seed: int = 0,
               n_users: int = 12, aff_density: float = 0.05) -> pd.DataFrame:
    """Build one OBD-schema DataFrame (index = row order, sorted by timestamp)."""
    if rows_per_day % 3:
        raise ValueError("rows_per_day must be a multiple of 3 (slates of 3 rows)")
    rng = np.random.default_rng(seed)
    ctr = np.broadcast_to(np.asarray(ctr, dtype=float), (K,))
    # Each user has a fixed sparse affinity vector (`aff_density` non-zero cells, counts 1-3).
    aff = np.where(rng.random((n_users, K)) < aff_density, rng.integers(1, 4, (n_users, K)), 0).astype(float)
    ufs = [[_hash(f"uf{j}_", rng.integers(0, 4)) for j in range(4)] for _ in range(n_users)]
    rows = []
    for d in range(N_DAYS):
        n_slates = rows_per_day // 3
        # distinct second offsets inside the day so timestamps are strictly ordered
        secs = np.sort(rng.choice(86_000, size=n_slates, replace=False))
        for s in secs:
            u = rng.integers(0, n_users)
            items = rng.choice(K, size=3, replace=False)
            base = FIRST_DAY + pd.Timedelta(days=d, seconds=int(s))
            for k, (pos, item) in enumerate(zip(rng.permutation([1, 2, 3]), items)):
                p_click = min(1.0, ctr[item] * (1.0 + affinity_boost * aff[u, item]))
                rows.append({
                    "timestamp": base + pd.Timedelta(microseconds=int(rng.integers(1, 300)) + 1000 * k),
                    "item_id": int(item), "position": int(pos),
                    "click": int(rng.random() < p_click),
                    "propensity_score": 1.0 / K if policy == "random" else float(rng.uniform(1e-4, 0.9)),
                    **{f"user_feature_{j}": ufs[u][j] for j in range(4)},
                    **{f"user-item_affinity_{i}": aff[u, i] for i in range(K)},
                })
    df = pd.DataFrame(rows).sort_values("timestamp", kind="stable").reset_index(drop=True)
    df["timestamp"] = df["timestamp"].map(lambda t: f"{t:%Y-%m-%d %H:%M:%S.%f}+00:00")
    return df


def make_item_context(K: int) -> pd.DataFrame:
    """item_context.csv: item_id and item_feature_0 (float) + 1..3 (hex hashes)."""
    return pd.DataFrame({
        "item_id": range(K),
        "item_feature_0": np.linspace(-1.5, 1.5, K),
        **{f"item_feature_{j}": [_hash(f"if{j}_", i % (3 + j)) for i in range(K)] for j in (1, 2, 3)},
    })


@dataclass
class ObdFixture:
    """Paths and ground truth for a generated fixture tree."""
    root: Path
    rows: int                       # rows per CSV (identical for every file)
    K: dict[str, int]               # campaign -> number of items
    frames: dict[tuple[str, str], pd.DataFrame] = field(default_factory=dict)

    def csv(self, policy: str, campaign: str) -> Path:
        return self.root / policy / campaign / f"{campaign}.csv"

    def item_context(self, policy: str, campaign: str) -> Path:
        return self.root / policy / campaign / "item_context.csv"

    @property
    def random_all(self) -> Path:
        return self.csv("random", "all")

    @property
    def bts_all(self) -> Path:
        return self.csv("bts", "all")


def make_obd_fixture(root: Path, K: int | None = None, rows_per_day: int = 30, ctr=0.2,
                     affinity_boost: float = 0.0, seed: int = 0,
                     policies=("random", "bts"), campaigns=("all",),
                     aff_density: float = 0.05) -> ObdFixture:
    """Write the fixture tree under `root` and return an ObdFixture.

    `K=None` uses the real item count of each campaign (80/34/46).
    """
    fx = ObdFixture(root=root, rows=rows_per_day * N_DAYS, K={})
    for policy in policies:
        for campaign in campaigns:
            k = K or CAMPAIGNS[campaign]
            fx.K[campaign] = k
            df = make_frame(policy, k, rows_per_day, ctr, affinity_boost, seed,
                           aff_density=aff_density)
            fx.frames[(policy, campaign)] = df
            path = fx.csv(policy, campaign)
            path.parent.mkdir(parents=True, exist_ok=True)
            df.to_csv(path, index=True)  # index=True gives the unnamed leading column
            make_item_context(k).to_csv(fx.item_context(policy, campaign), index=True)
    return fx
