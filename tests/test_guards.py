"""Tests for replay_lab.guards: the prereg git-tag guard."""
import subprocess

import pytest

from replay_lab import guards
from replay_lab.guards import PreregRequired, prereg_tagged, require_prereg


def _git(repo, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
                   cwd=repo, check=True, capture_output=True)


def test_prereg_guard(tmp_path):
    _git(tmp_path, "init", "-q")
    assert prereg_tagged(tmp_path) is False
    (tmp_path / "f.txt").write_text("x")
    _git(tmp_path, "add", "f.txt")
    _git(tmp_path, "commit", "-q", "-m", "c")
    _git(tmp_path, "tag", "prereg")
    assert prereg_tagged(tmp_path) is True


def test_require_prereg_raises_without_tag(tmp_path, monkeypatch):
    _git(tmp_path, "init", "-q")
    monkeypatch.setattr(guards, "ROOT", tmp_path)
    with pytest.raises(PreregRequired):
        require_prereg()


# ---- fix wave group C: PREREG read from the tag, code fingerprint ----
PLAN = "# P\n## 1. Q\n- H1\n## 6. Decision rule\nRULE A\n## 7. Power\nx\n## 11. Deviations log\n_None yet._\n"


@pytest.fixture
def tagged(tmp_path):
    _git(tmp_path, "init", "-q")
    (tmp_path / "PREREG.md").write_text(PLAN)
    _git(tmp_path, "add", "PREREG.md")
    _git(tmp_path, "commit", "-q", "-m", "prereg")
    return tmp_path


def test_prereg_text_uses_working_copy_before_tag(tagged):
    (tagged / "PREREG.md").write_text(PLAN.replace("RULE A", "RULE B"))
    assert "RULE B" in guards.prereg_text(tagged / "PREREG.md", tagged)


def test_prereg_text_uses_tag_and_aborts_on_difference(tagged):
    _git(tagged, "tag", "prereg")
    (tagged / "PREREG.md").unlink()
    assert guards.prereg_text(tagged / "PREREG.md", tagged) == PLAN          # tag only: tag wins
    (tagged / "PREREG.md").write_text(PLAN.replace("RULE A", "RULE B"))
    with pytest.raises(guards.PreregMismatch, match="differs"):
        guards.prereg_text(tagged / "PREREG.md", tagged)


def test_prereg_text_allows_deviations_log_edits_after_tag(tagged):
    _git(tagged, "tag", "prereg")
    (tagged / "PREREG.md").write_text(PLAN.replace("_None yet._", "- D1: fixed a bug (disclosed)"))
    assert guards.prereg_text(tagged / "PREREG.md", tagged) == PLAN


def test_prereg_tagged_is_false_outside_a_repo(tmp_path):
    assert prereg_tagged(tmp_path / "nowhere") is False


def _code_tree(root):
    for d, name in (("replay_lab", "a.py"), ("scripts", "b.py"), ("tests", "t.py")):
        (root / d).mkdir(parents=True, exist_ok=True)
        (root / d / name).write_text(f"# {name}\n")


def test_code_sha256_covers_package_and_scripts_only(tmp_path):
    _code_tree(tmp_path)
    first = guards.code_sha256(tmp_path)
    assert len(first) == 64 and guards.code_sha256(tmp_path) == first
    (tmp_path / "tests" / "t.py").write_text("changed")
    assert guards.code_sha256(tmp_path) == first                     # tests are not part of the fingerprint
    (tmp_path / "scripts" / "b.py").write_text("changed")
    assert guards.code_sha256(tmp_path) != first


def test_code_changed_since_prereg(tmp_path, capsys):
    _code_tree(tmp_path)
    sha = guards.code_sha256(tmp_path)
    (tmp_path / "PREREG.md").write_text(f"- **Code fingerprint (`code_sha256`):** `{sha}` x\n")
    _git(tmp_path, "init", "-q")
    assert guards.code_changed_since_prereg(tmp_path) is False
    (tmp_path / "replay_lab" / "a.py").write_text("bug fix")
    assert guards.code_changed_since_prereg(tmp_path) is True
    assert "WARNING" in capsys.readouterr().out
    (tmp_path / "PREREG.md").write_text("no fingerprint recorded\n")
    assert guards.code_changed_since_prereg(tmp_path) is None
