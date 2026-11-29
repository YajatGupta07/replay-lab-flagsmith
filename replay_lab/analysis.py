"""Results, reconciliation, the pre-registered decision, validation and the local A/A study.

Flagsmith results are the source of truth; every local number here is a labelled cross-check
(spec 10, amendment 1 A4 / B / C / D).

Formulas / rules implemented
----------------------------
Decision (A4), ship `smart` only if BOTH hold
    rule_1: Flagsmith ci_low > 0 for the variant (two-sided 95%, so chance_to_win >= 0.975;
            chance_to_win is reported, never used separately)
    rule_2: the time-block bootstrap 95% CI of relative lift excludes 0
Flagsmith's winner banner is ignored.

Block permutation (C, D): per 10-minute block take the accepted-row count n_b and click count
k_b. One permutation labels a random half of the BLOCKS "control" and the rest "treatment";
arm totals are matrix products of the 0/1 label matrix with (n_b, k_b), so 1,000 permutations
are one vectorised pass. For each permutation Flagsmith's formula (stats.flagsmith_inference,
sum_squares == sum for 0/1 clicks) gives lift, ci_low, chance_to_win.
    false-positive rate = share of permutations with ci_low > 0
    sd_ratio  = SD of the permuted lifts / mean formula SE   (inflation factor = sd_ratio^2)
    SRM sign-flip p-value: with the OBSERVED per-block imbalance d_b = n_t,b - n_c,b, flip the sign of
        each block at random (R = 1,000) and take p = (1 + #{|sum(+-d_b)| >= |sum d_b|}) / (1 + R).
        Under a fair split d_b is symmetric about 0 whatever the block's traffic volume, so the null
        spread comes from the real imbalance, not from day/night volume differences.
    The A/A false-positive share and SD ratio are conservative upper bounds for the real row-level
        hashed assignment (whole blocks share one label there, rows do not).

Validation (B), absolute CTRs throughout
    V1 (descriptive): BTS live CTR (ALL) inside the 95% Wilson interval of Flagsmith's
       bts_replica CTR sum/n.       Wilson: (p + z^2/2n +- z sqrt(p(1-p)/n + z^2/4n^2)) / (1 + z^2/n)
    V2: IPW CTR of bts_replica pooled over campaigns, V = sum_i click_i K_c pi(item_i|row_i) / N
        (random log, mu = 1/K_c), within +-10% of BTS live pooled CTR.
    V3: the V2 block-bootstrap 95% CI excludes the random log's pooled CTR.
"""
from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

import altair as alt
import numpy as np
import pandas as pd
from scipy.stats import chi2, norm

from replay_lab import config, guards
from replay_lab.artifacts import write_json
from replay_lab.flagsmith_api import FlagsmithAPIError
from replay_lab.policies import BTSReplica, RowContext
from replay_lab.stats import (ArmStats, Z_95, _block_sums, beta_binomial_prob, block_bootstrap_lift_detail,
                              block_ids, flagsmith_inference, srm_pvalue)

RULE_TEXT = ("Ship `smart` only if BOTH hold: (1) Flagsmith ci_low > 0 for smart (two-sided 95%); "
             "(2) the time-block bootstrap 95% CI for relative lift excludes 0.")
THROTTLE_SLEEP_S = 60
MATCH_TOL = 0.005
FORMULA_TOL = 1e-6
PERMUTATIONS = 1000


# ------------------------------------------------------------------ Flagsmith results
def refresh_and_wait(api, env_key: str, exp_id: int, poll_s: float = 30, timeout_s: float = 900,
                     sleep=time.sleep, run: str = "run") -> dict:
    """POST a refresh (sleeping 60 s and retrying on 429), then poll until as_of changes.

    Time is counted from the sleeps requested, so an injected `sleep` still honours `timeout_s`.
    Saves the raw JSON to results/flagsmith_results_{run}_{as_of}.json and returns it.
    """
    previous = api.get_results(env_key, exp_id)
    prev_as_of = previous.get("as_of") if previous else None
    waited = 0.0

    def wait(s):
        nonlocal waited
        if waited + s > timeout_s:
            raise TimeoutError(f"no fresh Flagsmith results within {timeout_s}s")
        sleep(s)
        waited += s

    while api.refresh_results(env_key, exp_id) == 429:
        wait(THROTTLE_SLEEP_S)
    while True:
        res = api.get_results(env_key, exp_id)
        if res is not None and res.get("as_of") != prev_as_of:
            as_of = "".join(ch if ch.isalnum() else "-" for ch in str(res.get("as_of")))
            write_json(config.RESULTS_DIR / f"flagsmith_results_{run}_{as_of}.json", res)
            return res
        wait(poll_s)


