"""JUnit XML ingestion: one file = one run.

Nested ``testsuite`` elements (some producers nest suites inside suites,
or wrap them in a nested ``testsuites``) are recursed into. Namespaced
documents (default ``xmlns=...`` or prefixed ``<j:testsuite>``) parse
identically to unnamespaced ones: element tags are compared by local
name, namespace stripped, at every level including nested suites and
``failure``/``error``/``skipped`` children. Suite-level
aggregate attributes (``tests=``, ``failures=`` …) are never used for
counting: every ``testcase`` element in the document is counted exactly
once, wherever it sits, so a parent suite whose aggregates already
include its nested children cannot double-count them — and a failing
test in a nested suite cannot be silently dropped either.

Security: any document containing a DOCTYPE or ENTITY declaration is
rejected before parsing (XXE / billion-laughs defence; the standard
library parser does not resolve external entities, but internal entity
expansion is still a denial-of-service vector, and legitimate JUnit
output never needs a DOCTYPE). Files are size-limited.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path

from .errors import InputErrorFatal, InputProblem
from .models import Run, TestResult, TestStatus

MAX_JUNIT_BYTES = 10 * 1024 * 1024
_FORBIDDEN = re.compile(rb"<!\s*(DOCTYPE|ENTITY)", re.IGNORECASE)


def _local(tag: object) -> str:
    """Element local name, namespace stripped: ElementTree expands both
    default (``xmlns=...``) and prefixed (``<j:testsuite>``) namespaces
    to ``{uri}testsuite``; compare only the part after ``}``."""
    if not isinstance(tag, str):
        return ""
    return tag.rsplit("}", 1)[-1]


def _status_of(testcase: ET.Element) -> tuple[TestStatus, str, str]:
    # Precedence if several markers are present: error > failure > skipped.
    for tag, status in (
        ("error", TestStatus.ERROR),
        ("failure", TestStatus.FAILED),
        ("skipped", TestStatus.SKIPPED),
    ):
        child = next((c for c in testcase if _local(c.tag) == tag), None)
        if child is not None:
            message = (child.get("message") or (child.text or "")).strip()
            return status, (child.get("type") or "").strip(), message
    return TestStatus.PASSED, "", ""


def parse_junit_file(path: str, problems: list[InputProblem]) -> Run:
    p = Path(path)
    try:
        raw = p.read_bytes()
    except OSError as exc:
        raise InputErrorFatal(f"cannot read JUnit file {path}: {exc.strerror or exc}") from exc
    if len(raw) > MAX_JUNIT_BYTES:
        raise InputErrorFatal(
            f"JUnit file {path} is {len(raw)} bytes, over the {MAX_JUNIT_BYTES} byte limit"
        )
    if _FORBIDDEN.search(raw):
        raise InputErrorFatal(
            f"JUnit file {path} contains a DOCTYPE/ENTITY declaration and was rejected "
            "(XXE / entity-expansion protection)"
        )
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        raise InputErrorFatal(f"JUnit file {path} is not well-formed XML: {exc}") from exc

    root_tag = _local(root.tag)
    if root_tag not in ("testsuite", "testsuites"):
        raise InputErrorFatal(
            f"JUnit file {path} has root element <{root_tag}>; expected <testsuites> or <testsuite>"
        )

    suite_names: list[str] = []
    timestamp: str | None = None
    results: list[TestResult] = []

    def register_suite(suite: ET.Element) -> str:
        nonlocal timestamp
        name = (suite.get("name") or "").strip()
        if name and name not in suite_names:
            suite_names.append(name)
        if timestamp is None and suite.get("timestamp"):
            timestamp = suite.get("timestamp", "").strip() or None
        return name

    def record(testcase: ET.Element, suite_name: str) -> None:
        test_name = (testcase.get("name") or "").strip()
        if not test_name:
            problems.append(InputProblem(
                source=path, location=f"testsuite '{suite_name or '?'}'",
                message="testcase without a name attribute was skipped",
            ))
            return
        duration = 0.0
        raw_time = testcase.get("time")
        if raw_time not in (None, ""):
            try:
                duration = max(0.0, float(raw_time))
            except ValueError:
                problems.append(InputProblem(
                    source=path, location=f"testcase '{test_name}'",
                    message=f"unparseable time attribute {raw_time!r}; treated as 0",
                ))
        status, failure_type, failure_message = _status_of(testcase)
        results.append(TestResult(
            name=test_name,
            classname=(testcase.get("classname") or "").strip(),
            status=status,
            duration_seconds=duration,
            failure_type=failure_type,
            failure_message=failure_message,
        ))

    def walk(element: ET.Element, suite_name: str) -> None:
        """Document-order walk, recursing into nested testsuite /
        testsuites elements. Each testcase element is visited once
        (it has exactly one parent), so nested suites are neither
        dropped nor double-counted via parent aggregate attributes,
        which are never used for counting."""
        for child in element:
            tag = _local(child.tag)
            if tag == "testsuite":
                walk(child, register_suite(child))
            elif tag == "testsuites":
                walk(child, suite_name)
            elif tag == "testcase":
                record(child, suite_name)
            # Anything else (properties, system-out, ...) carries no
            # test evidence and is ignored, as before.

    if root_tag == "testsuite":
        walk(root, register_suite(root))
    else:
        walk(root, "")

    if not results:
        problems.append(InputProblem(
            source=path, location="run",
            message="no test cases found in this file; the run contributes no evidence",
        ))
    # The file name is the run label: each file is one run, whereas suite
    # names repeat across runs (e.g. every pytest file is suite "pytest").
    # Suite names and the timestamp attribute are kept as run metadata.
    return Run(
        label=p.stem,
        source_file=path,
        timestamp=timestamp,
        suite_names=tuple(suite_names),
        results=tuple(results),
    )


def parse_junit_files(paths: list[str], problems: list[InputProblem]) -> list[Run]:
    """Parse files in CLI order; that order defines trend and 'latest run'."""
    runs: list[Run] = []
    seen_labels: dict[str, int] = {}
    for path in paths:
        run = parse_junit_file(path, problems)
        count = seen_labels.get(run.label, 0) + 1
        seen_labels[run.label] = count
        if count > 1:
            run = Run(
                label=f"{run.label} ({count})",
                source_file=run.source_file,
                timestamp=run.timestamp,
                suite_names=run.suite_names,
                results=run.results,
            )
        runs.append(run)
    return runs
