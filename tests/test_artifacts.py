"""Tests for replay_lab.artifacts: canonical ranker params and their SHA-256."""
import json

import pytest

from replay_lab.artifacts import canonical_ranker_params, ranker_params_sha256


def _art(scores=(0.0123456789, 0.5), m=1.23456789):
    return {"all": {"scores": list(scores), "m": m, "use_affinity": True, "alpha": 3.0, "pos_mult": {1: 1.0}}}


def test_canonical_form_is_compact_sorted_rounded():
    text = canonical_ranker_params(_art())
    assert text == '{"campaigns":{"all":{"m":1.23457,"scores":[0.0123457,0.5],"use_affinity":true}},"version":1}'
    assert json.loads(text)["version"] == 1


def test_sha_deterministic_and_sensitive():
    base = ranker_params_sha256(_art())
    assert base == ranker_params_sha256(_art())
    assert base == ranker_params_sha256(_art(scores=(0.01234567891, 0.5)))     # below 6-digit rounding
    assert base != ranker_params_sha256(_art(scores=(0.0123466, 0.5)))         # beyond rounding
    assert base != ranker_params_sha256(_art(m=1.2346))
    other = _art()
    other["all"]["use_affinity"] = False
    assert base != ranker_params_sha256(other)


def test_size_limit_enforced():
    with pytest.raises(ValueError, match="too large"):
        canonical_ranker_params({"all": {"scores": [0.123456] * 3000, "m": 1.0, "use_affinity": False}})
    real_size = {c: {"scores": [0.00123456] * k, "m": 1.5, "use_affinity": True}
                 for c, k in (("all", 80), ("men", 34), ("women", 46))}
    assert len(canonical_ranker_params(real_size)) < 5000                         # real shape is far below
