"""Idempotent Flagsmith setup (spec 8.1-8.5): project, environments, keys, features, warehouses,
metrics, experiments (created, not started) and the smart_ranker_params value.

Usage: uv run python scripts/10_flagsmith_setup.py [--only sandbox,aa,validation,main]
Needs `flagsmith` on PATH and FLAGSMITH_API_KEY + FLAGSMITH_ORG in .env. Keys go to .env (mode 600)
and are never printed; only ids are written to artifacts/flagsmith_ids.json. `main` needs a
`prereg` tag (or a PREREG.md commit); the ranker value needs artifacts/smart_ranker.json whose SHA
matches PREREG.md. Re-running is safe.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from replay_lab import config, flagsmith_setup as fsu  # noqa: E402
from replay_lab.flagsmith_api import FlagsmithAPI  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="comma-separated runs (default: all)")
    args = ap.parse_args(argv)
    s = config.load_settings(required=["FLAGSMITH_API_KEY", "FLAGSMITH_ORG"])
    only = set(args.only.split(",")) if args.only else None
    if only and only - set(fsu.RUNS):
        sys.exit(f"unknown run(s): {sorted(only - set(fsu.RUNS))}")
    return fsu.run_setup(
        api_key=s.flagsmith_api_key, org=s.flagsmith_org, env_path=config.ROOT / ".env",
        ids_path=config.ARTIFACTS_DIR / "flagsmith_ids.json", artifacts_dir=config.ARTIFACTS_DIR,
        prereg_path=config.ROOT / "PREREG.md", api=FlagsmithAPI(s.flagsmith_api_key),
        cli=lambda a: fsu.run_cli(a, s.flagsmith_api_key), only=only)


if __name__ == "__main__":
    main()
