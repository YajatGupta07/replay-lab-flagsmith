"""Start one experiment and wait until it is live for local evaluation (spec 8.6).

Usage: uv run python scripts/11_start_experiment.py <sandbox|aa|validation|main>
Starts the experiment (skipped if already running), then polls update_environment() every 15 s up
to 5 min until the probe (200 identifiers, no events sent) passes, and records started_at in
artifacts/flagsmith_ids.json. Run at least 5 minutes after setup created the warehouse.

For `main`, before the experiment is started the SDK client (local evaluation, events off) must read
the `smart_ranker_params` flag and pass replay.verified_ranker_params (all four SHAs agree). Once
`started_at` exists setup refuses to rewrite the flag, so a value that never reached the SDK document
would leave main started but unreplayable; this check refuses to start main in that case.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from flagsmith import Flagsmith  # noqa: E402

from replay_lab import config, flagsmith_setup as fsu, replay as rp  # noqa: E402
from replay_lab.artifacts import read_json, write_json  # noqa: E402
from replay_lab.flagsmith_api import FlagsmithAPI  # noqa: E402


def main(argv=None, api=None, fs=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("run", choices=sorted(fsu.RUNS))
    run = ap.parse_args(argv).run
    env = fsu.RUNS[run][0]
    s = config.load_settings(required=["FLAGSMITH_API_KEY", f"FS_{env.upper()}_CLIENT_KEY",
                                       f"FS_{env.upper()}_SERVER_KEY"])
    client_key, server_key = getattr(s, f"fs_{env}_client_key"), getattr(s, f"fs_{env}_server_key")
    ids_path = config.ARTIFACTS_DIR / "flagsmith_ids.json"
    ids = read_json(ids_path)
    fs = fs or Flagsmith(environment_key=server_key, enable_local_evaluation=True,
                         environment_refresh_interval_seconds=60, enable_events=False)
    try:
        if run == "main":
            fs.update_environment()
            try:
                rp.verified_ranker_params(fs, read_json(config.ARTIFACTS_DIR / "smart_ranker.json"),
                                          config.ROOT / "PREREG.md")
            except rp.ReplayAborted as err:
                sys.exit(f"refusing to start main: the SDK does not see correct smart_ranker_params ({err}). "
                         "Re-run scripts/10_flagsmith_setup.py and check the flag value in Flagsmith.")
        out = fsu.start_run(run, ids, client_key, api or FlagsmithAPI(s.flagsmith_api_key), fs)
    finally:
        fs.close()
    write_json(ids_path, ids)
    print(f"{run} live; started_at {out['started_at']}; probe {out['probe']}")
    return out


if __name__ == "__main__":
    main()
