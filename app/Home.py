"""Replay Lab explorer: home page (static explanation and the honesty box).

Run with: uv run streamlit run app/Home.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import streamlit as st  # noqa: E402

st.set_page_config(page_title="Replay Lab", layout="wide")
st.title("Replay Lab")
st.write("Recorded shoppers from the Open Bandit Dataset are replayed through a real Flagsmith "
         "Experimentation A/B test: a smart recommender against random recommendations.")
st.warning("Users are recorded impressions replayed from the Open Bandit Dataset (Nov 2019); not live traffic.")

st.subheader("How the replay works")
st.write("The logged recommendations were chosen uniformly at random, so a logged row is a fair sample of what "
         "any policy would have shown. For each row, Flagsmith assigns a variant. The row counts only if the "
         "assigned policy would have shown the same item at the same position as the log (about 1 row in K). "
         "Counted rows send an exposure event, then a conversion event if the shopper clicked.")
st.graphviz_chart("""digraph { rankdir=LR; node [shape=box];
  log [label="Logged shopper\\n(random log)"]; fs [label="Flagsmith\\nassigns variant"];
  pol [label="Policy slate matches\\nlogged item?"]; ev [label="Exposure, then\\nconversion event"];
  skip [label="Skip row"]; res [label="Flagsmith\\nexperiment results"];
  log -> fs -> pol; pol -> ev [label="yes"]; pol -> skip [label="no"]; ev -> res }""")

st.subheader("Pages")
st.write("Shopper: one logged row, each policy's slate, accept or reject. Replay: counters of a run. "
         "Results: Flagsmith numbers and the pre-registered decision. Validation: does the replay reproduce known CTRs.")
st.markdown("Flagsmith dashboard: https://app.flagsmith.com/  ·  Dataset: Saito et al. 2021, "
            "[Open Bandit Dataset](https://research.zozo.com/data.html) (CC BY 4.0)")
