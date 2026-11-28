"""Offline end-to-end dry run of the whole pipeline on SYNTHETIC data (no network, no Flagsmith, no keys).

Usage: make all-dry          (or: uv run python scripts/all_dry.py [--keep])

Why a temporary copy: the random-log replays are guarded by the git tag `prereg`, and the real
repository must never receive that tag until PREREG.md has been reviewed. So this script copies the
code (not .env, data, results or .git) into a throwaway directory, gives that copy its own throwaway
git repo with a `prereg` tag, and runs every stage there: synthetic OBD-shaped CSVs -> zip -> Parquet
-> Day-0 checks -> fit -> dry-run replays (sandbox, aa, validation, main). Nothing in the real repo
changes. The numbers it prints are meaningless (synthetic clicks); it only proves the plumbing runs.
"""
import argparse
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SKIP = shutil.ignore_patterns(".git", ".venv", ".env*", "data", "results", "artifacts", "reports",
                              "research_notes", ".superpowers", "docs", "__pycache__", ".pytest_cache")
STAGES = [["scripts/01_build_parquet.py", "{zip}"], ["scripts/02_day0_checks.py"], ["scripts/03_fit_smart.py"],
          *[["scripts/20_replay.py", "--experiment", run, "--dry-run"] for run in ("sandbox", "aa", "validation", "main")]]


def run(cmd, cwd):
    print(f"\n$ {' '.join(cmd)}", flush=True)
    subprocess.run(cmd, cwd=cwd, check=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--keep", action="store_true", help="keep the temporary directory")
    ap.add_argument("--rows-per-day", type=int, default=30000)
    args = ap.parse_args(argv)
    sys.path.insert(0, str(REPO))
    from tests.fixtures.make_obd_fixture import make_obd_fixture

    work = Path(tempfile.mkdtemp(prefix="replay-lab-dry-"))
    try:
        tmp = work / "repo"
        shutil.copytree(REPO, tmp, ignore=SKIP)
        # gpgsign off: a user-level signing config must not block (or prompt for) the throwaway commit/tag
        nosign = ["-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false"]
        for git in (["init", "-q"], ["add", "-A"], [*nosign, "-c", "user.name=dry", "-c", "user.email=dry@example.invalid",
                                                    "commit", "-qm", "synthetic dry run"], [*nosign, "tag", "prereg"]):
            subprocess.run(["git", *git], cwd=tmp, check=True)
        fx = make_obd_fixture(work / "csv", rows_per_day=args.rows_per_day, ctr=0.1,
                              campaigns=("all", "men", "women"), seed=1)
        zip_path = work / "open_bandit_dataset.zip"
        with zipfile.ZipFile(zip_path, "w") as zf:
            for f in fx.root.rglob("*.csv"):
                zf.write(f, "open_bandit_dataset/" + f.relative_to(fx.root).as_posix())
        for stage in STAGES:
            run([sys.executable, *[a.format(zip=zip_path) for a in stage]], tmp)
        print("\nall-dry OK: every stage ran on synthetic data in", tmp if args.keep else "a temp dir (removed)")
    finally:
        if not args.keep:
            shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
