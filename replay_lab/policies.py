"""Recommendation policies that are replayed against logged shoppers.

A policy looks at one logged row (`RowContext`) and proposes a slate of 3 distinct
items, one per position (1, 2, 3). The replay accepts the row only if the policy's
item at the row's own position equals the item that was actually logged.

Policies here:
  * RandomPolicy   - 3 distinct items drawn uniformly. Every item at every position
                     has probability 1/K, so the acceptance rate is 1/K.
  * SmartRanker    - deterministic ranking by a pre-fitted score per item, optionally
                     multiplied by `m` when the shopper has affinity for the item:
                         final_i = score_i * (m if affinity[i] > 0 else 1)
                     Top-3 by final_i; ties go to the lower item id.
  * BTSReplica     - imitates the logging policy of the OBD "bts" arm: the item at the
                     row's own position is sampled from the empirical per-(time bucket,
                     position) item frequencies. `prob()` exposes that probability
                     (used for inverse-propensity weighting).

Fitting of scores and frequency tables happens elsewhere (fitting.py). Item ids are
0-based (0..K-1) and positions are 1-based, as in OBD.

Randomness is always seeded from the row (`stable_seed`), so the same row always
gets the same slate, in any process, in any order.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Protocol

import numpy as np
import pandas as pd

N_SLOTS = 3


@dataclass(frozen=True)
class RowContext:
    """Everything a policy may see about one logged row."""
    campaign: str
    row_key: str
    ts: pd.Timestamp                  # tz-aware UTC (naive is treated as UTC)
    position: int                     # 1-based position of the logged item
    affinity: np.ndarray | None       # length K user-item affinity, or None


def stable_seed(*parts: str) -> int:
    """Deterministic 64-bit seed: first 8 bytes of blake2b("|".join(parts)).

    Python's built-in hash() is salted per process, so it cannot be used here.
    """
    digest = hashlib.blake2b("|".join(parts).encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big", signed=False)


class Policy(Protocol):
    """Anything with a name and a slate() method can be replayed."""
    name: str

    def slate(self, row: RowContext) -> tuple[int, int, int]: ...


class RandomPolicy:
    """Uniform random slate of 3 distinct items out of `n_items`."""
    name = "random"

    def __init__(self, n_items: int, salt: str):
        self.n_items = n_items
        self.salt = salt

    def slate(self, row: RowContext) -> tuple[int, int, int]:
        rng = np.random.default_rng(stable_seed(row.row_key, self.salt))
        a, b, c = rng.choice(self.n_items, N_SLOTS, replace=False)
        return int(a), int(b), int(c)


class SmartRanker:
    """Ranks items by fitted score, boosted by `m` for items the shopper has affinity for."""
    name = "smart"

    def __init__(self, scores: np.ndarray, m: float, use_affinity: bool):
        self.scores = np.asarray(scores, dtype=float)
        self.m = float(m)
        self.use_affinity = bool(use_affinity)
        self._ids = np.arange(len(self.scores))
        # Without affinity every row gets the same slate, so compute it once.
        self._static = self._top3(self.scores)

    @classmethod
    def from_artifact(cls, d: dict) -> "SmartRanker":
        """Build from one campaign's entry of artifacts/smart_ranker.json."""
        return cls(np.asarray(d["scores"], dtype=float), float(d["m"]), bool(d["use_affinity"]))

    def _top3(self, final: np.ndarray) -> tuple[int, int, int]:
        # lexsort uses the LAST key as primary: descending score, then ascending item id.
        order = np.lexsort((self._ids, -final))
        return int(order[0]), int(order[1]), int(order[2])

    def slate(self, row: RowContext) -> tuple[int, int, int]:
        if not self.use_affinity or row.affinity is None:
            return self._static
        final = self.scores * np.where(np.asarray(row.affinity) > 0, self.m, 1.0)
        return self._top3(final)