def wait_for_final(api, env_key: str, exp_id: int, poll_s: float = 60, timeout_s: float = 1800,
                   sleep=time.sleep) -> dict:
    """Poll GET results until `is_final` is true; raise TimeoutError otherwise.

    Live sandbox rehearsal (2026-11-29): after Complete, Flagsmith Cloud left results non-final for
    25+ minutes until one `results/refresh/` POST (accepted with 202), then finalised within
    seconds. So if the first GET is not final, request one refresh (again on a later poll if it
    was throttled with 429); a 400 ("already final") just means keep polling. As in
    refresh_and_wait, time is counted from the sleeps requested.
    """
    waited, refreshed = 0.0, False
    while True:
        res = api.get_results(env_key, exp_id)
        if res is not None and res.get("is_final"):
            return res
        if not refreshed:
            try:
                refreshed = api.refresh_results(env_key, exp_id) == 202
            except FlagsmithAPIError as e:
                if e.status != 400:
                    raise
                refreshed = True
        if waited + poll_s > timeout_s:
            raise TimeoutError(f"results not final within {timeout_s}s")
        sleep(poll_s)
        waited += poll_s


def _metric(results: dict | None) -> dict | None:
    metrics = ((results or {}).get("payload") or {}).get("metrics") or []
    return metrics[0] if metrics else None


def extract_arms(results: dict | None, variant_key: str) -> tuple[ArmStats, ArmStats] | None:
    """(control, variant) ArmStats from the first metric, or None if anything is missing."""
    m = _metric(results)
    variants = (m or {}).get("variants") or {}
    if config.CONTROL not in variants or variant_key not in variants:
        return None
    return tuple(ArmStats(int(variants[k]["n"]), float(variants[k]["sum"]), float(variants[k]["sum_squares"]))
                 for k in (config.CONTROL, variant_key))


def extract_inference(results: dict | None, variant_key: str) -> dict | None:
    """Flagsmith's {lift, ci_low, ci_high, chance_to_win} for the variant (None while it is null)."""
    m = _metric(results)
    return ((m or {}).get("inference") or {}).get(variant_key)


def _mirror_counts(mirror: pd.DataFrame, variant_key: str) -> dict:
    """Per variant: distinct identities (n) and distinct identities with a click (sum)."""
    out = {}
    for v in (config.CONTROL, variant_key):
        d = mirror[mirror["variant"] == v]
        out[v] = {"n": int(d["identity_sha"].nunique()),
                  "sum": int(d.loc[d["click"] > 0, "identity_sha"].nunique())}
    return out


def reconcile(results: dict | None, mirror: pd.DataFrame, variant_key: str) -> dict:
    """Compare mirror identities/clicks with Flagsmith's n and sum (spec 10.2).

    n_match: both arms' identities within 0.5% (relative).
    clicks_match (ruling R20): both arms' clicking identities within max(0.5% relative, 1 click), so a
    single duplicate or late event on a small click count does not block the decision.
    """
    local = _mirror_counts(mirror, variant_key)
    arms = extract_arms(results, variant_key)
    if arms is None:
        return {"n_match": False, "clicks_match": False, "mirror": local, "flagsmith": None}
    fs = {config.CONTROL: {"n": arms[0].n, "sum": arms[0].sum}, variant_key: {"n": arms[1].n, "sum": arms[1].sum}}

    def close(a, b):
        return abs(a - b) <= MATCH_TOL * max(a, b)

    def close_clicks(a, b):
        return abs(a - b) <= max(MATCH_TOL * max(a, b), 1)

    return {"n_match": all(close(local[k]["n"], fs[k]["n"]) for k in fs),
            "clicks_match": all(close_clicks(local[k]["sum"], fs[k]["sum"]) for k in fs),
            "mirror": local, "flagsmith": fs}


