"""Replay engine (spec 9, amendment 1 D/E/F4/G): stream logged shoppers through a Flagsmith A/B test.

Method (Li et al. 2011 replay on uniform-random logs). For each logged row, in (ts, campaign, row_id)
order, with identifier = run prefix + row_id:
    item_c = control.slate(row)[position-1];  item_t = treatment.slate(row)[position-1]
    if logged_item not in (item_c, item_t): skip            # prefilter: rejected under every variant
    variant = assigner.variant(identifier)                   # Flagsmith local evaluation (or a hash)
    if (item_c if variant == "control" else item_t) != logged_item: skip
    exposure(identifier, value=variant); if click: conversion(identifier)   # exposure FIRST
Because the logging policy was uniform, an accepted row is an unbiased sample of what the assigned
policy would have shown, so each arm's CTR (conversions / exposures) estimates that policy's CTR.
Each policy accepts a row with probability 1/K, so accepted/scanned should be about 1/K-bar, where
1/K-bar = sum_c(scanned_c / K_c) / scanned (the harmonic-weighted K over the campaigns seen).

Guards:
  * pre-run offline acceptance check (amendment D, click-free): each policy's acceptance rate per
    campaign must be within 1/K +- 10% (relative) or the replay refuses to start;
  * live gross guard: abort if accepted/scanned is outside [0.5/K-bar, 1.5/K-bar] once >= 200k rows
    have been scanned (catches indexing bugs; no binomial test, slates are clustered);
  * the event sink is flushed every 1,000 accepted rows; mirror rows, identifier rows and the
    checkpoint advance only after a flush that leaves the sink healthy (F4);
  * `smart_ranker_params` (main run) must carry a SHA-256 that matches its own canonical body, the
    local artifact and PREREG.md, at the start and again at the end (E).
"""
from __future__ import annotations

import hashlib
import heapq
import json
import logging
import subprocess
import time
from collections.abc import Callable, Iterable, Iterator
from dataclasses import asdict, dataclass, field
from itertools import chain
from pathlib import Path
from typing import Protocol

import numpy as np
import pandas as pd
from flagsmith import EventProcessorConfig, Flagsmith

from replay_lab import config, data
from replay_lab.artifacts import RANKER_PARAMS_MAX_BYTES, ranker_params_sha256
from replay_lab.flagsmith_setup import FEATURE_PARAMS, FEATURE_SBX, prereg_params_sha
from replay_lab.guards import PreregMismatch
from replay_lab.policies import Policy, RowContext, stable_seed
from replay_lab.replay_io import (IDENTIFIER_COLUMNS, Checkpoint, CsvAppender, MirrorWriter,  # noqa: F401
                                  identity_sha, utc_now)

BATCH_ROWS = 100_000
FLUSH_EVERY = 1_000
GUARD_AFTER = 200_000
GUARD_LOW, GUARD_HIGH = 0.5, 1.5            # accepted / expected accepted
ACCEPT_TOL = 0.10                           # offline check: |rate / (1/K) - 1| <= 10%
CLOSE_TIMEOUT_S = 30


class ReplayAborted(RuntimeError):
    """The replay stopped (or refused to start) because a guard failed. The checkpoint is consistent."""


# ------------------------------------------------------------------ rows
@dataclass(frozen=True)
class ReplayRow:
    campaign: str
    row_id: int
    ts: pd.Timestamp                 # tz-aware UTC
    item_id: int
    position: int                    # 1-based
    click: int                       # 0/1, or -1 when read click-free (only the offline check accepts that)
    affinity: np.ndarray | None


def _sort_key(r: ReplayRow):
    return (r.ts, r.campaign, r.row_id)


def _campaign_rows(con, campaign, start, end, with_affinity, allow_replay_clicks, with_click, batch_size):
    """One campaign's random-log rows in (ts, row_id) order, streamed as Arrow batches (never all in memory)."""
    cur = con.cursor()                       # a separate connection per stream so the merge can interleave
    try:
        cur.execute("SET TimeZone='UTC'")    # cursors do not inherit the parent's session setting (F5)
        aff_cols = data.affinity_columns(campaign) if with_affinity else []
        cols = ["row_id", "ts", "item_id", "position"] + (["click"] if with_click else []) + aff_cols
        rel = data.load_window(cur, "random", campaign, start, end, cols, allow_replay_clicks=allow_replay_clicks)
        for b in rel.to_arrow_reader(batch_size):
            n = b.num_rows
            ts = pd.DatetimeIndex(b.column("ts").to_numpy(zero_copy_only=False)).tz_localize("UTC")
            rid, item, pos = (b.column(c).to_numpy().tolist() for c in ("row_id", "item_id", "position"))
            click = b.column("click").to_numpy().tolist() if with_click else [-1] * n
            aff = (np.column_stack([b.column(a).to_numpy(zero_copy_only=False) for a in aff_cols])
                   if aff_cols else None)
            for i in range(n):
                yield ReplayRow(campaign, rid[i], ts[i], item[i], pos[i], click[i],
                                None if aff is None else aff[i])
    finally:
        cur.close()


