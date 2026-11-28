"""Analyse downloaded results (spec 10).

Usage: uv run python scripts/31_analyse.py {main,validation,aa,aa-study}
  main        reconcile the mirror with Flagsmith, apply the PRE-REGISTERED rule, write results/decision.json.
              Ruling R18: the rule is applied only to the first result whose per-arm n and sum reconcile
              with the mirror (identities within 0.5%; clicks within max(0.5%, 1 click), ruling R20). Until
              then it refreshes (one refresh per 5 minutes) and prints only whether counts match and the
              absolute per-arm gaps, never per-arm n, sum, lift or CI; on timeout it exits non-zero and
              writes no decision. It refuses to overwrite a reconciled decision.json without --force
              (a forced re-run must be logged as a deviation in PREREG section 11).
  validation  V1/V2/V3 and results/validation.json + validation_chart.png (needs the prereg tag)
  aa          Flagsmith's own aa_check numbers (pipeline sanity check: the interval should span 0)
  aa-study    local block-permutation A/A study on the main mirror -> results/aa_study.json
main and aa-study refuse unless results/checkpoint_main.json records completed: true (the read happens
once, at exhaustion of the replay, never on a partial mirror).
The PREREG decision rule is printed verbatim above the numbers. Flagsmith's winner banner is ignored.
"""
import argparse
import dataclasses
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd  # noqa: E402

from replay_lab import analysis, config, data, fitting, guards  # noqa: E402
from replay_lab.artifacts import read_json, write_json  # noqa: E402
from replay_lab.flagsmith_api import FlagsmithAPI  # noqa: E402
from replay_lab.policies import BTSReplica  # noqa: E402
from replay_lab.replay_io import incomplete_replay_message, replay_completed  # noqa: E402

REFRESH_GAP_S = 300        # Flagsmith allows one results refresh per 5 minutes
RECONCILE_ATTEMPTS = 12    # about an hour of ingestion lag before giving up
RUN_VARIANT = {"main": config.VARIANT_SMART, "validation": config.VARIANT_BTS, "aa": config.VARIANT_AA_B}


def prereg_rule_text() -> str:
    """Section 6 of PREREG.md verbatim, from the `prereg` tag once it exists (guards.prereg_text; a
    differing working copy aborts). Falls back to the rule constant if there is no PREREG.md."""
    text = guards.prereg_text(config.ROOT / "PREREG.md")
    if text:
        m = re.search(r"^## 6\. Decision rule.*?(?=^## )", text, re.S | re.M)
        if m:
            return m.group(0).strip()
    return analysis.RULE_TEXT


def latest_results_path(run: str) -> Path:
    files = sorted(config.RESULTS_DIR.glob(f"flagsmith_results_{run}_*.json"))
    if not files:
        sys.exit(f"no results/flagsmith_results_{run}_*.json: run scripts/30_refresh_results.py {run} first")
    return files[-1]


def latest_results(run: str) -> dict:
    return read_json(latest_results_path(run))


def load_mirror(run: str) -> pd.DataFrame:
    path = config.RESULTS_DIR / f"mirror_{run}.csv"
    if not path.exists():
        sys.exit(f"{path} not found: the replay must be run first")
    return pd.read_csv(path)


def reconciled_results(mirror: pd.DataFrame, key: str, api=None, sleep=None) -> tuple[Path, dict, dict]:
    """(results file, results, reconcile record) of the first result that reconciles with the mirror.

    Refreshes at most RECONCILE_ATTEMPTS times, REFRESH_GAP_S apart; exits non-zero on timeout.
    Only match flags and absolute per-arm gaps |mirror - flagsmith| are printed, never per-arm n or
    sum, so a failed reconcile reveals as little as possible about the effect.
    """
    sleep = sleep or time.sleep
    for attempt in range(RECONCILE_ATTEMPTS + 1):
        path = latest_results_path("main")
        res = read_json(path)
        rec = analysis.reconcile(res, mirror, key)
        gaps = ({arm: {"n_gap": abs(rec["mirror"][arm]["n"] - f["n"]), "sum_gap": abs(rec["mirror"][arm]["sum"] - f["sum"])}
                 for arm, f in rec["flagsmith"].items()} if rec["flagsmith"] else "no Flagsmith arms yet")
        print(f"reconcile ({path.name}): n_match={rec['n_match']} clicks_match={rec['clicks_match']} gaps={gaps}")
        if rec["n_match"] and rec["clicks_match"]:
            return path, res, rec
        if attempt == RECONCILE_ATTEMPTS:
            break
        settings = config.load_settings(required=["FLAGSMITH_API_KEY", "FS_EXPERIMENT_CLIENT_KEY"])
        api = api or FlagsmithAPI(settings.flagsmith_api_key)
        exp_id = read_json(config.ARTIFACTS_DIR / "flagsmith_ids.json")["environments"]["experiment"]["experiments"]["main"]["id"]
        if attempt:
            sleep(REFRESH_GAP_S)
        try:
            analysis.refresh_and_wait(api, settings.fs_experiment_client_key, exp_id, sleep=sleep, run="main")
        except TimeoutError:
            pass  # no new as_of yet; counts as one attempt
    sys.exit(f"mirror and Flagsmith did not reconcile after {RECONCILE_ATTEMPTS} refreshes: no decision written "
             "(ingestion lag? rerun later; investigate if the gap does not shrink)")