# ------------------------------------------------------------------ block machinery
def _block_table(mirror: pd.DataFrame, block_minutes: int):
    """Per-block accepted rows n_b and clicks k_b of the whole mirror (labels ignored)."""
    ids = block_ids(mirror["ts_logged"], block_minutes)
    return _block_sums(ids, np.ones(len(mirror)), mirror["click"].to_numpy(dtype=float))


def _permuted_arms(n_b, k_b, runs: int, seed: int):
    """(n_c, k_c, n_t, k_t), each of length `runs`: a random half of the blocks is control."""
    nb = len(n_b)
    if nb < 2:
        raise ValueError("block permutation needs at least 2 blocks")
    base = np.arange(nb) < nb // 2
    mask = np.random.default_rng(seed).permuted(np.tile(base, (runs, 1)), axis=1).astype(float)
    n_c, k_c = mask @ n_b, mask @ k_b
    return n_c, k_c, n_b.sum() - n_c, k_b.sum() - k_c


def _formula(n_c, k_c, n_t, k_t):
    """stats.flagsmith_inference vectorised for 0/1 metrics (sum_squares == sum); NaN where undefined."""
    with np.errstate(divide="ignore", invalid="ignore"):
        m_c, m_t = k_c / n_c, k_t / n_t
        s2_c = (k_c - k_c**2 / n_c) / (n_c - 1)
        s2_t = (k_t - k_t**2 / n_t) / (n_t - 1)
        var = s2_t / (n_t * m_c**2) + m_t**2 * s2_c / (n_c * m_c**4)
        se, lift = np.sqrt(var), (m_t - m_c) / m_c
    bad = (k_c == 0) | (n_c < 2) | (n_t < 2) | ~(var > 0)
    se, lift = np.where(bad, np.nan, se), np.where(bad, np.nan, lift)
    return lift, se


def srm_block_permutation_p(mirror: pd.DataFrame, variant_key: str, block_minutes: int,
                            runs: int = PERMUTATIONS, seed: int = 0) -> float:
    """Sign-flip SRM p-value on per-block imbalance d_b = n_t,b - n_c,b (module docstring)."""
    ids = block_ids(mirror["ts_logged"], block_minutes)
    n_c, n_t = _block_sums(ids, (mirror["variant"] == config.CONTROL).to_numpy(),
                           (mirror["variant"] == variant_key).to_numpy())
    d = n_t - n_c
    signs = np.random.default_rng(seed).choice([-1.0, 1.0], size=(runs, len(d)))
    return float((1 + np.sum(np.abs(signs @ d) >= abs(d.sum()))) / (1 + runs))


def aa_study(mirror: pd.DataFrame, runs: int = PERMUTATIONS, seed: int = 0, block_minutes: int = config.BLOCK_MINUTES,
             path: Path | None = None) -> dict:
    """Local A/A study (amendment C): permute variant labels at block level on accepted rows.

    Returns share_ci_low_gt0 (the decision rule's real false-positive rate), share_win_95
    (chance_to_win >= 0.95), share_naive_srm_lt_001, chance_hist (20 bins on [0,1]), sd_ratio and
    inflation = sd_ratio^2. Inflation and false-positive share are conservative upper bounds for the
    real row-level hashed assignment. The optional peeking illustration is not implemented.
    """
    t0 = time.perf_counter()
    n_b, k_b = _block_table(mirror, block_minutes)
    n_c, k_c, n_t, k_t = _permuted_arms(n_b, k_b, runs, seed)
    lift, se = _formula(n_c, k_c, n_t, k_t)
    ok = ~np.isnan(se)
    lift, se = lift[ok], se[ok]
    chance = norm.cdf(lift / se)
    srm_p = chi2.sf((n_c - n_t) ** 2 / (n_c + n_t), 1)
    sd_ratio = float(np.std(lift, ddof=1) / np.mean(se))
    out = {"runs": runs, "valid_runs": int(ok.sum()), "n_blocks": int(len(n_b)), "block_minutes": block_minutes,
           "share_ci_low_gt0": float(np.mean(lift - Z_95 * se > 0)), "share_win_95": float(np.mean(chance >= 0.95)),
           "share_naive_srm_lt_001": float(np.mean(srm_p < 0.001)),
           "chance_hist": np.histogram(chance, bins=20, range=(0, 1))[0].tolist(),
           "sd_ratio": sd_ratio, "inflation": sd_ratio**2,
           "note": "conservative upper bounds for row-level hashed assignment (whole blocks share a label here)", "seconds": time.perf_counter() - t0}
    if path is not None:
        write_json(path, out)
    return out


