"""Tiny helpers for reading/writing the JSON artifacts under artifacts/.

`write_json` is deterministic (sorted keys, 2-space indent, trailing newline) so that the
SHA-256 of an artifact is reproducible, converts numpy scalars/arrays to plain Python and
writes NaN/inf as null (they are not valid JSON).
"""
import hashlib
import json
import math
from pathlib import Path

import numpy as np


def _clean(x):
    if isinstance(x, dict):
        return {str(k): _clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_clean(v) for v in x]
    if isinstance(x, np.ndarray):
        return _clean(x.tolist())
    if isinstance(x, np.generic):
        return _clean(x.item())
    if isinstance(x, float) and not math.isfinite(x):
        return None
    return x


def write_json(path: Path, obj) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(_clean(obj), indent=2, sort_keys=True) + "\n")
    return path


def read_json(path: Path):
    return json.loads(Path(path).read_text())


def sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


RANKER_PARAMS_MAX_BYTES = 20_000
_SHA_FIELD_ALLOWANCE = 100          # room for the `"sha256": "<64 hex>",` field Task 7 adds


def _round6(x: float) -> float:
    return float(f"{x:.6g}")


def canonical_ranker_params(artifact: dict) -> str:
    """Canonical JSON of the ranker parameters (amendment 1, E), the text whose SHA-256 is recorded.

    `artifact` is artifacts/smart_ranker.json ({campaign: {scores, m, use_affinity, ...}}).
    Scores and m are rounded to 6 significant digits; keys sorted; compact separators.
    Raises ValueError if the text (plus the sha256 field added later) exceeds 20,000 bytes.
    """
    body = {"version": 1, "campaigns": {c: {"scores": [_round6(x) for x in a["scores"]],
                                            "m": _round6(a["m"]), "use_affinity": bool(a["use_affinity"])}
                                        for c, a in artifact.items()}}
    text = json.dumps(body, sort_keys=True, separators=(",", ":"))
    if len(text.encode()) + _SHA_FIELD_ALLOWANCE > RANKER_PARAMS_MAX_BYTES:
        raise ValueError(f"ranker params too large: {len(text.encode())} bytes")
    return text


def ranker_params_sha256(artifact: dict) -> str:
    return hashlib.sha256(canonical_ranker_params(artifact).encode()).hexdigest()
