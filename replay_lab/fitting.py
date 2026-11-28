"""Fitting of the SmartRanker and the BTS replica, plus the out-of-sample lift estimate.

Spec 6.3 / 6.4 / 7.1 as amended (amendment 1, A1/A3). All aggregation over the (large) Parquet
logs happens in DuckDB SQL; only small summaries (per item/position, per time block) reach
pandas/numpy. The SmartRanker is fitted on the BTS log ONLY. Random-log clicks are never read
here (they are replay data and `data.load_window` would raise before the `prereg` tag).

Formulas
--------
Position multipliers (BTS log, compared WITHIN item so BTS's item-by-position selection
cancels). With clicks_ip / imps_ip per item i and position p, and ctr_i = sum_p clicks_ip /
sum_p imps_ip:
    raw_p      = sum_i clicks_ip / sum_i (imps_ip * ctr_i)      (observed / expected clicks)
    pos_mult_p = raw_p / [ sum_p imps_p raw_p / sum_p imps_p ]  (impression-weighted mean = 1)
Per item i (BTS rows only):
    clicks_i  = sum of click over the item's rows
    eff_imp_i = sum over the item's rows of pos_mult[position]
Empirical-Bayes shrinkage. Raw rates r_i = clicks_i / eff_imp_i with weights w_i = eff_imp_i:
    mu  = sum(w r) / sum(w)                 (weighted mean = total clicks / total eff. impressions)
    var = sum(w (r - mu)^2) / sum(w)        (weighted variance of the observed rates)
    Beta(alpha, beta) by method of moments:
        k = mu (1 - mu) / var - 1,   alpha = mu k,   beta = (1 - mu) k
    score_i = (clicks_i + alpha) / (eff_imp_i + alpha + beta)       (posterior mean)
  `var` includes binomial sampling noise, so the fitted prior is, if anything, weaker than the
  true spread of item CTRs (a conservative choice). If mu is 0 or 1, var <= 0 or k <= 0 the
  moments are degenerate: a weak prior of total strength 2 centred on mu is used and
  `prior_fallback` is recorded as true.
Affinity multiplier (BTS log, a = affinity of the item that was shown):
    m_aff = CTR(a > 0) / CTR(a = 0)
    m     = 1 + (m_aff - 1) * n_aff / (n_aff + 2000)       n_aff = BTS rows with a > 0
  2000 is a pseudo-count fixed before any replay data was looked at. Its CI is a row bootstrap:
  resampling rows i.i.d. is the same as drawing the four cell counts (affinity x click) from a
  multinomial with the observed cell shares, so no rows need to be loaded.
Out-of-sample estimate (INDICATIVE only: BTS propensities are noisy). Refit on BTS
[TRAIN_START, FIT_INNER_END), evaluate on BTS [FIT_INNER_END, TRAIN_END) with self-normalised
inverse propensity weighting. With logged propensity mu_i clipped below at 1e-4, and pi_i = the
target policy's probability of the logged item:
    V_hat = sum(click_i * pi_i / mu_i) / sum(pi_i / mu_i)
  smart: pi_i = 1 if the SmartRanker's item at the row's position equals the logged item else 0.
  random: pi_i = 1/K.   lift = V_smart / V_random - 1.
  The CI resamples whole time blocks (BLOCK_MINUTES) and recomputes the lift each draw.
BTS replica table: freq[bucket, position, item] = count / sum over items of count, with
    bucket = floor(epoch seconds / (bucket_hours * 3600)), the same epoch-aligned floor the
    policy uses.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from replay_lab import config, data
from replay_lab.stats import block_ids

AFFINITY_PSEUDO_COUNT = 2000
FALLBACK_PRIOR_STRENGTH = 2.0     # alpha + beta of the weak prior used on degenerate moments
EVAL_CHUNK_ROWS = 100_000
PROPENSITY_FLOOR = 1e-4          # logged BTS propensities are clipped below at this value


# ------------------------------------------------------------------ small SQL helpers
def shown_affinity_sql(campaign: str) -> str:
    """SQL expression: affinity of the item that was shown (aff_{item_id}) for this row."""
    k = config.CAMPAIGNS[campaign]
    return "CASE item_id " + " ".join(f"WHEN {i} THEN aff_{i}" for i in range(k)) + " END"


def window_row_count(con, policy: str, campaign: str, start: str, end: str) -> int:
    """Number of rows with start <= ts < end (no click is read)."""
    rel = data.load_window(con, policy, campaign, start, end, ["ts"], ordered=False)
    return int(rel.query("w", "SELECT count(*) FROM w").fetchall()[0][0])


# ------------------------------------------------------------------ step 1: position effects
def item_position_counts(con, campaign: str, start: str, end: str) -> pd.DataFrame:
    """Per (item_id, position) of the BTS log: rows `n` and `clicks`."""
    rel = data.load_window(con, "bts", campaign, start, end, ["item_id", "position", "click"], ordered=False)
    return rel.query("w", "SELECT item_id::INT item_id, position::INT position, "
                          "count(*)::DOUBLE n, sum(click)::DOUBLE clicks FROM w "
                          "GROUP BY item_id, position").fetchdf()


def pos_mult_from_counts(counts: pd.DataFrame) -> dict[int, float]:
    """Within-item position multipliers from (item_id, position, n, clicks); see module doc."""
    c = counts.copy()
    item = c.groupby("item_id")[["n", "clicks"]].sum()
    ctr = (item["clicks"] / item["n"]).rename("ctr")
    c = c.join(ctr, on="item_id")
    c["expected"] = c["n"] * c["ctr"]
    by_pos = c.groupby("position")[["n", "clicks", "expected"]].sum()
    if by_pos["expected"].sum() <= 0:
        raise ValueError("no BTS clicks in the window: cannot estimate position multipliers")
    raw = {int(p): (r.clicks / r.expected if r.expected > 0 else 1.0) for p, r in by_pos.iterrows()}
    norm = sum(by_pos.loc[p, "n"] * raw[p] for p in raw) / by_pos["n"].sum()
    return {p: raw.get(p, 1.0) / norm for p in config.POSITIONS}


def position_multipliers(con, campaign: str, start: str, end: str) -> dict[int, float]:
    """pos_mult[p] from the BTS log in [start, end), impression-weighted mean 1."""
    return pos_mult_from_counts(item_position_counts(con, campaign, start, end))


# ------------------------------------------------------------------ steps 2-3: items, shrinkage
def fit_beta_prior(clicks: np.ndarray, eff_imp: np.ndarray) -> tuple[float, float, bool]:
    """Weighted method-of-moments Beta(alpha, beta); returns (alpha, beta, prior_fallback)."""
    clicks, eff_imp = np.asarray(clicks, float), np.asarray(eff_imp, float)
    seen = eff_imp > 0
    if not seen.any():
        raise ValueError("no effective impressions: cannot fit a prior")
    w, r = eff_imp[seen], clicks[seen] / eff_imp[seen]
    mu = float((w * r).sum() / w.sum())
    var = float((w * (r - mu) ** 2).sum() / w.sum())
    if 0 < mu < 1 and var > 0:
        k = mu * (1 - mu) / var - 1
        if k > 0:
            return mu * k, (1 - mu) * k, False
    mu = min(max(mu, 1e-6), 1 - 1e-6)
    return mu * FALLBACK_PRIOR_STRENGTH, (1 - mu) * FALLBACK_PRIOR_STRENGTH, True


def shrunk_scores(clicks: np.ndarray, eff_imp: np.ndarray):
    """(alpha, beta, prior_fallback, scores) with score_i = (clicks_i+alpha)/(eff_imp_i+alpha+beta)."""
    a, b, fb = fit_beta_prior(clicks, eff_imp)
    scores = (np.asarray(clicks, float) + a) / (np.asarray(eff_imp, float) + a + b)
    return a, b, fb, scores


# ------------------------------------------------------------------ step 4: affinity multiplier
def shrink_m(n_aff: float, k_aff: float, n_non: float, k_non: float) -> float:
    """m = 1 + (m_aff - 1) * n_aff / (n_aff + 2000); 1.0 when m_aff is undefined."""
    if n_aff <= 0 or n_non <= 0 or k_non <= 0:
        return 1.0
    m_aff = (k_aff / n_aff) / (k_non / n_non)
    return 1.0 + (m_aff - 1.0) * n_aff / (n_aff + AFFINITY_PSEUDO_COUNT)


def affinity_counts(con, campaign: str, start: str, end: str) -> dict[str, float]:
    """BTS-log rows and clicks split by shown-item affinity > 0 (aff) vs = 0 (non)."""
    cols = ["item_id", "click", *data.affinity_columns(campaign)]
    rel = data.load_window(con, "bts", campaign, start, end, cols, ordered=False)
    a = f"(({shown_affinity_sql(campaign)}) > 0)"
    n, k, n_aff, k_aff = rel.query(
        "w", f"SELECT count(*), sum(click), sum({a}::INT), sum({a}::INT * click) FROM w").fetchall()[0]
    n, k, n_aff, k_aff = (float(x or 0) for x in (n, k, n_aff, k_aff))
    return {"n_aff": n_aff, "k_aff": k_aff, "n_non": n - n_aff, "k_non": k - k_aff}


def bootstrap_m(counts: dict[str, float], B: int, seed: int) -> tuple[float, float]:
    """2.5/97.5 percentiles of the shrunk m over B row-bootstrap draws (multinomial cells)."""
    cells = np.array([counts["k_aff"], counts["n_aff"] - counts["k_aff"],
                      counts["k_non"], counts["n_non"] - counts["k_non"]], float)
    total = int(cells.sum())
    if total == 0:
        return 1.0, 1.0
    draws = np.random.default_rng(seed).multinomial(total, cells / total, size=B)
    ka, na = draws[:, 0], draws[:, 0] + draws[:, 1]
    kn, nn = draws[:, 2], draws[:, 2] + draws[:, 3]
    ok = (na > 0) & (nn > 0) & (kn > 0)
    if not ok.any():
        return 1.0, 1.0
    m_aff = (ka[ok] / na[ok]) / (kn[ok] / nn[ok])
    m = 1.0 + (m_aff - 1.0) * na[ok] / (na[ok] + AFFINITY_PSEUDO_COUNT)
    lo, hi = np.percentile(m, [2.5, 97.5])
    return float(lo), float(hi)


# ------------------------------------------------------------------ fit_smart
def fit_smart(con, campaign: str, start: str, end: str, use_affinity: bool) -> dict:
    """Fit one campaign's SmartRanker on the BTS log in [start, end) (A3). Returns the artifact.

    `train_rows` / `train_clicks` count the BTS rows used for item scores.
    """
    k_items = config.CAMPAIGNS[campaign]
    counts = item_position_counts(con, campaign, start, end)
    pos_mult = pos_mult_from_counts(counts)
    counts["eff"] = counts["n"] * counts["position"].map(pos_mult)
    per_item = counts.groupby("item_id")[["clicks", "eff"]].sum().reindex(range(k_items), fill_value=0.0)
    clicks, eff = per_item["clicks"].to_numpy(), per_item["eff"].to_numpy()
    alpha, beta, fallback, scores = shrunk_scores(clicks, eff)
    art = {"pos_mult": pos_mult, "alpha": alpha, "beta": beta, "prior_fallback": fallback,
           "scores": scores.tolist(), "use_affinity": bool(use_affinity),
           "train_rows": int(counts["n"].sum()), "train_clicks": int(counts["clicks"].sum()),
           "item_clicks": clicks.tolist(), "item_eff_imp": eff.tolist(),
           "window": [start, end]}
    if use_affinity:
        c = affinity_counts(con, campaign, start, end)
        lo, hi = bootstrap_m(c, config.BOOTSTRAP_B, config.BOOTSTRAP_SEED)
        art.update(m=shrink_m(**c), m_ci=[lo, hi], n_aff=int(c["n_aff"]),
                   m_ci_method=f"row bootstrap (multinomial over affinity x click cells), "
                               f"B={config.BOOTSTRAP_B}, seed={config.BOOTSTRAP_SEED}")
    else:
        art.update(m=1.0, m_ci=[1.0, 1.0], n_aff=0, m_ci_method="not used (use_affinity=False)")
    return art


# ------------------------------------------------------------------ BTS replica table
def fit_bts_replica(con, start: str, end: str, bucket_hours: int, campaign: str = "all") -> pd.DataFrame:
    """freq[bucket, position, item] from bts/`campaign` in [start, end); one row per key.

    Columns: bucket (UTC), position, item_id, n (count), freq (n / sum of n over items).
    """
    if int(bucket_hours) != bucket_hours or bucket_hours < 1:
        raise ValueError("bucket_hours must be a positive integer")
    secs = int(bucket_hours) * 3600
    rel = data.load_window(con, "bts", campaign, start, end, ["ts", "item_id", "position"], ordered=False)
    return rel.query("w", f"""
        WITH c AS (
          SELECT to_timestamp(floor(epoch(ts) / {secs}) * {secs}) AS bucket,
                 position::INT AS position, item_id::INT AS item_id, count(*)::DOUBLE AS n
          FROM w GROUP BY ALL)
        SELECT bucket, position, item_id, n,
               n / sum(n) OVER (PARTITION BY bucket, position) AS freq
        FROM c ORDER BY bucket, position, item_id""").fetchdf()


# ------------------------------------------------------------------ out-of-sample lift
def smart_top3_matrix(scores: np.ndarray, m: float, affinity: np.ndarray) -> np.ndarray:
    """Top-3 item ids per row (n x 3), identical to SmartRanker.slate with affinity.

    final = scores * (m where affinity > 0 else 1); a stable argsort of -final puts ties
    on the lower item id first, like the policy's lexsort.
    """
    final = np.asarray(scores, float) * np.where(np.asarray(affinity) > 0, m, 1.0)
    return np.argsort(-final, axis=1, kind="stable")[:, :3]


def _oos_eval(con, campaign: str, use_affinity: bool) -> dict:
    """Fit on BTS [TRAIN_START, FIT_INNER_END); score BTS [FIT_INNER_END, TRAIN_END) by SNIPS.

    Returns per-time-block sums of the IPW numerators/denominators for smart and random.
    """
    art = fit_smart(con, campaign, config.TRAIN_START, config.FIT_INNER_END, use_affinity)
    k = config.CAMPAIGNS[campaign]
    scores, m = np.asarray(art["scores"]), art["m"]
    static = smart_top3_matrix(scores, 1.0, np.zeros((1, k)))[0]
    cols = ["ts", "item_id", "position", "click", "propensity"] + (
        data.affinity_columns(campaign) if use_affinity else [])
    rel = data.load_window(con, "bts", campaign, config.FIT_INNER_END, config.TRAIN_END, cols, ordered=False)
    parts = {key: [] for key in ("ts", "num_s", "den_s", "num_r", "den_r")}
    for batch in rel.to_arrow_reader(EVAL_CHUNK_ROWS):
        df = batch.to_pandas()
        if use_affinity:
            top3 = smart_top3_matrix(scores, m, df[data.affinity_columns(campaign)].to_numpy(float))
        else:
            top3 = np.broadcast_to(static, (len(df), 3))
        slate_item = top3[np.arange(len(df)), df["position"].to_numpy(int) - 1]
        pi = (slate_item == df["item_id"].to_numpy(int)).astype(float)
        click = df["click"].to_numpy(float)
        inv = 1.0 / np.maximum(df["propensity"].to_numpy(float), PROPENSITY_FLOOR)   # 1 / mu
        parts["ts"].append(df["ts"])
        parts["num_s"].append(click * pi * inv)
        parts["den_s"].append(pi * inv)
        parts["num_r"].append(click * inv / k)             # pi_random = 1/K
        parts["den_r"].append(inv / k)
    ids = block_ids(pd.concat(parts["ts"], ignore_index=True), config.BLOCK_MINUTES)
    uniq, inverse = np.unique(ids, return_inverse=True)
    out = {"ids": uniq, "rows": int(len(ids)), "m": m}
    for key in ("num_s", "den_s", "num_r", "den_r"):
        out[key] = np.bincount(inverse, weights=np.concatenate(parts[key]))
    return out


def _lift_summary(evals: dict[str, dict], weights: dict[str, float]) -> dict:
    """Weighted SNIPS values, lift and block-bootstrap CI over one or more campaigns.

    V_policy,c = sum_blocks num / sum_blocks den ; V_policy = sum_c w_c V_policy,c / sum w.
    Campaigns share the time axis, so each draw resamples the SAME blocks for every campaign
    (blocks missing in a campaign contribute zeros).
    """
    names = list(evals)
    w = np.array([weights[c] for c in names], float)
    w = w / w.sum()
    all_ids = np.unique(np.concatenate([evals[c]["ids"] for c in names]))

    def aligned(key):
        out = np.zeros((len(names), len(all_ids)))
        for j, c in enumerate(names):
            out[j, np.searchsorted(all_ids, evals[c]["ids"])] = evals[c][key]
        return out
    ns, ds, nr, dr = (aligned(k) for k in ("num_s", "den_s", "num_r", "den_r"))

    def values(pick):                        # pick: indices of blocks (with repeats)
        with np.errstate(divide="ignore", invalid="ignore"):
            v_s = w @ (ns[:, pick].sum(1) / ds[:, pick].sum(1))
            v_r = w @ (nr[:, pick].sum(1) / dr[:, pick].sum(1))
        return v_s, v_r
    v_s, v_r = values(np.arange(len(all_ids)))
    rng = np.random.default_rng(config.BOOTSTRAP_SEED)
    lifts = []
    for _ in range(config.BOOTSTRAP_B):
        bs, br = values(rng.integers(0, len(all_ids), len(all_ids)))
        if np.isfinite(bs) and np.isfinite(br) and br > 0:
            lifts.append(bs / br - 1)
    lo, hi = np.percentile(lifts, [2.5, 97.5]) if lifts else (float("nan"), float("nan"))
    return {"v_smart": float(v_s), "v_random": float(v_r), "lift": float(v_s / v_r - 1),
            "lift_ci": [float(lo), float(hi)], "draws_used": len(lifts),
            "n_blocks": int(len(all_ids)), "indicative": True,
            "eval_rows": {c: evals[c]["rows"] for c in names},
            "m": {c: evals[c]["m"] for c in names},
            "estimator": f"self-normalised IPW, logged propensity clipped below at {PROPENSITY_FLOOR}",
            "ci_method": f"time-block bootstrap, {config.BLOCK_MINUTES}-minute blocks, "
                         f"B={config.BOOTSTRAP_B}, seed={config.BOOTSTRAP_SEED}",
            "note": "indicative only: BTS propensities are noisy"}


def oos_lift(con, campaign: str, use_affinity: bool) -> dict:
    """Indicative out-of-sample SNIPS lift of the fitted SmartRanker over random (BTS Nov 30)."""
    return _lift_summary({campaign: _oos_eval(con, campaign, use_affinity)}, {campaign: 1.0})


def oos_lift_all(con, use_affinity: dict[str, bool], weights: dict[str, float]) -> dict:
    """Per-campaign results plus a pooled estimate weighted by `weights` (replay accepted rows).

    Returns {"by_campaign": {c: oos_lift-style dict}, "pooled": dict}.
    """
    evals = {c: _oos_eval(con, c, use_affinity[c]) for c in use_affinity}
    return {"by_campaign": {c: _lift_summary({c: e}, {c: 1.0}) for c, e in evals.items()},
            "pooled": _lift_summary(evals, weights)}