# ------------------------------------------------------------------ decision
def prereg_commit_sha() -> str | None:
    r = subprocess.run(["git", "rev-list", "-n1", "prereg"], cwd=config.ROOT, capture_output=True, text=True)
    return r.stdout.strip() or None if r.returncode == 0 else None


def _git_out(*args: str, timeout: float | None = None) -> str | None:
    """stdout of `git <args>` in the repo, or None on any failure (never prompts for credentials)."""
    try:
        r = subprocess.run(["git", *args], cwd=config.ROOT, capture_output=True, text=True, timeout=timeout,
                           env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() or None if r.returncode == 0 else None


def prereg_evidence(started_at: str | None) -> dict:
    """Timing evidence stored in decision.json (fix wave item 9). It shows the tag's commit time
    precedes the experiment start; commit time is author-controlled, so it does not prove the order.
    The remote tag sha (if `origin` exists) and Flagsmith's server-side started_at are the stronger
    anchors, together with the PREREG commit sha in the experiment hypothesis."""
    remote = _git_out("ls-remote", "--tags", "origin", "refs/tags/prereg", timeout=30) if _git_out(
        "remote", "get-url", "origin") else None
    return {"prereg_tag_commit_time": _git_out("log", "-1", "--format=%cI", "prereg"),
            "experiment_started_at": started_at,
            "prereg_remote_sha": remote.split()[0] if remote else None,
            "code_changed_since_prereg": guards.code_changed_since_prereg(config.ROOT)}


def decide(results: dict | None, mirror: pd.DataFrame, variant_key: str, block_minutes: int, B: int, seed: int) -> dict:
    """Apply the pre-registered rule mechanically (module docstring). Null results give ship False."""
    arms = extract_arms(results, variant_key)
    fs = extract_inference(results, variant_key)
    boot = block_bootstrap_lift_detail(mirror, block_minutes, B, seed, control=config.CONTROL, treatment=variant_key)
    rule_1 = bool(fs is not None and fs["ci_low"] > 0)
    rule_2 = bool(boot["ci_low"] > 0 or boot["ci_high"] < 0)       # CI excludes 0
    if arms is None:
        local = _mirror_counts(mirror, variant_key)
        arms = tuple(ArmStats(local[k]["n"], local[k]["sum"], local[k]["sum"]) for k in (config.CONTROL, variant_key))
        flagsmith = None
    else:
        flagsmith = dict(fs) if fs else {}
        flagsmith.update(n_control=arms[0].n, n_treatment=arms[1].n, sum_control=arms[0].sum,
                         sum_treatment=arms[1].sum, as_of=(results or {}).get("as_of"),
                         is_final=(results or {}).get("is_final"))
    matches = False
    if fs is not None and extract_arms(results, variant_key) is not None:
        ours = flagsmith_inference(*arms)
        matches = all(abs(ours[k] - fs[k]) <= FORMULA_TOL for k in ours)
    if results is None or extract_arms(results, variant_key) is None:
        reason = "no Flagsmith results"
    elif fs is None:
        reason = "Flagsmith inference null (an arm has n<50 or sum<5)"
    elif not rule_1:
        reason = f"rule_1 failed: ci_low={fs['ci_low']:.4f}"
    elif not rule_2:
        reason = f"rule_2 failed: bootstrap CI [{boot['ci_low']:.4f}, {boot['ci_high']:.4f}] includes 0"
    else:
        reason = "both rules passed"
    return {"rule": RULE_TEXT, "reason": reason, "rule_1": rule_1, "rule_2": rule_2, "ship": rule_1 and rule_2,
            "flagsmith": flagsmith, "bootstrap_ci": boot, "formula_matches_flagsmith": matches,
            "srm_p": {"naive_chi_squared": srm_pvalue(arms[0].n, arms[1].n),
                      "block_permutation": srm_block_permutation_p(mirror, variant_key, block_minutes, seed=seed)},
            "beta_binomial": beta_binomial_prob(*arms), "prereg_sha": prereg_commit_sha()}


# ------------------------------------------------------------------ validation
def wilson_interval(k: float, n: float, z: float = Z_95) -> tuple[float, float]:
    """Wilson score interval for a proportion (module docstring)."""
    p = k / n
    centre = p + z**2 / (2 * n)
    half = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2))
    denom = 1 + z**2 / n
    return float((centre - half) / denom), float((centre + half) / denom)


