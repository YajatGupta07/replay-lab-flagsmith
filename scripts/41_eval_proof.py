"""`flagsmith eval` proof, before or after Complete (spec 11.2, amendment 1 F7).

Usage: uv run python scripts/41_eval_proof.py --phase {before,after,sandbox}
  sandbox rehearsal only: 10 sandbox identifiers, remote (Edge) `flagsmith eval` vs the variant the SDK
          assigned during the sandbox replay (data/derived/identifiers_sandbox.csv); needs
          FS_SANDBOX_CLIENT_KEY; writes results/eval_proof_sandbox.txt; any mismatch exits 1: stop before main
  before  experiment must still be running; each identity's variant must equal its mirror variant
  after   experiment must be completed; every identity must return the shipped value (decision.json)
Writes results/eval_proof_{phase}.txt (identifiers are dataset row ids, so they are safe to show) and
exits non-zero on any mismatch. Needs FS_EXPERIMENT_CLIENT_KEY and FLAGSMITH_API_KEY in .env.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from replay_lab import config, ship  # noqa: E402
from replay_lab.artifacts import read_json  # noqa: E402
from replay_lab.flagsmith_api import FlagsmithAPI  # noqa: E402

FEATURE = config.FEATURE_MAIN
WANT_STATUS = {"before": "running", "after": "completed"}


def sandbox_rehearsal(cli=None):
    key = config.load_settings(required=["FS_SANDBOX_CLIENT_KEY"]).fs_sandbox_client_key
    rows, ok, text = ship.sandbox_parity(config.DERIVED_DIR / "identifiers_sandbox.csv",
                                         cli or ship.flagsmith_eval_cli, "rec_strategy_sbx", key)
    config.RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (config.RESULTS_DIR / "eval_proof_sandbox.txt").write_text(text)
    print(text)
    if not ok:
        sys.exit("Edge (remote) evaluation disagrees with SDK local evaluation: stop and report before main")
    return rows


def main(argv=None, api=None, cli=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--phase", required=True, choices=["before", "after", "sandbox"])
    args = ap.parse_args(argv)
    if args.phase == "sandbox":
        return sandbox_rehearsal(cli)
    settings = config.load_settings(required=["FLAGSMITH_API_KEY", "FS_EXPERIMENT_CLIENT_KEY"])
    key = settings.fs_experiment_client_key
    exp = read_json(config.ARTIFACTS_DIR / "flagsmith_ids.json")["environments"]["experiment"]["experiments"]["main"]
    api = api or FlagsmithAPI(settings.flagsmith_api_key)
    status = api.get_experiment(key, exp["id"]).get("status")
    if status != WANT_STATUS[args.phase]:
        sys.exit(f"refusing: phase {args.phase!r} needs status {WANT_STATUS[args.phase]!r}, experiment is {status!r}")
    ids = ship.pick_proof_identities(config.DERIVED_DIR / "identifiers_main.csv")
    expected = None
    if args.phase == "after":
        expected = ship.shipped_value(read_json(config.RESULTS_DIR / "decision.json"), exp["variant_key"])
    rows, ok, text = ship.run_proof(args.phase, ids, cli or ship.flagsmith_eval_cli, FEATURE, key, expected)
    config.RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (config.RESULTS_DIR / f"eval_proof_{args.phase}.txt").write_text(text)
    print(text)
    if not ok:
        sys.exit(1)
    return rows


if __name__ == "__main__":
    main()
