"""Headless smoke tests of every explorer page (streamlit.testing AppTest, no browser)."""
import json
import shutil
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from replay_lab import config

PAGES = ["app/Home.py", "app/pages/1_Shopper.py", "app/pages/2_Replay.py", "app/pages/3_Results.py",
         "app/pages/4_Validation.py"]
ROOT = Path(__file__).resolve().parent.parent
CP = {"last_ts": "2019-11-26T00:00:00+00:00", "last_row_key": ["all", 5], "completed": True,
      "started_at": "t0", "updated_at": "t1",
      "counters": {"scanned": 8000, "rejected_prefilter": 7500, "evaluated": 500, "rejected_assigned": 250,
                   "accepted": 100, "accepted_by_variant": {"control": 50, "smart": 50},
                   "clicks_by_variant": {"control": 2, "smart": 3}, "scanned_by_campaign": {"all": 8000}}}
DECISION = {"rule": "rule text", "reason": "both rules passed", "rule_1": True, "rule_2": True, "ship": True,
            "prereg_sha": "abc", "flagsmith": {"n_control": 50, "n_treatment": 50, "sum_control": 2,
                                               "sum_treatment": 3, "lift": 0.5, "ci_low": 0.1, "ci_high": 0.9,
                                               "chance_to_win": 0.99},
            "formula_matches_flagsmith": True, "bootstrap_ci": {"ci_low": 0.1, "ci_high": 0.8, "n_blocks": 50,
                                                                "draws_used": 2000},
            "srm_p": {"naive_chi_squared": 0.5, "block_permutation": 0.4},
            "reconcile": {"n_match": True, "clicks_match": True, "mirror": {}, "flagsmith": {}}}
CTR = {"est": 0.005, "ci_low": 0.004, "ci_high": 0.006}
VALIDATION = {"ctr_bts_live": CTR, "ctr_bts_pooled": CTR, "ctr_random_pooled": CTR, "ipw_bts": CTR,
              "flagsmith_bts_ctr": CTR, "campaigns_pooled": ["all"], "ratio_live": 1.4, "lift_live": 0.4,
              "V1": {"passed": None}, "V2": {"passed": True, "rel_diff": 0.02}, "V3": {"passed": True},
              "pooling_note": "note"}
AA = {"share_ci_low_gt0": 0.03, "sd_ratio": 1.2, "inflation": 1.44, "chance_hist": [1] * 20}


@pytest.fixture
def results_only(tmp_path, monkeypatch):
    """results/ with committed-style JSON and a dry-run checkpoint; no data/ directory."""
    monkeypatch.setattr(config, "RESULTS_DIR", tmp_path / "results")
    monkeypatch.setattr(config, "PARQUET_DIR", tmp_path / "nodata")
    r = config.RESULTS_DIR
    r.mkdir()
    for n, o in (("decision", DECISION), ("validation", VALIDATION), ("aa_study", AA), ("checkpoint_main_dryrun", CP)):
        (r / f"{n}.json").write_text(json.dumps(o))
    (r / "mirror_main_dryrun.csv").write_text("identity_sha,campaign,row_id,ts_logged,position,item_id,variant,click,sent_at\n")
    return r


@pytest.mark.parametrize("page", PAGES)
def test_page_runs_with_results_only(page, results_only):
    at = AppTest.from_file(str(ROOT / page), default_timeout=30).run()
    assert not at.exception, at.exception


def test_shopper_shows_data_message(results_only):
    at = AppTest.from_file(str(ROOT / "app/pages/1_Shopper.py")).run()
    assert any("not downloaded" in i.value for i in at.info)


@pytest.mark.parametrize("page", PAGES[2:])
def test_pages_without_any_results(page, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RESULTS_DIR", tmp_path / "empty")
    at = AppTest.from_file(str(ROOT / page)).run()
    assert not at.exception and at.info


def test_shopper_with_data_hides_clicks_before_prereg(planted, tmp_path, monkeypatch):
    """Parquet fixture + ranker artifact; no prereg tag (guard patched), no server key, no mirror."""
    import streamlit as st
    from replay_lab import guards
    st.cache_data.clear()
    st.cache_resource.clear()
    monkeypatch.setattr(config, "ARTIFACTS_DIR", tmp_path / "artifacts")
    monkeypatch.setattr(config, "RESULTS_DIR", tmp_path / "results")
    monkeypatch.setattr(config, "ROOT", tmp_path)                       # no .env, so no SDK client
    monkeypatch.setattr(guards, "prereg_tagged", lambda repo=None: False)
    config.ARTIFACTS_DIR.mkdir()
    (config.ARTIFACTS_DIR / "smart_ranker.json").write_text(json.dumps(
        {"all": {"scores": list(range(8)), "m": 1.5, "use_affinity": True}}))
    at = AppTest.from_file(str(ROOT / "app/pages/1_Shopper.py"), default_timeout=60).run()
    assert not at.exception, at.exception
    assert any("prereg" in c.value for c in at.caption)
    assert any("Accepted for replay" in m.value for m in at.markdown)
    at.button[0].click().run()                                          # "Random accepted row"
    assert not at.exception, at.exception


def test_replay_survives_partial_checkpoint(results_only):
    (results_only / "checkpoint_main_dryrun.json").write_text('{"counters": {"scanned": 0}, "completed": false')
    at = AppTest.from_file(str(ROOT / "app/pages/2_Replay.py")).run()
    assert not at.exception and at.warning
    (results_only / "checkpoint_main_dryrun.json").write_text('{"counters": {}}')
    at = AppTest.from_file(str(ROOT / "app/pages/2_Replay.py")).run()
    assert not at.exception