def _ratio_ci(num: np.ndarray, den: np.ndarray, B: int, seed: int) -> dict:
    """Point estimate sum(num)/sum(den) and block-bootstrap 95% CI (blocks resampled whole)."""
    nb = len(num)
    pick = np.random.default_rng(seed).integers(0, nb, (B, nb))
    draws = num[pick].sum(axis=1) / den[pick].sum(axis=1)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return {"est": float(num.sum() / den.sum()), "ci_low": float(lo), "ci_high": float(hi)}


_BLK = "CAST(floor(epoch(ts) / %d) AS BIGINT)" % (config.BLOCK_MINUTES * 60)


def _block_counts(con, policy: str, campaigns: list[str], start: str, end: str) -> pd.DataFrame:
    """Rows n and clicks k per 10-minute block, summed over `campaigns` (index = block id)."""
    guards.require_prereg()
    from replay_lab import data
    parts = [data.load_window(con, policy, c, start, end, ["ts", "click"], allow_replay_clicks=True, ordered=False)
             .aggregate(f"{_BLK} AS blk, count(*)::DOUBLE AS n, sum(click)::DOUBLE AS k", "blk").df()
             for c in campaigns]
    return pd.concat(parts).groupby("blk").sum()


def _ipw_numerator(con, replicas: dict[str, BTSReplica], start: str, end: str) -> pd.Series:
    """Per block: sum over random-log clicked rows of K_c * pi_replica(item | row)."""
    guards.require_prereg()
    from replay_lab import data
    out = []
    for c, rep in replicas.items():
        clicked = data.load_window(con, "random", c, start, end, ["ts", "item_id", "position", "click"],
                                   allow_replay_clicks=True, ordered=False).filter("click = 1").df()
        k_items = config.CAMPAIGNS[c]
        w = [k_items * rep.prob(RowContext(c, "ipw", pd.Timestamp(t), int(p), None), int(i))
             for t, i, p in zip(clicked["ts"], clicked["item_id"], clicked["position"])]
        blk = block_ids(clicked["ts"], config.BLOCK_MINUTES)
        out.append(pd.Series(w, index=blk, dtype=float))
    return pd.concat(out).groupby(level=0).sum() if out else pd.Series(dtype=float)


def build_validation_chart(rep: dict) -> alt.LayerChart:
    """Absolute CTRs with intervals plus the +-10% band around BTS's live pooled CTR."""
    rows = [("Random live (pooled)", rep["ctr_random_pooled"]), ("BTS live (pooled)", rep["ctr_bts_pooled"]),
            ("BTS predicted by IPW (pooled)", rep["ipw_bts"]), ("Random live (ALL)", rep["ctr_random_live"]),
            ("BTS live (ALL)", rep["ctr_bts_live"])]
    if rep.get("flagsmith_bts_ctr"):
        rows.append(("BTS predicted by Flagsmith replay (ALL)", rep["flagsmith_bts_ctr"]))
    df = pd.DataFrame([{"series": n, **{k: v[k] for k in ("est", "ci_low", "ci_high")}} for n, v in rows if v])
    live = rep["ctr_bts_pooled"]["est"]
    band = pd.DataFrame({"lo": [live * 0.9], "hi": [live * 1.1]})
    x = alt.X("series:N", sort=None, title=None, axis=alt.Axis(labelAngle=-30))
    return (alt.Chart(band).mark_rect(opacity=0.15, color="gray").encode(y="lo:Q", y2="hi:Q")
            + alt.Chart(df).mark_bar().encode(x=x, y=alt.Y("est:Q", title="Absolute CTR"))
            + alt.Chart(df).mark_rule().encode(x=x, y="ci_low:Q", y2="ci_high:Q")
            ).properties(title="Validation: absolute CTRs (grey band = BTS live pooled +-10%)")


