"""Validation page: absolute-CTR chart and V1-V3 (amendment 1 B). V1 is descriptive, not discriminating."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import streamlit as st  # noqa: E402

from app.loaders import load_results  # noqa: E402
from replay_lab import config  # noqa: E402

st.title("Validation")
v = load_results(config.RESULTS_DIR)["validation"]
if v is None:
    st.info("results/validation.json not found: run scripts/31_analyse.py validation first.")
    st.stop()
chart = config.RESULTS_DIR / "validation_chart.png"
if chart.exists():
    st.image(str(chart), caption="Absolute CTRs (not ratios), grey band = BTS live pooled +-10%")
st.write("Does the replay reproduce a known answer? The BTS policy's real CTR is known from its own log; "
         "we predict it from the random log and compare.")


def pct(x):
    return f"{x['est']:.4%} (95% CI {x['ci_low']:.4%} to {x['ci_high']:.4%})"


def mark(p):
    return "descriptive only" if p is None else ("PASS" if p else "FAIL")


fs = v.get("flagsmith_bts_ctr")
st.markdown(f"**V1 (descriptive, not a pass/fail claim of discrimination): {mark(v['V1']['passed'])}.** "
            f"BTS live CTR, ALL: {pct(v['ctr_bts_live']) if v.get('ctr_bts_live') else 'n/a'}; "
            f"Flagsmith replay of BTS: {pct(fs) if fs else 'n/a'}.")
st.markdown(f"**V2: {mark(v['V2']['passed'])}.** Local IPW estimate of BTS pooled over {v['campaigns_pooled']}: "
            f"{pct(v['ipw_bts'])} vs BTS live pooled {pct(v['ctr_bts_pooled'])}; relative difference "
            f"{v['V2']['rel_diff']:.1%} (must be within 10%).")
st.markdown(f"**V3: {mark(v['V3']['passed'])}.** The IPW CI must exclude the random log's pooled CTR "
            f"{pct(v['ctr_random_pooled'])}.")
if v.get("lift_live") is not None:
    st.write(f"Live BTS vs random, ALL: ratio {v['ratio_live']:.3f}, i.e. lift {v['lift_live']:.3f}.")
st.caption(v["pooling_note"])
