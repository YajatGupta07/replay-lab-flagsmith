"""Build the Replay Lab demo video (post-run tooling, outside code_sha256).

Usage: uv run python tools/demo_video/build.py  ->  docs/demo/video/replay-lab-demo.mp4

Pipeline: each scene is a 1920x1080 HTML page (real Flagsmith screenshots from docs/demo/assets,
results/validation_hero.png, numbers copied from results/*.json of the 2026-11-29 run) rendered to
PNG by headless Chrome; its narration is spoken by macOS `say`; ffmpeg turns each PNG + voice into a
clip with a slow push-in and fades, then concatenates the clips. Needs Google Chrome, `say`, ffmpeg.
"""
import html
import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "docs" / "demo" / "assets"
OUT = ROOT / "docs" / "demo" / "video"
WORK = OUT / "build"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
VOICE, RATE = "Samantha", 175
W, H, FPS = 1920, 1080, 30

dec = json.loads((ROOT / "results" / "decision.json").read_text())
val = json.loads((ROOT / "results" / "validation.json").read_text())
fs = dec["flagsmith"]
# every on-screen number comes from the run's own result files
N_C, N_T, C_C, C_T = fs["n_control"], fs["n_treatment"], int(fs["sum_control"]), int(fs["sum_treatment"])
LIFT, LO, HI = 100 * fs["lift"], 100 * fs["ci_low"], 100 * fs["ci_high"]
B_LO, B_HI = 100 * dec["bootstrap_ci"]["ci_low"], 100 * dec["bootstrap_ci"]["ci_high"]
TRUTH, PRED, OFF = 100 * val["ctr_bts_pooled"]["est"], 100 * val["ipw_bts"]["est"], 100 * val["V2"]["rel_diff"]
assert (N_C, N_T, C_C, C_T) == (24791, 24719, 101, 172) and dec["ship"] and dec["reconciled"]

CSS = """
*{box-sizing:border-box;margin:0}
body{width:1920px;height:1080px;overflow:hidden;font-family:-apple-system,'SF Pro Display','Helvetica Neue',sans-serif;
 background:radial-gradient(1200px 700px at 80% -10%,#2a1f5c 0%,#0e1020 55%,#0a0b14 100%);color:#f3f2f7}
.badge{position:absolute;top:36px;right:48px;font-size:22px;color:#b9b5cc;border:1px solid #3a3556;border-radius:999px;padding:10px 22px;background:#14132299}
.brand{position:absolute;top:36px;left:56px;font-size:26px;font-weight:700;letter-spacing:.5px;color:#cfc8ff}
.brand b{color:#8e6cff}
.cap{position:absolute;left:0;right:0;bottom:0;padding:26px 120px 34px;background:linear-gradient(transparent,#07070dee 30%);
 font-size:34px;line-height:1.35;text-align:center;color:#fff}
.k{color:#a58bff;font-weight:700}
h1{font-size:120px;font-weight:800;letter-spacing:-2px}
h2{font-size:64px;font-weight:750;letter-spacing:-1px;line-height:1.1}
.sub{font-size:38px;color:#c9c5da;margin-top:24px;line-height:1.35}
.center{position:absolute;inset:0;display:flex;flex-direction:column;justify-content:center;padding:0 140px 140px}
.chips{display:flex;gap:28px;margin-top:56px;flex-wrap:wrap}
.chip{background:#1a1830;border:1px solid #3b3566;border-radius:20px;padding:28px 34px;font-size:30px;color:#d9d5ea}
.chip b{display:block;font-size:54px;color:#fff;margin-bottom:6px}
.frame{position:absolute;left:50%;top:120px;transform:translateX(-50%);border-radius:18px;overflow:hidden;
 box-shadow:0 30px 90px #000a,0 0 0 1px #ffffff22;background:#fff}
.bar{height:44px;background:#e9e7f0;display:flex;align-items:center;gap:10px;padding:0 18px;font-size:20px;color:#5b5870}
.dot{width:14px;height:14px;border-radius:50%;background:#d0ccdb}
.frame img{display:block}
.hl{position:absolute;border:5px solid #ff4fa3;border-radius:12px;box-shadow:0 0 30px #ff4fa3aa}
.tag{position:absolute;background:#ff4fa3;color:#fff;font-size:26px;font-weight:700;padding:8px 18px;border-radius:10px;white-space:nowrap}
.flow{display:flex;align-items:center;gap:22px;margin-top:60px}
.box{background:#1a1830;border:2px solid #4b4380;border-radius:22px;padding:30px 28px;font-size:30px;width:330px;text-align:center;line-height:1.3}
.box.y{border-color:#3ecf8e;background:#10251d}.box.n{border-color:#55506f;color:#9d99b3}
.arrow{font-size:52px;color:#8e6cff}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:30px;margin-top:40px;width:1500px}
.card{background:#1a1830;border:1px solid #3b3566;border-radius:24px;padding:34px 40px}
.card .l{font-size:28px;color:#b9b5cc}.card .v{font-size:76px;font-weight:800;margin-top:8px}
.big{font-size:150px;font-weight:850;color:#3ecf8e;letter-spacing:-3px}
.stamp{position:absolute;right:220px;top:420px;transform:rotate(-8deg);border:8px solid #3ecf8e;color:#3ecf8e;
 font-size:84px;font-weight:900;padding:14px 40px;border-radius:18px;background:#0a1a12dd}
"""
BADGE = '<div class="brand">Replay <b>Lab</b> · Flagsmith Toggle Wars · Track 01</div>' \
        '<div class="badge">Recorded shoppers · Open Bandit Dataset · Nov 2019 · not live users</div>'


