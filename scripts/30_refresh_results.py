"""Refresh and download one experiment's Flagsmith results (spec 10.1).

Usage: uv run python scripts/30_refresh_results.py {sandbox,aa,validation,main}
POSTs a refresh (waiting out the 5-minute throttle), polls until `as_of` changes and saves the raw
JSON to results/flagsmith_results_{run}_{as_of}.json. Needs FLAGSMITH_API_KEY and the environment's
client key in .env; nothing is printed that could contain a key.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from replay_lab import analysis, config, replay as rp  # noqa: E402
from replay_lab.artifacts import read_json  # noqa: E402
from replay_lab.flagsmith_api import FlagsmithAPI  # noqa: E402


def main(argv=None, api=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("run", choices=sorted(rp.RUN_SPECS))
    args = ap.parse_args(argv)
    spec = rp.RUN_SPECS[args.run]
    client = f"FS_{spec.env.upper()}_CLIENT_KEY"
    settings = config.load_settings(required=["FLAGSMITH_API_KEY", client])
    exp = read_json(config.ARTIFACTS_DIR / "flagsmith_ids.json")["environments"][spec.env]["experiments"][args.run]
    api = api or FlagsmithAPI(settings.flagsmith_api_key)
    res = analysis.refresh_and_wait(api, getattr(settings, client.lower()), exp["id"], run=args.run)
    print(f"{args.run}: results as_of {res.get('as_of')} (is_final={res.get('is_final')}) saved under results/")
    return res


if __name__ == "__main__":
    main()
