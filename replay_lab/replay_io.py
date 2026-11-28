"""Durable outputs of a replay run: the local mirror CSV, the identifier list and the checkpoint.

Amendment 1 F4: these advance only after a successful flush of the event sink, so the files never
claim an event that Flagsmith may not have received. Each CSV remembers how many data rows the
checkpoint vouches for; on resume, rows beyond that count (written just before a crash, ahead of
the checkpoint) are truncated so they are not duplicated when the replay re-sends them.

Mirror rows carry the dataset row_id (so a mirror row can be traced to its log row) and the hashed
identity_sha; identity_sha = first 16 hex chars of SHA-256(identifier); no user features are ever written.
"""
import csv
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

MIRROR_COLUMNS = ["identity_sha", "campaign", "row_id", "ts_logged", "position", "item_id", "variant", "click", "sent_at"]
IDENTIFIER_COLUMNS = ["identifier", "identity_sha", "variant"]


def identity_sha(identifier: str) -> str:
    return hashlib.sha256(identifier.encode()).hexdigest()[:16]


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class CsvAppender:
    """Append-only CSV with a fixed header (written when the file is created)."""

    def __init__(self, path: Path, columns: list[str]):
        self.path, self.columns = Path(path), columns

    def rows(self) -> int:
        """Data rows currently in the file (0 if missing)."""
        if not self.path.exists():
            return 0
        with open(self.path, newline="") as f:
            return max(sum(1 for _ in csv.reader(f)) - 1, 0)

    def append(self, rows: list[tuple]) -> None:
        new = not self.path.exists()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "a", newline="") as f:
            w = csv.writer(f)
            if new:
                w.writerow(self.columns)
            w.writerows(rows)

    def truncate(self, n: int) -> None:
        """Keep the header plus the first `n` data rows. Fewer than `n` rows means lost data: raise."""
        if not self.path.exists():
            if n:
                raise RuntimeError(f"{self.path} is missing but the checkpoint vouches for {n} rows")
            return
        with open(self.path, newline="") as f:
            lines = list(csv.reader(f))
        if len(lines) - 1 < n:
            raise RuntimeError(f"{self.path} has {len(lines) - 1} rows, checkpoint vouches for {n}")
        if len(lines) - 1 > n:
            with open(self.path, "w", newline="") as f:
                csv.writer(f).writerows(lines[:n + 1])


class MirrorWriter(CsvAppender):
    """results/mirror_{run}.csv (spec 9.5): one row per accepted, flushed impression."""

    def __init__(self, path: Path):
        super().__init__(path, MIRROR_COLUMNS)


class Checkpoint:
    """results/checkpoint_{run}.json: last flushed row key, counters, started_at, completed (spec 9.6)."""

    def __init__(self, path: Path):
        self.path = Path(path)

    def load(self) -> dict | None:
        return json.loads(self.path.read_text()) if self.path.exists() else None

    def save(self, last_ts, last_row_key, counters: dict, completed: bool, **extra) -> None:
        """Atomic write (temp file + os.replace) so a crash never leaves half a checkpoint.

        `last_row_key` is (campaign, row_id); together with `last_ts` it is the replay sort key.
        `started_at` is kept from the first save.
        """
        old = self.load() or {}
        body = {"last_ts": None if last_ts is None else last_ts.isoformat(),
                "last_row_key": None if last_row_key is None else list(last_row_key),
                "counters": counters, "completed": bool(completed),
                "started_at": old.get("started_at") or utc_now(), "updated_at": utc_now(), **extra}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(json.dumps(body, indent=2, sort_keys=True) + "\n")
        os.replace(tmp, self.path)


def replay_completed(results_dir: Path, run: str = "main") -> bool:
    """True iff results_dir/checkpoint_{run}.json exists and records completed: true (replay finished)."""
    state = Checkpoint(Path(results_dir) / f"checkpoint_{run}.json").load()
    return bool(state and state.get("completed") is True)


def incomplete_replay_message(run: str = "main") -> str:
    return (f"refusing: results/checkpoint_{run}.json is missing or not completed. The pre-registered read "
            f"happens once, at exhaustion of the replay; finish scripts/20_replay.py --experiment {run} first")
