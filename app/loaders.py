"""Pure helpers for the Streamlit explorer (no Streamlit import, so they are unit-testable).

No formulas here. The app reads data only through `data.load_window` (via `replay.iter_rows`), so the
pre-registration guard applies (amendment 1 F6).
"""
import json
from pathlib import Path

from replay_lab import replay as rp
from replay_lab.policies import Policy, RowContext

DATA_MISSING_MSG = ("Dataset not downloaded — run scripts/00_download_data.py and 01_build_parquet.py "
                    "to explore individual shoppers.")


def read_json_or_none(path: Path):
    """Parsed JSON, or None if the file is missing or unreadable (partial write)."""
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return None


def flag_variant(flag) -> tuple[str | None, str]:
    """(variant, "") from an SDK flag, or (None, reason) when the replay's FlagsmithAssigner would raise."""
    exp = getattr(flag, "experiment", None)
    if not (exp and exp.in_experiment):
        return None, "Flagsmith returned no live experiment for this feature (experiment not live?)"
    if getattr(flag, "variant", None) is None:
        return None, "Flagsmith returned no variant (keyless option, bug #9154?)"
    return flag.variant, ""


def load_results(results_dir: Path) -> dict:
    """Saved analysis outputs; a missing file maps to None. `flagsmith_main` = newest main results file."""
    results_dir = Path(results_dir)
    mains = sorted(results_dir.glob("flagsmith_results_main_*.json"))
    return {"decision": read_json_or_none(results_dir / "decision.json"),
            "validation": read_json_or_none(results_dir / "validation.json"),
            "aa_study": read_json_or_none(results_dir / "aa_study.json"),
            "flagsmith_main": read_json_or_none(mains[-1]) if mains else None}


def shopper_data_status(parquet_dir: Path) -> tuple[bool, str]:
    """(True, "") if any random-log Parquet file exists, else (False, how to get the data)."""
    if any(Path(parquet_dir).glob("random_*.parquet")):
        return True, ""
    return False, DATA_MISSING_MSG


def item_label(item_id: int, item_feature_0: float | None) -> str:
    """'Item #23 (feature 0: 0.41)': anonymised id plus feature, never an invented name."""
    return f"Item #{item_id}" + ("" if item_feature_0 is None or item_feature_0 != item_feature_0 else f" (feature 0: {item_feature_0:g})")


def explain_row(row: rp.ReplayRow, control: Policy, treatment: Policy, variant: str | None) -> dict:
    """Why one logged row is accepted or rejected (replay rule: policy's item at the row's position == logged item).

    `accepted_under` says whether each arm would accept; `accepted` is the answer for the assigned
    `variant` (None if unknown). `click` is None when it was not read (before the prereg tag).
    """
    ctx = RowContext(row.campaign, f"main-{row.campaign}-{row.row_id}", row.ts, row.position, row.affinity)
    sc, st = control.slate(ctx), treatment.slate(ctx)
    under = {"control": sc[row.position - 1] == row.item_id, "treatment": st[row.position - 1] == row.item_id}
    accepted = None if variant is None else under["control" if variant == "control" else "treatment"]
    return {"slate_control": sc, "slate_treatment": st, "logged_item": row.item_id,
            "accepted_under": under, "accepted": accepted, "click": None if row.click < 0 else row.click}
