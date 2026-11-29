"""Video-ready validation chart: did replay predict the live algorithm? (post-run tooling, outside code_sha256).

Usage: uv run python tools/hero_chart.py   ->  results/validation_hero.png (1600x900)

Reads results/validation.json only. Two panels, dot = estimate, line = 95% interval:
- pooled over the three campaigns: random live, BTS live (truth, grey band = truth +/-10%, the V2 target),
  BTS predicted by local IPW on the random log;
- campaign ALL: random live, BTS live, BTS predicted by the Flagsmith `bts_replica` replay (Wilson interval).
CTRs are shown in percent. No number is computed here beyond reading and scaling by 100.
"""
import json
import sys
from pathlib import Path

import altair as alt
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
INK, MUTED, GRID, PRED, BAND, SURFACE = "#0b0b0b", "#52514e", "#e4e3df", "#2a78d6", "#dcdad4", "#fcfcfb"


def rows(v: dict) -> pd.DataFrame:
    def r(panel, label, kind, d):
        return {"panel": panel, "label": label, "kind": kind,
                "est": 100 * d["est"], "lo": 100 * d["ci_low"], "hi": 100 * d["ci_high"]}
    pooled, all_ = "Pooled over 3 campaigns (local IPW check)", "Campaign ALL (Flagsmith replay)"
    return pd.DataFrame([
        r(pooled, "Random, live", "live", v["ctr_random_pooled"]),
        r(pooled, "BTS, live (truth)", "truth", v["ctr_bts_pooled"]),
        r(pooled, "BTS, predicted by replay", "pred", v["ipw_bts"]),
        r(all_, "Random, live", "live", v["ctr_random_live"]),
        r(all_, "BTS, live (truth)", "truth", v["ctr_bts_live"]),
        r(all_, "BTS, predicted by Flagsmith", "pred", v["flagsmith_bts_ctr"]),
    ])


def panel(df: pd.DataFrame, title: str, band: tuple[float, float] | None, x_dom: list[float]) -> alt.LayerChart:
    d = df[df.panel == title]
    y = alt.Y("label:N", sort=list(d.label), title=None,
              axis=alt.Axis(labelFontSize=26, labelColor=INK, labelLimit=520, ticks=False, domain=False, minExtent=380))
    scale = alt.Scale(domain=x_dom, nice=False, zero=False)
    x = alt.X("est:Q", title="Click-through rate (%)", scale=scale,
              axis=alt.Axis(labelFontSize=22, titleFontSize=22, titleColor=MUTED, labelColor=MUTED,
                            gridColor=GRID, domain=False, tickCount=6, format=".1f"))
    color = alt.Color("kind:N", scale=alt.Scale(domain=["live", "truth", "pred"], range=[MUTED, INK, PRED]),
                      legend=None)
    base = alt.Chart(d).encode(y=y)
    layers = []
    if band:
        layers.append(alt.Chart(pd.DataFrame([{"lo": band[0], "hi": band[1]}])).mark_rect(color=BAND, opacity=0.7)
                      .encode(x=alt.X("lo:Q", scale=scale), x2="hi:Q"))
    layers += [
        base.mark_rule(strokeWidth=4, strokeCap="round").encode(x=alt.X("lo:Q", scale=scale), x2="hi:Q", color=color),
        base.mark_circle(size=520, opacity=1, stroke=SURFACE, strokeWidth=3).encode(x=x, color=color),
        base.mark_text(dy=-34, fontSize=24, fontWeight="bold").encode(
            x=x, color=color, text=alt.Text("est:Q", format=".3f")),
    ]
    return alt.layer(*layers).properties(title=alt.TitleParams(title, fontSize=26, color=MUTED, anchor="start"),
                                         width=1050, height=260)


def main() -> Path:
    v = json.loads((ROOT / "results" / "validation.json").read_text())
    df = rows(v)
    truth = 100 * v["ctr_bts_pooled"]["est"]
    band = (0.9 * truth, 1.1 * truth)
    off = 100 * v["V2"]["rel_diff"]
    assert v["V2"]["passed"] and band[0] <= df.est[2] <= band[1], "prediction must sit in the +/-10% band"
    x_dom = [0.25, 0.70]
    assert df.lo.min() >= x_dom[0] and df.hi.max() <= x_dom[1], "interval outside the axis range"
    chart = alt.vconcat(
        panel(df, df.panel[0], band, x_dom), panel(df, df.panel[3], None, x_dom), spacing=50,
    ).properties(title=alt.TitleParams(
        f"Replay predicted the live algorithm within {off:.1f}%",
        subtitle=["Recorded ZOZOTOWN shoppers, Nov 2019 (Open Bandit Dataset). Dot = estimate, line = 95% interval.",
                  "Grey band = live truth ±10%, the pre-registered target."],
        fontSize=40, subtitleFontSize=24, color=INK, subtitleColor=MUTED, anchor="start", offset=24),
        padding=40, background=SURFACE).configure_view(stroke=None)
    out = ROOT / "results" / "validation_hero.png"
    chart.save(str(out), format="png", scale_factor=1)
    return out


if __name__ == "__main__":
    print(main())
    sys.exit(0)
