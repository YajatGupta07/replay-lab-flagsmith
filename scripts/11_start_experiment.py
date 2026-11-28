"""Start one experiment and wait until it is live for local evaluation (spec 8.6).

Usage: uv run python scripts/11_start_experiment.py <sandbox|aa|validation|main>
Starts the experiment (skipped if already running), then polls update_environment() every 15 s up
to 5 min until the probe (200 identifiers, no events sent) passes, and records started_at in
artifacts/flagsmith_ids.json. Run at least 5 minutes after setup created the warehouse.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from flagsmith import Flagsmith  # noqa: E402

from replay_lab import config, flagsmith_setup as fsu  # noqa: E402
from replay_lab.artifacts import read_json, write_json  # noqa: E402
from replay_lab.flagsmith_api import FlagsmithAPI  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("run", choices=sorted(fsu.RUNS))
    run = ap.parse_args(argv).run
    env = fsu.RUNS[run][0]
    s = config.load_settings(required=["FLAGSMITH_API_KEY", f"FS_{env.upper()}_CLIENT_KEY",
                                       f"FS_{env.upper()}_SERVER_KEY"])
    client_key, server_key = getattr(s, f"fs_{env}_client_key"), getattr(s, f"fs_{env}_server_key")
    ids_path = config.ARTIFACTS_DIR / "flagsmith_ids.json"
    ids = read_json(ids_path)
    fs = Flagsmith(environment_key=server_key, enable_local_evaluation=True,
                   environment_refresh_interval_seconds=60, enable_events=False)
    try:
        out = fsu.start_run(run, ids, client_key, FlagsmithAPI(s.flagsmith_api_key), fs)
    finally:
        fs.close()
    write_json(ids_path, ids)
    print(f"{run} live; started_at {out['started_at']}; probe {out['probe']}")
    return out


if __name__ == "__main__":
    main()
