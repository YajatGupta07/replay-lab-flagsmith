"""Shopper page: one logged row, both policies' slates, the live variant, and accept or reject.

Read-only: rows come through replay.iter_rows -> data.load_window, so the prereg guard applies; before the
`prereg` tag the click is not read. The Flagsmith client (only if .env has the server key) uses local
evaluation with enable_events=False: it never sends events and never writes to Flagsmith.
"""
import json
import random
import sys
from itertools import islice
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from app.loaders import explain_row, flag_variant, item_label, shopper_data_status  # noqa: E402
from replay_lab import config, data, replay as rp  # noqa: E402
from replay_lab.artifacts import canonical_ranker_params, read_json  # noqa: E402
from replay_lab.guards import PreregRequired  # noqa: E402
from replay_lab.policies import RandomPolicy, SmartRanker  # noqa: E402
from replay_lab.replay_io import identity_sha  # noqa: E402

SAMPLE = 3000      # rows scanned from the start of the window (first 3,000 by time)

st.title("Shopper")
ok, msg = shopper_data_status(config.PARQUET_DIR)
if not ok:
    st.info(msg)
    st.stop()
campaigns = data.available_campaigns("random")
ranker_path = config.ARTIFACTS_DIR / "smart_ranker.json"
if not ranker_path.exists():
    st.info("artifacts/smart_ranker.json not found: run scripts/03_fit_smart.py first.")
    st.stop()
campaign = st.selectbox("Campaign", campaigns)


@st.cache_data(show_spinner=False)
def load_rows(campaign: str, parquet_mtime: float):
    """First SAMPLE rows of the replay window; with clicks only if the prereg guard allows."""
    args = (data.connect(), [campaign], config.REPLAY_START, config.REPLAY_END)
    try:
        return list(islice(rp.iter_rows(*args, with_affinity=True, allow_replay_clicks=False, batch_size=SAMPLE), SAMPLE)), True
    except PreregRequired:
        return list(islice(rp.iter_rows(*args, with_affinity=True, allow_replay_clicks=False,
                                        with_click=False, batch_size=SAMPLE), SAMPLE)), False


rows, clicks_read = load_rows(campaign, data.parquet_path("random", campaign).stat().st_mtime)
if not clicks_read:
    st.caption("Clicks are hidden: random-log clicks stay unread until the `prereg` git tag exists.")
control = RandomPolicy(config.CAMPAIGNS[campaign], "M")
# the rounded params the live flag carries, so the page ranks exactly like the live run
treatment = SmartRanker.from_artifact(json.loads(canonical_ranker_params(read_json(ranker_path)))["campaigns"][campaign])


@st.cache_resource
def sdk_client():
    """Read-only local-evaluation client, or None when .env has no experiment server key."""
    try:
        key = config.load_settings(required=["FS_EXPERIMENT_SERVER_KEY"]).fs_experiment_server_key
        from flagsmith import Flagsmith
        return Flagsmith(environment_key=key, enable_local_evaluation=True, enable_events=False)
    except Exception:
        return None


def assigned_variant(ident: str) -> tuple[str | None, str]:
    """(variant, where it came from)."""
    fs = sdk_client()
    if fs is not None:
        flag = fs.get_identity_flags(ident).get_flag(config.FEATURE_MAIN)
        variant, why = flag_variant(flag)
        return variant, ("Flagsmith local evaluation (read-only, no events sent)" if variant else why)
    for name in ("mirror_main.csv", "mirror_main_dryrun.csv"):
        path = config.RESULTS_DIR / name
        if path.exists():
            m = pd.read_csv(path)
            hit = m[m["identity_sha"] == identity_sha(ident)]
            if len(hit):
                return hit["variant"].iloc[0], f"mirror file {name}"
    return None, "not in the mirror (rejected under its variant, or not replayed yet)"


if "pick" not in st.session_state or st.session_state.get("pick_campaign") != campaign:
    st.session_state.update(pick=0, pick_campaign=campaign)
if st.button("Random accepted row"):
    cand = [i for i, r in enumerate(rows) if any(explain_row(r, control, treatment, None)["accepted_under"].values())]
    st.session_state.pick = random.choice(cand) if cand else 0
idx = st.number_input(f"Row index (0-{len(rows) - 1}, by time)", 0, len(rows) - 1, key="pick")
row = rows[idx]
ident = f"main-{campaign}-{row.row_id}"
variant, source = assigned_variant(ident)
ex = explain_row(row, control, treatment, variant)

labels = {}
ctx_path = data.item_context_path("random", campaign)
if ctx_path.exists():
    labels = pd.read_parquet(ctx_path).set_index("item_id")["item_feature_0"].to_dict()


def label(i):
    return item_label(int(i), labels.get(int(i)))


st.subheader(f"Row {row.row_id} at {row.ts:%Y-%m-%d %H:%M:%S} UTC, position {row.position}")
aff = row.affinity
st.write(f"Affinity: {int((aff > 0).sum())} of {len(aff)} items have positive affinity; strongest: "
         + ", ".join(label(i) for i in aff.argsort()[::-1][:3]))
st.write(f"Assigned variant: **{variant or 'unknown'}** ({source})")
c1, c2 = st.columns(2)
for col, name, key in ((c1, "Control (random)", "slate_control"), (c2, "Treatment (smart)", "slate_treatment")):
    col.markdown(f"**{name} slate**")
    for pos, item in enumerate(ex[key], 1):
        col.write(f"{'→ ' if pos == row.position else ''}Position {pos}: {label(item)}")
st.write(f"Logged item: {label(ex['logged_item'])} at position {row.position}. "
         f"Click: {'hidden (before prereg tag)' if ex['click'] is None else bool(ex['click'])}")
under = ex["accepted_under"]
st.write(f"Would control accept? {under['control']}. Would treatment accept? {under['treatment']}.")
if ex["accepted"] is None:
    st.write("Accepted for replay: unknown (variant not available).")
else:
    why = "the assigned policy shows the logged item at this position" if ex["accepted"] else \
        "the assigned policy shows a different item at this position"
    st.write(f"Accepted for replay: **{ex['accepted']}** — {why}.")
