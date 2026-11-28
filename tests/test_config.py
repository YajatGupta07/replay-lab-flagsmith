"""Tests for replay_lab.config: constants and .env loading."""
import pytest

from replay_lab import config
from replay_lab.config import load_settings


def test_campaign_constants():
    from replay_lab import config as c
    assert c.CAMPAIGNS == {"all": 80, "men": 34, "women": 46}
    # amendment 1 A1: BTS train and random replay both cover the full week
    assert (c.TRAIN_START, c.TRAIN_END) == ("2019-11-24", "2019-12-01")
    assert (c.REPLAY_START, c.REPLAY_END) == ("2019-11-24", "2019-12-01")
    assert c.FIT_INNER_END == "2019-11-30"
    assert c.METRIC_EVENT == "rec_click" and c.CONTROL == "control"


def test_load_settings_missing_key(tmp_path):
    (tmp_path / ".env").write_text("FLAGSMITH_API_KEY=\n")
    with pytest.raises(KeyError, match="FLAGSMITH_API_KEY"):
        load_settings(tmp_path / ".env")


def test_load_settings_ok_and_obd_optional(tmp_path):
    keys = ["FLAGSMITH_API_KEY", "FLAGSMITH_ORG", "FS_PROJECT_ID",
            "FS_EXPERIMENT_CLIENT_KEY", "FS_EXPERIMENT_SERVER_KEY",
            "FS_VALIDATION_CLIENT_KEY", "FS_VALIDATION_SERVER_KEY",
            "FS_SANDBOX_CLIENT_KEY", "FS_SANDBOX_SERVER_KEY"]
    (tmp_path / ".env").write_text("".join(f"{k}=v_{k}\n" for k in keys))
    s = load_settings(tmp_path / ".env")
    assert s.fs_experiment_server_key == "v_FS_EXPERIMENT_SERVER_KEY"
    assert s.obd_dir == "./data/obd"


def _env(tmp_path, **over):
    keys = ["FLAGSMITH_API_KEY", "FLAGSMITH_ORG", "FS_PROJECT_ID",
            "FS_EXPERIMENT_CLIENT_KEY", "FS_EXPERIMENT_SERVER_KEY",
            "FS_VALIDATION_CLIENT_KEY", "FS_VALIDATION_SERVER_KEY",
            "FS_SANDBOX_CLIENT_KEY", "FS_SANDBOX_SERVER_KEY"]
    vals = {k: f"secret_{k}_abcd1234" for k in keys} | over
    (tmp_path / ".env").write_text("".join(f"{k}={v}\n" for k, v in vals.items()))
    return tmp_path / ".env"


def test_settings_repr_and_str_mask_secrets(tmp_path):
    s = load_settings(_env(tmp_path, FLAGSMITH_ORG=""), required=["FLAGSMITH_API_KEY"])
    for text in (repr(s), str(s)):
        assert "secret_FLAGSMITH_API_KEY_abcd1234" not in text
        assert "****1234" in text
        assert "flagsmith_org=''" in text


def test_load_settings_required_subset(tmp_path):
    env = _env(tmp_path, FLAGSMITH_ORG="", FS_SANDBOX_SERVER_KEY="")
    with pytest.raises(KeyError, match="FLAGSMITH_ORG"):
        load_settings(env)                                   # default: everything required
    s = load_settings(env, required=["FLAGSMITH_API_KEY", "FS_PROJECT_ID"])
    assert s.flagsmith_org == "" and s.fs_sandbox_server_key == ""
    with pytest.raises(KeyError, match="FS_SANDBOX_SERVER_KEY"):
        load_settings(env, required=["FS_SANDBOX_SERVER_KEY"])


def test_load_settings_rejects_bad_required(tmp_path):
    env = _env(tmp_path)
    with pytest.raises(ValueError, match="FLAGSMITH_ORGG"):
        load_settings(env, required=["FLAGSMITH_ORGG"])
    with pytest.raises(TypeError):
        load_settings(env, required="FS_PROJECT_ID")


def test_short_secret_fully_masked(tmp_path):
    s = load_settings(_env(tmp_path, FS_PROJECT_ID="12345678"))
    assert "12345678" not in repr(s) and "5678" not in repr(s)


def test_gitignore_covers_key_temp_files_and_duckdb_spill():
    """Item 14: a crash inside write_env_keys leaves .env.tmp; DuckDB spills to ./.tmp/."""
    import subprocess
    for path in (".env.tmp", ".env.local.tmp", "x.tmp/f", ".tmp/duckdb_spill.bin", ".env"):
        r = subprocess.run(["git", "check-ignore", "-q", path], cwd=config.ROOT)
        assert r.returncode == 0, f"{path} is not gitignored"
    r = subprocess.run(["git", "check-ignore", "-q", ".env.example"], cwd=config.ROOT)
    assert r.returncode == 1
