"""Tests for replay_lab.policies: determinism, distinctness, marginals, ranking, BTS sampling."""
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest
from scipy.stats import chisquare

from replay_lab.policies import (
    BTSReplica, RandomPolicy, RowContext, SmartRanker, stable_seed,
)

ts0 = pd.Timestamp("2019-11-27 10:15:00", tz="UTC")


def ctx(key="k", pos=1, ts=ts0, aff=None, campaign="x"):
    return RowContext(campaign, key, ts, pos, aff)


# ---- stable_seed ----------------------------------------------------------
def test_stable_seed_is_deterministic_across_processes():
    code = "from replay_lab.policies import stable_seed; print(stable_seed('main-all-7','M'))"
    outs = {subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                           check=True).stdout.strip() for _ in range(2)}
    assert outs == {str(stable_seed("main-all-7", "M"))}
    assert stable_seed("a", "b") != stable_seed("b", "a")
    assert 0 <= stable_seed("a") < 2**64


# ---- RandomPolicy ---------------------------------------------------------
def test_random_policy_deterministic_and_distinct():
    p = RandomPolicy(80, "M"); r = RowContext("all", "main-all-7", ts0, 2, None)
    assert p.name == "random"
    assert p.slate(r) == p.slate(r) and len(set(p.slate(r))) == 3
    assert all(0 <= i < 80 for i in p.slate(r))


def test_random_policy_salt_changes_draws():
    a, b = RandomPolicy(80, "M"), RandomPolicy(80, "N")
    assert [a.slate(ctx(f"k{i}")) for i in range(20)] != [b.slate(ctx(f"k{i}")) for i in range(20)]


def test_random_policy_uniform_marginal():
    p = RandomPolicy(34, "M")
    picks = [p.slate(RowContext("men", f"k{i}", ts0, 1, None))[0] for i in range(200_000)]
    assert chisquare(np.bincount(picks, minlength=34)).pvalue > 1e-3


# ---- SmartRanker ----------------------------------------------------------
def test_smart_ranker_affinity_boost_changes_order():
    # m=20: 0.001*20 = 0.02 beats 0.010. (The brief's m=3 would give 0.003 and could not
    # reorder, since the formula final_i = score_i * m is binding.)
    s = SmartRanker(np.array([0.010, 0.009, 0.001, 0.0005]), m=20.0, use_affinity=True)
    aff = np.array([0, 0, 1, 0])
    assert s.slate(RowContext("x", "k", ts0, 1, aff)) == (2, 0, 1)
    assert SmartRanker(s.scores, 20.0, False).slate(RowContext("x", "k", ts0, 1, aff)) == (0, 1, 2)


def test_smart_ranker_ignores_missing_affinity_and_breaks_ties_by_id():
    s = SmartRanker(np.array([0.1, 0.5, 0.5, 0.5, 0.2]), m=2.0, use_affinity=True)
    assert s.slate(ctx(aff=None)) == (1, 2, 3)
    assert s.name == "smart"


def test_smart_ranker_from_artifact():
    d = {"scores": [0.01, 0.02, 0.03, 0.04], "m": 1.5, "use_affinity": True, "alpha": 1.0}
    s = SmartRanker.from_artifact(d)
    assert s.slate(ctx(aff=np.array([0, 0, 0, 0]))) == (3, 2, 1)
    assert s.m == 1.5 and s.use_affinity is True


def test_smart_ranker_shrinkage_toy_scores():
    # Illustrates the spec toy case: shrunk score of 1/10 sits below that of 100/10000.
    a, b = 10.0, 1990.0   # prior mean 0.5%, strength 2000
    assert (1 + a) / (10 + a + b) < (100 + a) / (10_000 + a + b)
    s = SmartRanker(np.array([(1 + a) / (10 + a + b), (100 + a) / (10_000 + a + b), 0.0]), 1.0, False)
    assert s.slate(ctx())[0] == 1


# ---- BTSReplica -----------------------------------------------------------
def make_bts(bucket_hours=1, n_items=3):
    b = ts0.floor(f"{bucket_hours}h")
    df = pd.DataFrame({
        "bucket": [b, b, b, b, b],
        "position": [1, 1, 1, 2, 2],
        "item_id": [0, 1, 2, 0, 1],
        "freq": [70, 20, 10, 1, 1],       # deliberately unnormalised
    })
    return BTSReplica.from_frame(df, n_items=n_items, bucket_hours=bucket_hours), b


def test_bts_replica_sampling_frequencies():
    bts, _ = make_bts()
    assert bts.name == "bts_replica"
    picks = np.array([bts.slate(ctx(f"r{i}", pos=1))[0] for i in range(50_000)])
    emp = np.bincount(picks, minlength=3) / len(picks)
    assert emp == pytest.approx([0.7, 0.2, 0.1], abs=0.01)


def test_bts_replica_prob_and_normalisation():
    bts, _ = make_bts()
    assert bts.prob(ctx(pos=1), 0) == pytest.approx(0.7)
    assert bts.prob(ctx(pos=2), 2) == 0.0           # absent item
    assert bts.prob(ctx(pos=2), 0) == pytest.approx(0.5)
    # any timestamp inside the same hour maps to the same bucket
    assert bts.prob(ctx(pos=1, ts=ts0 + pd.Timedelta(minutes=30)), 1) == pytest.approx(0.2)


def test_bts_replica_slate_distinct_deterministic_and_own_slot_follows_dist():
    bts, _ = make_bts()
    for i in range(300):
        for pos in (1, 2):
            r = ctx(f"r{i}", pos=pos)
            s = bts.slate(r)
            assert s == bts.slate(r) and len(set(s)) == 3
    # pos 2 has item 2 at zero prob, so the own slot is never item 2
    assert all(bts.slate(ctx(f"q{i}", pos=2))[1] != 2 for i in range(500))


def test_bts_replica_missing_own_bucket_or_position_raises():
    bts, _ = make_bts()
    with pytest.raises(KeyError, match="bucket"):
        bts.slate(ctx(pos=3))                                         # position missing
    with pytest.raises(KeyError, match="bucket"):
        bts.slate(ctx(pos=1, ts=ts0 + pd.Timedelta(hours=5)))         # bucket missing
    with pytest.raises(KeyError):
        bts.prob(ctx(pos=3), 0)


def test_bts_replica_missing_filler_position_falls_back_to_uniform():
    bts, _ = make_bts()
    s = bts.slate(ctx("z", pos=1))       # position 3 has no table -> uniform filler; pos 2 present
    assert len(set(s)) == 3 and set(s) == {0, 1, 2}


def test_bts_replica_two_hour_buckets_and_naive_timestamps():
    b = pd.Timestamp("2019-11-27 10:00:00")          # naive in frame -> treated as UTC
    df = pd.DataFrame({"bucket": [b] * 3, "position": [1] * 3, "item_id": [0, 1, 2],
                       "freq": [1, 1, 2]})
    bts = BTSReplica.from_frame(df, 3, 2)
    r = ctx(pos=1, ts=pd.Timestamp("2019-11-27 11:59:00", tz="UTC"))
    assert bts.prob(r, 2) == pytest.approx(0.5)
    with pytest.raises(KeyError):
        bts.prob(ctx(pos=1, ts=pd.Timestamp("2019-11-27 12:00:00", tz="UTC")), 2)
