"""Tests for replay_lab.data: download guard/resume, extraction, Parquet schema, windows."""
import hashlib
import json
import zipfile

import duckdb
import pandas as pd
import pytest

from replay_lab import config, data
from replay_lab.data import (affinity_columns, csv_to_parquet, download_zip, extract_csvs,
                             load_window)
from replay_lab.guards import PreregRequired
from tests.fixtures.make_obd_fixture import make_obd_fixture


def test_csv_to_parquet_schema_and_order(obd_fixture, tmp_path):
    out = tmp_path / "out.parquet"
    n = csv_to_parquet(obd_fixture.random_all, out, "random", "all")
    df = pd.read_parquet(out)
    assert n == len(df) == obd_fixture.rows
    assert {"row_id", "ts", "item_id", "position", "click", "propensity", "uf0", "aff_0",
            "campaign", "policy"} <= set(df.columns)
    assert df["ts"].is_monotonic_increasing and str(df["ts"].dt.tz) == "UTC"
    assert [c for c in df.columns if c.startswith("aff_")] == affinity_columns("all")
    assert set(df["campaign"]) == {"all"} and set(df["policy"]) == {"random"}
    assert df["propensity"].eq(1 / 80).all()
    # values survive the round trip
    src = obd_fixture.frames[("random", "all")]
    assert df["click"].tolist() == src["click"].tolist()
    assert df["uf0"].tolist() == src["user_feature_0"].tolist()


def test_csv_to_parquet_sorts_by_ts_then_row_id(tmp_path):
    fx = make_obd_fixture(tmp_path / "o", policies=("random",))
    lines = fx.random_all.read_text().splitlines()
    shuffled = [lines[0]] + lines[1:][::-1]            # reverse the data rows
    bad = tmp_path / "rev.csv"
    bad.write_text("\n".join(shuffled) + "\n")
    out = tmp_path / "o.parquet"
    csv_to_parquet(bad, out, "random", "all")
    df = pd.read_parquet(out)
    assert df["ts"].is_monotonic_increasing
    assert df["row_id"].tolist() == sorted(df["row_id"])  # fixture ts are strictly increasing


def test_csv_to_parquet_raises_on_bad_value(obd_fixture, tmp_path):
    lines = obd_fixture.random_all.read_text().splitlines()
    cells = lines[3].split(",")
    cells[1] = "not-a-timestamp"
    lines[3] = ",".join(cells)
    bad = tmp_path / "bad.csv"
    bad.write_text("\n".join(lines) + "\n")
    with pytest.raises(Exception):
        csv_to_parquet(bad, tmp_path / "bad.parquet", "random", "all")
    cells = lines[3].split(",")
    cells[1] = lines[2].split(",")[1]
    cells[4] = "maybe"                                   # click is not an integer
    lines[3] = ",".join(cells)
    bad.write_text("\n".join(lines) + "\n")
    with pytest.raises(Exception):
        csv_to_parquet(bad, tmp_path / "bad2.parquet", "random", "all")


def test_item_context_to_parquet(obd_fixture, tmp_path):
    out = tmp_path / "ic.parquet"
    n = data.item_context_to_parquet(obd_fixture.item_context("random", "all"), out)
    df = pd.read_parquet(out)
    assert n == len(df) == 80
    assert list(df.columns) == ["item_id", "item_feature_0", "item_feature_1",
                                "item_feature_2", "item_feature_3"]


def test_affinity_columns_and_paths(monkeypatch, tmp_path):
    assert affinity_columns("men") == [f"aff_{i}" for i in range(34)]
    assert len(affinity_columns("women")) == 46
    monkeypatch.setattr(config, "PARQUET_DIR", tmp_path)
    assert data.parquet_path("bts", "men") == tmp_path / "bts_men.parquet"


def test_load_window_blocks_replay_clicks_before_prereg(con_with_fixture, monkeypatch):
    monkeypatch.setattr("replay_lab.guards.prereg_tagged", lambda *_: False)
    with pytest.raises(PreregRequired):
        load_window(con_with_fixture, "random", "all", "2019-11-27", "2019-12-01", ["click"])
    load_window(con_with_fixture, "random", "all", "2019-11-27", "2019-12-01",
                ["item_id", "propensity"])  # allowed


