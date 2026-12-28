"""File-based run history: append, compare, trend — no backend.

History is a single JSON document the user owns (commit it, artefact it,
or keep it beside the evidence). Each entry is a snapshot of one
analysis: latest-run counts, per-test worst statuses, defect/coverage
headlines and the gate verdict with every rule outcome. That is enough
to answer "what changed since last time?" — new failures, fixes, trend
deltas, verdict movement — without a database or a live integration
(ADR-0004). Entries are deterministic: no wall-clock timestamps are
invented; an entry carries the latest run's own timestamp when the
JUnit evidence provided one.

Definitions:
- A test's status in an entry is its worst status in the latest run
  (error > failed > skipped > passed), matching flaky-test reporting.
- "New failure" (regression) = failed/error now and passed in the
  compared entry. A test failing now that was absent before is a
  "new test failing", reported separately — it is not evidence of a
  regression in previously-passing behaviour.
- "Fixed" = failed/error before, passed now. "Still failing" =
  failed/error in both. Skipped transitions are reported, not hidden.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

from .errors import InputErrorFatal
from .models import Evidence, TestStatus

HISTORY_SCHEMA_VERSION = 1
MAX_HISTORY_BYTES = 25 * 1024 * 1024
FAILING = frozenset({"failed", "error"})
_WORST_FIRST = (TestStatus.ERROR, TestStatus.FAILED,
                TestStatus.SKIPPED, TestStatus.PASSED)


def worst_statuses(run) -> dict[str, str]:
    """test_id -> worst status in one run, sorted by test_id."""
    per_test: dict[str, set[TestStatus]] = defaultdict(set)
    for result in run.results:
        per_test[result.test_id].add(result.status)
    out: dict[str, str] = {}
    for test_id in sorted(per_test):
        for status in _WORST_FIRST:
            if status in per_test[test_id]:
                out[test_id] = status.value
                break
    return out


def build_entry(evidence: Evidence, metrics: dict, gate: dict,
                label: str | None = None) -> dict:
    """Snapshot one analysis as a history entry (pure; no I/O)."""
    latest = metrics["latest_run"]
    defects = metrics["defects"]
    trace = metrics["traceability"]
    return {
        "entry_id": label or latest["label"],
        "run_label": latest["label"],
        "timestamp": latest["timestamp"],
        "runs_analysed": metrics["overall"]["runs"],
        "counts": {k: latest[k] for k in
                   ("total", "passed", "failed", "error", "skipped", "executed")},
        "pass_rate": latest["pass_rate"],
        "skipped_ratio": latest["skipped_ratio"],
        "duration_seconds": latest["duration_seconds"],
        "flaky_tests": [f["test_id"] for f in metrics["flaky_tests"]],
        "open_defects": None if defects is None else {
            "total": defects["open_total"],
            "critical": defects["open_critical"],
            "high": defects["open_high"],
            "unknown_severity": defects.get("open_unknown_severity", 0),
            "unknown_status": defects.get("unknown_status", 0),
        },
        "requirement_coverage": None if trace is None else trace["coverage"],
        "verdict": gate["verdict"],
        "gate_rules": {r["rule_id"]: r["outcome"] for r in gate["rules"]},
        "test_statuses": worst_statuses(evidence.runs[-1]),
    }


def empty_history() -> dict:
    return {"schema_version": HISTORY_SCHEMA_VERSION,
            "tool": "test-evidence-analytics", "entries": []}


def load_history(path: str, *, allow_missing: bool = False) -> dict:
    """Load and validate a history file. Structural problems are fatal:
    silently resetting someone's history would destroy the evidence."""
    target = Path(path)
    if not target.exists():
        if allow_missing:
            return empty_history()
        raise InputErrorFatal(f"history file not found: {path}")
    try:
        raw = target.read_bytes()
    except OSError as exc:
        raise InputErrorFatal(f"cannot read history {path}: {exc.strerror or exc}") from exc
    if len(raw) > MAX_HISTORY_BYTES:
        raise InputErrorFatal(f"history file exceeds {MAX_HISTORY_BYTES // (1024*1024)} MiB limit: {path}")
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise InputErrorFatal(f"history file is not valid JSON: {path} ({exc})") from exc
    if not isinstance(data, dict) or data.get("schema_version") != HISTORY_SCHEMA_VERSION:
        raise InputErrorFatal(
            f"unsupported history schema in {path}: expected schema_version "
            f"{HISTORY_SCHEMA_VERSION}")
    entries = data.get("entries")
    if not isinstance(entries, list):
        raise InputErrorFatal(f"history file {path} has no 'entries' list")
    seen: set[str] = set()
    for index, entry in enumerate(entries):
        _validate_entry(entry, path, index)
        if entry["entry_id"] in seen:
            raise InputErrorFatal(
                f"history file {path} has duplicate entry_id {entry['entry_id']!r}")
        seen.add(entry["entry_id"])
    return {"schema_version": HISTORY_SCHEMA_VERSION,
            "tool": "test-evidence-analytics", "entries": entries}


