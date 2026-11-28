"""Stage 0 data layer: download the Open Bandit Dataset, extract, convert to Parquet, window.

No formulas here; this module only moves and reshapes data. Key rules (spec 5.1-5.3):
  * the download needs >= `min_free_gb` of free disk, is resumable (HTTP Range), is
    verified against Content-Length and its SHA-256 goes into artifacts/data_manifest.json;
  * Parquet files are sorted by (ts, row_id) and any unparseable value aborts the build;
  * `load_window` is the only sanctioned way to read rows by time and it enforces the
    pre-registration guard for random-policy replay-window clicks.
Paths are read from `replay_lab.config` at call time so tests can redirect them.
"""
import csv
import hashlib
import json
import re
import shutil
import zipfile
from pathlib import Path

import duckdb
import pandas as pd
import requests

from replay_lab import config, guards

CHUNK = 1 << 20
_CAMPAIGN_RE = r"(all|men|women)"
_CSV_RE = re.compile(rf"(?:^|/)(random|bts)/{_CAMPAIGN_RE}/{_CAMPAIGN_RE}\.csv$")
_CTX_RE = re.compile(rf"(?:^|/)(random|bts)/{_CAMPAIGN_RE}/item_context\.csv$")
_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


# ----------------------------------------------------------------------------- manifest
def update_manifest(section: str, value: dict) -> Path:
    """Merge `value` into `artifacts/data_manifest.json` under key `section`; return the path."""
    path = config.ARTIFACTS_DIR / "data_manifest.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(path.read_text()) if path.exists() else {}
    manifest.setdefault(section, {}).update(value)
    path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return path


# ----------------------------------------------------------------------------- download
def download_zip(url: str, dest: Path, min_free_gb: float = 20.0) -> Path:
    """Download `url` to `dest` with Range-resume; verify size; record SHA-256 in the manifest.

    The disk check runs first so that a full disk fails before any network request.
    Partial data lives in `dest + '.part'`; a re-run continues from its size.
    """
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    _, _, free = shutil.disk_usage(dest.parent)
    if free / 1e9 < min_free_gb:
        raise RuntimeError(f"Not enough free disk: {free / 1e9:.1f} GB free, "
                           f"need at least {min_free_gb:.0f} GB (extracted data is ~11.75 GB).")
    head = requests.head(url, allow_redirects=True, timeout=60)
    head.raise_for_status()
    total = int(head.headers["Content-Length"])
    part = dest.with_name(dest.name + ".part")
    have = part.stat().st_size if part.exists() else 0
    if have > total:                      # stale/corrupt partial: start again
        part.unlink()
        have = 0
    if have < total:
        headers = {"Range": f"bytes={have}-"} if have else {}
        with requests.get(url, headers=headers, stream=True, timeout=60) as r:
            r.raise_for_status()
            if have and r.status_code != 206:   # server ignored Range: restart from zero
                have = 0
            with open(part, "ab" if have else "wb") as f:
                for chunk in r.iter_content(chunk_size=CHUNK):
                    f.write(chunk)
    if part.stat().st_size != total:
        raise RuntimeError(f"Downloaded size {part.stat().st_size} != Content-Length {total}; "
                           "re-run to resume.")
    part.replace(dest)
    sha = hashlib.sha256()
    with open(dest, "rb") as f:
        for block in iter(lambda: f.read(CHUNK), b""):
            sha.update(block)
    update_manifest("zip", {"url": url, "file": dest.name,  # bare name: no local path in public artifacts
                    "bytes": total, "sha256": sha.hexdigest()})
    return dest


