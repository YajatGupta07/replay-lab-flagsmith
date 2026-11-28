"""Tests for replay_lab.fitting: position effects, shrinkage, SmartRanker fit, BTS table, OOS lift."""
import numpy as np
import pandas as pd
import pytest

from replay_lab import config, data
from replay_lab.fitting import (fit_beta_prior, fit_bts_replica, fit_smart, oos_lift,
                                position_multipliers, shrink_m, shrunk_scores, smart_top3_matrix)
from replay_lab.policies import BTSReplica, RowContext, SmartRanker
from tests.fixtures.planted import write_log

K = 8


# ------------------------------------------------------------------ position multipliers
def test_position_multipliers_within_item_exact(tmp_path, monkeypatch):
    monkeypatch.setitem(config.CAMPAIGNS, "all", 2)
    monkeypatch.setattr(config, "PARQUET_DIR", tmp_path / "parquet")
    # (item, position, imps, clicks): item 0 is mostly shown at position 2, item 1 at position 1,
    # which would confound a naive per-position CTR; the within-item formula must not be fooled.
    cells = [(0, 1, 100, 20), (0, 2, 300, 30), (1, 1, 200, 10), (1, 2, 100, 4)]
    rows = [{"ts": "2019-11-24 01:00:00+00:00", "item_id": i, "position": p, "click": int(j < c)}
            for i, p, n, c in cells for j in range(n)]
    write_log("bts", "all", pd.DataFrame(rows))
    mult = position_multipliers(data.connect(), "all", "2019-11-24", "2019-12-01")
    # independent computation: raw_p = sum clicks / sum(imps * ctr_i), then impression-weighted mean 1
    ctr = {0: 50 / 400, 1: 14 / 300}
    raw = {p: sum(c for i, q, n, c in cells if q == p) / sum(n * ctr[i] for i, q, n, c in cells if q == p)
           for p in (1, 2)}
    imps = {p: sum(n for i, q, n, c in cells if q == p) for p in (1, 2)}
    norm = sum(imps[p] * raw[p] for p in (1, 2)) / sum(imps.values())
    assert mult[1] == pytest.approx(raw[1] / norm) and mult[2] == pytest.approx(raw[2] / norm)
    assert mult[3] == pytest.approx(1.0 / norm)               # unseen position: raw 1.0, then scaled
    assert (imps[1] * mult[1] + imps[2] * mult[2]) / 700 == pytest.approx(1.0)


def test_position_multipliers_recover_planted_effect_despite_item_selection(tmp_path, monkeypatch):
    """Position 1 truly has 2x the CTR of position 2, but the strong item sits mostly at position 2."""
    monkeypatch.setitem(config.CAMPAIGNS, "all", 2)
    monkeypatch.setattr(config, "PARQUET_DIR", tmp_path / "parquet")
    # item 0 (base 0.10) shown 200x at pos 2, 50x at pos 1; item 1 (base 0.02) 50x at pos 2, 200x at pos 1
    cells = [(0, 1, 50, 10), (0, 2, 200, 20), (1, 1, 200, 8), (1, 2, 50, 1)]
    rows = [{"ts": "2019-11-24 01:00:00+00:00", "item_id": i, "position": p, "click": int(j < c)}
            for i, p, n, c in cells for j in range(n)]
    write_log("bts", "all", pd.DataFrame(rows))
    mult = position_multipliers(data.connect(), "all", "2019-11-24", "2019-12-01")
    assert mult[1] > mult[2]                                  # naive CTR: pos1 18/250 < pos2 21/250


def test_position_multipliers_average_one_on_fixture(planted):
    con, _ = planted
    mult = position_multipliers(con, "all", config.TRAIN_START, config.TRAIN_END)
    assert set(mult) == {1, 2, 3}
    assert sum(mult.values()) / 3 == pytest.approx(1.0, abs=0.05)   # equal rows per position, no real effect


# ------------------------------------------------------------------ shrinkage
def test_beta_prior_matches_independent_moments():
    clicks = np.array([5.0, 20.0, 1.0, 0.0])
    eff = np.array([1000.0, 2000.0, 500.0, 300.0])
    a, b, fb = fit_beta_prior(clicks, eff)
    r, w = clicks / eff, eff
    mu = (w * r).sum() / w.sum()
    var = (w * (r - mu) ** 2).sum() / w.sum()
    k = mu * (1 - mu) / var - 1
    assert not fb and a == pytest.approx(mu * k) and b == pytest.approx((1 - mu) * k)


def test_beta_prior_degenerate_falls_back():
    a, b, fb = fit_beta_prior(np.array([10.0, 10.0]), np.array([1000.0, 1000.0]))  # zero variance
    assert fb and a + b == pytest.approx(2.0) and a / (a + b) == pytest.approx(0.01)
    a, b, fb = fit_beta_prior(np.zeros(3), np.array([10.0, 10.0, 10.0]))            # no clicks at all
    assert fb and a > 0 and b > 0


