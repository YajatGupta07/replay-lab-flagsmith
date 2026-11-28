"""Stage 6 library: the rollout payload and the `flagsmith eval` proof (spec 11, amendment 1 F7).

Proof = for the same fixed identities (25 per arm, drawn with a seeded RNG from the local identifier
list so BEFORE and AFTER Complete use the identical set) run `flagsmith eval <feature> --identity <id>`
(transient: `--persist` is never passed, so no identities are created) and compare the variant it
returns with an expectation:
  phase "before": the arm recorded in the mirror (the experiment is still running, so assignment is unchanged)
  phase "after":  the single shipped value, "smart" if the decision shipped else "control" (rollout is on)
The CLI is injected as `cli(args, env_key) -> dict` so everything is testable offline.
"""
import csv
import json
import os
import random
import subprocess

from replay_lab import config

PASS_LINE, FAIL_LINE = "RESULT: PASS", "RESULT: FAIL"


def ship_payload(decision: dict, option_id: int) -> tuple[str, int | None]:
    """Arguments for FlagsmithAPI.complete_experiment: ship the variant option or fall back to control."""
    return ("variant", option_id) if decision["ship"] else ("control", None)


def shipped_value(decision: dict, variant_key: str) -> str:
    """The value every identity must get once the rollout is live."""
    return variant_key if decision["ship"] else config.CONTROL


def pick_proof_identities(identifiers_csv, n_per_arm: int = 25, seed: int = 0) -> list[dict]:
    """n_per_arm rows per variant (columns identifier, identity_sha, variant), deterministic for a seed."""
    with open(identifiers_csv, newline="") as f:
        rows = sorted(csv.DictReader(f), key=lambda r: r["identifier"])
    out = []
    for arm in sorted({r["variant"] for r in rows}):
        pool = [r for r in rows if r["variant"] == arm]
        if len(pool) < n_per_arm:
            raise ValueError(f"arm {arm!r} has only {len(pool)} identifiers, need {n_per_arm}")
        out += random.Random(f"{seed}:{arm}").sample(pool, n_per_arm)
    return out


def flagsmith_eval_cli(args: list[str], env_key: str) -> dict:
    """Run `flagsmith <args> --json -e <client key>`; errors never echo the key."""
    r = subprocess.run(["flagsmith", *args, "--json", "-e", env_key], capture_output=True, text=True,
                       env={**os.environ})
    if r.returncode != 0:
        raise RuntimeError(f"flagsmith eval failed (exit {r.returncode}): {r.stderr.replace(env_key, '***').strip()[:200]}")
    return json.loads(r.stdout)


MISSING = "<missing>"


def eval_identity(cli, feature: str, identifier: str, env_key: str) -> str:
    """Variant key the CLI returns for `identifier` (falls back to `value` for a keyless control).

    CLI v2.0.0 with a feature argument prints the bare flag object
    {"name": feature, "enabled", "value", "variant"?, "reason"?} (seen live in the sandbox rehearsal);
    the wrapped {"flags": {feature: {...}}} shape is also accepted. If the feature is absent (or the
    bare object names another feature), or it has neither variant nor value, returns MISSING, which
    never equals an expected value, so the identity shows up as a MISMATCH row instead of crashing.
    """
    out = cli(["eval", feature, "--identity", identifier], env_key) or {}
    flag = out if out.get("name") == feature else (out.get("flags") or {}).get(feature) or {}
    got = flag.get("variant") or flag.get("value")
    return MISSING if got is None else str(got)


def run_proof(phase: str, identities: list[dict], cli, feature: str, env_key: str,
              expected_all: str | None = None) -> tuple[list[dict], bool, str]:
    """Evaluate every identity; returns (rows, all_match, text table). `expected_all` is required for
    phase "after" and forbidden for "before"."""
    if phase not in ("before", "after"):
        raise ValueError(f"phase must be 'before' or 'after', not {phase!r}")
    if (phase == "after") != (expected_all is not None):
        raise ValueError("expected_all is for phase 'after' only (and required there)")
    rows = []
    for ident in identities:
        expected = expected_all if phase == "after" else ident["variant"]
        got = eval_identity(cli, feature, ident["identifier"], env_key)
        rows.append({**ident, "expected": expected, "got": got, "match": got == expected})
    ok = all(r["match"] for r in rows)
    lines = [f"flagsmith eval {feature} proof ({phase} Complete); transient, never --persist",
             "arm\tidentifier\tidentity_sha\texpected\tgot\tmatch"]
    lines += [f"{r['variant']}\t{r['identifier']}\t{r['identity_sha']}\t{r['expected']}\t{r['got']}\t"
              f"{'ok' if r['match'] else 'MISMATCH'}" for r in rows]
    n_ok = sum(r["match"] for r in rows)
    what = f"returned {expected_all}" if phase == "after" else "matched the mirror variant"
    lines += [f"{n_ok}/{len(rows)} {what}", PASS_LINE if ok else FAIL_LINE]
    return rows, ok, "\n".join(lines) + "\n"


def sandbox_parity(identifiers_csv, cli, feature: str, env_key: str, n: int = 10) -> tuple[list[dict], bool, str]:
    """Rehearsal check (verification-3 I1): does remote (Edge) evaluation agree with the SDK local
    evaluation that produced the sandbox mirror? Evaluates `n` identifiers (n/2 per arm, seeded) and
    compares each with the variant recorded in the identifiers CSV. A mismatch means the "before"
    proof for main would fail: stop and report before touching main."""
    ids = pick_proof_identities(identifiers_csv, n // 2)
    return run_proof("before", ids, cli, feature, env_key)