# ----------------------------------------------------------------------------- extraction
def extract_csvs(zip_path: Path, out_dir: Path) -> dict[tuple[str, str], Path]:
    """Extract the 6 data CSVs and 6 item_context CSVs, discovering their paths in the zip.

    Matches `.../{random|bts}/{c}/{c}.csv` and `.../{random|bts}/{c}/item_context.csv` for any
    leading prefix (the layout is unverified, spec 5.1). Files land at
    `out_dir/{policy}/{campaign}/...` (names are rebuilt from the match, never taken from the
    archive). Returns {(policy, campaign): csv, ("item_context", f"{policy}_{campaign}"): csv}.
    Raises RuntimeError listing what the zip contains if any required file is missing.
    """
    out_dir = Path(out_dir)
    with zipfile.ZipFile(zip_path) as zf:
        names = [n for n in zf.namelist() if not n.startswith("__MACOSX/")]
        wanted: dict[tuple[str, str], str] = {}
        for n in names:
            if (m := _CSV_RE.search(n)) and m.group(2) == m.group(3):
                wanted[(m.group(1), m.group(2))] = n
            elif m := _CTX_RE.search(n):
                wanted[("item_context", f"{m.group(1)}_{m.group(2)}")] = n
        required = [(p, c) for p in ("random", "bts") for c in config.CAMPAIGNS]
        required += [("item_context", f"{p}_{c}") for p, c in required[:]]
        missing = [k for k in required if k not in wanted]
        if missing:
            found = [n for n in names if n.endswith(".csv")] or names[:20]
            def _path(k):
                return (f"{k[1].replace('_', '/')}/item_context.csv" if k[0] == "item_context"
                        else f"{k[0]}/{k[1]}/{k[1]}.csv")
            raise RuntimeError(f"Zip is missing required file(s): {[_path(k) for k in missing]}. "
                               f"CSV files found in the zip: {found}")
        result = {}
        for key, member in wanted.items():
            policy, campaign = key if key[0] != "item_context" else key[1].split("_")
            target = out_dir / policy / campaign / ("item_context.csv" if key[0] == "item_context"
                                                    else f"{campaign}.csv")
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(member) as src, open(target, "wb") as dst:
                shutil.copyfileobj(src, dst, CHUNK)
            result[key] = target
    return result


# ----------------------------------------------------------------------------- parquet
def parquet_path(policy: str, campaign: str) -> Path:
    """Where the converted file for (policy, campaign) lives."""
    return config.PARQUET_DIR / f"{policy}_{campaign}.parquet"


def item_context_path(policy: str, campaign: str) -> Path:
    """Parquet path of the item feature table (join on item_id; hashes differ per folder)."""
    return config.PARQUET_DIR / f"item_context_{policy}_{campaign}.parquet"


def affinity_columns(campaign: str) -> list[str]:
    """['aff_0', ..., 'aff_{K-1}'] for the campaign's K items (80/34/46)."""
    return [f"aff_{i}" for i in range(config.CAMPAIGNS[campaign])]


def available_campaigns(*policies: str) -> list[str]:
    """Campaigns (config order) whose Parquet file exists for every given policy."""
    return [c for c in config.CAMPAIGNS if all(parquet_path(p, c).exists() for p in policies)]


def connect() -> duckdb.DuckDBPyConnection:
    """In-memory DuckDB connection with the session time zone pinned to UTC."""
    con = duckdb.connect()
    con.execute("SET TimeZone='UTC'")
    return con


def _sql_str(s) -> str:
    return "'" + str(s).replace("'", "''") + "'"


