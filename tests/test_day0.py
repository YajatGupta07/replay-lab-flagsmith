"""Tests for replay_lab.day0: checks D1-D8 (spec 5.4)."""
import pandas as pd
import pytest

from replay_lab import config, day0
from tests.fixtures.planted import write_log


@pytest.fixture
def small(tmp_path, monkeypatch):
    """K=3 campaign 'all' with an empty parquet dir; tests write their own logs."""
    monkeypatch.setitem(config.CAMPAIGNS, "all", 3)
    monkeypatch.setattr(config, "PARQUET_DIR", tmp_path / "parquet")
    from replay_lab import data
    return data.connect()


def _by_id(results):
    return {r["id"]: r for r in results}


def test_day0_never_reads_replay_clicks(con_with_fixture, monkeypatch):
    monkeypatch.setattr("replay_lab.guards.prereg_tagged", lambda *_: False)
    results = day0.run_day0(con_with_fixture)            # must not raise PreregRequired
    assert {r["id"] for r in results} == {f"D{i}" for i in range(1, 10)}
    assert all(set(r) >= {"id", "passed", "detail"} for r in results)


def test_day0_on_fixture_reports_row_count_failure_gracefully(con_with_fixture):
    res = _by_id(day0.run_day0(con_with_fixture))
    assert res["D1"]["passed"] is False                  # 210 rows vs ~1.37M expected
    assert res["D2"]["passed"] is True                   # fixture random propensity is exactly 1/80
    assert res["D4"]["detail"]["counts"]["all"] > 0
    rec = day0.recommendations(list(res.values()))
    assert set(rec) == {"use_affinity", "bucket_hours"}


def test_d1_within_three_percent(small, monkeypatch):
    rows = pd.DataFrame({"ts": ["2019-11-24 01:00:00+00:00"] * 100, "item_id": 0, "position": 1,
                         "click": 0})
    write_log("random", "all", rows)
    monkeypatch.setattr(day0, "EXPECTED_ROWS", {("random", "all"): 102})   # 1.96% off
    assert day0.check_d1(small)["passed"] is True
    monkeypatch.setattr(day0, "EXPECTED_ROWS", {("random", "all"): 110})   # 9.1% off
    assert day0.check_d1(small)["passed"] is False
    monkeypatch.setattr(day0, "EXPECTED_ROWS", {("bts", "all"): 100})      # file missing
    d1 = day0.check_d1(small)
    assert d1["passed"] is False and "missing" in str(d1["detail"])


def test_d2_detects_nonconstant_propensity(small):
    rows = pd.DataFrame({"ts": ["2019-11-24 01:00:00+00:00"] * 4, "item_id": [0, 1, 2, 0],
                         "position": 1, "click": 0, "propensity": [1 / 3, 1 / 3, 1 / 3, 0.5]})
    write_log("random", "all", rows)
    d2 = day0.check_d2(small)
    assert d2["passed"] is False and "rejection" in d2["detail"]["action"]


def test_d3_time_coverage(small):
    rows = pd.DataFrame({"ts": ["2019-11-24 00:00:30+00:00", "2019-11-30 23:59:30+00:00"],
                         "item_id": 0, "position": 1, "click": 0})
    write_log("random", "all", rows)
    assert day0.check_d3(small)["passed"] is True
    rows.loc[1, "ts"] = "2019-11-29 12:00:00+00:00"
    write_log("random", "all", rows)
    assert day0.check_d3(small)["passed"] is False


def test_d4_counts_replay_rows(small):
    rows = pd.DataFrame({"ts": ["2019-11-23 23:59:59+00:00", "2019-11-24 00:00:00+00:00",
                                "2019-11-30 23:00:00+00:00", "2019-12-01 00:00:00+00:00"],
                         "item_id": 0, "position": 1, "click": 0})
    write_log("random", "all", rows)
    d4 = day0.check_d4(small)
    assert d4["detail"]["counts"] == {"all": 2}              # full week [Nov 24, Dec 1)
    assert d4["detail"]["expected_n_per_arm"] == pytest.approx(2 / 3 / 2)   # rows / K / 2


def test_d5_affinity_share_on_bts(small):
    ts = ["2019-11-25 10:00:00+00:00"] * 10
    write_log("bts", "all", pd.DataFrame({"ts": ts, "item_id": 0, "position": 1, "click": 0,
                                          "shown_aff": [1.0] * 3 + [0.0] * 7}))
    d5 = day0.check_d5(small)
    assert d5["detail"]["share"]["all"] == pytest.approx(0.3) and d5["passed"] is True


def _bts_week(rates, ctrs, n=20):
    """7 days of BTS rows; day d has round(rates[d]*n) rows with shown affinity, CTR among them ctrs[d]."""
    rows = []
    for d in range(7):
        n_aff = round(rates[d] * n)
        n_clk = round(ctrs[d] * n_aff)
        for i in range(n):
            rows.append({"ts": f"2019-11-{24 + d} 10:00:00+00:00", "item_id": 1, "position": 1,
                         "click": int(i < n_clk), "shown_aff": 1.0 if i < n_aff else 0.0})
    return pd.DataFrame(rows)


FLAT = [0.5] * 7
RISING = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7]


def test_d6_flags_rising_affinity_rate(small):
    write_log("bts", "all", _bts_week(RISING, FLAT))
    d6 = day0.check_d6(small)
    c = d6["detail"]["by_campaign"]["all"]
    assert d6["passed"] is False and d6["detail"]["use_affinity"] is False
    assert c["aff_rate"]["leakage"] is True and c["aff_rate"]["rho"] == pytest.approx(1.0)
    assert c["ctr_given_aff"]["leakage"] is False