def validation_report(con, results: dict | None, replica: BTSReplica | dict[str, BTSReplica], B: int, seed: int,
                      start: str = config.VAL_START, end: str = config.VAL_END,
                      out_dir: Path | None = None) -> dict:
    """V1/V2/V3 (module docstring). `replica` is one BTSReplica (campaign ALL) or {campaign: replica}.

    Reads random-log clicks, so it needs the prereg tag. Pooled values cover the campaigns that
    have a replica. Writes validation.json and validation_chart.png into `out_dir`.
    """
    guards.require_prereg()
    replicas = {"all": replica} if isinstance(replica, BTSReplica) else dict(replica)
    camps = list(replicas)
    rand_all, bts_all = (_block_counts(con, p, ["all"], start, end) for p in ("random", "bts")) \
        if "all" in camps else (None, None)
    rand_p, bts_p = (_block_counts(con, p, camps, start, end) for p in ("random", "bts"))

    def ctr(t):
        return None if t is None else _ratio_ci(t["k"].to_numpy(), t["n"].to_numpy(), B, seed)

    ctr_rand_all, ctr_bts_all, ctr_rand_p, ctr_bts_p = ctr(rand_all), ctr(bts_all), ctr(rand_p), ctr(bts_p)
    num = _ipw_numerator(con, replicas, start, end).reindex(rand_p.index, fill_value=0.0)
    ipw = _ratio_ci(num.to_numpy(), rand_p["n"].to_numpy(), B, seed)

    arms = extract_arms(results, config.VARIANT_BTS)
    fs_ctr = None
    if arms is not None:
        lo, hi = wilson_interval(arms[1].sum, arms[1].n)
        fs_ctr = {"est": arms[1].mean, "ci_low": lo, "ci_high": hi, "n": arms[1].n}
    v1 = {"label": "descriptive", "passed": None}
    if fs_ctr and ctr_bts_all:
        v1["passed"] = bool(fs_ctr["ci_low"] <= ctr_bts_all["est"] <= fs_ctr["ci_high"])
    rel = abs(ipw["est"] - ctr_bts_p["est"]) / ctr_bts_p["est"]
    rep = {"ctr_random_live": ctr_rand_all, "ctr_bts_live": ctr_bts_all, "ctr_random_pooled": ctr_rand_p,
           "ctr_bts_pooled": ctr_bts_p, "campaigns_pooled": camps,
           "ratio_live": None if ctr_bts_all is None else ctr_bts_all["est"] / ctr_rand_all["est"],
           "lift_live": None if ctr_bts_all is None else ctr_bts_all["est"] / ctr_rand_all["est"] - 1,
           "flagsmith_lift": extract_inference(results, config.VARIANT_BTS), "flagsmith_bts_ctr": fs_ctr,
           "ipw_bts": ipw, "V1": v1,
           "pooling_note": ("IPW is weighted by the random-log campaign mix (denominator = random-log rows); "
                            "the BTS live pooled CTR is weighted by the BTS-log campaign mix"),
           "V2": {"rel_diff": rel, "passed": bool(rel <= 0.10)},
           "V3": {"passed": bool(ipw["ci_low"] > ctr_rand_p["est"] or ipw["ci_high"] < ctr_rand_p["est"])}}
    out_dir = Path(out_dir or config.RESULTS_DIR)
    write_json(out_dir / "validation.json", rep)
    build_validation_chart(rep).save(str(out_dir / "validation_chart.png"), format="png")
    return rep