def test_shrinkage_pulls_sparse_item_below_dense_item():
    # 30 items at 0.5% over 10k impressions, one item at 100/10_000 (1%), one lucky 1/10 (10%).
    clicks = np.array([50.0] * 30 + [100.0, 1.0])
    eff = np.array([10_000.0] * 31 + [10.0])
    alpha, beta, fallback, scores = shrunk_scores(clicks, eff)     # prior is FITTED, not chosen
    assert not fallback
    assert clicks[-1] / eff[-1] > clicks[-2] / eff[-2]             # raw rates: 1/10 beats 100/10k
    assert scores[-1] < scores[-2]                                  # shrunk scores: reversed
    assert scores[-2] == pytest.approx((100 + alpha) / (10_000 + alpha + beta))


def test_shrink_m_formula():
    # m_aff = (30/100)/(70/1000) = 4.2857; shrink factor 100/2100
    assert shrink_m(100, 30, 1000, 70) == pytest.approx(1 + (30 / 100 / (70 / 1000) - 1) * 100 / 2100)
    assert shrink_m(0, 0, 1000, 70) == 1.0 and shrink_m(100, 30, 1000, 0) == 1.0


# ------------------------------------------------------------------ fit_smart
def test_fit_smart_ranks_planted_item_first(planted):
    con, _ = planted
    art = fit_smart(con, "all", "2019-11-24", "2019-12-01", use_affinity=True)
    assert int(np.argmax(art["scores"])) == 3 and art["m"] > 1.0
    assert len(art["scores"]) == K and art["use_affinity"] is True
    lo, hi = art["m_ci"]
    assert lo <= art["m"] <= hi
    assert art["train_rows"] > 0 and art["train_clicks"] > 0
    assert set(art["pos_mult"]) == {1, 2, 3}
    assert isinstance(art["prior_fallback"], bool)


def test_fit_smart_scores_follow_formula(planted):
    con, fx = planted
    art = fit_smart(con, "all", "2019-11-24", "2019-12-01", use_affinity=False)
    # independent recomputation from the BTS fixture frame only
    fr = fx.frames[("bts", "all")]
    assert art["train_rows"] == len(fr) and art["train_clicks"] == int(fr["click"].sum())
    clicks = fr.groupby("item_id")["click"].sum().reindex(range(K), fill_value=0).to_numpy(float)
    eff = (fr["position"].map(art["pos_mult"]).groupby(fr["item_id"]).sum()
           .reindex(range(K), fill_value=0).to_numpy(float))
    expected = (clicks + art["alpha"]) / (eff + art["alpha"] + art["beta"])
    assert np.allclose(art["scores"], expected)
    assert art["m"] == 1.0 and art["m_ci"] == [1.0, 1.0]


def test_fit_smart_uses_bts_only(planted):
    con, _ = planted
    data.parquet_path("random", "all").unlink()      # the random log is not needed (or read) at all
    art = fit_smart(con, "all", config.TRAIN_START, config.TRAIN_END, use_affinity=True)
    assert int(np.argmax(art["scores"])) == 3


def test_affinity_multiplier_uses_bts_shown_affinity_rows(tmp_path, monkeypatch):
    monkeypatch.setitem(config.CAMPAIGNS, "all", 3)
    monkeypatch.setattr(config, "PARQUET_DIR", tmp_path / "parquet")
    # 100 rows with shown affinity > 0 (30 clicks), 900 without (63 clicks)
    rows = [{"ts": "2019-11-24 01:00:00+00:00", "item_id": i % 3, "position": 1 + i % 3,
             "click": int(i < 30 or 100 <= i < 163), "shown_aff": 1.0 if i < 100 else 0.0}
            for i in range(1000)]
    write_log("bts", "all", pd.DataFrame(rows))
    art = fit_smart(data.connect(), "all", "2019-11-24", "2019-12-01", use_affinity=True)
    assert art["n_aff"] == 100
    assert art["m"] == pytest.approx(shrink_m(100, 30, 900, 63))


def test_fit_smart_artifact_builds_smart_ranker(planted):
    con, _ = planted
    art = fit_smart(con, "all", "2019-11-24", "2019-12-01", use_affinity=True)
    ranker = SmartRanker.from_artifact(art)
    row = RowContext("all", "r0", pd.Timestamp("2019-11-28", tz="UTC"), 1, None)
    assert ranker.slate(row)[0] == 3


def test_fit_smart_never_reads_replay_clicks_without_tag(planted, monkeypatch):
    con, _ = planted
    monkeypatch.setattr("replay_lab.guards.prereg_tagged", lambda *_: False)
    fit_smart(con, "all", config.TRAIN_START, config.TRAIN_END, use_affinity=True)  # no raise


# ------------------------------------------------------------------ vectorised top-3
def test_smart_top3_matrix_matches_smart_ranker_including_ties():
    rng = np.random.default_rng(0)
    scores = np.array([0.5, 0.2, 0.5, 0.2, 0.9, 0.2, 0.5, 0.1])        # many ties
    aff = np.where(rng.random((200, 8)) < 0.3, 1.0, 0.0)
    ranker = SmartRanker(scores, m=2.0, use_affinity=True)
    got = smart_top3_matrix(scores, 2.0, aff)
    for i in range(200):
        row = RowContext("all", str(i), pd.Timestamp("2019-11-26", tz="UTC"), 1, aff[i])
        assert tuple(got[i]) == ranker.slate(row)


