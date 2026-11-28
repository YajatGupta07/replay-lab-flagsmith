"""Results page: Flagsmith numbers (source of truth), reconciliation, SRM, bootstrap CI, A/A and the decision."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import altair as alt  # noqa: E402
import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from app.loaders import load_results  # noqa: E402
from replay_lab import config  # noqa: E402

st.title("Results")
res = load_results(config.RESULTS_DIR)
d = res["decision"]
if d is None:
    st.info("results/decision.json not found: run scripts/31_analyse.py main first.")
    st.stop()
st.markdown("Pre-registered rule")
st.code(d["rule"])
(st.success if d["ship"] else st.error)(f"Decision: {'SHIP smart' if d['ship'] else 'DO NOT SHIP'} — {d['reason']} "
                                        f"(rule 1: {d['rule_1']}, rule 2: {d['rule_2']}, prereg commit {d['prereg_sha']})")
fs = d.get("flagsmith")
st.subheader("Flagsmith (source of truth)")
if fs:
    for arm in ("control", "treatment"):
        fs[f"ctr_{arm}"] = fs[f"sum_{arm}"] / fs[f"n_{arm}"] if fs.get(f"n_{arm}") else None
    st.dataframe(pd.DataFrame([{k: fs.get(k) for k in ("n_control", "n_treatment", "sum_control", "sum_treatment", "ctr_control", "ctr_treatment",
                                                       "lift", "ci_low", "ci_high", "chance_to_win", "as_of", "is_final")}]))
    st.caption("Chance to win is reported only; it plays no part in the decision. "
               "Our own formula matches Flagsmith's: " + str(d.get("formula_matches_flagsmith")))
else:
    st.write("No Flagsmith results saved yet.")
st.markdown("[Flagsmith dashboard](https://app.flagsmith.com/)")
st.subheader("Reconciliation (local mirror vs Flagsmith, cross-check)")
rec = d.get("reconcile")
if rec:
    st.write(f"Identities match: {rec['n_match']}; clicks match: {rec['clicks_match']}")
    st.json({"mirror": rec["mirror"], "flagsmith": rec["flagsmith"]})
boot = d["bootstrap_ci"]
st.subheader("Block-bootstrap lift CI (cross-check)")
st.write(f"({boot['ci_low']:.4f}, {boot['ci_high']:.4f}) over {boot['n_blocks']} ten-minute blocks, "
         f"{boot['draws_used']} draws used")
st.subheader("Sample ratio mismatch")
st.write(f"Naive chi-squared p = {d['srm_p']['naive_chi_squared']:.4g}; "
         f"block sign-flip p = {d['srm_p']['block_permutation']:.4g}")
aa = res["aa_study"]
st.subheader("A/A study (block-level permutation of variant labels)")
if aa:
    st.write(f"Share of runs with ci_low > 0 (false-positive rate of the rule): {aa['share_ci_low_gt0']:.3f}; "
             f"SD ratio {aa['sd_ratio']:.2f}, inflation {aa['inflation']:.2f}")
    h = pd.DataFrame({"chance_to_win": [(i + 0.5) / 20 for i in range(20)], "runs": aa["chance_hist"]})
    st.altair_chart(alt.Chart(h).mark_bar().encode(x="chance_to_win:Q", y="runs:Q"), width="stretch")
else:
    st.write("results/aa_study.json not found: run scripts/31_analyse.py aa-study.")
