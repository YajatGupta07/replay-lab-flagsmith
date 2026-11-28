"""Library behind scripts/10_flagsmith_setup.py and scripts/11_start_experiment.py (spec 8, amendment 1 E/F3/F8/G).

Idempotent setup: ids come from artifacts/flagsmith_ids.json and .env first, then from list
endpoints after a 409. The `flagsmith` CLI creates project, environments, keys, features and
keyed variants (never `--variants`, bug #9154); FlagsmithAPI does warehouses, metrics,
experiments and the `smart_ranker_params` value. New environment keys go straight to `.env`
(mode 600); nothing here ever prints a key or logs a request body.

smart_ranker_params flag value = canonical_ranker_params(artifact) parsed, plus "sha256" =
SHA-256 of the canonical text (no sha field), re-serialised with sorted keys, compact separators.
"""
import json
import os
import re
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

from dotenv import dotenv_values

from replay_lab import config, guards
from replay_lab.artifacts import (RANKER_PARAMS_MAX_BYTES, canonical_ranker_params, ranker_params_sha256,
                                  read_json, write_json)
from replay_lab.flagsmith_api import FlagsmithAPIError
from replay_lab.probe import check_experiment_live

PROJECT_NAME = "replay-lab"
FEATURE_SBX, FEATURE_PARAMS = "rec_strategy_sbx", "smart_ranker_params"
ENVIRONMENTS = ("experiment", "validation", "sandbox")
# run -> (environment, feature, variant key, experiment name)
RUNS = {
    "main": ("experiment", config.FEATURE_MAIN, config.VARIANT_SMART, "Smart ranker vs random (replay)"),
    "validation": ("validation", config.FEATURE_VAL, config.VARIANT_BTS, "BTS replica vs random (validation)"),
    "aa": ("validation", config.FEATURE_AA, config.VARIANT_AA_B, "Random vs random (A/A)"),
    "sandbox": ("sandbox", FEATURE_SBX, config.VARIANT_SMART, "Sandbox plumbing test"),
}
# feature -> variant key (None = plain flag)
FEATURES = {config.FEATURE_MAIN: config.VARIANT_SMART, config.FEATURE_VAL: config.VARIANT_BTS,
            config.FEATURE_AA: config.VARIANT_AA_B, FEATURE_SBX: config.VARIANT_SMART, FEATURE_PARAMS: None}
START_POLL_S, START_TIMEOUT_S = 15, 300