def test_load_window_guard_edges(con_with_fixture, monkeypatch):
    monkeypatch.setattr("replay_lab.guards.prereg_tagged", lambda *_: False)
    # the whole random log is replay data (amendment 1): ANY random click read is blocked
    for start, end in (("2019-11-24", "2019-11-27"), ("2019-11-30", "2019-12-01")):
        with pytest.raises(PreregRequired):
            load_window(con_with_fixture, "random", "all", start, end, ["click"])
    # bts (training) clicks are always allowed
    load_window(con_with_fixture, "bts", "all", "2019-11-24", "2019-12-01", ["click"])
    load_window(con_with_fixture, "bts", "all", "2019-11-27", "2019-12-01", ["click"])
    # partial overlap (validation window) is blocked
    with pytest.raises(PreregRequired):
        load_window(con_with_fixture, "random", "all", "2019-11-24", "2019-12-01", ["click"])
    # explicit opt-in bypasses the guard
    load_window(con_with_fixture, "random", "all", "2019-11-27", "2019-12-01", ["click"],
                allow_replay_clicks=True)
    # once tagged, allowed
    monkeypatch.setattr("replay_lab.guards.prereg_tagged", lambda *_: True)
    load_window(con_with_fixture, "random", "all", "2019-11-27", "2019-12-01", ["click"])


def test_load_window_is_half_open_and_utc(con_with_fixture):
    rel = load_window(con_with_fixture, "random", "all", "2019-11-24", "2019-11-27",
                      ["ts", "row_id"])
    df = rel.df()
    assert len(df) == 3 * 30
    assert df["ts"].min() >= pd.Timestamp("2019-11-24", tz="UTC")
    assert df["ts"].max() < pd.Timestamp("2019-11-27", tz="UTC")
    assert df["ts"].is_monotonic_increasing


def test_load_window_rejects_bad_column(con_with_fixture):
    with pytest.raises(ValueError):
        load_window(con_with_fixture, "random", "all", "2019-11-24", "2019-11-27", ["item_id; DROP"])


def test_download_refuses_low_disk(monkeypatch, tmp_path):
    monkeypatch.setattr("shutil.disk_usage", lambda p: (100, 99, 1))
    monkeypatch.setattr("requests.head", lambda *a, **k: pytest.fail("network touched"))
    monkeypatch.setattr("requests.get", lambda *a, **k: pytest.fail("network touched"))
    with pytest.raises(RuntimeError, match="disk"):
        download_zip("https://example.invalid/x.zip", tmp_path / "x.zip")


class _FakeResp:
    def __init__(self, body, status=200, headers=None):
        self._body, self.status_code, self.headers = body, status, headers or {}

    def raise_for_status(self):
        pass

    def iter_content(self, chunk_size=0):
        for i in range(0, len(self._body), 7):
            yield self._body[i:i + 7]

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass


def _patch_http(monkeypatch, payload, seen):
    monkeypatch.setattr("shutil.disk_usage", lambda p: (10**12, 0, 10**12))
    monkeypatch.setattr("requests.head", lambda *a, **k: _FakeResp(
        b"", headers={"Content-Length": str(len(payload))}))

    def fake_get(url, headers=None, **k):
        rng = (headers or {}).get("Range")
        seen.append(rng)
        if rng:
            start = int(rng.split("=")[1].rstrip("-"))
            return _FakeResp(payload[start:], 206)
        return _FakeResp(payload, 200)
    monkeypatch.setattr("requests.get", fake_get)


def test_download_resumes_and_writes_manifest(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "ARTIFACTS_DIR", tmp_path / "art")
    payload = bytes(range(256)) * 20
    seen = []
    _patch_http(monkeypatch, payload, seen)
    dest = tmp_path / "raw" / "x.zip"
    dest.parent.mkdir()
    (tmp_path / "raw" / "x.zip.part").write_bytes(payload[:1000])  # interrupted earlier
    out = download_zip("https://example.invalid/x.zip", dest)
    assert out == dest and dest.read_bytes() == payload
    assert seen == ["bytes=1000-"]
    manifest = json.loads((tmp_path / "art" / "data_manifest.json").read_text())
    assert manifest["zip"]["sha256"] == hashlib.sha256(payload).hexdigest()
    assert manifest["zip"]["bytes"] == len(payload)


def test_download_detects_size_mismatch(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "ARTIFACTS_DIR", tmp_path / "art")
    payload = b"abc" * 100
    _patch_http(monkeypatch, payload, [])
    monkeypatch.setattr("requests.head", lambda *a, **k: _FakeResp(
        b"", headers={"Content-Length": str(len(payload) + 5)}))
    with pytest.raises(RuntimeError, match="size"):
        download_zip("https://example.invalid/x.zip", tmp_path / "x.zip")


