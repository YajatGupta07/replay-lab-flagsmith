"""Pre-registration guard (spec 0.3) and the integrity checks around the frozen plan (fix wave, group C).

Click outcomes for random-policy rows in the replay window must not be read until
the analysis plan is frozen, which is evidenced by the git tag `prereg`.

Once the tag exists, every stage reads PREREG.md from the tag (`git show prereg:PREREG.md`), not
from the working copy, so a post-tag edit of the plan cannot silently change what the setup,
replay or analysis use. If the working copy's plan (everything before section 11, the deviations
log, which is meant to grow after the tag) differs from the tagged one, the stage aborts.

Code fingerprint: code_sha256 = SHA-256 over the sorted list of `replay_lab/*.py` and
`scripts/*.py` (relative path, NUL, file bytes, NUL per file). Script 04 records it in PREREG.md;
the main replay and the analysis recompute it and warn (never abort) if the code changed, because
post-tag bug fixes are allowed but must be disclosed.
"""
import hashlib
import re
import subprocess
from pathlib import Path

from replay_lab.config import ROOT

DEVIATIONS_HEADING = "## 11. Deviations log"
CODE_GLOBS = ("replay_lab/*.py", "scripts/*.py")


class PreregRequired(RuntimeError):
    """Raised when replay-window clicks are requested before the `prereg` tag exists."""


class PreregMismatch(RuntimeError):
    """The working-copy PREREG.md plan differs from the tagged one (or the tag has no PREREG.md)."""


def prereg_tagged(repo: Path = ROOT) -> bool:
    """True iff `git tag --list prereg` in `repo` is non-empty (False if git fails: clicks stay locked)."""
    try:
        out = subprocess.run(["git", "tag", "--list", "prereg"], cwd=repo, capture_output=True, text=True)
    except OSError:
        return False
    return out.returncode == 0 and bool(out.stdout.strip())


def require_prereg() -> None:
    """Raise PreregRequired unless the project repo carries the `prereg` tag."""
    if not prereg_tagged(ROOT):
        raise PreregRequired("git tag 'prereg' not found: commit PREREG.md and tag it "
                             "before reading clicks for random-policy replay rows.")


def _plan(text: str) -> str:
    return text.split(DEVIATIONS_HEADING, 1)[0]


def prereg_text(path: Path | None = None, repo: Path | None = None) -> str | None:
    """The PREREG.md text a stage must use: the tagged version once `prereg` exists, else the working
    copy at `path` (None if absent). Raises PreregMismatch if both exist and their plans differ.
    `repo` defaults to the directory holding `path` (the repo root for the real PREREG.md)."""
    path = Path(path) if path else ROOT / "PREREG.md"
    repo = Path(repo or path.parent)
    working = path.read_text() if path.exists() else None
    if not prereg_tagged(repo):
        return working
    r = subprocess.run(["git", "show", "prereg:PREREG.md"], cwd=repo, capture_output=True, text=True)
    if r.returncode != 0:
        raise PreregMismatch("tag `prereg` exists but holds no PREREG.md: the plan was not committed before tagging")
    if working is not None and _plan(working) != _plan(r.stdout):
        raise PreregMismatch("working-copy PREREG.md differs from `git show prereg:PREREG.md` (outside section 11): "
                             "a post-tag plan edit is not allowed; restore it and log changes as deviations")
    return r.stdout


def code_sha256(root: Path | None = None) -> str:
    """Fingerprint of the pipeline code (module docstring)."""
    root = Path(root or ROOT)
    h = hashlib.sha256()
    for p in sorted({p for g in CODE_GLOBS for p in root.glob(g)}):
        h.update(p.relative_to(root).as_posix().encode() + b"\0" + p.read_bytes() + b"\0")
    return h.hexdigest()


def prereg_code_sha(text: str | None) -> str | None:
    """The code_sha256 recorded in PREREG.md text, or None."""
    m = re.search(r"`code_sha256`[^\n]*?`([0-9a-f]{64})`", text or "")
    return m.group(1) if m else None


def code_changed_since_prereg(repo: Path | None = None) -> bool | None:
    """True/False if the code differs from the fingerprint recorded in PREREG.md; None if none recorded.
    Prints a loud warning when it changed (warn, don't abort: post-tag fixes must be disclosed)."""
    repo = Path(repo or ROOT)
    recorded = prereg_code_sha(prereg_text(repo / "PREREG.md", repo))
    if recorded is None:
        return None
    changed = recorded != code_sha256(repo)
    if changed:
        print("WARNING: pipeline code (replay_lab/*.py, scripts/*.py) changed since PREREG.md recorded its "
              "code_sha256; disclose every post-tag change in the PREREG deviations log.")
    return changed
