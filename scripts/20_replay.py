"""Replay one experiment's shoppers through Flagsmith (spec 9, amendment 1 D/E/F4/G).

Usage: uv run python scripts/20_replay.py --experiment {sandbox,aa,validation,main} [--dry-run]

Policies per run (spec 9.1): aa = random(A) vs random(B); validation = random(V) vs BTS replica
(data/derived/bts_hourly_dist.parquet); main = random(M) vs SmartRanker per campaign, whose parameters
are read from the Flagsmith flag `smart_ranker_params` and SHA-verified (local artifact on --dry-run);
sandbox = fixed slates over 1,000 synthetic rows.

Before sending anything: the click-free offline acceptance check must pass. `main` (live) also needs
the `prereg` tag, committed before the experiment's started_at (artifacts/flagsmith_ids.json), and
warns if the pipeline code differs from the code_sha256 recorded in the tagged PREREG.md.
--dry-run uses a hash assigner and sends nothing; outputs then get a `_dryrun` suffix so a dry run can
never mark the real run completed. Outputs: results/mirror_{run}.csv, results/checkpoint_{run}.json,
data/derived/identifiers_{run}.csv (gitignored).
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd  # noqa: E402
from tqdm import tqdm  # noqa: E402

from replay_lab import config, data, guards, replay as rp  # noqa: E402
from replay_lab.artifacts import canonical_ranker_params, read_json  # noqa: E402
from replay_lab.policies import BTSReplica, RandomPolicy, SmartRanker  # noqa: E402

SALTS = {"aa": ("A", "B"), "validation": ("V", None), "main": ("M", None)}


def dry_run_params(artifact: dict) -> dict:
    """Per-campaign SmartRanker params exactly as the live flag carries them (rounded to 6 significant
    digits by canonical_ranker_params), so the dry run ranks with the same numbers as the live run."""
    return json.loads(canonical_ranker_params(artifact))["campaigns"]


def build_policies(run: str, ks: dict, params: dict | None = None):
    """(control, treatment) for `run`; `params` = per-campaign SmartRanker parameters (main only)."""
    if run == "sandbox":
        return rp.sandbox_policies()
    spec = rp.RUN_SPECS[run]
    salt_c, salt_t = SALTS[run]
    control = rp.CampaignPolicy({c: RandomPolicy(ks[c], salt_c) for c in spec.campaigns}, "random")
    if run == "aa":
        return control, rp.CampaignPolicy({c: RandomPolicy(ks[c], salt_t) for c in spec.campaigns}, "random_b")
    if run == "validation":
        meta = read_json(config.ARTIFACTS_DIR / "bts_replica_meta.json")
        table = pd.read_parquet(config.DERIVED_DIR / "bts_hourly_dist.parquet")
        return control, BTSReplica.from_frame(table, ks["all"], int(meta["bucket_hours"]))
    return control, rp.CampaignPolicy({c: SmartRanker.from_artifact(params[c]) for c in spec.campaigns}, "smart")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--experiment", required=True, choices=sorted(rp.RUN_SPECS))
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    run, dry = args.experiment, args.dry_run
    spec = rp.RUN_SPECS[run]
    tag = run + ("_dryrun" if dry else "")
    ks = rp.SANDBOX_K if run == "sandbox" else config.CAMPAIGNS
    prereg_path = config.ROOT / "PREREG.md"

    exp = {}
    if not dry:
        if run == "main":
            guards.require_prereg()
        ids = read_json(config.ARTIFACTS_DIR / "flagsmith_ids.json")
        exp = ids["environments"][spec.env]["experiments"][run]
        if run == "main":
            rp.check_tag_before_start(rp.prereg_tag_time(), exp.get("started_at"))
            guards.code_changed_since_prereg()    # warns loudly; post-tag fixes are allowed but disclosed

    fs = None
    if not dry:
        key = f"FS_{spec.env.upper()}_SERVER_KEY"
        settings = config.load_settings(required=[key])
        fs = rp.make_fs_client(getattr(settings, key.lower()))
    try:
        params, final_check = None, None
        if run == "main":
            artifact = read_json(config.ARTIFACTS_DIR / "smart_ranker.json")
            if dry:
                params = dry_run_params(artifact)
            else:
                params = rp.verified_ranker_params(fs, artifact, prereg_path)

                def final_check():
                    rp.refresh_environment(fs)        # fetch the current document or abort (never the cache)
                    rp.verified_ranker_params(fs, artifact, prereg_path)
        control, treatment = build_policies(run, ks, params)

        def rows(with_click=True):
            if run == "sandbox":
                return rp.sandbox_rows()
            return rp.iter_rows(data.connect(), spec.campaigns, spec.start, spec.end,
                                with_affinity=run == "main", allow_replay_clicks=False, with_click=with_click)

        check = rp.offline_acceptance_check(lambda: rows(with_click=False), control, treatment, spec, ks)
        print(f"offline acceptance check OK: {check['by_campaign']}")

        if dry:
            assigner, sink = rp.HashAssigner(f"dry-{run}", spec.variant_key), rp.NullSink()
        else:
            assigner = rp.FlagsmithAssigner(fs, spec.feature, experiment_id=exp["id"])
            sink = rp.FlagsmithSink(fs, spec.feature, config.METRIC_EVENT, experiment_id=exp["id"])
        stats = rp.replay(tqdm(rows(), desc=f"replay {tag}", unit=" rows", mininterval=2.0), spec, control,
                          treatment, assigner, sink, rp.MirrorWriter(config.RESULTS_DIR / f"mirror_{tag}.csv"),
                          rp.Checkpoint(config.RESULTS_DIR / f"checkpoint_{tag}.json"),
                          identifiers_path=config.DERIVED_DIR / f"identifiers_{tag}.csv",
                          k_by_campaign=ks, final_check=final_check)
    finally:
        if fs is not None:
            fs.close(timeout_seconds=rp.CLOSE_TIMEOUT_S)    # no-op if the sink already closed it
    rate = stats.accepted / max(stats.scanned, 1)
    print(f"{tag}: scanned {stats.scanned:,}, evaluated {stats.evaluated:,}, accepted {stats.accepted:,} "
          f"({rate:.5f} of scanned); by variant {stats.accepted_by_variant}; clicks {stats.clicks_by_variant} "
          f"(local cross-check; Flagsmith is the source of truth)")
    return stats


if __name__ == "__main__":
    main()