def _validate_entry(entry: object, path: str, index: int) -> None:
    where = f"history entry {index} in {path}"
    if not isinstance(entry, dict):
        raise InputErrorFatal(f"{where} is not an object")
    for key in ("entry_id", "counts", "pass_rate", "verdict", "test_statuses"):
        if key not in entry:
            raise InputErrorFatal(f"{where} is missing {key!r}")
    if not isinstance(entry["entry_id"], str) or not entry["entry_id"]:
        raise InputErrorFatal(f"{where} has an invalid entry_id")
    if entry["verdict"] not in ("READY", "CONDITIONAL", "NOT READY"):
        raise InputErrorFatal(f"{where} has unknown verdict {entry['verdict']!r}")
    if not isinstance(entry["test_statuses"], dict) or not all(
            isinstance(k, str) and v in ("passed", "failed", "error", "skipped")
            for k, v in entry["test_statuses"].items()):
        raise InputErrorFatal(f"{where} has invalid test_statuses")
    if not isinstance(entry["counts"], dict):
        raise InputErrorFatal(f"{where} has invalid counts")


def append_entry(history: dict, entry: dict) -> str:
    """Append, or replace an entry with the same id (CI re-run of the
    same label updates its snapshot instead of duplicating it).
    Returns 'appended' or 'replaced'."""
    entries = history["entries"]
    for index, existing in enumerate(entries):
        if existing["entry_id"] == entry["entry_id"]:
            entries[index] = entry
            return "replaced"
    entries.append(entry)
    return "appended"


def serialise_history(history: dict) -> str:
    return json.dumps(history, indent=2, sort_keys=True) + "\n"


def compare_statuses(previous: dict[str, str], current: dict[str, str]) -> dict:
    """Regression/fix classification between two status snapshots."""
    prev_ids, curr_ids = set(previous), set(current)
    both = prev_ids & curr_ids
    new_failures = sorted(t for t in both
                          if current[t] in FAILING and previous[t] == "passed")
    fixed = sorted(t for t in both
                   if previous[t] in FAILING and current[t] == "passed")
    still_failing = sorted(t for t in both
                           if previous[t] in FAILING and current[t] in FAILING)
    newly_skipped = sorted(t for t in both
                           if current[t] == "skipped" and previous[t] != "skipped")
    new_tests = sorted(curr_ids - prev_ids)
    return {
        "new_failures": new_failures,
        "fixed": fixed,
        "still_failing": still_failing,
        "newly_skipped": newly_skipped,
        "new_tests": new_tests,
        "new_tests_failing": sorted(t for t in new_tests if current[t] in FAILING),
        "removed_tests": sorted(prev_ids - curr_ids),
        "counts": {
            "new_failures": len(new_failures), "fixed": len(fixed),
            "still_failing": len(still_failing),
            "newly_skipped": len(newly_skipped),
            "new_tests": len(new_tests),
            "removed_tests": len(prev_ids - curr_ids),
        },
    }


def _delta(current, previous):
    if current is None or previous is None:
        return None
    return round(current - previous, 4)