class BTSReplica:
    """Samples the row's own slot from the empirical BTS item distribution of its time bucket.

    `freq[(bucket, position)]` is a length-K probability vector. The other two slots
    are filled with distinct items drawn from that bucket's distributions for those
    positions, renormalised over the items still available (uniform if the table has
    no such (bucket, position) or no mass left). Only the own slot matters for
    acceptance; the fillers just make the slate realistic.
    """
    name = "bts_replica"

    def __init__(self, freq: dict[tuple[pd.Timestamp, int], np.ndarray], bucket_hours: int):
        self.bucket_hours = bucket_hours
        self.freq = {(_utc(b), int(p)): np.asarray(v, dtype=float) for (b, p), v in freq.items()}
        self.n_items = len(next(iter(self.freq.values())))
        # Cumulative sums let us sample the own slot with one searchsorted (fast path).
        self._cdf = {k: np.cumsum(v) for k, v in self.freq.items()}

    @classmethod
    def from_frame(cls, df: pd.DataFrame, n_items: int, bucket_hours: int) -> "BTSReplica":
        """df columns: bucket (UTC hour-floored), position (1-3), item_id, freq (counts or probs)."""
        freq: dict[tuple[pd.Timestamp, int], np.ndarray] = {}
        for (bucket, pos), g in df.groupby(["bucket", "position"], sort=False):
            vec = np.zeros(n_items)
            vec[g["item_id"].to_numpy(dtype=int)] = g["freq"].to_numpy(dtype=float)
            total = vec.sum()
            if total <= 0:
                raise ValueError(f"no frequency mass for bucket={bucket} position={pos}")
            freq[(_utc(bucket), int(pos))] = vec / total      # normalise to sum to 1
        return cls(freq, bucket_hours)

    def _bucket(self, ts: pd.Timestamp) -> pd.Timestamp:
        return _utc(ts).floor(f"{self.bucket_hours}h")

    def _own_key(self, row: RowContext) -> tuple[pd.Timestamp, int]:
        key = (self._bucket(row.ts), int(row.position))
        if key not in self.freq:
            raise KeyError(f"no BTS frequency table for bucket={key[0]} position={key[1]} "
                           f"(row {row.row_key}); the replay must not fall back silently")
        return key

    def prob(self, row: RowContext, item: int) -> float:
        """P(BTS shows `item` at the row's position in the row's time bucket)."""
        return float(self.freq[self._own_key(row)][item])

    def slate(self, row: RowContext) -> tuple[int, int, int]:
        bucket, own_pos = self._own_key(row)
        rng = np.random.default_rng(stable_seed(row.row_key, "bts"))
        cdf = self._cdf[(bucket, own_pos)]
        own = int(min(np.searchsorted(cdf, rng.random() * cdf[-1], side="right"), self.n_items - 1))
        slate = [-1] * N_SLOTS
        slate[own_pos - 1] = own
        taken = [own]
        for pos in (1, 2, 3):
            if pos == own_pos:
                continue
            item = self._filler(bucket, pos, taken, rng)
            slate[pos - 1] = item
            taken.append(item)
        return slate[0], slate[1], slate[2]

    def _filler(self, bucket, pos, taken, rng) -> int:
        """One item for slot `pos`, distinct from `taken`, from the renormalised bucket distribution."""
        mask = np.ones(self.n_items)
        mask[taken] = 0.0
        vec = self.freq.get((bucket, pos))
        p = None if vec is None else vec * mask
        if p is None or p.sum() <= 0:
            p = mask                                           # uniform over remaining items
        return int(rng.choice(self.n_items, p=p / p.sum()))


def _utc(ts) -> pd.Timestamp:
    """Timestamp as tz-aware UTC (naive values are assumed to already be UTC)."""
    ts = pd.Timestamp(ts)
    return ts.tz_localize("UTC") if ts.tzinfo is None else ts.tz_convert("UTC")
