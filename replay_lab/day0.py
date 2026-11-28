"""Day-0 data checks D1-D9 (spec 5.4 as amended by amendment 1). Each returns {id, passed, detail}.

The whole random log is replay data (A1/A2): NO check reads a random-log `click`. D2 uses
propensity, D3 timestamps, D4 counts. Click/affinity statistics (D5-D7) use the BTS (training)
log. Heavy work is DuckDB SQL. A missing Parquet file never raises: D1 reports it and the other
checks skip that campaign.

Checks
------
D1  row count of each file within 3% of the paper's count (EXPECTED_ROWS)
D2  random-policy propensity equals 1/K, per campaign and position (min and max)
D3  timestamps start within one hour of Nov 24 00:00 UTC and end within one hour of Dec 1
    00:00 UTC (the validation window), with nothing outside it
D4  random replay-window row counts per campaign; expected accepted rows per arm = rows / K / 2
D5  share of BTS train-window rows with any affinity > 0; flagged below 2%
D6  affinity leakage on the BTS log over the 7 days: two daily series, (a) the rate of
    aff_{shown item} > 0 and (b) the CTR among rows with aff_{shown item} > 0. A series leaks if
    Spearman rho > 0.8 AND (last day / first day - 1) > 20%. If either leaks (in any campaign),
    use_affinity = False
D7  BTS train-window CTR per campaign, within a factor 2 of the paper (0.50/0.67/0.64%): a
    sanity check
D8  BTS (campaign all) rows per (hour, position) over the validation window; if the smallest
    cell has fewer than MIN_BUCKET_ROWS rows, recommend bucket_hours = 2
D9  row_id is unique within each (policy, campaign) file: count(*) - count(DISTINCT row_id) == 0.
    Identities are `<run>-<campaign>-<row_id>`, so a repeated row_id would merge two impressions
    into one Flagsmith identity (a silent n mismatch). Count-only, so allowed before the tag.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from replay_lab import config, data
from replay_lab.fitting import shown_affinity_sql

EXPECTED_ROWS = {("random", "all"): 1_374_327, ("random", "men"): 452_949,
                 ("random", "women"): 864_585, ("bts", "all"): 12_170_000,
                 ("bts", "men"): 4_077_727, ("bts", "women"): 7_765_497}
ROW_TOLERANCE = 0.03
PROPENSITY_RTOL = 1e-6
COVERAGE_SLACK = pd.Timedelta(hours=1)
MIN_AFFINITY_SHARE = 0.02
LEAK_RHO, LEAK_RISE = 0.8, 0.20
PAPER_CTR = {"all": 0.0050, "men": 0.0067, "women": 0.0064}          # BTS (D7 sanity check)
# Published random-policy CTRs. Random-log clicks are locked until the prereg tag, so these
# stand in for the control CTR p_c in the power calculation.
PAPER_RANDOM_CTR = {"all": 0.0035, "men": 0.0051, "women": 0.0048}
CTR_FACTOR = 2.0
MIN_BUCKET_ROWS = 1000


def _result(check_id: str, passed: bool, detail: dict) -> dict:
    return {"id": check_id, "passed": bool(passed), "detail": detail}


def _q(con, sql: str, *params) -> pd.DataFrame:
    return con.execute(sql, list(params)).fetchdf()


def _random_campaigns() -> list[str]:
    return data.available_campaigns("random")


# ------------------------------------------------------------------ D1
def check_d1(con) -> dict:
    files, ok = {}, True
    for (policy, campaign), expected in EXPECTED_ROWS.items():
        path = data.parquet_path(policy, campaign)
        key = f"{policy}/{campaign}"
        if not path.exists():
            files[key] = {"status": "missing", "expected": expected}
            ok = False
            continue
        rows = int(_q(con, "SELECT count(*) n FROM read_parquet(?)", str(path))["n"][0])
        rel = rows / expected - 1
        good = abs(rel) <= ROW_TOLERANCE
        files[key] = {"status": "ok" if good else "off", "rows": rows, "expected": expected,
                      "rel_diff": rel}
        ok &= good
    return _result("D1", ok, {"tolerance": ROW_TOLERANCE, "files": files})


# ------------------------------------------------------------------ D2
def check_d2(con) -> dict:
    cells, ok = [], True
    for c in _random_campaigns():
        k = config.CAMPAIGNS[c]
        df = _q(con, "SELECT position, min(propensity) lo, max(propensity) hi, count(*) n "
                     "FROM read_parquet(?) GROUP BY position ORDER BY position",
                str(data.parquet_path("random", c)))
        for r in df.itertuples():
            good = (abs(r.lo - 1 / k) <= PROPENSITY_RTOL / k) and (abs(r.hi - 1 / k) <= PROPENSITY_RTOL / k)
            cells.append({"campaign": c, "position": int(r.position), "min": r.lo, "max": r.hi,
                          "expected": 1 / k, "ok": bool(good)})
            ok &= good
    detail = {"cells": cells}
    if not ok:
        detail["action"] = ("propensity is not constant 1/K: switch to rejection sampling with "
                            "acceptance (1/K)/propensity capped at 1 and update the tests")
    return _result("D2", ok and bool(cells), detail)


# ------------------------------------------------------------------ D3
def check_d3(con) -> dict:
    lo_ok, hi_ok = pd.Timestamp(config.VAL_START, tz="UTC"), pd.Timestamp(config.VAL_END, tz="UTC")
    files, ok = {}, True
    for policy in ("random", "bts"):
        for c in data.available_campaigns(policy):
            df = _q(con, "SELECT min(ts) lo, max(ts) hi FROM read_parquet(?)",
                    str(data.parquet_path(policy, c)))
            lo, hi = pd.Timestamp(df["lo"][0]), pd.Timestamp(df["hi"][0])
            good = (lo_ok <= lo < lo_ok + COVERAGE_SLACK) and (hi_ok - COVERAGE_SLACK <= hi < hi_ok)
            files[f"{policy}/{c}"] = {"min_ts": str(lo), "max_ts": str(hi), "ok": bool(good)}
            ok &= good
    return _result("D3", ok and bool(files), {"expected": [config.VAL_START, config.VAL_END],
                                              "files": files})


# ------------------------------------------------------------------ D4
def replay_row_counts(con) -> dict[str, int]:
    """Random-policy rows in the replay window per campaign (timestamps only, no clicks)."""
    out = {}
    for c in _random_campaigns():
        rel = data.load_window(con, "random", c, config.REPLAY_START, config.REPLAY_END, ["ts"], ordered=False)
        out[c] = int(rel.query("w", "SELECT count(*) FROM w").fetchall()[0][0])
    return out


def check_d4(con) -> dict:
    counts = replay_row_counts(con)
    n_arm = sum(n / config.CAMPAIGNS[c] / 2 for c, n in counts.items())
    return _result("D4", bool(counts) and all(n > 0 for n in counts.values()),
                   {"counts": counts, "expected_n_per_arm": n_arm})


# ------------------------------------------------------------------ D5
def _bts_campaigns() -> list[str]:
    return data.available_campaigns("bts")


def check_d5(con) -> dict:
    share = {}
    for c in _bts_campaigns():
        cols = data.affinity_columns(c)
        rel = data.load_window(con, "bts", c, config.TRAIN_START, config.TRAIN_END, cols, ordered=False)
        any_aff = f"greatest({', '.join(cols)}) > 0"
        share[c] = float(rel.query("w", f"SELECT avg(({any_aff})::INT) FROM w").fetchall()[0][0] or 0)
    ok = bool(share) and all(s >= MIN_AFFINITY_SHARE for s in share.values())
    return _result("D5", ok, {"share": share, "min_share": MIN_AFFINITY_SHARE,
                              "note": "below the minimum the affinity boost will matter little"})


# ------------------------------------------------------------------ D6
def _trend(values: list[float]) -> dict:
    """Spearman rho over the days and the last/first rise; leakage = rho > 0.8 and rise > 20%."""
    rho = float("nan")
    if len(values) >= 3 and len(set(values)) > 1:
        rho = float(spearmanr(range(len(values)), values).statistic)
    rise = float("nan")
    if len(values) >= 2:
        rise = (values[-1] / values[0] - 1) if values[0] > 0 else (float("inf") if values[-1] > 0 else 0.0)
    return {"daily": values, "rho": rho, "rise": rise, "leakage": bool(rho > LEAK_RHO and rise > LEAK_RISE)}


def check_d6(con) -> dict:
    by_campaign, leak = {}, False
    for c in _bts_campaigns():
        cols = ["ts", "item_id", "click", *data.affinity_columns(c)]
        rel = data.load_window(con, "bts", c, config.TRAIN_START, config.TRAIN_END, cols, ordered=False)
        a = f"(({shown_affinity_sql(c)}) > 0)"
        daily = rel.query("w", f"SELECT date_trunc('day', ts) d, avg({a}::INT) rate, "
                               f"sum({a}::INT * click) / nullif(sum({a}::INT), 0) ctr_aff "
                               f"FROM w GROUP BY d ORDER BY d").fetchdf()
        rate = _trend(daily["rate"].astype(float).tolist())
        ctr = _trend(daily["ctr_aff"].dropna().astype(float).tolist())   # days without affinity rows have no CTR
        by_campaign[c] = {"aff_rate": rate, "ctr_given_aff": ctr}
        leak |= rate["leakage"] or ctr["leakage"]
    return _result("D6", not leak, {"by_campaign": by_campaign, "use_affinity": not leak,
                                    "rule": f"rho > {LEAK_RHO} and rise > {LEAK_RISE:.0%}, "
                                            "either series, BTS log"})


# ------------------------------------------------------------------ D7
def train_ctr(con) -> dict[str, float]:
    """Mean click of the BTS (training) log over the train window, per campaign."""
    out = {}
    for c in _bts_campaigns():
        rel = data.load_window(con, "bts", c, config.TRAIN_START, config.TRAIN_END, ["click"], ordered=False)
        out[c] = float(rel.query("w", "SELECT avg(click) FROM w").fetchall()[0][0])
    return out


def check_d7(con) -> dict:
    ctr = train_ctr(con)
    ok = bool(ctr) and all(PAPER_CTR[c] / CTR_FACTOR <= v <= PAPER_CTR[c] * CTR_FACTOR
                           for c, v in ctr.items())
    return _result("D7", ok, {"bts_ctr": ctr, "paper": PAPER_CTR, "factor": CTR_FACTOR})


# ------------------------------------------------------------------ D8
def check_d8(con) -> dict:
    if not data.parquet_path("bts", "all").exists():
        return _result("D8", False, {"bucket_hours": 1, "status": "bts/all missing"})
    rel = data.load_window(con, "bts", "all", config.VAL_START, config.VAL_END,
                           ["ts", "item_id", "position"], ordered=False)
    out = {}
    for hours in (1, 2):
        secs = hours * 3600
        v0 = int(pd.Timestamp(config.VAL_START, tz="UTC").timestamp())
        v1 = int(pd.Timestamp(config.VAL_END, tz="UTC").timestamp())
        df = rel.query("w", f"""
            WITH grid AS (
              SELECT b AS bucket, p AS position
              FROM (SELECT unnest(range({v0}, {v1}, {secs})) AS b) CROSS JOIN
                   (SELECT unnest([1, 2, 3]) AS p)),
            cnt AS (
              SELECT floor(epoch(ts) / {secs})::BIGINT * {secs} AS bucket, position::INT AS position,
                     count(*) AS n, count(DISTINCT item_id) AS items FROM w GROUP BY ALL)
            SELECT g.bucket, g.position, coalesce(c.n, 0) AS n, coalesce(c.items, 0) AS items
            FROM grid g LEFT JOIN cnt c USING (bucket, position)""").fetchdf()
        out[hours] = {"min_rows": int(df["n"].min()), "min_items": int(df["items"].min()),
                      "median_items": float(df["items"].median()), "cells": len(df)}
    ok = out[1]["min_rows"] >= MIN_BUCKET_ROWS
    detail = {"bucket_hours": 1 if ok else 2, "min_rows_per_bucket": out[1]["min_rows"],
              "min_rows_per_2h_bucket": out[2]["min_rows"], "distinct_items_per_cell": {
                  "min": out[1]["min_items"], "median": out[1]["median_items"]},
              "threshold": MIN_BUCKET_ROWS, "cells": out[1]["cells"]}
    if not ok and out[2]["min_rows"] < MIN_BUCKET_ROWS:
        detail["warning"] = "even 2-hour buckets fall below the threshold"
    return _result("D8", ok, detail)


# ------------------------------------------------------------------ D9
def check_d9(con) -> dict:
    files, ok = {}, True
    for policy in ("random", "bts"):
        for c in data.available_campaigns(policy):
            df = _q(con, "SELECT count(*) n, count(DISTINCT row_id) u FROM read_parquet(?)",
                    str(data.parquet_path(policy, c)))
            n, dup = int(df["n"][0]), int(df["n"][0] - df["u"][0])
            files[f"{policy}/{c}"] = {"rows": n, "duplicate_row_ids": dup}
            ok &= dup == 0
    return _result("D9", ok and bool(files), {"files": files})


# ------------------------------------------------------------------ driver
def run_day0(con) -> list[dict]:
    """Run D1-D9 in order and return their results."""
    return [check_d1(con), check_d2(con), check_d3(con), check_d4(con),
            check_d5(con), check_d6(con), check_d7(con), check_d8(con), check_d9(con)]


def recommendations(results: list[dict]) -> dict:
    """use_affinity from D6 and bucket_hours from D8."""
    by_id = {r["id"]: r for r in results}
    return {"use_affinity": bool(by_id["D6"]["detail"]["use_affinity"]),
            "bucket_hours": int(by_id["D8"]["detail"]["bucket_hours"])}
