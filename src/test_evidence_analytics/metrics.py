"""Metric computation. Pure functions over ingested evidence; no I/O.

Definitions (also stated in README — keep the two in sync):
- pass rate = passed / (passed + failed + error). Skipped tests are
  excluded from the denominator because they produced no evidence either
  way; they are reported separately and gated via the skipped ratio.
  If nothing executed, the pass rate is null, never 0% or 100%.
- "Latest run" = the last JUnit file supplied on the command line.
- A test is flaky when it passed in at least one run and failed/errored
  in at least one (different) run.
- Requirement coverage = requirements with at least one mapped test
  passing in the latest run / all requirements in the traceability file.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict

from .models import (DEFECT_SEVERITIES, DEFECT_STATUSES, UNKNOWN_SEVERITY,
                     UNKNOWN_STATUS, Evidence, Run, TestStatus,
                     severity_rank)

SLOWEST_LIMIT = 10


def _counts(run: Run) -> dict:
    counts = Counter(r.status.value for r in run.results)
    total = len(run.results)
    executed = counts["passed"] + counts["failed"] + counts["error"]
    return {
        "label": run.label,
        "source_file": run.source_file,
        "timestamp": run.timestamp,
        "suite_names": list(run.suite_names),
        "total": total,
        "passed": counts["passed"],
        "failed": counts["failed"],
        "error": counts["error"],
        "skipped": counts["skipped"],
        "executed": executed,
        "pass_rate": (counts["passed"] / executed) if executed else None,
        "skipped_ratio": (counts["skipped"] / total) if total else None,
        "duration_seconds": round(sum(r.duration_seconds for r in run.results), 3),
    }


def per_run_metrics(runs: list[Run]) -> list[dict]:
    return [_counts(run) for run in runs]


def overall_metrics(runs: list[Run]) -> dict:
    totals = Counter()
    for run in runs:
        for result in run.results:
            totals[result.status.value] += 1
            totals["total"] += 1
    executed = totals["passed"] + totals["failed"] + totals["error"]
    return {
        "runs": len(runs),
        "total_executions": totals["total"],
        "passed": totals["passed"],
        "failed": totals["failed"],
        "error": totals["error"],
        "skipped": totals["skipped"],
        "pass_rate": (totals["passed"] / executed) if executed else None,
    }


def flaky_tests(runs: list[Run]) -> list[dict]:
    # Per test, per run: did it pass / fail-or-error in that run?
    history: dict[str, dict[str, list[str]]] = defaultdict(
        lambda: {"passed_in": [], "failed_in": [], "last_status": ""}
    )
    for run in runs:
        per_test: dict[str, set[TestStatus]] = defaultdict(set)
        for result in run.results:
            per_test[result.test_id].add(result.status)
        for test_id, statuses in per_test.items():
            entry = history[test_id]
            if TestStatus.PASSED in statuses:
                entry["passed_in"].append(run.label)
            if statuses & {TestStatus.FAILED, TestStatus.ERROR}:
                entry["failed_in"].append(run.label)
            # Deterministic "last status": worst status in the latest run
            # where the test appeared (error > failed > skipped > passed).
            for status in (TestStatus.ERROR, TestStatus.FAILED,
                           TestStatus.SKIPPED, TestStatus.PASSED):
                if status in statuses:
                    entry["last_status"] = status.value
                    break
    # Flaky = passed in some run and failed/errored in a *different* run.
    # Passing and failing within a single run (duplicate test ids) alone
    # does not qualify.
    flaky = [
        {"test_id": test_id, **entry}
        for test_id, entry in history.items()
        if entry["passed_in"] and entry["failed_in"]
        and len(set(entry["passed_in"]) | set(entry["failed_in"])) > 1
    ]
    return sorted(flaky, key=lambda f: f["test_id"])


def slowest_tests(latest: Run, limit: int = SLOWEST_LIMIT) -> list[dict]:
    ordered = sorted(latest.results, key=lambda r: (-r.duration_seconds, r.test_id))
    return [
        {"test_id": r.test_id, "status": r.status.value,
         "duration_seconds": r.duration_seconds}
        for r in ordered[:limit]
    ]


_DIGITS = re.compile(r"\d+")
_HEX = re.compile(r"\b[0-9a-f]{8,}\b", re.IGNORECASE)
_WHITESPACE = re.compile(r"\s+")


def normalise_message(message: str) -> str:
    """Collapse volatile parts (ids, amounts, hashes) so equal failures cluster."""
    text = _HEX.sub("<hex>", message.strip().lower())
    text = _DIGITS.sub("#", text)
    return _WHITESPACE.sub(" ", text)[:200]


def failure_clusters(runs: list[Run]) -> list[dict]:
    """Clusters from the latest run, annotated with runs each signature hit."""
    latest = runs[-1]
    signatures_by_run: dict[tuple[str, str], set[str]] = defaultdict(set)
    for run in runs:
        for r in run.results:
            if r.status in (TestStatus.FAILED, TestStatus.ERROR):
                key = (r.failure_type or r.status.value, normalise_message(r.failure_message))
                signatures_by_run[key].add(run.label)
    clusters: dict[tuple[str, str], dict] = {}
    for r in latest.results:
        if r.status not in (TestStatus.FAILED, TestStatus.ERROR):
            continue
        key = (r.failure_type or r.status.value, normalise_message(r.failure_message))
        cluster = clusters.setdefault(key, {
            "failure_type": key[0],
            "normalised_message": key[1],
            "count_latest_run": 0,
            "test_ids": [],
            "runs_affected": sorted(signatures_by_run[key]),
        })
        cluster["count_latest_run"] += 1
        if r.test_id not in cluster["test_ids"]:
            cluster["test_ids"].append(r.test_id)
    return sorted(clusters.values(),
                  key=lambda c: (-c["count_latest_run"], c["failure_type"],
                                 c["normalised_message"]))


def defect_metrics(evidence: Evidence) -> dict | None:
    if evidence.defects is None:
        return None
    # Any non-canonical severity is bucketed as "unknown" (with its
    # supplied label preserved per-defect), so the severity counts
    # always reconcile with the total and an unrecognised label can
    # never masquerade as "0 critical".
    def bucket(d) -> str:
        return d.severity if d.severity in DEFECT_SEVERITIES else UNKNOWN_SEVERITY

    # Same reconciliation for status: any non-canonical status is
    # bucketed as "unknown" in by_status (supplied label preserved
    # per-defect). Unknown-status defects are neither counted open
    # nor assumed closed; they are reported additively below and
    # gated as potentially open (gate G2).
    def status_bucket(d) -> str:
        return d.status if d.status in DEFECT_STATUSES else UNKNOWN_STATUS

    by_severity = Counter(bucket(d) for d in evidence.defects)
    by_status = Counter(status_bucket(d) for d in evidence.defects)
    open_defects = [d for d in evidence.defects if d.is_open]
    open_by_severity = Counter(bucket(d) for d in open_defects)
    open_unknown = [d for d in open_defects if d.severity_is_unknown]
    unknown_status = [d for d in evidence.defects if d.status_is_unknown]
    unknown_status_critical = [d for d in unknown_status
                               if bucket(d) == "critical"]
    severity_keys = (*DEFECT_SEVERITIES, UNKNOWN_SEVERITY)

    def defect_row(d) -> dict:
        return {"defect_id": d.defect_id, "title": d.title,
                "severity": d.severity, "severity_raw": d.severity_raw,
                "status": status_bucket(d), "status_raw": d.status_raw,
                "requirement_id": d.requirement_id}

    return {
        "total": len(evidence.defects),
        "by_severity": {s: by_severity.get(s, 0) for s in severity_keys},
        "by_status": dict(sorted(by_status.items())),
        "open_total": len(open_defects),
        "open_by_severity": {s: open_by_severity.get(s, 0) for s in severity_keys},
        "open_critical": open_by_severity.get("critical", 0),
        "open_high": open_by_severity.get("high", 0),
        "open_unknown_severity": len(open_unknown),
        "open_unknown_severities": sorted({d.severity_label for d in open_unknown}),
        "open_unknown_defect_ids": sorted(d.defect_id for d in open_unknown),
        "unknown_status": len(unknown_status),
        "unknown_statuses": sorted({d.status_label for d in unknown_status}),
        "unknown_status_defect_ids": sorted(d.defect_id for d in unknown_status),
        "unknown_status_critical": len(unknown_status_critical),
        "unknown_status_critical_defect_ids": sorted(
            d.defect_id for d in unknown_status_critical),
        "open_defects": [
            defect_row(d)
            for d in sorted(open_defects,
                            key=lambda d: (severity_rank(d.severity), d.defect_id))
        ],
        "unknown_status_defects": [
            defect_row(d)
            for d in sorted(unknown_status,
                            key=lambda d: (severity_rank(d.severity), d.defect_id))
        ],
    }


def _resolve_test_id(mapped: str, latest_by_id: dict, latest_by_name: dict) -> str | None:
    """Exact 'classname::name' match, else a unique bare-name match."""
    if mapped in latest_by_id:
        return mapped
    if "::" not in mapped and len(latest_by_name.get(mapped, [])) == 1:
        return latest_by_name[mapped][0]
    return None


def traceability_metrics(evidence: Evidence) -> dict | None:
    if evidence.traceability is None:
        return None
    latest = evidence.runs[-1]
    latest_by_id: dict[str, set[TestStatus]] = defaultdict(set)
    latest_by_name: dict[str, list[str]] = defaultdict(list)
    for r in latest.results:
        latest_by_id[r.test_id].add(r.status)
        if r.test_id not in latest_by_name[r.name]:
            latest_by_name[r.name].append(r.test_id)

    requirements: dict[str, dict] = {}
    for mapping in evidence.traceability:
        req = requirements.setdefault(mapping.requirement_id, {
            "requirement_id": mapping.requirement_id,
            "title": mapping.requirement_title,
            "mapped_test_ids": [],
            "resolved_test_ids": [],
            "unresolved_test_ids": [],
        })
        if mapping.requirement_title and not req["title"]:
            req["title"] = mapping.requirement_title
        req["mapped_test_ids"].append(mapping.test_id)
        resolved = _resolve_test_id(mapping.test_id, latest_by_id, latest_by_name)
        if resolved is None:
            req["unresolved_test_ids"].append(mapping.test_id)
        elif resolved not in req["resolved_test_ids"]:
            req["resolved_test_ids"].append(resolved)

    covered, failing_only, skipped_only, uncovered = [], [], [], []
    for req in requirements.values():
        statuses: set[TestStatus] = set()
        for test_id in req["resolved_test_ids"]:
            statuses |= latest_by_id[test_id]
        if TestStatus.PASSED in statuses:
            req["state"] = "covered_passing"
            covered.append(req["requirement_id"])
        elif statuses & {TestStatus.FAILED, TestStatus.ERROR}:
            req["state"] = "failing_only"
            failing_only.append(req["requirement_id"])
        elif TestStatus.SKIPPED in statuses:
            req["state"] = "skipped_only"
            skipped_only.append(req["requirement_id"])
        else:
            req["state"] = "uncovered"
            uncovered.append(req["requirement_id"])

    total = len(requirements)
    return {
        "total_requirements": total,
        "covered_passing": sorted(covered),
        "failing_only": sorted(failing_only),
        "skipped_only": sorted(skipped_only),
        "uncovered": sorted(uncovered),
        "coverage": (len(covered) / total) if total else None,
        "requirements": [requirements[k] for k in sorted(requirements)],
    }


def regression_vs_previous_run(runs: list[Run]) -> dict | None:
    """New failures / fixes / still-failing between the last two runs.

    Same classification as history comparison (history.compare_statuses);
    None when fewer than two runs were supplied — no baseline, no claim.
    """
    if len(runs) < 2:
        return None
    from .history import compare_statuses, worst_statuses
    result = compare_statuses(worst_statuses(runs[-2]), worst_statuses(runs[-1]))
    return {"previous_run": runs[-2].label, "latest_run": runs[-1].label, **result}


def compute_metrics(evidence: Evidence) -> dict:
    per_run = per_run_metrics(evidence.runs)
    return {
        "latest_run": per_run[-1],
        "per_run": per_run,
        "overall": overall_metrics(evidence.runs),
        "flaky_tests": flaky_tests(evidence.runs),
        "slowest_tests_latest_run": slowest_tests(evidence.runs[-1]),
        "failure_clusters_latest_run": failure_clusters(evidence.runs),
        "regression_vs_previous_run": regression_vs_previous_run(evidence.runs),
        "defects": defect_metrics(evidence),
        "traceability": traceability_metrics(evidence),
    }