def iter_rows(con, campaigns: list[str], start: str, end: str, with_affinity: bool, allow_replay_clicks: bool,
              with_click: bool = True, batch_size: int = BATCH_ROWS) -> Iterator[ReplayRow]:
    """Random-log rows of `campaigns` in [start, end), merged in (ts, campaign, row_id) order.

    Clicks are read through data.load_window, so the prereg guard applies (amendment A2). With
    `with_click=False` no click is read (click = -1): used by the pre-run offline acceptance check.
    """
    streams = [_campaign_rows(con, c, start, end, with_affinity, allow_replay_clicks, with_click, batch_size)
               for c in campaigns]
    yield from heapq.merge(*streams, key=_sort_key)


# ------------------------------------------------------------------ run specs
@dataclass(frozen=True)
class RunSpec:
    name: str
    feature: str
    variant_key: str
    identifier_prefix: str           # may contain {campaign}
    campaigns: list[str]
    start: str
    end: str
    env: str                         # Flagsmith environment


RUN_SPECS: dict[str, RunSpec] = {   # amendment 1 G (identity budget) and C (A/A on Nov 24-25)
    "sandbox": RunSpec("sandbox", FEATURE_SBX, config.VARIANT_SMART, "sbx-", ["sandbox"],
                       "2019-11-24", "2019-11-25", "sandbox"),
    "aa": RunSpec("aa", config.FEATURE_AA, config.VARIANT_AA_B, "aa-all-", ["all"],
                  "2019-11-24", "2019-11-26", "validation"),
    "validation": RunSpec("validation", config.FEATURE_VAL, config.VARIANT_BTS, "val-all-", ["all"],
                          config.VAL_START, config.VAL_END, "validation"),
    "main": RunSpec("main", config.FEATURE_MAIN, config.VARIANT_SMART, "main-{campaign}-",
                    ["all", "men", "women"], config.REPLAY_START, config.REPLAY_END, "experiment"),
}


def identifier(spec: RunSpec, row: ReplayRow) -> str:
    return spec.identifier_prefix.format(campaign=row.campaign) + str(row.row_id)


# ------------------------------------------------------------------ sandbox (spec 8.7)
SANDBOX_ROWS = 1_000
SANDBOX_K = {"sandbox": 2}


class FixedPolicy:
    """Always the same slate. Only used by the sandbox plumbing run."""

    def __init__(self, slate: tuple[int, int, int], name: str = "fixed"):
        self._slate, self.name = tuple(slate), name

    def slate(self, row: RowContext) -> tuple[int, int, int]:
        return self._slate


def sandbox_policies() -> tuple[FixedPolicy, FixedPolicy]:
    """Control shows item 0 at position 1, the variant item 1: a row is accepted by exactly one arm."""
    return FixedPolicy((0, 1, 2), "fixed_0"), FixedPolicy((1, 0, 2), "fixed_1")