def test_d6_flags_rising_ctr_given_affinity(small):
    write_log("bts", "all", _bts_week(FLAT, [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7], n=40))
    d6 = day0.check_d6(small)
    c = d6["detail"]["by_campaign"]["all"]
    assert c["ctr_given_aff"]["leakage"] is True and c["aff_rate"]["leakage"] is False
    assert d6["detail"]["use_affinity"] is False


def test_d6_ignores_flat_small_rise_or_nonmonotone(small):
    write_log("bts", "all", _bts_week(FLAT, [0.5] * 7))
    assert day0.check_d6(small)["detail"]["use_affinity"] is True
    # monotone but only +10% overall
    write_log("bts", "all", _bts_week([0.50, 0.50, 0.51, 0.52, 0.53, 0.54, 0.55], FLAT, n=100))
    assert day0.check_d6(small)["detail"]["use_affinity"] is True
    # big rise but not monotone
    write_log("bts", "all", _bts_week([0.1, 0.7, 0.2, 0.6, 0.3, 0.5, 0.4], FLAT))
    assert day0.check_d6(small)["detail"]["use_affinity"] is True


def _bts_grid(rows_per_cell):
    start = pd.Timestamp(config.VAL_START, tz="UTC")
    rows = [{"ts": start + pd.Timedelta(hours=h, minutes=5), "item_id": 0, "position": p, "click": 0}
            for h in range(168) for p in (1, 2, 3) for _ in range(rows_per_cell)]
    return pd.DataFrame(rows)


def test_d8_bucket_recommendation(small, monkeypatch):
    write_log("bts", "all", _bts_grid(4))
    monkeypatch.setattr(day0, "MIN_BUCKET_ROWS", 4)
    d8 = day0.check_d8(small)
    assert d8["passed"] is True and d8["detail"]["bucket_hours"] == 1
    assert d8["detail"]["min_rows_per_bucket"] == 4
    monkeypatch.setattr(day0, "MIN_BUCKET_ROWS", 5)
    d8 = day0.check_d8(small)
    assert d8["passed"] is False and d8["detail"]["bucket_hours"] == 2
    assert d8["detail"]["min_rows_per_2h_bucket"] == 8


def test_d7_bts_ctr_sanity(small):
    rows = pd.DataFrame({"ts": ["2019-11-25 10:00:00+00:00"] * 1000, "item_id": 0, "position": 1,
                         "click": [1] * 5 + [0] * 995})
    write_log("bts", "all", rows)
    d7 = day0.check_d7(small)
    assert d7["detail"]["bts_ctr"]["all"] == pytest.approx(0.005) and d7["passed"] is True


def test_day0_reads_no_random_clicks_at_all(small, monkeypatch):
    """Random-log click columns must never be requested, even inside the old train days."""
    from replay_lab import data
    seen = []
    real = data.load_window

    def spy(con, policy, campaign, start, end, columns, allow_replay_clicks=False, ordered=True):
        seen.append((policy, tuple(columns)))
        return real(con, policy, campaign, start, end, columns, allow_replay_clicks, ordered)
    monkeypatch.setattr(data, "load_window", spy)
    monkeypatch.setattr("replay_lab.guards.prereg_tagged", lambda *_: False)
    write_log("random", "all", pd.DataFrame({"ts": ["2019-11-25 10:00:00+00:00"] * 3, "item_id": 0,
                                             "position": 1, "click": 1}))
    write_log("bts", "all", pd.DataFrame({"ts": ["2019-11-25 10:00:00+00:00"] * 3, "item_id": 0,
                                          "position": 1, "click": 1}))
    day0.run_day0(small)
    assert not [s for s in seen if s[0] == "random" and "click" in s[1]]
    assert any(s[0] == "bts" and "click" in s[1] for s in seen)


def test_d6_day_without_affinity_rows_is_dropped_not_zero(small):
    # day 4 has no affinity rows at all: its CTR-given-affinity is undefined, not 0.
    rates = [0.5, 0.5, 0.5, 0.0, 0.5, 0.5, 0.5]
    df = _bts_week(rates, [0.5] * 7)
    write_log("bts", "all", df)
    c = day0.check_d6(small)["detail"]["by_campaign"]["all"]["ctr_given_aff"]
    assert len(c["daily"]) == 6 and c["leakage"] is False and c["rise"] == pytest.approx(0.0)


def test_d9_row_id_unique_per_file(small):
    """Identities are `<run>-<campaign>-<row_id>`: a repeated row_id would merge two impressions."""
    rows = pd.DataFrame({"ts": ["2019-11-24 01:00:00+00:00"] * 3, "item_id": 0, "position": 1, "click": 0})
    write_log("random", "all", rows)
    d9 = day0.check_d9(small)
    assert d9["passed"] is True and d9["detail"]["files"]["random/all"] == {"rows": 3, "duplicate_row_ids": 0}
    write_log("random", "all", rows.assign(row_id=[0, 1, 1]))
    d9 = day0.check_d9(small)
    assert d9["passed"] is False and d9["detail"]["files"]["random/all"]["duplicate_row_ids"] == 1


def test_d9_reads_no_clicks(small, monkeypatch):
    rows = pd.DataFrame({"ts": ["2019-11-24 01:00:00+00:00"] * 2, "item_id": 0, "position": 1, "click": 0})
    write_log("random", "all", rows)
    seen = []
    orig = day0._q
    monkeypatch.setattr(day0, "_q", lambda con, sql, *p: seen.append(sql) or orig(con, sql, *p))
    day0.check_d9(small)
    assert seen and not any("click" in q for q in seen)
