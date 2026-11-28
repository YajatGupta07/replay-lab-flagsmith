"""Compute the power report and fill the PREREG template (spec 7.1 / 7.2).

Usage: uv run python scripts/04_power_and_prereg.py [--template PREREG.template.md]
                                                    [--out PREREG.md] [--force]
Needs scripts 02 and 03 to have run. Writes artifacts/power.json and the filled PREREG.md
(refuses to overwrite an existing PREREG.md without --force, so hand edits are not lost).
It does NOT create the git tag: review PREREG.md, commit it, then `git tag prereg` yourself.
PREREG.md records `code_sha256` (guards.code_sha256), the pipeline-code fingerprint the replay and
analysis compare against; run this right before tagging so it matches the tagged code.
Only counts, BTS-log values and published CTRs are used; no random-log clicks are read.
"""
import argparse
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from replay_lab import config, data, day0, guards  # noqa: E402
from replay_lab.artifacts import ranker_params_sha256, read_json, sha256_file, write_json  # noqa: E402
from replay_lab.stats import power_report  # noqa: E402


def _pct(x: float, signed: bool = False) -> str:
    return f"{x:+.1%}" if signed else f"{x:.1%}"


def build_power(con) -> tuple[dict, dict]:
    """Return (power.json content, the inputs used: counts, control CTRs, weights)."""
    counts = day0.replay_row_counts(con)              # random-log rows per campaign (counts only)
    ctr = {c: day0.PAPER_RANDOM_CTR[c] for c in counts}   # random clicks are locked: paper CTRs
    weights = {c: n / config.CAMPAIGNS[c] for c, n in counts.items()}     # accepted rows if all-in
    n_per_arm = sum(weights.values()) / 2
    p_c = sum(weights[c] * ctr[c] for c in counts) / sum(weights.values())
    oos = read_json(config.ARTIFACTS_DIR / "oos_lift.json")["pooled"]
    report = power_report(n_per_arm, p_c, oos["lift"], tuple(oos["lift_ci"]))
    report["bootstrap_b"], report["bootstrap_seed"] = config.BOOTSTRAP_B, config.BOOTSTRAP_SEED
    report["p_c_source"] = "published OBD random-policy CTRs, weighted by replay accepted rows"
    return report, {"counts": counts, "ctr": ctr, "weights": weights}


def fill_template(template: str, values: dict[str, str]) -> str:
    """Replace every {{name}}; raise if a placeholder has no value or a value is unused."""
    names = set(re.findall(r"\{\{(\w+)\}\}", template))
    if names - set(values):
        raise KeyError(f"template placeholders without a value: {sorted(names - set(values))}")
    if set(values) - names:
        raise KeyError(f"values with no placeholder in the template: {sorted(set(values) - names)}")
    return re.sub(r"\{\{(\w+)\}\}", lambda m: values[m.group(1)], template)


def main(argv=None) -> dict:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--template", type=Path, default=config.ROOT / "PREREG.template.md")
    ap.add_argument("--out", type=Path, default=config.ROOT / "PREREG.md")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args(argv)
    if args.out.exists() and not args.force:
        sys.exit(f"{args.out} exists; pass --force to overwrite (hand edits would be lost)")

    con = data.connect()
    power, inp = build_power(con)
    write_json(config.ARTIFACTS_DIR / "power.json", power)
    smart_path = config.ARTIFACTS_DIR / "smart_ranker.json"
    smart = read_json(smart_path)
    meta = read_json(config.ARTIFACTS_DIR / "bts_replica_meta.json")

    bts_ctr = day0.train_ctr(con)
    rows = ["| Campaign | K | Replay rows (random) | Expected accepted per arm | Control CTR p_c (paper) | BTS train CTR |",
            "|---|---|---|---|---|---|"]
    for c, n in inp["counts"].items():
        k = config.CAMPAIGNS[c]
        rows.append(f"| {c} | {k} | {n:,} | {n / k / 2:,.0f} | {inp['ctr'][c]:.2%} "
                    f"| {bts_ctr.get(c, float('nan')):.2%} |")
    vrows = ["| Campaign | Affinity boost | m (95% CI) | Beta prior (alpha, beta) | Prior fallback | Train rows |",
             "|---|---|---|---|---|---|"]
    for c, a in smart.items():
        vrows.append(f"| {c} | {'yes' if a['use_affinity'] else 'no'} | {a['m']:.3f} "
                     f"({a['m_ci'][0]:.3f}, {a['m_ci'][1]:.3f}) | ({a['alpha']:.3f}, {a['beta']:.1f}) "
                     f"| {'yes' if a['prior_fallback'] else 'no'} | {a['train_rows']:,} |")
    values = {
        "generated_on": date.today().isoformat(),
        "train_start": config.TRAIN_START, "train_end": config.TRAIN_END,
        "replay_start": config.REPLAY_START, "replay_end": config.REPLAY_END,
        "val_start": config.VAL_START, "val_end": config.VAL_END,
        "campaign_table": "\n".join(rows), "variant_table": "\n".join(vrows),
        "smart_sha256": sha256_file(smart_path),
        "code_sha256": guards.code_sha256(config.ROOT),
        "block_minutes": str(config.BLOCK_MINUTES),
        "boot_b": str(config.BOOTSTRAP_B), "boot_seed": str(config.BOOTSTRAP_SEED),
        "n_per_arm": f"{power['expected_n_per_arm']:,.0f}",
        "p_c": f"{power['p_c']:.3%}",
        "mde_raw": _pct(power["mde_raw"], True),
        "mde_inflated": "PENDING (squared SD ratio from the A/A study; factor = null for now)"
        if power["mde_inflated"] is None else _pct(power["mde_inflated"], True),
        "prob_ref": ", ".join(f"{_pct(v)} at {float(k):+.0%}"
                              for k, v in power["prob_decisive_reference"].items()),
        "params_sha": ranker_params_sha256(smart),
        "oos_lift": _pct(power["oos_lift_estimate"], True),
        "oos_ci": f"{_pct(power['oos_lift_ci'][0], True)} to {_pct(power['oos_lift_ci'][1], True)}",
        "prob_decisive": _pct(power["prob_decisive"]),
        "bucket_hours": str(meta["bucket_hours"]),
    }
    args.out.write_text(fill_template(args.template.read_text(), values))
    print(f"MDE (raw) {values['mde_raw']}, out-of-sample lift {values['oos_lift']}, "
          f"prob_decisive {values['prob_decisive']}")
    print(f"wrote {args.out} and {config.ARTIFACTS_DIR / 'power.json'}; "
          "review, commit, then tag `prereg` yourself")
    return power


if __name__ == "__main__":
    main()