def sandbox_rows(n: int = SANDBOX_ROWS) -> Iterator[ReplayRow]:
    """Synthetic K=2 log with a known pattern: item 0 rows click 20% of the time, item 1 rows 30%.

    Even row ids show item 0, odd show item 1, all at position 1. Replayed against sandbox_policies,
    about n/2 rows are accepted (~500 identities, amendment G) and control's CTR is ~0.2, the
    variant's ~0.3, so Flagsmith's n, sum and inference can be checked against a known answer.
    """
    t0 = pd.Timestamp("2019-11-24", tz="UTC")
    for i in range(n):
        item = i % 2
        click = int((i // 2) % 10 < (2 if item == 0 else 3))
        yield ReplayRow("sandbox", i, t0 + pd.Timedelta(seconds=i), item, 1, click, None)


class CampaignPolicy:
    """Dispatch to one policy per campaign (K and fitted parameters differ by campaign)."""

    def __init__(self, policies: dict[str, Policy], name: str):
        self.policies, self.name = policies, name

    def slate(self, row: RowContext) -> tuple[int, int, int]:
        return self.policies[row.campaign].slate(row)


# ------------------------------------------------------------------ assigners
class Assigner(Protocol):
    def variant(self, identifier: str) -> str: ...


class FlagsmithAssigner:
    """Variant from Flagsmith local evaluation (no network per call). Refuses if the experiment is not live."""

    def __init__(self, fs, feature: str, experiment_id: int | None = None):
        self.fs, self.feature, self.experiment_id = fs, feature, experiment_id

    def variant(self, identifier: str) -> str:
        flag = self.fs.get_identity_flags(identifier).get_flag(self.feature)
        exp = getattr(flag, "experiment", None)
        if not (exp and exp.in_experiment):
            raise RuntimeError(f"experiment not live for feature {self.feature} (identifier {identifier})")
        if self.experiment_id is not None and exp.id != self.experiment_id:
            raise RuntimeError(f"experiment id {exp.id} != expected {self.experiment_id} for {self.feature}")
        if flag.variant is None:
            raise RuntimeError(f"flag {self.feature} has no variant (keyless option, bug #9154?)")
        return flag.variant


class HashAssigner:
    """Dry-run stand-in: `variant_key` if stable_seed(identifier, salt) is odd, else control."""

    def __init__(self, salt: str, variant_key: str):
        self.salt, self.variant_key = salt, variant_key

    def variant(self, identifier: str) -> str:
        return self.variant_key if stable_seed(identifier, self.salt) % 2 else config.CONTROL


# ------------------------------------------------------------------ event sinks
class EventSink(Protocol):
    def exposure(self, identifier: str, variant: str) -> None: ...
    def conversion(self, identifier: str) -> None: ...
    def flush(self) -> None: ...
    def close(self) -> None: ...
    def healthy(self) -> bool: ...


SDK_LOGGER = "flagsmith.analytics"
# The only WARNING the SDK's event processor logs that is not a loss of events: one failed attempt
# that will be retried. Every other WARNING/ERROR from that logger means events were dropped, kept
# undelivered, or event tracking stopped (401/403). The exact messages are pinned in the tests (R6).
SDK_RETRY_MESSAGE = "Failed to send %d events, attempt %d of %d: %s"


class _SdkFailureHandler(logging.Handler):
    def __init__(self):
        super().__init__(logging.WARNING)
        self.failures: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        if record.msg == SDK_RETRY_MESSAGE:
            return
        try:
            self.failures.append(record.getMessage())
        except Exception:                                  # bad args must not hide the failure
            self.failures.append(str(record.msg))


class FlagsmithSink:
    """Sends events through the SDK client and reports whether every flushed event got out.

    Exposures carry metadata.experiment_id, as get_experiment_flag does (track_exposure_event does not
    add it by itself; flagsmith.py get_experiment_flag). healthy() is False once the SDK logged a loss
    of events or refused the key (the event processor's `_refused`, set on 401/403, is checked too:
    there is no public signal for it).
    """

    def __init__(self, fs, feature: str, event: str, experiment_id: int):
        if getattr(fs, "_event_processor", None) is None:
            raise RuntimeError("Flagsmith client has events disabled (enable_events=True is required)")
        self.fs, self.feature, self.event, self.experiment_id = fs, feature, event, experiment_id
        self._handler = _SdkFailureHandler()
        self._logger = logging.getLogger(SDK_LOGGER)
        if self._logger.getEffectiveLevel() > logging.WARNING:
            self._logger.setLevel(logging.WARNING)
        self._logger.addHandler(self._handler)

    def exposure(self, identifier: str, variant: str) -> None:
        self.fs.track_exposure_event(self.feature, identifier=identifier, value=variant,
                                     metadata={"experiment_id": self.experiment_id})

    def conversion(self, identifier: str) -> None:
        self.fs.track_event(self.event, identifier=identifier)

    def flush(self) -> None:
        self.fs.flush_events()

    def close(self) -> None:
        try:
            self.fs.close(timeout_seconds=CLOSE_TIMEOUT_S)
        finally:
            self._logger.removeHandler(self._handler)

    def healthy(self) -> bool:
        refused = getattr(getattr(self.fs, "_event_processor", None), "_refused", False)
        return not self._handler.failures and not refused


class NullSink:
    """Dry run: sends nothing, always healthy."""

    def exposure(self, identifier, variant): pass
    def conversion(self, identifier): pass
    def flush(self): pass
    def close(self): pass
    def healthy(self): return True


class RecordingSink:
    """Test sink that models the SDK buffer: events are delivered (`calls`) only on flush/close.

    With `fail_after_exposures`, a flush that would deliver more exposures than that refuses instead,
    drops its buffer and stays unhealthy, like the SDK after a 401/403.
    """

    def __init__(self, fail_after_exposures: int | None = None):
        self.calls: list[tuple[str, str, str | None]] = []
        self._pending: list[tuple[str, str, str | None]] = []
        self.fail_after, self._refused, self.closed = fail_after_exposures, False, False

    def _queue(self, call):
        if not (self._refused or self.closed):
            self._pending.append(call)

    def exposure(self, identifier, variant):
        self._queue(("exposure", identifier, variant))

    def conversion(self, identifier):
        self._queue(("conversion", identifier, None))

    def flush(self):
        n = sum(c[0] == "exposure" for c in self.calls + self._pending)
        if self.fail_after is not None and n > self.fail_after:
            self._refused = True
        else:
            self.calls.extend(self._pending)
        self._pending.clear()

    def close(self):
        self.flush()
        self.closed = True

    def healthy(self):
        return not self._refused


def make_fs_client(server_key: str) -> Flagsmith:
    """SDK client per spec 9.2 / global constraints (never max_buffer_items=1)."""
    return Flagsmith(environment_key=server_key, enable_local_evaluation=True,
                     environment_refresh_interval_seconds=60, enable_events=True,
                     event_processor_config=EventProcessorConfig(max_buffer_items=2000, flush_interval_seconds=5.0))


# ------------------------------------------------------------------ amendment E: params from Flagsmith
def verified_ranker_params(fs, artifact: dict, prereg_path: Path) -> dict:
    """Per-campaign SmartRanker parameters read from the `smart_ranker_params` flag, SHA-verified.

    sha = SHA-256 of json.dumps(flag JSON without "sha256", sort_keys, compact separators); it must
    equal the flag's own "sha256", ranker_params_sha256(artifact) and the SHA recorded in PREREG.md
    (read from the `prereg` tag once it exists; a differing working copy raises PreregMismatch).
    """
    flag = fs.get_environment_flags().get_flag(FEATURE_PARAMS)
    if not getattr(flag, "enabled", False) or not isinstance(flag.value, str):
        raise ReplayAborted(f"{FEATURE_PARAMS} is disabled or has no string value")
    if len(flag.value.encode()) > RANKER_PARAMS_MAX_BYTES:
        raise ReplayAborted(f"{FEATURE_PARAMS} value exceeds {RANKER_PARAMS_MAX_BYTES} bytes")
    try:
        body = json.loads(flag.value)
    except ValueError as err:
        raise ReplayAborted(f"{FEATURE_PARAMS} is not JSON (setup did not write it?)") from err
    claimed = body.pop("sha256", None)
    actual = hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    try:
        prereg_sha = prereg_params_sha(prereg_path)
    except PreregMismatch as err:
        raise ReplayAborted(str(err)) from err
    shas = {"flag claims": claimed, "flag body": actual, "artifact": ranker_params_sha256(artifact),
            "PREREG.md": prereg_sha}
    if len(set(shas.values())) != 1 or claimed is None:
        raise ReplayAborted("ranker params SHA mismatch: " + ", ".join(f"{k}={(v or 'none')[:12]}"
                                                                     for k, v in shas.items()))
    return body["campaigns"]


def refresh_environment(fs, sleep=time.sleep, retry_s: float = 5.0) -> None:
    """Fetch the current environment document, or abort (the end-of-run params check needs it fresh).

    flagsmith 6.x `update_environment()` logs and swallows any fetch or parse error and keeps the
    cached document. On success it always installs a new `_local_evaluation` object, so an unchanged
    object means the fetch failed. (`_environment_updated_at` is the document's server-side
    updated_at, which legitimately stays the same when nothing changed, so it cannot tell a failed
    fetch from an unchanged environment.) One retry after `retry_s` absorbs a transient network
    error before giving up.
    """
    before = getattr(fs, "_local_evaluation", None)
    for attempt in (1, 2):
        fs.update_environment()
        if getattr(fs, "_local_evaluation", None) is not before:
            return
        if attempt == 1:
            sleep(retry_s)
    raise ReplayAborted("could not fetch a fresh environment document for the final params check "
                        "(the SDK kept its cached copy); the replay is consistent, investigate and rerun the check")


# ------------------------------------------------------------------ prereg timing (main run)
def prereg_tag_time(repo: Path = config.ROOT) -> str:
    """Commit time (ISO 8601) of the commit tagged `prereg`."""
    return subprocess.run(["git", "-C", str(repo), "log", "-1", "--format=%cI", "prereg"],
                          check=True, capture_output=True, text=True).stdout.strip()


def check_tag_before_start(tag_time: str, started_at: str | None) -> None:
    """The analysis plan must be frozen (tagged) before the experiment started collecting data."""
    if not started_at:
        raise ReplayAborted("main experiment has no recorded started_at (run scripts/11_start_experiment.py)")
    tag, start = pd.Timestamp(tag_time), pd.Timestamp(started_at)
    tag, start = (t if t.tzinfo else t.tz_localize("UTC") for t in (tag, start))   # naive means UTC
    if tag >= start:
        raise ReplayAborted(f"prereg tag commit time {tag_time} is not before experiment started_at {started_at}")


# ------------------------------------------------------------------ the replay
@dataclass
class ReplayStats:
    scanned: int = 0
    rejected_prefilter: int = 0
    evaluated: int = 0
    rejected_assigned: int = 0
    accepted: int = 0
    accepted_by_variant: dict = field(default_factory=dict)
    clicks_by_variant: dict = field(default_factory=dict)
    scanned_by_campaign: dict = field(default_factory=dict)


def _ctx(row: ReplayRow, ident: str) -> RowContext:
    return RowContext(row.campaign, ident, row.ts, row.position, row.affinity)


def offline_acceptance_check(rows_iter_factory: Callable[[], Iterable[ReplayRow]], control: Policy,
                             treatment: Policy, spec: RunSpec, k_by_campaign: dict | None = None,
                             tol: float = ACCEPT_TOL) -> dict:
    """Amendment D pre-run check (click-free): per campaign, each policy's acceptance rate over all rows
    (logged item == policy item at the logged position) must be within 1/K * (1 +- tol).

    Returns {"by_campaign": {c: {rows, expected, control, treatment, ok}}, "ok": True}; raises
    ReplayAborted (with the numbers) if any campaign fails or no rows were seen.
    """
    ks = k_by_campaign or config.CAMPAIGNS
    counts: dict[str, list[int]] = {}
    for row in rows_iter_factory():
        ctx = _ctx(row, identifier(spec, row))
        c = counts.setdefault(row.campaign, [0, 0, 0])
        c[0] += 1
        c[1] += control.slate(ctx)[row.position - 1] == row.item_id
        c[2] += treatment.slate(ctx)[row.position - 1] == row.item_id
    out = {}
    for camp, (n, a, b) in counts.items():
        exp = 1 / ks[camp]
        rc, rt = a / n, b / n
        out[camp] = {"rows": n, "expected": exp, "control": rc, "treatment": rt,
                     "ok": abs(rc / exp - 1) <= tol and abs(rt / exp - 1) <= tol}
    result = {"by_campaign": out, "ok": bool(out) and all(v["ok"] for v in out.values())}
    if not result["ok"]:
        raise ReplayAborted(f"offline acceptance check failed (want 1/K +- {tol:.0%}): {out or 'no rows'}")
    return result


def replay(rows: Iterable[ReplayRow], spec: RunSpec, control: Policy, treatment: Policy, assigner: Assigner,
           sink: EventSink, mirror: MirrorWriter, checkpoint: Checkpoint, identifiers_path: Path | None = None,
           flush_every: int = FLUSH_EVERY, guard_after: int = GUARD_AFTER, prefilter: bool = True,
           k_by_campaign: dict | None = None, final_check: Callable[[], None] | None = None) -> ReplayStats:
    """Run the replay (module docstring). Resumes after the checkpoint; refuses a completed run.

    `prefilter=False` evaluates every row (tests prove it changes no outcome). `final_check` runs after
    the last flush and before the run is marked completed (main: re-verify the ranker params SHA).
    """
    ks = k_by_campaign or config.CAMPAIGNS
    state = checkpoint.load()
    if state and state["completed"]:
        raise ReplayAborted(f"run {spec.name} already completed ({checkpoint.path}); re-running would resend events")
    ids_csv = CsvAppender(identifiers_path, IDENTIFIER_COLUMNS) if identifiers_path else None
    outputs = [o for o in (mirror, ids_csv) if o is not None]
    if state:
        stats = ReplayStats(**state["counters"])
        resume = None if state["last_ts"] is None else (pd.Timestamp(state["last_ts"]), *state["last_row_key"])
        mirror.truncate(state["mirror_rows"])
        if ids_csv:
            ids_csv.truncate(state.get("identifier_rows", 0))
    else:
        for o in outputs:
            if o.path.exists():
                raise ReplayAborted(f"{o.path} exists without a checkpoint; refusing to overwrite or append")
        stats, resume = ReplayStats(), None
    last = resume
    pending_mirror: list[tuple] = []
    pending_ids: list[tuple] = []
    prefixes: dict[str, str] = {}
    allowed = {config.CONTROL, spec.variant_key}

    def save(completed: bool) -> None:
        checkpoint.save(None if last is None else last[0], None if last is None else last[1:], asdict(stats),
                        completed, mirror_rows=mirror_rows, identifier_rows=identifier_rows)

    def commit() -> None:
        nonlocal mirror_rows, identifier_rows
        sink.flush()
        if not sink.healthy():
            raise ReplayAborted(f"event sink unhealthy after flush (events dropped or refused); "
                                f"checkpoint stays at {last_saved}")
        mirror.append(pending_mirror)
        mirror_rows += len(pending_mirror)
        if ids_csv:
            ids_csv.append(pending_ids)
            identifier_rows += len(pending_ids)
        pending_mirror.clear()
        pending_ids.clear()
        save(False)

    mirror_rows = state["mirror_rows"] if state else 0
    identifier_rows = state.get("identifier_rows", 0) if state else 0
    last_saved = resume
    it = iter(rows)
    first = next(it, None)                        # a guard failure (PreregRequired) must surface before any file is written
    save(False)                                   # records started_at; points at the last flushed row
    since_flush = 0
    for row in (it if first is None else chain([first], it)):
        key = _sort_key(row)
        if resume is not None and key <= resume:
            continue
        if last is not None and key <= last:
            raise ValueError(f"rows out of order: {key} after {last}")
        if row.click not in (0, 1):
            raise ValueError(f"row {key} has no click value (read click-free?)")
        last = key
        camp = row.campaign
        stats.scanned += 1
        stats.scanned_by_campaign[camp] = stats.scanned_by_campaign.get(camp, 0) + 1
        prefix = prefixes.get(camp) or prefixes.setdefault(camp, spec.identifier_prefix.format(campaign=camp))
        ident = prefix + str(row.row_id)
        ctx = _ctx(row, ident)
        p = row.position - 1
        item_c, item_t = control.slate(ctx)[p], treatment.slate(ctx)[p]
        if prefilter and row.item_id != item_c and row.item_id != item_t:
            stats.rejected_prefilter += 1
        else:
            stats.evaluated += 1
            variant = assigner.variant(ident)
            if variant not in allowed:
                raise ReplayAborted(f"unexpected variant {variant!r} for {ident} (want one of {sorted(allowed)})")
            if (item_c if variant == config.CONTROL else item_t) != row.item_id:
                stats.rejected_assigned += 1
            else:
                sink.exposure(ident, variant)             # exposure first ...
                if row.click:
                    sink.conversion(ident)                # ... then the conversion
                stats.accepted += 1
                stats.accepted_by_variant[variant] = stats.accepted_by_variant.get(variant, 0) + 1
                stats.clicks_by_variant[variant] = stats.clicks_by_variant.get(variant, 0) + row.click
                sha = identity_sha(ident)
                pending_mirror.append((sha, camp, row.row_id, row.ts.isoformat(), row.position, row.item_id, variant,
                                       row.click, utc_now()))
                pending_ids.append((ident, sha, variant))
                since_flush += 1
        if stats.scanned >= guard_after:
            expected = sum(n / ks[c] for c, n in stats.scanned_by_campaign.items())
            if not GUARD_LOW <= stats.accepted / expected <= GUARD_HIGH:
                raise ReplayAborted(f"gross acceptance deviation: accepted/scanned = {stats.accepted}/"
                                    f"{stats.scanned}, expected about {expected / stats.scanned:.5f} "
                                    f"(1/K-bar); checkpoint stays at {last_saved}")
        if since_flush >= flush_every:
            commit()
            last_saved, since_flush = last, 0
    commit()
    if final_check:
        final_check()
    sink.close()
    if not sink.healthy():
        raise ReplayAborted("event sink reported a failure while closing; run not marked completed")
    save(True)
    return stats