def _make_zip(path, prefix, drop=None):
    fx = make_obd_fixture(path.parent / "src", policies=("random", "bts"),
                          campaigns=("all", "men", "women"), rows_per_day=3)
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("__MACOSX/._junk.csv", "x")
        for policy in ("random", "bts"):
            for c in ("all", "men", "women"):
                for f in (fx.csv(policy, c), fx.item_context(policy, c)):
                    arc = f"{prefix}{policy}/{c}/{f.name}"
                    if arc != drop:
                        zf.write(f, arc)


def test_extract_csvs_discovers_layout(tmp_path):
    z = tmp_path / "t.zip"
    _make_zip(z, "open_bandit_dataset/")
    out = extract_csvs(z, tmp_path / "raw")
    assert len(out) == 12
    assert out[("random", "men")].name == "men.csv" and out[("random", "men")].exists()
    assert out[("item_context", "bts_women")].name == "item_context.csv"
    assert pd.read_csv(out[("bts", "all")], index_col=0).shape[0] == 21


def test_extract_csvs_other_prefix_and_missing_file(tmp_path):
    z = tmp_path / "t.zip"
    _make_zip(z, "")  # no top-level folder
    assert len(extract_csvs(z, tmp_path / "raw1")) == 12
    z2 = tmp_path / "t2.zip"
    _make_zip(z2, "open_bandit_dataset/", drop="open_bandit_dataset/bts/men/men.csv")
    with pytest.raises(RuntimeError, match=r"bts/men.*found"):
        extract_csvs(z2, tmp_path / "raw2")


def test_load_window_ordered_false_has_no_order_by(con_with_fixture):
    args = (con_with_fixture, "bts", "all", "2019-11-24", "2019-12-01", ["ts", "click"])
    assert "ORDER BY" in load_window(*args).sql_query().upper()
    assert "ORDER BY" not in load_window(*args, ordered=False).sql_query().upper()
    assert len(load_window(*args, ordered=False).df()) == len(load_window(*args).df())


def test_csv_to_parquet_accepts_timestamp_without_fraction(obd_fixture, tmp_path):
    """F1: '...:01+00:00' (no fractional seconds) parses next to '...:00.123456+00:00'."""
    lines = obd_fixture.random_all.read_text().splitlines()
    first, second = lines[1].split(","), lines[2].split(",")
    first[1], second[1] = "2019-11-24 00:00:00.123456+00:00", "2019-11-24 00:00:01+00:00"
    lines[1], lines[2] = ",".join(first), ",".join(second)
    src = tmp_path / "frac.csv"
    src.write_text("\n".join(lines) + "\n")
    out = tmp_path / "frac.parquet"
    csv_to_parquet(src, out, "random", "all")
    ts = pd.read_parquet(out)["ts"]
    assert pd.Timestamp("2019-11-24 00:00:00.123456", tz="UTC") in set(ts)
    assert pd.Timestamp("2019-11-24 00:00:01", tz="UTC") in set(ts)


def test_csv_to_parquet_malformed_timestamp_message(obd_fixture, tmp_path):
    lines = obd_fixture.random_all.read_text().splitlines()
    cells = lines[3].split(",")
    cells[1] = "2019-13-45 99:00:00+00:00"
    lines[3] = ",".join(cells)
    bad = tmp_path / "badts.csv"
    bad.write_text("\n".join(lines) + "\n")
    with pytest.raises(duckdb.ConversionException, match="(?i)convert|timestamp"):
        csv_to_parquet(bad, tmp_path / "badts.parquet", "random", "all")


def test_utc_buckets_ignore_process_timezone(monkeypatch):
    """F5: with TZ=Asia/Kolkata the connection still buckets on UTC hours."""
    import time
    monkeypatch.setenv("TZ", "Asia/Kolkata")
    time.tzset()
    try:
        con = data.connect()
        rows = con.execute(
            "SELECT date_trunc('hour', TIMESTAMPTZ '2019-11-24 00:45:00+00:00')::VARCHAR, "
            "current_setting('TimeZone')").fetchone()
        con.close()
    finally:
        monkeypatch.undo()
        time.tzset()
    assert rows[0].startswith("2019-11-24 00:00:00") and rows[0].endswith("+00")
    assert rows[1] == "UTC"
