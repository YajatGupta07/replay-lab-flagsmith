"""Fit the SmartRanker per campaign, the BTS replica table and the out-of-sample lift.

Usage: uv run python scripts/03_fit_smart.py [--use-affinity | --no-use-affinity] [--bucket-hours N]
Defaults for `use_affinity` and `bucket_hours` come from artifacts/day0.json (run script 02
first); flags override them. BTS log only (amendment 1, A1/A3). Writes:
  artifacts/smart_ranker.json     {campaign: artifact}   (its SHA-256 goes into PREREG)
  artifacts/bts_replica_meta.json bucket_hours, window and row counts
  data/derived/bts_hourly_dist.parquet
  artifacts/oos_lift.json         per-campaign and pooled out-of-sample SNIPS lift (INDICATIVE only)
The pooled estimate weights each campaign by its expected accepted replay rows (rows / K,
from random-log row counts only).
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from replay_lab import config, data, day0, fitting  # noqa: E402
from replay_lab.artifacts import read_json, write_json  # noqa: E402


def main(argv=None) -> dict:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--use-affinity", action=argparse.BooleanOptionalAction, default=None)
    ap.add_argument("--bucket-hours", type=int, default=None)
    args = ap.parse_args(argv)
    day0_path = config.ARTIFACTS_DIR / "day0.json"
    if (args.use_affinity is None or args.bucket_hours is None) and not day0_path.exists():
        sys.exit("artifacts/day0.json not found: run scripts/02_day0_checks.py first "
                 "or pass --use-affinity/--no-use-affinity and --bucket-hours")
    rec = read_json(day0_path)["recommendations"] if day0_path.exists() else {}
    use_affinity = rec.get("use_affinity") if args.use_affinity is None else args.use_affinity
    bucket_hours = rec.get("bucket_hours") if args.bucket_hours is None else args.bucket_hours

    con = data.connect()
    campaigns = data.available_campaigns("bts")
    smart = {c: fitting.fit_smart(con, c, config.TRAIN_START, config.TRAIN_END, use_affinity)
             for c in campaigns}
    write_json(config.ARTIFACTS_DIR / "smart_ranker.json", smart)
    for c, a in smart.items():
        print(f"{c}: top item {max(range(len(a['scores'])), key=a['scores'].__getitem__)}, "
              f"m={a['m']:.3f}, prior_fallback={a['prior_fallback']}, rows={a['train_rows']:,}")

    weights = {c: n / config.CAMPAIGNS[c] for c, n in day0.replay_row_counts(con).items() if c in smart}
    oos = fitting.oos_lift_all(con, {c: use_affinity for c in campaigns}, weights)
    write_json(config.ARTIFACTS_DIR / "oos_lift.json", {**oos, "weights": weights})
    print(f"pooled out-of-sample lift (indicative): {oos['pooled']['lift']:+.1%} "
          f"(CI {oos['pooled']['lift_ci'][0]:+.1%}..{oos['pooled']['lift_ci'][1]:+.1%})")

    if "all" in campaigns:
        table = fitting.fit_bts_replica(con, config.VAL_START, config.VAL_END, bucket_hours)
        out = config.DERIVED_DIR / "bts_hourly_dist.parquet"
        out.parent.mkdir(parents=True, exist_ok=True)
        table.to_parquet(out, index=False)
        write_json(config.ARTIFACTS_DIR / "bts_replica_meta.json", {
            "bucket_hours": bucket_hours, "window": [config.VAL_START, config.VAL_END],
            "bts_rows": int(table["n"].sum()), "table_rows": len(table),
            "buckets": int(table["bucket"].nunique()), "parquet": out.name})  # bare name: artifacts are public, no local paths
        print(f"BTS table: {len(table):,} rows, {bucket_hours}-hour buckets -> {out}")
    return {"smart": smart, "oos": oos}


if __name__ == "__main__":
    main()