def csv_to_parquet(csv_path: Path, out_path: Path, policy: str, campaign: str) -> int:
    """Convert one OBD CSV to Parquet (spec 5.2 schema), sorted by (ts, row_id). Return rows.

    Column mapping: unnamed index -> row_id; timestamp -> ts (TIMESTAMPTZ, UTC);
    propensity_score -> propensity; user_feature_i -> uf{i}; user-item_affinity_i -> aff_i;
    plus constants campaign and policy. The number of affinity columns is taken from the CSV
    header (K), so reduced-K test fixtures work. Every column has an explicit type: a value
    that does not parse (bad timestamp, non-integer click, ...) raises instead of being dropped.
    """
    csv_path, out_path = Path(csv_path), Path(out_path)
    with open(csv_path, newline="") as f:
        header = next(csv.reader(f))
    k = sum(h.startswith("user-item_affinity_") for h in header)
    expected = ["", "timestamp", "item_id", "position", "click", "propensity_score",
                *[f"user_feature_{i}" for i in range(4)],
                *[f"user-item_affinity_{i}" for i in range(k)]]
    if header != expected:
        raise ValueError(f"{csv_path}: unexpected header {header[:12]}...")
    names = ["row_id", "ts_raw", "item_id", "position", "click", "propensity",
             "uf0", "uf1", "uf2", "uf3", *[f"aff_{i}" for i in range(k)]]
    types = ["BIGINT", "VARCHAR", "SMALLINT", "TINYINT", "TINYINT", "DOUBLE",
             "VARCHAR", "VARCHAR", "VARCHAR", "VARCHAR", *["REAL"] * k]
    aff = ", ".join(f"aff_{i}" for i in range(k))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    con = connect()
    con.execute(f"""
        COPY (
          SELECT row_id,
                 CAST(ts_raw AS TIMESTAMPTZ) AS ts,
                 item_id, position, click, propensity, uf0, uf1, uf2, uf3, {aff},
                 {_sql_str(campaign)}::VARCHAR AS campaign,
                 {_sql_str(policy)}::VARCHAR AS policy
          FROM read_csv({_sql_str(csv_path)}, header=true, names={names!r}, types={types!r},
                        ignore_errors=false)
          ORDER BY ts, row_id
        ) TO {_sql_str(out_path)} (FORMAT parquet)""")
    (n,) = con.execute(f"SELECT count(*) FROM read_parquet({_sql_str(out_path)})").fetchone()
    con.close()
    return n


def item_context_to_parquet(csv_path: Path, out_path: Path) -> int:
    """Convert item_context.csv (drops the unnamed index; keeps item_id, item_feature_0..3)."""
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    con = connect()
    con.execute(f"""
        COPY (SELECT item_id, item_feature_0, item_feature_1, item_feature_2, item_feature_3
              FROM read_csv({_sql_str(csv_path)}, header=true,
                   names=['idx','item_id','item_feature_0','item_feature_1','item_feature_2','item_feature_3'],
                   types=['BIGINT','SMALLINT','DOUBLE','VARCHAR','VARCHAR','VARCHAR'])
              ORDER BY item_id) TO {_sql_str(out_path)} (FORMAT parquet)""")
    (n,) = con.execute(f"SELECT count(*) FROM read_parquet({_sql_str(out_path)})").fetchone()
    con.close()
    return n


# ----------------------------------------------------------------------------- windows
def _utc(s) -> pd.Timestamp:
    """Parse a date/datetime string as UTC (naive input is taken to be UTC)."""
    t = pd.Timestamp(s)
    return t.tz_localize("UTC") if t.tzinfo is None else t.tz_convert("UTC")


def load_window(con: duckdb.DuckDBPyConnection, policy: str, campaign: str, start: str,
                end: str, columns: list[str],
                allow_replay_clicks: bool = False,
                ordered: bool = True) -> duckdb.DuckDBPyRelation:
    """Rows with start <= ts < end (UTC) for (policy, campaign), selecting `columns`.

    Pre-registration guard (spec 0.3 / 5.3): if policy is 'random', 'click' is requested,
    the window overlaps [REPLAY_START, REPLAY_END) and `allow_replay_clicks` is False, then
    `guards.require_prereg()` runs first and raises PreregRequired until the `prereg` tag exists.

    `ordered=False` drops ORDER BY ts, row_id. DuckDB keeps an inner ORDER BY under a GROUP BY,
    so every aggregation over a big file must pass False (else it sorts all scanned columns).
    """
    bad = [c for c in columns if not _IDENT_RE.match(c)]
    if bad:
        raise ValueError(f"invalid column name(s): {bad}")
    t0, t1 = _utc(start), _utc(end)
    overlaps_replay = t0 < _utc(config.REPLAY_END) and t1 > _utc(config.REPLAY_START)
    if policy == "random" and "click" in columns and overlaps_replay and not allow_replay_clicks:
        guards.require_prereg()
    cols = ", ".join(f'"{c}"' for c in columns)
    order = " ORDER BY ts, row_id" if ordered else ""
    return con.sql(
        f"SELECT {cols} FROM read_parquet({_sql_str(parquet_path(policy, campaign))}) "
        f"WHERE ts >= $t0::TIMESTAMPTZ AND ts < $t1::TIMESTAMPTZ{order}",
        params={"t0": t0.isoformat(), "t1": t1.isoformat()})