# ------------------------------------------------------------------ BTS replica table
@pytest.mark.parametrize("hours", [1, 2])
def test_fit_bts_replica_matches_pandas(planted, hours):
    con, fx = planted
    df = fit_bts_replica(con, config.VAL_START, config.VAL_END, hours)
    assert not df.duplicated(["bucket", "position", "item_id"]).any()
    assert np.allclose(df.groupby(["bucket", "position"])["freq"].sum(), 1.0)
    src = fx.frames[("bts", "all")].copy()
    ts = pd.to_datetime(src["timestamp"], utc=True)
    src["bucket"] = ts.dt.floor(f"{hours}h")
    exp = (src.groupby(["bucket", "position", "item_id"]).size()
           .groupby(level=["bucket", "position"]).transform(lambda s: s / s.sum()))
    got = df.set_index(["bucket", "position", "item_id"])["freq"]
    assert len(got) == len(exp)
    assert np.allclose(got.sort_index().to_numpy(), exp.sort_index().to_numpy())
    # round-trips into the policy and probabilities are the table values
    rep = BTSReplica.from_frame(df, K, hours)
    r0 = df.iloc[0]
    row = RowContext("all", "x", r0["bucket"] + pd.Timedelta(minutes=1), int(r0["position"]), None)
    assert rep.prob(row, int(r0["item_id"])) == pytest.approx(r0["freq"])


# ------------------------------------------------------------------ out-of-sample lift
@pytest.mark.parametrize("use_aff", [True, False])
def test_oos_lift_matches_independent_snips(planted, use_aff):
    con, fx = planted
    res = oos_lift(con, "all", use_affinity=use_aff)
    assert {"v_smart", "v_random", "lift", "lift_ci", "indicative"} <= set(res)
    assert res["indicative"] is True
    art = fit_smart(con, "all", config.TRAIN_START, config.FIT_INNER_END, use_affinity=use_aff)
    ranker = SmartRanker.from_artifact(art)
    fr = fx.frames[("bts", "all")]
    ev = fr[(fr["timestamp"] >= "2019-11-30") & (fr["timestamp"] < "2019-12-01")]
    aff = ev[[f"user-item_affinity_{i}" for i in range(K)]].to_numpy(float)
    inv = 1.0 / np.maximum(ev["propensity_score"].to_numpy(float), 1e-4)
    click = ev["click"].to_numpy(float)
    pi = np.array([ranker.slate(RowContext("all", str(i), pd.Timestamp(r.timestamp), int(r.position),
                                           aff[i]))[int(r.position) - 1] == r.item_id
                   for i, r in enumerate(ev.itertuples(index=False))], float)
    assert res["v_smart"] == pytest.approx((click * pi * inv).sum() / (pi * inv).sum())
    assert res["v_random"] == pytest.approx((click * inv).sum() / inv.sum())   # K cancels
    assert res["lift"] == pytest.approx(res["v_smart"] / res["v_random"] - 1)
    lo, hi = res["lift_ci"]
    assert lo <= hi
    assert pi.sum() > 0


def test_oos_lift_never_touches_random_log(planted):
    con, _ = planted
    data.parquet_path("random", "all").unlink()
    assert oos_lift(con, "all", use_affinity=False)["lift"] is not None


def test_propensity_clipped_below(tmp_path, monkeypatch):
    """A propensity far below 1e-4 must weigh like 1e-4, not blow up."""
    monkeypatch.setitem(config.CAMPAIGNS, "all", 3)
    monkeypatch.setattr(config, "PARQUET_DIR", tmp_path / "parquet")
    rows = []
    for day in range(24, 30):                           # fit days (Nov 24-29): item 0 clearly best
        for j in range(60):
            rows.append({"ts": f"2019-11-{day} 0{j % 9}:00:00+00:00", "item_id": j % 3, "position": 1,
                         "click": int(j % 3 == 0 and j % 2 == 0), "propensity": 0.3})
    for j in range(30):                                 # Nov 30 evaluation rows
        rows.append({"ts": f"2019-11-30 1{j % 9}:00:00+00:00", "item_id": j % 3, "position": 1,
                     "click": int(j == 0), "propensity": 1e-9 if j == 0 else 0.3})
    write_log("bts", "all", pd.DataFrame(rows))
    res = oos_lift(data.connect(), "all", use_affinity=False)
    # smart shows item 0 at position 1; its rows: 10 of 30. Row 0 (click, propensity 1e-9) weighs 1e4.
    inv = np.array([1e4] + [1 / 0.3] * 9)
    assert res["v_smart"] == pytest.approx(1e4 / inv.sum())     # ~0.9970; unclipped would be ~1.0
    assert res["v_smart"] < 0.999
