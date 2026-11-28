"""Tests for app/loaders.py (pure logic of the explorer app, no Streamlit)."""
import pandas as pd

from types import SimpleNamespace as NS

from app.loaders import flag_variant, read_json_or_none, explain_row, item_label, load_results, shopper_data_status
from replay_lab.replay import FixedPolicy, ReplayRow


def test_load_results_without_data(tmp_path):     # only results/ present, no data/
    (tmp_path / "decision.json").write_text('{"ship": false}')
    out = load_results(tmp_path)
    assert out["decision"] == {"ship": False} and out["validation"] is None
    assert out["aa_study"] is None and out["flagsmith_main"] is None


def test_load_results_picks_latest_main_results(tmp_path):
    (tmp_path / "flagsmith_results_main_2026-11-28T10.json").write_text('{"as_of": 1}')
    (tmp_path / "flagsmith_results_main_2026-11-29T10.json").write_text('{"as_of": 2}')
    (tmp_path / "flagsmith_results_validation_2026-11-30T10.json").write_text('{"as_of": 3}')
    assert load_results(tmp_path)["flagsmith_main"] == {"as_of": 2}


def test_shopper_data_missing_message(tmp_path):
    ok, msg = shopper_data_status(tmp_path)
    assert not ok and "not downloaded" in msg and "00_download_data.py" in msg
    (tmp_path / "random_all.parquet").write_bytes(b"x")
    assert shopper_data_status(tmp_path) == (True, "")


def test_item_label_no_invented_names():
    assert item_label(23, 0.41) == "Item #23 (feature 0: 0.41)"
    assert item_label(23, None) == "Item #23"


def _row(item_id, position=1, click=1):
    return ReplayRow("sandbox", 7, pd.Timestamp("2019-11-24", tz="UTC"), item_id, position, click, None)


def test_explain_row_accept_reject():
    control, treatment = FixedPolicy((0, 1, 2)), FixedPolicy((1, 0, 2))
    out = explain_row(_row(0), control, treatment, "control")
    assert out["slate_control"] == (0, 1, 2) and out["slate_treatment"] == (1, 0, 2)
    assert out["logged_item"] == 0 and out["click"] == 1
    assert out["accepted_under"] == {"control": True, "treatment": False}
    assert out["accepted"] is True
    assert explain_row(_row(0), control, treatment, "treatment")["accepted"] is False
    assert explain_row(_row(0), control, treatment, None)["accepted"] is None


def test_explain_row_click_hidden_when_unread():
    control, treatment = FixedPolicy((0, 1, 2)), FixedPolicy((1, 0, 2))
    assert explain_row(_row(0, click=-1), control, treatment, None)["click"] is None


def test_flag_variant_refuses_like_the_replay():
    live = NS(in_experiment=True)
    assert flag_variant(NS(experiment=live, variant="smart")) == ("smart", "")
    assert flag_variant(NS(experiment=live, variant=None))[0] is None
    assert flag_variant(NS(experiment=NS(in_experiment=False), variant="smart"))[0] is None
    assert flag_variant(NS(experiment=None, variant="smart"))[0] is None


def test_item_label_nan_is_none():
    assert item_label(5, float("nan")) == "Item #5"


def test_read_json_or_none_partial_file(tmp_path):
    (tmp_path / "x.json").write_text('{"a": ')
    assert read_json_or_none(tmp_path / "x.json") is None
