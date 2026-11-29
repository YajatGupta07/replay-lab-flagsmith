"""Build the Replay Lab demo video (post-run tooling, outside code_sha256).

Usage: uv run python tools/demo_video/build.py  ->  docs/demo/video/replay-lab-demo.mp4

Pipeline: macOS `say` speaks each scene's narration; the clip lengths set the scene timeline; scene.html
(GSAP motion graphics, real Flagsmith screenshots from docs/demo/assets, numbers from results/*.json of
the 2026-11-29 run) is captured frame by frame by capture.js (puppeteer-core + Chrome) into ffmpeg; the
voice track and a quiet synthesized pad are mixed in. Needs Chrome, `say`, ffmpeg, node + npm i in this dir.
"""
import html
import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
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

HERE = Path(__file__).resolve().parent
SCENES = [  # (caption html, spoken text) in scene.html order
    ("No users? <span class='k'>Replay real ones.</span>",
     "Track one says: run a real A/B test. I have no users, and fake clicks prove nothing. So I replayed real shoppers."),
    ("Recommendations were chosen <span class='k'>at random</span>, and every real click was logged.",
     "The Open Bandit Dataset logged millions of real impressions where the shop's recommendations were chosen at random, "
     "together with the real clicks. That randomness lets me replay any recommender fairly."),
    ("Matching rows send an exposure, and the shopper's <span class='k'>real click</span> becomes <span class='k'>rec_click</span>.",
     "For every recorded row, Flagsmith assigns a variant. If that variant would have shown the item the real shopper saw, "
     "the row counts: I send the exposure, and the shopper's real click becomes the rec click event."),
    ("Both versions live behind one multivariate flag: <span class='k'>rec_strategy</span>.",
     "Both versions sit behind one multivariate flag, rec strategy: random recommendations as control, and my smart ranker."),
    ("Frozen in git tag <span class='k'>prereg</span> before a single click was read.",
     "The hypothesis, the metric and the decision rule were frozen in a git tag before I read a single click. "
     "Flagsmith's hypothesis carries that commit."),
    (f"Live truth <span class='k'>{TRUTH:.3f}%</span> · replay predicted <span class='k'>{PRED:.3f}%</span> · <b>{OFF:.1f}% off</b>",
     "Before trusting it, I tested the method. The shop also ran a learning algorithm live that week, with a true click-through rate "
     "of zero point five seven one percent. My replay predicted zero point six zero eight: six and a half percent off, "
     "inside the ten percent target, and clearly above random."),
    (f"Flagsmith: <span class='g'>+{LIFT:.1f}%</span> lift · 95% interval <b>+{LO:.1f}% to +{HI:.1f}%</b>",
     "In Flagsmith, about twenty four thousand seven hundred replayed impressions per arm. "
     "Smart lifts click-through by seventy point eight percent, with a 95 percent interval from twenty nine to a hundred and thirteen percent."),
    ("Both pre-registered rules pass, on counts that match the local log <span class='g'>exactly</span>.",
     "Smart got a hundred and seventy two clicks, random a hundred and one. My independent bootstrap agrees, "
     "Flagsmith's counts matched my local log exactly, and both pre-registered rules passed."),
    ("Completed in Flagsmith · <span class='k'>flagsmith eval</span>: every user now gets smart.",
     "So it ships: completed through Flagsmith, and flagsmith eval confirms every user now gets smart."),
    ("One shop, one week, honest limits, all in the README.",
     "One shop, one week, honest limits, all documented. That's Replay Lab."),
]
LEAD, TAIL = 0.5, 0.8   # seconds of silence before / after each narration


def run(cmd: list[str], cwd=None) -> str:
    return subprocess.run(cmd, check=True, capture_output=True, text=True, cwd=cwd).stdout


def dur(path: Path) -> float:
    return float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)]))


def main() -> Path:
    for tool in ("ffmpeg", "ffprobe", "say", "node"):
        assert shutil.which(tool), f"{tool} not found"
    WORK.mkdir(parents=True, exist_ok=True)
    timeline, t = [], 0.0
    for i, (cap, spoken) in enumerate(SCENES, 1):
        aiff = WORK / f"v{i:02}.aiff"
        run(["say", "-v", VOICE, "-r", str(RATE), "-o", str(aiff), html.unescape(spoken)])
        d = LEAD + dur(aiff) + TAIL
        timeline.append({"start": round(t, 3), "dur": round(d, 3), "cap": cap, "voice": str(aiff)})
        t += d
    v = {"truth": TRUTH, "truthLo": 100 * val["ctr_bts_pooled"]["ci_low"], "truthHi": 100 * val["ctr_bts_pooled"]["ci_high"],
         "pred": PRED, "predLo": 100 * val["ipw_bts"]["ci_low"], "predHi": 100 * val["ipw_bts"]["ci_high"],
         "rnd": 100 * val["ctr_random_pooled"]["est"], "rndLo": 100 * val["ctr_random_pooled"]["ci_low"],
         "rndHi": 100 * val["ctr_random_pooled"]["ci_high"], "off": OFF}
    page = HERE / "render.html"
    inject = f"<script>window.TIMELINE={json.dumps([{k: s[k] for k in ('start', 'dur', 'cap')} for s in timeline])};window.V={json.dumps(v)};</script>"
    page.write_text((HERE / "scene.html").read_text().replace("<head>", "<head>" + inject, 1))
    silent = WORK / "video.mp4"
    subprocess.run(["node", "capture.js", page.as_uri(), str(silent), str(FPS)], check=True, cwd=HERE)
    # voice: each clip delayed to its scene start + LEAD; pad: soft A-minor-ish chord, low-passed, very quiet
    ins, parts = [], []
    for j, s in enumerate(timeline):
        ins += ["-i", s["voice"]]
        ms = int((s["start"] + LEAD) * 1000)
        parts.append(f"[{j + 1}:a]aformat=sample_rates=48000:channel_layouts=stereo,adelay={ms}|{ms}[a{j}]")
    n = len(timeline)
    pad = (f"aevalsrc='0.05*sin(2*PI*220*t)*(0.6+0.4*sin(2*PI*0.1*t))+0.04*sin(2*PI*261.63*t)+0.035*sin(2*PI*329.63*t)"
           f"+0.03*sin(2*PI*392*t)*(0.5+0.5*sin(2*PI*0.07*t))':s=48000:d={t:.2f},lowpass=f=900,"
           f"afade=t=in:d=2,afade=t=out:st={t - 3:.2f}:d=3,aformat=channel_layouts=stereo,volume=0.35[pad]")
    mix = ";".join(parts) + f";{pad};" + "".join(f"[a{j}]" for j in range(n)) + f"[pad]amix=inputs={n + 1}:normalize=0,alimiter=limit=0.9[aout]"
    out = OUT / "replay-lab-demo.mp4"
    run(["ffmpeg", "-y", "-v", "error", "-i", str(silent), *ins, "-filter_complex", mix, "-map", "0:v", "-map", "[aout]",
         "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest", str(out)])
    print(f"wrote {out} ({dur(out):.1f}s)")
    return out


if __name__ == "__main__":
    main()