def shot(img: str, scale: float, boxes: list[tuple], url: str) -> str:
    """Framed browser screenshot (source is 800x449) with highlight boxes (x1, y1, x2, y2, label) in source px."""
    w, h = int(800 * scale), int(449 * scale)
    hls = "".join(
        f'<div class="hl" style="left:{x1*scale-8}px;top:{y1*scale-8}px;width:{(x2-x1)*scale+16}px;height:{(y2-y1)*scale+16}px"></div>'
        + (f'<div class="tag" style="left:{x1*scale-8}px;top:{y2*scale+16}px">{lab}</div>' if lab else "")
        for x1, y1, x2, y2, lab in boxes)
    return (f'<div class="frame" style="width:{w}px"><div class="bar"><span class="dot"></span><span class="dot"></span>'
            f'<span class="dot"></span>&nbsp; {url}</div><div style="position:relative">'
            f'<img src="{(ASSETS / img).as_uri()}" style="width:{w}px;height:{h}px">{hls}</div></div>')


SCENES = [  # (body html, caption html, spoken text)
    ('<div class="center"><h1>Replay Lab</h1><div class="sub">A real Flagsmith A/B test on <span class="k">2.7 million</span> '
     'recorded shopper impressions.</div></div>',
     "Track 01 says: run a real A/B test. No users? Replay real ones.",
     "Track one says: run a real A/B test. I have no users, and fake clicks prove nothing. So I replayed real shoppers."),
    ('<div class="center"><h2>Real shoppers, recorded clicks</h2><div class="chips">'
     '<div class="chip"><b>2.69M</b>random-policy impressions</div><div class="chip"><b>1 week</b>ZOZOTOWN fashion shop, Nov 2019</div>'
     '<div class="chip"><b>Open Bandit</b>Dataset · CC BY 4.0</div></div></div>',
     "Recommendations were chosen <span class='k'>at random</span>, and every real click was logged. That makes any recommender replayable.",
     "The Open Bandit Dataset logged millions of real impressions where the shop's recommendations were chosen at random, "
     "together with the real clicks. That randomness lets me replay any recommender fairly."),
    ('<div class="center"><h2>How the replay works</h2><div class="flow">'
     '<div class="box">Recorded row<br><small style="color:#9d99b3">real shopper, real item</small></div><div class="arrow">→</div>'
     '<div class="box">Flagsmith assigns<br><b class="k">rec_strategy</b></div><div class="arrow">→</div>'
     '<div class="box">Same item as the shopper saw?</div><div class="arrow">→</div>'
     '<div style="display:flex;flex-direction:column;gap:18px"><div class="box y">Yes: exposure +<br>real click → <b>rec_click</b></div>'
     '<div class="box n">No: skip row</div></div></div></div>',
     "Flagsmith assigns each row a variant. Matching rows send an exposure, and the shopper's <span class='k'>real click</span> becomes <span class='k'>rec_click</span>.",
     "For every recorded row, Flagsmith assigns a variant. If that variant would have shown the item the real shopper saw, "
     "the row counts: I send the exposure, and the shopper's real click becomes the rec click event."),
    (shot("fs-features-flags.png", 1.75, [(213, 282, 790, 318, "multivariate flag: random vs smart")], "app.flagsmith.com · replay-lab · Features"),
     "Both versions live behind one multivariate flag, <span class='k'>rec_strategy</span>: random (control) and the smart ranker.",
     "Both versions sit behind one multivariate flag, rec strategy: random recommendations as control, and my smart ranker."),
    (shot("fs-main-hypothesis.png", 1.75, [(208, 150, 790, 232, "hypothesis carries the prereg commit 986abf0")], "app.flagsmith.com · Experiments · Smart ranker vs random"),
     "Hypothesis, metric and decision rule were frozen in the git tag <span class='k'>prereg</span> before a single click was read.",
     "The hypothesis, the metric and the decision rule were frozen in a git tag before I read a single click. "
     "Flagsmith's hypothesis carries that commit."),
    ('<div class="frame" style="top:110px;width:1240px;border-radius:18px"><img src="' + (ROOT / "results" / "validation_hero.png").as_uri()
     + '" style="width:1240px;height:auto"></div>',
     f"Live truth <span class='k'>{TRUTH:.3f}%</span> · replay predicted <span class='k'>{PRED:.3f}%</span> · <b>{OFF:.1f}% off</b>, inside the ±10% target.",
     "Before trusting it, I tested the method. The shop also ran a learning algorithm live that week, with a true click-through rate "
     "of zero point five seven one percent. My replay predicted zero point six zero eight: six and a half percent off, "
     "inside the ten percent target, and clearly above random."),
    (shot("fs-main-results.png", 1.75, [(648, 128, 780, 195, "+70.8% lift"), (380, 360, 712, 392, "")], "app.flagsmith.com · Experiments · Results"),
     f"Flagsmith: <span class='k'>+{LIFT:.1f}%</span> lift, 95% interval <b>+{LO:.1f}% to +{HI:.1f}%</b>.",
     "In Flagsmith, about twenty four thousand seven hundred replayed impressions per arm. "
     "Smart lifts click-through by seventy point eight percent, with a 95 percent interval from twenty nine to a hundred and thirteen percent."),
    (f'<div class="center"><h2>The pre-registered decision</h2><div class="grid">'
     f'<div class="card"><div class="l">Random (control)</div><div class="v">{C_C} <small style="font-size:34px;color:#b9b5cc">clicks / {N_C:,}</small></div></div>'
     f'<div class="card"><div class="l">Smart</div><div class="v" style="color:#3ecf8e">{C_T} <small style="font-size:34px;color:#b9b5cc">clicks / {N_T:,}</small></div></div>'
     f'<div class="card"><div class="l">Rule 1 · Flagsmith 95% interval</div><div class="v" style="font-size:56px">+{LO:.1f}% … +{HI:.1f}% ✓</div></div>'
     f'<div class="card"><div class="l">Rule 2 · our block bootstrap</div><div class="v" style="font-size:56px">+{B_LO:.1f}% … +{B_HI:.1f}% ✓</div></div>'
     f'</div><div class="sub">Flagsmith counts = local log, <span class="k">exactly</span>.</div></div>',
     "Both pre-registered rules pass, on counts that match the local log exactly.",
     "Smart got a hundred and seventy two clicks, random a hundred and one. My independent bootstrap agrees, "
     "Flagsmith's counts matched my local log exactly, and both pre-registered rules passed."),
    (shot("fs-experiments-completed.png", 1.75, [(410, 150, 478, 176, "")], "app.flagsmith.com · Experiments") + '<div class="stamp">SHIPPED: smart</div>',
     "Completed in Flagsmith; <span class='k'>flagsmith eval</span> confirms every user now gets smart.",
     "So it ships: completed through Flagsmith, and flagsmith eval confirms every user now gets smart."),
    ('<div class="center"><h1 style="font-size:96px">Replay Lab</h1><div class="sub">Test with real behaviour, before real users.</div>'
     '<div class="sub" style="font-size:32px;margin-top:50px;color:#a58bff">github.com/YajatGupta07/replay-lab-flagsmith</div></div>',
     "One shop, one week, honest limits, all in the README.",
     "One shop, one week, honest limits, all documented. That's Replay Lab."),
]


