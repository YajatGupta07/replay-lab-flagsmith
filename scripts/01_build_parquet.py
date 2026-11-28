"""Extract the OBD CSVs from the zip and convert all six data files plus item context to Parquet.

Usage: uv run python scripts/01_build_parquet.py [path/to/open_bandit_dataset.zip]
Writes data/parquet/{policy}_{campaign}.parquet and item_context_{policy}_{campaign}.parquet,
and records each file's row_count (and the paper's expected count) in artifacts/data_manifest.json.
Any value that fails to parse aborts the build (nothing is dropped silently).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from replay_lab import config, data  # noqa: E402

# Paper counts (spec 5.2); bts/all is approximate (third party reports 12,357,200).
EXPECTED = {("random", "all"): 1_374_327, ("random", "men"): 452_949,
            ("random", "women"): 864_585, ("bts", "all"): 12_170_000,
            ("bts", "men"): 4_077_727, ("bts", "women"): 7_765_497}


def main() -> None:
    zip_path = Path(sys.argv[1]) if len(sys.argv) > 1 else config.RAW_DIR / "open_bandit_dataset.zip"
    csvs = data.extract_csvs(zip_path, config.RAW_DIR / "csv")
    for policy in ("random", "bts"):
        for campaign in config.CAMPAIGNS:
            n = data.csv_to_parquet(csvs[(policy, campaign)], data.parquet_path(policy, campaign),
                                    policy, campaign)
            data.item_context_to_parquet(csvs[("item_context", f"{policy}_{campaign}")],
                                         data.item_context_path(policy, campaign))
            data.update_manifest("parquet", {f"{policy}_{campaign}": {
                "row_count": n, "expected_approx": EXPECTED[(policy, campaign)]}})
            print(f"{policy}/{campaign}: {n:,} rows (paper: ~{EXPECTED[(policy, campaign)]:,})")


if __name__ == "__main__":
    main()
