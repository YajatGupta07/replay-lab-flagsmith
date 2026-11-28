"""Complete the experiments and archive final results (spec 11.1, amendment 1 F7).

Usage: uv run python scripts/40_complete_and_ship.py
Main is completed with the pre-registered decision (results/decision.json): variant `smart` if it
shipped, else control. Validation and A/A complete with control (measurement only). Refuses unless
results/eval_proof_before.txt exists and passed AND decision.json records `reconciled: true` (ruling
R18: never Complete on counts that did not reconcile with the mirror) AND results/checkpoint_main.json
records completed: true (never Complete on a partial replay). Then polls each run's results
(GET only: Flagsmith answers 400 to a refresh once results are final) until is_final and saves
results/flagsmith_results_{run}_final.json. Re-running is safe: completed runs are not completed
again and a run whose _final.json exists is skipped. Run `41_eval_proof.py --phase after` next.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from replay_lab import analysis, config, ship  # noqa: E402
from replay_lab.artifacts import read_json, write_json  # noqa: E402
from replay_lab.flagsmith_api import FlagsmithAPI  # noqa: E402
from replay_lab.replay_io import incomplete_replay_message, replay_completed  # noqa: E402
from replay_lab.ship import ship_payload  # noqa: E402,F401  (re-exported)

FINAL_POLL_S = 60
FINAL_TIMEOUT_S = 1800
# run -> client key setting
RUNS = {"main": "fs_experiment_client_key", "validation": "fs_validation_client_key", "aa": "fs_validation_client_key"}


def main(argv=None, api=None, sleep=None):
    proof = config.RESULTS_DIR / "eval_proof_before.txt"
    if not proof.exists() or not proof.read_text().rstrip().endswith(ship.PASS_LINE):
        sys.exit("refusing to complete: run scripts/41_eval_proof.py --phase before first and make it pass")
    if not replay_completed(config.RESULTS_DIR):
        sys.exit(incomplete_replay_message())
    decision_path = config.RESULTS_DIR / "decision.json"
    if not decision_path.exists():
        sys.exit("refusing to complete: results/decision.json not found (run scripts/31_analyse.py main first)")
    decision = read_json(decision_path)
    if decision.get("reconciled") is not True:
        sys.exit("refusing to complete: decision.json was not made on reconciled counts "
                 "(rerun scripts/31_analyse.py main until it reconciles)")
    settings = config.load_settings(required=["FLAGSMITH_API_KEY", "FS_EXPERIMENT_CLIENT_KEY", "FS_VALIDATION_CLIENT_KEY"])
    api = api or FlagsmithAPI(settings.flagsmith_api_key)
    envs = read_json(config.ARTIFACTS_DIR / "flagsmith_ids.json")["environments"]
    kw = {"sleep": sleep} if sleep else {}
    for run, key_attr in RUNS.items():
        key = getattr(settings, key_attr)
        exp = envs["experiment" if run == "main" else "validation"]["experiments"][run]
        if api.get_experiment(key, exp["id"]).get("status") != "completed":
            if run == "main":
                api.complete_experiment(key, exp["id"], *ship_payload(decision, exp["option_id"]))
            else:
                api.complete_experiment(key, exp["id"], config.CONTROL)
            print(f"{run}: completed")
        final = config.RESULTS_DIR / f"flagsmith_results_{run}_final.json"
        if final.exists():
            print(f"{run}: final results already saved; skipping")
            continue
        try:
            res = analysis.wait_for_final(api, key, exp["id"], FINAL_POLL_S, FINAL_TIMEOUT_S, **kw)
        except TimeoutError:
            sys.exit(f"{run}: results still not final after {FINAL_TIMEOUT_S}s; rerun later (safe)")
        write_json(final, res)
        print(f"{run}: final results saved (as_of {res.get('as_of')})")


if __name__ == "__main__":
    main()