def run(cmd: list[str]) -> str:
    return subprocess.run(cmd, check=True, capture_output=True, text=True).stdout


def main() -> Path:
    for tool in ("ffmpeg", "ffprobe", "say"):
        assert shutil.which(tool), f"{tool} not found"
    WORK.mkdir(parents=True, exist_ok=True)
    clips = []
    for i, (body, cap, spoken) in enumerate(SCENES, 1):
        page = WORK / f"s{i:02}.html"
        page.write_text(f"<!doctype html><meta charset=utf-8><style>{CSS}</style><body>{BADGE}{body}"
                        f'<div class="cap">{cap}</div></body>')
        png, aiff, clip = WORK / f"s{i:02}.png", WORK / f"s{i:02}.aiff", WORK / f"s{i:02}.mp4"
        run([CHROME, "--headless=new", "--hide-scrollbars", "--force-device-scale-factor=1", f"--window-size={W},{H}",
             "--allow-file-access-from-files", "--virtual-time-budget=3000", f"--screenshot={png}", page.as_uri()])
        run(["say", "-v", VOICE, "-r", str(RATE), "-o", str(aiff), html.unescape(spoken)])
        dur = float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(aiff)])) + 0.9
        frames = int(dur * FPS)
        vf = (f"scale=3840:-1,zoompan=z='1+0.035*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
              f":d={frames}:s={W}x{H}:fps={FPS},fade=t=in:st=0:d=0.35,fade=t=out:st={dur-0.35:.2f}:d=0.35,format=yuv420p")
        run(["ffmpeg", "-y", "-loop", "1", "-i", str(png), "-i", str(aiff), "-filter_complex",
             f"[0:v]{vf}[v];[1:a]adelay=300|300,apad,atrim=0:{dur:.2f},aformat=sample_rates=48000:channel_layouts=stereo[a]",
             "-map", "[v]", "-map", "[a]", "-t", f"{dur:.2f}", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
             "-c:a", "aac", "-b:a", "192k", str(clip)])
        clips.append(clip)
        print(f"scene {i}: {dur:.1f}s")
    lst = WORK / "clips.txt"
    lst.write_text("".join(f"file '{c}'\n" for c in clips))
    out = OUT / "replay-lab-demo.mp4"
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", "-movflags", "+faststart", str(out)])
    total = float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out)]))
    print(f"wrote {out} ({total:.1f}s)")
    return out


if __name__ == "__main__":
    main()
