"""Run Day-0 checks D1-D9 (spec 5.4), print PASS/FAIL and write artifacts/day0.json.

Usage: uv run python scripts/02_day0_checks.py
Never reads replay-window clicks. The JSON holds the per-check results plus the two
recommendations later steps consume: `use_affinity` (from D6) and `bucket_hours` (from D8).
A FAIL is reported, not raised: read the detail and decide (spec 5.4 "If it fails").
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from replay_lab import config, data, day0  # noqa: E402
from replay_lab.artifacts import write_json  # noqa: E402


def main() -> dict:
    con = data.connect()
    results = day0.run_day0(con)
    rec = day0.recommendations(results)
    out = {"checks": results, "recommendations": rec}
    path = write_json(config.ARTIFACTS_DIR / "day0.json", out)
    for r in results:
        print(f"{r['id']}: {'PASS' if r['passed'] else 'FAIL'}")
    print(f"recommendations: {rec}")
    print(f"wrote {path}")
    return out


if __name__ == "__main__":
    main()
