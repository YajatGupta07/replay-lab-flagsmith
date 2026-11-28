"""Download the Open Bandit Dataset zip (412,931,917 bytes) to data/raw/. Asks before downloading.

Usage: uv run python scripts/00_download_data.py
Resumable: re-running continues a partial download. Records the SHA-256 in
artifacts/data_manifest.json. Requires >= 20 GB free disk (extracted data is ~11.75 GB).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from replay_lab import config, data  # noqa: E402

URL = "https://research.zozo.com/data_release/open_bandit_dataset.zip"
SIZE_BYTES = 412_931_917


def main() -> None:
    dest = config.RAW_DIR / "open_bandit_dataset.zip"
    print(f"Source:      {URL}\nDestination: {dest}\nSize:        {SIZE_BYTES / 1e6:.0f} MB "
          f"(about 11.75 GB once extracted)")
    if input("Proceed? [y/N] ").strip().lower() != "y":
        print("Aborted; nothing downloaded.")
        return
    path = data.download_zip(URL, dest)
    print(f"Done: {path}\nSHA-256 recorded in {config.ARTIFACTS_DIR / 'data_manifest.json'}")


if __name__ == "__main__":
    main()
