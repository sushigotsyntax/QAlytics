"""CSV ingestion for defects and requirements traceability.

A missing/invalid header is fatal (the file is not what it claims to be);
individual bad rows are collected as InputProblems and skipped, so one
typo does not destroy an otherwise usable evidence file — but the
problem is always reported and weighed by the release gate.

Two exceptions to "skipped": a defect whose severity label is not
recognised (after mapping common aliases such as blocker/sev1/P0 — see
models.DEFECT_SEVERITY_ALIASES), and a defect whose status label is not
recognised (after mapping common aliases such as new/triaged/fixed/
won't fix — see models.DEFECT_STATUS_ALIASES). Skipping either row
would let a possibly-open blocker vanish and the gate report "0
critical defects", so the row is kept with severity/status "unknown",
the supplied label preserved, an explicit InputProblem naming it, and
gate rule G2 caps the verdict below READY (for unknown severity while
the defect is open; for unknown status unconditionally, with a
critical unknown-status defect counted as potentially open). Unknown
is never guessed into a known value, and never silently dropped either.
"""

from __future__ import annotations

import csv
import io
from pathlib import Path

from .errors import InputErrorFatal, InputProblem
from .models import (DEFECT_SEVERITIES, DEFECT_STATUSES, UNKNOWN_SEVERITY,
                     UNKNOWN_STATUS, Defect, TraceMapping,
                     normalise_severity, normalise_status)

MAX_CSV_BYTES = 5 * 1024 * 1024


def _read_rows(path: str, required: tuple[str, ...]) -> list[tuple[int, dict[str, str]]]:
    p = Path(path)
    try:
        raw = p.read_bytes()
    except OSError as exc:
        raise InputErrorFatal(f"cannot read CSV file {path}: {exc.strerror or exc}") from exc
    if len(raw) > MAX_CSV_BYTES:
        raise InputErrorFatal(
            f"CSV file {path} is {len(raw)} bytes, over the {MAX_CSV_BYTES} byte limit"
        )
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise InputErrorFatal(f"CSV file {path} is not valid UTF-8: {exc}") from exc
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None:
        raise InputErrorFatal(f"CSV file {path} is empty; expected a header row")
    headers = [(h or "").strip() for h in reader.fieldnames]
    missing = [c for c in required if c not in headers]
    if missing:
        raise InputErrorFatal(
            f"CSV file {path} is missing required column(s): {', '.join(missing)} "
            f"(found: {', '.join(headers) or 'none'})"
        )
    rows: list[tuple[int, dict[str, str]]] = []
    for line_no, row in enumerate(reader, start=2):
        cleaned = {(k or "").strip(): (v or "").strip() for k, v in row.items() if k}
        if not any(cleaned.values()):
            continue  # blank line
        rows.append((line_no, cleaned))
    return rows


def parse_defects_csv(path: str, problems: list[InputProblem]) -> list[Defect]:
    rows = _read_rows(path, required=("defect_id", "title", "severity", "status"))
    defects: list[Defect] = []
    seen_ids: set[str] = set()
    for line_no, row in rows:
        defect_id = row.get("defect_id", "")
        severity_raw = row.get("severity", "")
        status_raw = row.get("status", "")
        if not defect_id or not row.get("title"):
            problems.append(InputProblem(path, f"line {line_no}",
                                         "defect row needs defect_id and title; row skipped"))
            continue
        if defect_id in seen_ids:
            problems.append(InputProblem(path, f"line {line_no}",
                                         f"duplicate defect_id {defect_id}; later row skipped"))
            continue
        status = normalise_status(status_raw)
        if status is None:
            # Kept, not skipped (see module docstring): an unrecognised
            # status must not make a possibly-open defect disappear
            # from the gate's view.
            status = UNKNOWN_STATUS
            problems.append(InputProblem(
                path, f"line {line_no}",
                f"defect {defect_id}: unrecognised status {status_raw!r} "
                f"(expected {'/'.join(DEFECT_STATUSES)} or a known alias such as "
                "new/triaged/fixed/verified/done/won't fix/duplicate/invalid); "
                "row kept with status 'unknown', not skipped or guessed — "
                "the release gate caps the verdict below READY (rule G2) and "
                "treats a critical defect with unknown status as "
                "potentially open"))
        severity = normalise_severity(severity_raw)
        if severity is None:
            # Kept, not skipped (see module docstring): an unrecognised
            # severity must not make a possibly-critical open defect
            # disappear from the gate's view.
            severity = UNKNOWN_SEVERITY
            problems.append(InputProblem(
                path, f"line {line_no}",
                f"defect {defect_id}: unrecognised severity {severity_raw!r} "
                f"(expected {'/'.join(DEFECT_SEVERITIES)} or a known alias such as "
                "blocker/major/minor/sev1-sev4/P0-P3); row kept with severity "
                "'unknown', not skipped or guessed — while it is open the "
                "release gate caps the verdict below READY (rule G2)"))
        seen_ids.add(defect_id)
        defects.append(Defect(
            defect_id=defect_id,
            title=row["title"],
            severity=severity,
            status=status,
            requirement_id=row.get("requirement_id", ""),
            severity_raw="" if severity_raw == severity else severity_raw,
            status_raw="" if status_raw == status else status_raw,
        ))
    return defects


def parse_traceability_csv(path: str, problems: list[InputProblem]) -> list[TraceMapping]:
    rows = _read_rows(path, required=("requirement_id", "test_id"))
    mappings: list[TraceMapping] = []
    seen_pairs: set[tuple[str, str]] = set()
    titles: dict[str, str] = {}
    for line_no, row in rows:
        requirement_id = row.get("requirement_id", "")
        test_id = row.get("test_id", "")
        title = row.get("requirement_title", "")
        if not requirement_id or not test_id:
            problems.append(InputProblem(
                path, f"line {line_no}",
                "traceability row needs requirement_id and test_id; row skipped"))
            continue
        if (requirement_id, test_id) in seen_pairs:
            problems.append(InputProblem(
                path, f"line {line_no}",
                f"duplicate mapping {requirement_id} -> {test_id}; later row skipped"))
            continue
        if title and titles.get(requirement_id) not in (None, title):
            problems.append(InputProblem(
                path, f"line {line_no}",
                f"requirement {requirement_id} has conflicting titles "
                f"({titles[requirement_id]!r} vs {title!r}); keeping the first"))
            title = titles[requirement_id]
        elif title:
            titles[requirement_id] = title
        seen_pairs.add((requirement_id, test_id))
        mappings.append(TraceMapping(requirement_id, titles.get(requirement_id, title), test_id))
    return mappings
