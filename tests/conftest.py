"""Shared pytest fixtures: a generated OBD-shaped fixture and a DuckDB connection over it."""
import numpy as np
import pytest

from replay_lab import config, data
from tests.fixtures.make_obd_fixture import make_obd_fixture as _make


@pytest.fixture
def obd_fixture(tmp_path):
    """Tiny OBD CSV tree (random + bts, campaign 'all') under tmp_path/obd."""
    return _make(tmp_path / "obd")


@pytest.fixture
def con_with_fixture(obd_fixture, tmp_path, monkeypatch):
    """DuckDB connection whose PARQUET_DIR (redirected to tmp) holds the converted fixture."""
    monkeypatch.setattr(config, "PARQUET_DIR", tmp_path / "parquet")
    for policy in ("random", "bts"):
        data.csv_to_parquet(obd_fixture.csv(policy, "all"), data.parquet_path(policy, "all"),
                            policy, "all")
    return data.connect()


PLANTED_K = 8


@pytest.fixture
def planted(tmp_path, monkeypatch):
    """K=8 items, item 3 has 5x CTR, shown affinity doubles-to-quadruples CTR; 6000 rows/day."""
    monkeypatch.setitem(config.CAMPAIGNS, "all", PLANTED_K)
    monkeypatch.setattr(config, "PARQUET_DIR", tmp_path / "parquet")
    ctr = np.full(PLANTED_K, 0.02)
    ctr[3] = 0.10
    fx = _make(tmp_path / "obd", K=PLANTED_K, rows_per_day=6000, ctr=ctr, affinity_boost=2.0,
                          aff_density=0.3, seed=1)
    for policy in ("random", "bts"):
        data.csv_to_parquet(fx.csv(policy, "all"), data.parquet_path(policy, "all"), policy, "all")
    return data.connect(), fx