# ---------- small helpers ----------
def write_env_keys(path: Path, mapping: dict[str, str]) -> None:
    """Set KEY=value lines in `path` (create if missing, replace existing incl. `export KEY=`, keep others).

    Atomic: written to a mode-600 temp file in the same directory, then os.replace'd.
    """
    path = Path(path)
    lines = path.read_text().splitlines() if path.exists() else []
    pending = dict(mapping)
    out = []
    for line in lines:
        key = line.split("=", 1)[0].strip().removeprefix("export ").strip()
        out.append(f"{key}={pending.pop(key)}" if key in pending and "=" in line else line)
    out += [f"{k}={v}" for k, v in pending.items()]
    tmp = path.with_name(path.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write("\n".join(out) + "\n")
    os.replace(tmp, path)
    path.chmod(0o600)


def ranker_params_flag_value(artifact: dict) -> str:
    """Exact string stored in the smart_ranker_params flag (see module docstring); <= 20,000 bytes."""
    body = json.loads(canonical_ranker_params(artifact))
    body["sha256"] = ranker_params_sha256(artifact)
    text = json.dumps(body, sort_keys=True, separators=(",", ":"))
    if len(text.encode()) > RANKER_PARAMS_MAX_BYTES:
        raise ValueError(f"flag value too large: {len(text.encode())} bytes")
    return text


def _git(repo: Path, *args: str) -> str:
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def prereg_commit_sha(repo: Path = config.ROOT) -> str | None:
    """Commit of tag `prereg`, else None. No fallback to the last PREREG.md commit: the SHA put in the
    main experiment's hypothesis must be exactly the commit that is tagged."""
    return _git(repo, "rev-list", "-n1", "prereg") or None


def prereg_params_sha(path: Path) -> str | None:
    """The smart_ranker_params SHA-256 recorded in PREREG.md (the tagged copy once `prereg` exists,
    see guards.prereg_text), or None if file/line is absent."""
    text = guards.prereg_text(path)
    if text is None:
        return None
    m = re.search(r"smart_ranker_params`[^\n]*?SHA-256:\*\*\s*`([0-9a-f]{64})`", text)
    return m.group(1) if m else None


def prereg_section1(path: Path) -> str | None:
    """Verbatim text of PREREG.md section 1 (after its heading, up to the next `## `; the tagged copy once
    `prereg` exists), or None if the file/section is missing, empty or still contains a `{{` placeholder."""
    text = guards.prereg_text(path)
    if text is None:
        return None
    m = re.search(r"^## 1\.[^\n]*\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    body = m.group(1).strip() if m else ""
    return body if body and "{{" not in body else None


UNKNOWN_SUBCOMMAND = ("unknown command", "unknown subcommand")


def _adopt(cli, args: list[str], name: str, log=print) -> dict | None:
    """Find an existing object called `name` via a CLI v2 list command, else None.

    CLI v2 `--json` list commands print a bare JSON array (verified in the CLI source). A list failure
    is retried once and then raised: falling through to `create` would make duplicate projects or
    environments. The one exception is an error that clearly says the subcommand is unknown (an older
    CLI), which returns None so the create path runs. Both cases log a warning.
    """
    for attempt in (1, 2):
        try:
            out = cli(args)
            break
        except RuntimeError as err:
            if any(m in str(err).lower() for m in UNKNOWN_SUBCOMMAND):
                log(f"WARNING: `flagsmith {' '.join(args[:2])}` is not a known subcommand; creating instead")
                return None
            log(f"WARNING: `flagsmith {' '.join(args[:2])}` failed (attempt {attempt}/2): {err}")
            if attempt == 2:
                raise RuntimeError(f"`flagsmith {' '.join(args[:2])}` failed twice; refusing to create a duplicate "
                                   "(verify CLI syntax with --help)") from err
    if not isinstance(out, list):
        raise RuntimeError(f"`flagsmith {' '.join(args[:2])} --json` did not print an array "
                           "(verify CLI version >= 2)")
    return next((x for x in out if isinstance(x, dict) and x.get("name") == name), None)


def run_cli(args: list[str], api_key: str):
    """Run `flagsmith <args> --json`; return parsed JSON ({} for empty output).

    Errors name only the leading words of the command (before any flag), never keys.
    """
    cmd = ["flagsmith", *args, "--json"]
    r = subprocess.run(cmd, capture_output=True, text=True, env={**os.environ, "FLAGSMITH_API_KEY": api_key})
    if r.returncode != 0:
        words = []
        for a in args:
            if a.startswith("-"):
                break
            words.append(a)
        raise RuntimeError(f"flagsmith {' '.join(words)} failed (exit {r.returncode}): {r.stderr.strip()[:200]}")
    return json.loads(r.stdout) if r.stdout.strip() else {}


def _pick(d: dict, *names: str, what: str):
    """First non-empty field of a CLI v2 `--json` object; errors list field names only, never values."""
    if not isinstance(d, dict):
        raise RuntimeError(f"{what}: expected a JSON object from the CLI, got {type(d).__name__}")
    for n in names:
        if d.get(n):
            return d[n]
    raise RuntimeError(f"{what}: none of {names} in CLI output (fields: {sorted(d)}) [VERIFY --json shape]")


def _env_key_names(env: str) -> tuple[str, str]:
    return f"FS_{env.upper()}_CLIENT_KEY", f"FS_{env.upper()}_SERVER_KEY"


# ---------- setup ----------
def _ensure_feature(api, cli, project_id, name, variant, ctx):
    try:
        feat = api.get_feature(project_id, name)
    except LookupError:
        cli(["feature", "create", name, "--value", "pending" if variant is None else config.CONTROL,
             "--enabled", *ctx])
        feat = api.get_feature(project_id, name)
    if variant and not any(o.get("key") == variant for o in feat.get("multivariate_options", [])):
        cli(["feature", "variant", "add", name, "--value", variant, "--key", variant, "--weight", "0", *ctx])
        feat = api.get_feature(project_id, name)
    for o in feat.get("multivariate_options", []):
        assert o.get("key"), f"feature {name}: multivariate option {o.get('id')} has an empty key (bug #9154)"
    return feat


def run_setup(*, api_key, org, env_path, ids_path, artifacts_dir, prereg_path, api, cli, repo=config.ROOT,
              log=print, only=None) -> dict:
    """Create/recover everything in spec 8.1-8.5 and write artifacts/flagsmith_ids.json.

    `cli(args) -> dict` runs the flagsmith CLI. `only` limits the runs (e.g. {"sandbox"}).
    Ids are saved after every create so a mid-run failure loses nothing. Existing projects and
    environments are adopted by name before anything is created. Experiments are never started.
    """
    runs = [r for r in RUNS if only is None or r in only]
    envs = [e for e in ENVIRONMENTS if any(RUNS[r][0] == e for r in runs)]
    ids_path = Path(ids_path)
    ids = read_json(ids_path) if ids_path.exists() else {}
    dotenv = {k: v for k, v in dotenv_values(env_path).items() if v} if Path(env_path).exists() else {}

    def save():
        write_json(ids_path, ids)

    def remember(mapping):
        write_env_keys(env_path, mapping)
        dotenv.update(mapping)
        for k in mapping:
            log(f"wrote {k} to .env")

    project_id = ids.get("project_id") or (int(dotenv["FS_PROJECT_ID"]) if dotenv.get("FS_PROJECT_ID") else None)
    if project_id is None:
        found = _adopt(cli, ["project", "list", "--organisation", org], PROJECT_NAME, log)
        out = found or cli(["project", "create", PROJECT_NAME, "--organisation", org])
        project_id = int(_pick(out, "id", what="project create"))
        remember({"FS_PROJECT_ID": str(project_id)})
    ids["project_id"] = project_id
    save()

    for env in envs:                      # 8.1 environments and server keys
        ck, sk = _env_key_names(env)
        if not dotenv.get(ck):
            found = _adopt(cli, ["environment", "list", "--project", PROJECT_NAME], env, log)
            out = found or cli(["environment", "create", env, "--project", PROJECT_NAME])
            remember({ck: _pick(out, "api_key", what="environment create")})   # api_key = client-side key
        if not dotenv.get(sk):
            # live CLI v2 needs the project here too ("Error: no project")
            out = cli(["environment", "key", "create", env, "--name", "replay", "--project", PROJECT_NAME])
            remember({sk: _pick(out, "key", what="environment key create")})   # `ser.` key, shown once

    first_client = dotenv[_env_key_names(envs[0])[0]]
    ctx = ["-p", PROJECT_NAME, "-e", first_client]
    wanted = {RUNS[r][1] for r in runs} | ({FEATURE_PARAMS} if "main" in runs else set())
    feats = {n: _ensure_feature(api, cli, project_id, n, v, ctx) for n, v in FEATURES.items() if n in wanted}

    sha = prereg_commit_sha(Path(repo))
    hyp_main = prereg_section1(prereg_path)
    ids.setdefault("environments", {})
    for env in envs:
        client = dotenv[_env_key_names(env)[0]]
        e = ids["environments"].setdefault(env, {"experiments": {}})
        e.setdefault("experiments", {})
        if not e.get("warehouse_id"):     # 8.3
            existing = api.list_warehouses(client)
            if existing:
                wh = existing[0]
                if wh.get("status") == "created":
                    api.test_warehouse(client, wh["id"])
                e["warehouse_created_at"] = wh.get("created_at")
            else:
                wh = api.create_flagsmith_warehouse(client)
                api.test_warehouse(client, wh["id"])
                e["warehouse_created_at"] = datetime.now(timezone.utc).isoformat()
            e["warehouse_id"] = wh["id"]
            save()
        if not e.get("metric_id"):        # 8.4
            e["metric_id"] = api.create_metric(client, "Recommendation click", config.METRIC_EVENT,
                                               "Recorded shopper clicked the recommended item")["id"]
            save()
        for run in (r for r in runs if RUNS[r][0] == env and r not in e["experiments"]):   # 8.5
            _, fname, variant, title = RUNS[run]
            if run == "main" and not (sha and hyp_main):
                log("refusing to create the main experiment: needs the `prereg` tag (its commit SHA goes into the "
                    "hypothesis) AND a filled PREREG.md section 1 (fill it, commit, tag prereg, rerun setup)")
                continue
            feat = feats[fname]
            opt = next(o for o in feat["multivariate_options"] if o["key"] == variant)
            hyp = (f"{hyp_main} (PREREG commit {sha})" if run == "main"
                   else f"{title}: pipeline/validation run, see spec section 8.")
            try:
                exp_id = api.create_experiment(client, feat["id"], title, hyp, e["metric_id"], opt["id"])["id"]
            except FlagsmithAPIError as err:
                if err.status != 409:
                    raise
                exp_id = next(x["id"] for x in api.list_experiments(client)
                              if x.get("status") != "completed"
                              and (x["feature"]["id"] if isinstance(x["feature"], dict) else x["feature"]) == feat["id"])
            e["experiments"][run] = {"id": exp_id, "feature_id": feat["id"], "option_id": opt["id"],
                                     "variant_key": variant}
            save()

    if "main" in runs:                    # amendment E: remote-config ranker parameters
        art_path = Path(artifacts_dir) / "smart_ranker.json"
        prereg_sha = prereg_params_sha(prereg_path)
        main_exp = ids["environments"].get("experiment", {}).get("experiments", {}).get("main", {})
        if main_exp.get("started_at"):
            log(f"skip {FEATURE_PARAMS}: main experiment already started (value must not change)")
        elif not art_path.exists():
            log(f"skip {FEATURE_PARAMS}: {art_path.name} not found")
        else:
            art = read_json(art_path)
            if prereg_sha is None:
                log(f"skip {FEATURE_PARAMS}: PREREG.md records no params SHA yet (run script 04)")
            elif prereg_sha != ranker_params_sha256(art):
                raise RuntimeError(f"{art_path.name} SHA does not match the smart_ranker_params SHA recorded in "
                                   "PREREG.md: the ranker changed after pre-registration; not writing the flag")
            else:
                api.set_feature_value(dotenv[_env_key_names("experiment")[0]], feats[FEATURE_PARAMS]["id"],
                                      ranker_params_flag_value(art))
                log(f"set {FEATURE_PARAMS} in environment experiment (sha {prereg_sha[:12]}...)")
    log("Next: wait at least 5 minutes before building any SDK client (ingestion key cache is 300 s).")
    return ids


# ---------- start ----------
def start_run(run, ids, client_key, api, fs, sleep=time.sleep, clock=time.monotonic) -> dict:
    """Start experiment `run` (skipped if already running), poll update_environment() every 15 s up
    to 5 min until the probe passes, then record started_at in `ids` (caller saves). `fs` must be an
    SDK client with enable_events=False. Raises TimeoutError if the probe never passes."""
    env, feature, _, _ = RUNS[run]
    exp = ids["environments"][env]["experiments"][run]
    if api.get_experiment(client_key, exp["id"]).get("status") != "running":
        api.start_experiment(client_key, exp["id"])
    t0 = clock()
    while True:
        fs.update_environment()
        probe = check_experiment_live(fs, feature)
        if probe["ok"]:
            break
        if clock() - t0 + START_POLL_S > START_TIMEOUT_S:
            raise TimeoutError(f"probe not ok after {START_TIMEOUT_S}s: {probe}")
        sleep(START_POLL_S)
    # Prefer the server's start time; never move an existing value later (tag-before-start proof).
    server_started = api.get_experiment(client_key, exp["id"]).get("started_at")
    exp["started_at"] = server_started or exp.get("started_at") or datetime.now(timezone.utc).isoformat()
    return {"started_at": exp["started_at"], "probe": probe}