def entry_deltas(previous: dict, current: dict) -> dict:
    """Headline movement from one entry to the next."""
    prev_open = (previous.get("open_defects") or {}).get("total")
    curr_open = (current.get("open_defects") or {}).get("total")
    return {
        "from_entry": previous["entry_id"],
        "to_entry": current["entry_id"],
        "pass_rate_delta": _delta(current.get("pass_rate"), previous.get("pass_rate")),
        "passed_delta": current["counts"].get("passed", 0) - previous["counts"].get("passed", 0),
        "failed_delta": current["counts"].get("failed", 0) - previous["counts"].get("failed", 0),
        "error_delta": current["counts"].get("error", 0) - previous["counts"].get("error", 0),
        "skipped_delta": current["counts"].get("skipped", 0) - previous["counts"].get("skipped", 0),
        "duration_seconds_delta": _delta(current.get("duration_seconds"),
                                         previous.get("duration_seconds")),
        "flaky_delta": len(current.get("flaky_tests", [])) - len(previous.get("flaky_tests", [])),
        "open_defects_delta": _delta(curr_open, prev_open),
        "coverage_delta": _delta(current.get("requirement_coverage"),
                                 previous.get("requirement_coverage")),
        "verdict_from": previous["verdict"],
        "verdict_to": current["verdict"],
        "verdict_changed": previous["verdict"] != current["verdict"],
    }


def gate_history(entries: list[dict]) -> dict:
    verdicts = [e["verdict"] for e in entries]
    counts = Counter(verdicts)
    changes = [
        {"from_entry": a["entry_id"], "to_entry": b["entry_id"],
         "from_verdict": a["verdict"], "to_verdict": b["verdict"]}
        for a, b in zip(entries, entries[1:]) if a["verdict"] != b["verdict"]
    ]
    rule_changes: list[dict] = []
    if len(entries) >= 2:
        prev_rules = entries[-2].get("gate_rules", {})
        curr_rules = entries[-1].get("gate_rules", {})
        for rule_id in sorted(set(prev_rules) | set(curr_rules)):
            if prev_rules.get(rule_id) != curr_rules.get(rule_id):
                rule_changes.append({"rule_id": rule_id,
                                     "from_outcome": prev_rules.get(rule_id),
                                     "to_outcome": curr_rules.get(rule_id)})
    streak = 0
    for verdict in reversed(verdicts):
        if verdicts and verdict == verdicts[-1]:
            streak += 1
        else:
            break
    return {
        "entries": len(entries),
        "verdict_sequence": [{"entry_id": e["entry_id"], "verdict": e["verdict"],
                              "timestamp": e.get("timestamp")} for e in entries],
        "verdict_counts": {v: counts.get(v, 0)
                           for v in ("READY", "CONDITIONAL", "NOT READY")},
        "verdict_changes": changes,
        "latest_rule_changes": rule_changes,
        "current_verdict": verdicts[-1] if verdicts else None,
        "current_verdict_streak": streak,
    }


def history_report(history: dict, current_entry: dict, *,
                   appended: str | None, limit: int | None = None) -> dict:
    """Comparison of the current analysis against stored history.

    The comparison baseline is the last stored entry that is not the
    current entry itself (so re-running with --append-history still
    compares against the previous distinct snapshot)."""
    entries = history["entries"]
    baseline = next((e for e in reversed(entries)
                     if e["entry_id"] != current_entry["entry_id"]), None)
    window = entries[-limit:] if limit else entries
    trend = [entry_deltas(a, b) for a, b in zip(window, window[1:])]
    comparison = None
    if baseline is not None:
        comparison = {
            "baseline_entry": baseline["entry_id"],
            "deltas": entry_deltas(baseline, current_entry),
            "regression": compare_statuses(baseline["test_statuses"],
                                           current_entry["test_statuses"]),
        }
    return {
        "schema_version": HISTORY_SCHEMA_VERSION,
        "entries_stored": len(entries),
        "appended": appended,
        "current_entry_id": current_entry["entry_id"],
        "comparison_vs_previous": comparison,
        "trend_deltas": trend,
        "gate_history": gate_history(window),
    }
