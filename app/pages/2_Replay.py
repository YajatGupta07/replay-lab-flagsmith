"""Replay page: counters from results/checkpoint_*.json (live while a run is active, final otherwise).

Accepted/scanned should be about 1/K-bar, where 1/K-bar = sum_c(scanned_c / K_c) / scanned.
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from app.loaders import read_json_or_none  # noqa: E402
from replay_lab import config  # noqa: E402

@st.cache_data(show_spinner=False)
def read_mirror(path, mtime):
    """Mirror CSV, cached per file modification time."""
    return pd.read_csv(path)


st.title("Replay")
files = sorted(config.RESULTS_DIR.glob("checkpoint_*.json"))
if not files:
    st.info("No checkpoint files in results/ yet: run scripts/20_replay.py first.")
    st.stop()
name = st.selectbox("Run", [f.stem.removeprefix("checkpoint_") for f in files])
cp = read_json_or_none(config.RESULTS_DIR / f"checkpoint_{name}.json")
if not cp or "counters" not in cp:
    st.warning("This checkpoint is unreadable or incomplete (it may be mid-write): reload in a moment.")
    st.stop()
c = {"scanned": 0, "rejected_prefilter": 0, "evaluated": 0, "accepted": 0, "accepted_by_variant": {},
     "clicks_by_variant": {}, **cp["counters"]}
st.write(f"Status: **{'completed' if cp.get('completed') else 'running or paused'}**; started {cp.get('started_at')}, "
         f"last update {cp.get('updated_at')}, last row time {cp.get('last_ts')}")
a, b, d, e = st.columns(4)
a.metric("Scanned", f"{c['scanned']:,}")
b.metric("Rejected by prefilter", f"{c['rejected_prefilter']:,}")
d.metric("Evaluated", f"{c['evaluated']:,}")
e.metric("Accepted", f"{c['accepted']:,}")
by_c = c.get("scanned_by_campaign") or {}
expected = sum(n / config.CAMPAIGNS.get(k, 1) for k, n in by_c.items()) / c["scanned"] if c["scanned"] else None
if c["scanned"] and expected:
    rate = c["accepted"] / c["scanned"]
    st.metric("Accepted / scanned vs 1/K-bar", f"{rate:.5f}", f"{rate / expected:.2f}x of expected {expected:.5f}")
    st.progress(min(rate / expected / 2, 1.0), text="gauge: 1.0x (the middle) is expected; the run aborts outside 0.5x-1.5x")
st.write("Accepted by variant (local mirror, a cross-check; Flagsmith is the source of truth)")
st.dataframe(pd.DataFrame({"accepted": c["accepted_by_variant"], "clicks": c["clicks_by_variant"]}))
mirror = config.RESULTS_DIR / f"mirror_{name}.csv"
if mirror.exists():
    st.write(f"Mirror rows: {len(read_mirror(mirror, mirror.stat().st_mtime)):,}")
if st.checkbox("Auto-refresh every 5 s") and not cp.get("completed"):
    time.sleep(5)
    st.rerun()