def require_completed_replay() -> None:
    """main and aa-study read the whole mirror: exit unless checkpoint_main.json says completed."""
    if not replay_completed(config.RESULTS_DIR):
        sys.exit(incomplete_replay_message())


def do_main(api=None, sleep=None, force=False) -> dict:
    require_completed_replay()
    existing = config.RESULTS_DIR / "decision.json"
    if existing.exists() and read_json(existing).get("reconciled") is True:
        if not force:
            sys.exit("results/decision.json already holds the reconciled, pre-registered read; refusing to "
                     "overwrite it (pass --force, and log the re-run as a deviation in PREREG section 11)")
        print("FORCED re-run of the decision: log this as a deviation in PREREG section 11.")
    mirror, key = load_mirror("main"), config.VARIANT_SMART
    path, res, rec = reconciled_results(mirror, key, api, sleep)
    print(prereg_rule_text(), "\n")
    d = analysis.decide(res, mirror, key, config.BLOCK_MINUTES, config.BOOTSTRAP_B, config.BOOTSTRAP_SEED)
    d.update(reconcile=rec, reconciled=True, results_file=path.name, as_of=res.get("as_of"))
    ids_path = config.ARTIFACTS_DIR / "flagsmith_ids.json"
    main_exp = (read_json(ids_path)["environments"].get("experiment", {}).get("experiments", {}).get("main", {})
                if ids_path.exists() else {})
    d.update(analysis.prereg_evidence(main_exp.get("started_at")))
    write_json(config.RESULTS_DIR / "decision.json", d)
    fs, boot = d["flagsmith"] or {}, d["bootstrap_ci"]
    print(f"Flagsmith (cross-checked, formula matches={d['formula_matches_flagsmith']}): lift={fs.get('lift')} "
          f"CI=({fs.get('ci_low')}, {fs.get('ci_high')}) chance_to_win={fs.get('chance_to_win')} (reported only)")
    print(f"block bootstrap CI ({config.BLOCK_MINUTES}-min blocks, B={config.BOOTSTRAP_B}): "
          f"({boot['ci_low']:.4f}, {boot['ci_high']:.4f})")
    print(f"SRM p: naive chi-squared {d['srm_p']['naive_chi_squared']:.4g} (naive), "
          f"block sign-flip {d['srm_p']['block_permutation']:.4g}; beta-binomial P(smart>random)={d['beta_binomial']:.4f}")
    print(f"reason: {d['reason']}")
    print(f"rule_1={d['rule_1']} rule_2={d['rule_2']} -> SHIP smart: {d['ship']} (prereg commit {d['prereg_sha']})")
    return d


def do_validation() -> dict:
    meta = read_json(config.ARTIFACTS_DIR / "bts_replica_meta.json")
    hours = int(meta["bucket_hours"])
    con = data.connect()
    replicas = {}
    for c in data.available_campaigns("random", "bts"):
        table = (pd.read_parquet(config.DERIVED_DIR / "bts_hourly_dist.parquet") if c == "all"
                 else fitting.fit_bts_replica(con, config.VAL_START, config.VAL_END, hours, campaign=c))
        replicas[c] = BTSReplica.from_frame(table, config.CAMPAIGNS[c], hours)
    rep = analysis.validation_report(con, latest_results("validation"), replicas,
                                     config.BOOTSTRAP_B, config.BOOTSTRAP_SEED)
    print(f"V1 (descriptive) passed={rep['V1']['passed']}; V2 rel diff {rep['V2']['rel_diff']:.1%} "
          f"passed={rep['V2']['passed']}; V3 passed={rep['V3']['passed']} (pooled over {rep['campaigns_pooled']})")
    return rep


def do_aa() -> dict:
    res = latest_results("aa")
    inf = analysis.extract_inference(res, config.VARIANT_AA_B)
    arms = analysis.extract_arms(res, config.VARIANT_AA_B)
    out = {"inference": inf, "arms": [dataclasses.asdict(a) for a in arms] if arms else None}
    if inf:
        print(f"Flagsmith A/A: lift={inf['lift']:.4f} CI=({inf['ci_low']:.4f}, {inf['ci_high']:.4f}); "
              f"spans 0: {inf['ci_low'] <= 0 <= inf['ci_high']}")
    else:
        print("Flagsmith A/A: inference not available yet (null)")
    write_json(config.RESULTS_DIR / "aa_flagsmith.json", out)
    return out


def do_aa_study() -> dict:
    require_completed_replay()
    out = analysis.aa_study(load_mirror("main"), analysis.PERMUTATIONS, config.BOOTSTRAP_SEED,
                            config.BLOCK_MINUTES, config.RESULTS_DIR / "aa_study.json")
    print(f"A/A study ({out['runs']} block permutations, {out['n_blocks']} blocks): false-positive rate of "
          f"ci_low > 0 = {out['share_ci_low_gt0']:.1%}; SD ratio {out['sd_ratio']:.3f}, "
          f"inflation (squared) {out['inflation']:.3f}")
    return out


def main(argv=None, api=None, sleep=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("what", choices=["main", "validation", "aa", "aa-study"])
    ap.add_argument("--force", action="store_true", help="main only: overwrite a reconciled decision.json")
    args = ap.parse_args(argv)
    if args.what == "main":
        return do_main(api, sleep, args.force)
    return {"validation": do_validation, "aa": do_aa, "aa-study": do_aa_study}[args.what]()


if __name__ == "__main__":
    main()
