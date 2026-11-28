"""Central configuration: filesystem paths, experiment constants and .env settings.

Constants mirror spec section 4. Secrets are read only from `.env` (never hard-coded).
"""
from collections.abc import Iterable
from dataclasses import dataclass, fields
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PARQUET_DIR = DATA_DIR / "parquet"
DERIVED_DIR = DATA_DIR / "derived"
ARTIFACTS_DIR = ROOT / "artifacts"
RESULTS_DIR = ROOT / "results"

CAMPAIGNS = {"all": 80, "men": 34, "women": 46}        # K = number of items
POSITIONS = (1, 2, 3)
# Windows are half-open [start, end), all UTC (spec amendment 1, A1).
# smart trains on the BTS log over the full week; the main replay uses the random log, full week.
TRAIN_START, TRAIN_END = "2019-11-24", "2019-12-01"    # BTS log
REPLAY_START, REPLAY_END = "2019-11-24", "2019-12-01"  # random log
VAL_START, VAL_END = "2019-11-24", "2019-12-01"        # ALL campaign only
FIT_INNER_END = "2019-11-30"                           # fit BTS Nov 24-29, evaluate BTS Nov 30
BLOCK_MINUTES = 10
BOOTSTRAP_B, BOOTSTRAP_SEED = 2000, 20261128           # block/row bootstrap draws and RNG seed
FEATURE_MAIN, FEATURE_VAL, FEATURE_AA = "rec_strategy", "validation_policy", "aa_check"
METRIC_EVENT = "rec_click"
VARIANT_SMART, VARIANT_BTS, VARIANT_AA_B = "smart", "bts_replica", "random_b"
CONTROL = "control"


@dataclass(frozen=True)
class Settings:
    """One field per .env key (spec 2.3), lower-cased."""
    flagsmith_api_key: str
    flagsmith_org: str
    fs_project_id: str
    fs_experiment_client_key: str
    fs_experiment_server_key: str
    fs_validation_client_key: str
    fs_validation_server_key: str
    fs_sandbox_client_key: str
    fs_sandbox_server_key: str
    obd_dir: str = "./data/obd"  # optional

    def __repr__(self) -> str:
        """Mask every field except obd_dir: '****' + last 4 chars; empty shows ''."""
        def show(name, v):
            if name == "obd_dir" or not v:
                return repr(v)
            return "****" + (v[-4:] if len(v) > 8 else "")
        body = ", ".join(f"{f.name}={show(f.name, getattr(self, f.name))}" for f in fields(self))
        return f"Settings({body})"

    __str__ = __repr__


def load_settings(env_file: Path | None = None, required: Iterable[str] | None = None) -> Settings:
    """Read settings from `env_file` (default: ROOT/.env).

    `required` lists the .env keys that must be non-empty (others may be ''); None means all
    keys except OBD_DIR. Raises KeyError naming the first required key missing or empty.
    """
    values = dotenv_values(env_file or ROOT / ".env")
    known = {f.name.upper() for f in fields(Settings)}
    if isinstance(required, str):
        raise TypeError("required must be an iterable of key names, not a str")
    need = known - {"OBD_DIR"} if required is None else set(required)
    if need - known:
        raise ValueError(f"unknown settings key(s): {sorted(need - known)}")
    kwargs = {}
    for f in fields(Settings):
        key = f.name.upper()
        val = (values.get(key) or "").strip()
        if val:
            kwargs[f.name] = val
        elif key in need:
            raise KeyError(key)
        elif key != "OBD_DIR":
            kwargs[f.name] = ""
    return Settings(**kwargs)
