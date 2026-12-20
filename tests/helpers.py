"""Shared builders for tests: tiny JUnit documents and evidence objects."""

from __future__ import annotations

import tempfile
from pathlib import Path

from test_evidence_analytics.models import Evidence, Run, TestResult, TestStatus


def junit_xml(cases, suite_name="suite", timestamp="2026-12-20T09:00:00"):
    """cases: list of (classname, name, status, duration, message)."""
    body = []
    for classname, name, status, duration, message in cases:
        attrs = f'classname="{classname}" name="{name}" time="{duration}"'
        if status == "passed":
            body.append(f"<testcase {attrs}/>")
        elif status in ("failed", "error", "skipped"):
            tag = {"failed": "failure", "error": "error", "skipped": "skipped"}[status]
            body.append(
                f'<testcase {attrs}><{tag} type="SomeError" '
                f'message="{message}">{message}</{tag}></testcase>'
            )
        else:
            raise ValueError(status)
    return (
        f'<testsuites><testsuite name="{suite_name}" timestamp="{timestamp}">'
        + "".join(body)
        + "</testsuite></testsuites>"
    )


def write(tmpdir, name, content):
    path = Path(tmpdir) / name
    path.write_text(content, encoding="utf-8")
    return str(path)


def make_run(label, specs):
    """specs: list of (test_id_or_name, status) or (name, status, duration)."""
    results = []
    for spec in specs:
        name, status = spec[0], spec[1]
        duration = spec[2] if len(spec) > 2 else 0.1
        classname, _, test_name = name.rpartition("::")
        results.append(TestResult(
            name=test_name or name,
            classname=classname,
            status=TestStatus(status),
            duration_seconds=duration,
            failure_type="SomeError" if status in ("failed", "error") else "",
            failure_message="boom 123" if status in ("failed", "error") else "",
        ))
    return Run(label=label, source_file=f"{label}.xml", timestamp=None,
               suite_names=(), results=tuple(results))


def make_evidence(runs, defects=None, traceability=None):
    return Evidence(runs=runs, defects=defects, traceability=traceability, problems=[])


class TempDirMixin:
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = self._tmp.name
