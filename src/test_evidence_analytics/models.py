"""Domain models. Plain dataclasses; no I/O happens in this module."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class TestStatus(str, Enum):
    PASSED = "passed"
    FAILED = "failed"
    ERROR = "error"
    SKIPPED = "skipped"


@dataclass(frozen=True)
class TestResult:
    name: str
    classname: str
    status: TestStatus
    duration_seconds: float = 0.0
    failure_type: str = ""
    failure_message: str = ""

    @property
    def test_id(self) -> str:
        """Stable identity used for flakiness and traceability matching."""
        return f"{self.classname}::{self.name}" if self.classname else self.name


@dataclass(frozen=True)
class Run:
    """One JUnit XML file = one test run, in the order supplied on the CLI."""

    label: str
    source_file: str
    timestamp: str | None
    suite_names: tuple[str, ...]
    results: tuple[TestResult, ...]


@dataclass(frozen=True)
class Defect:
    defect_id: str
    title: str
    severity: str  # critical | high | medium | low (normalised, lower-case)
    status: str  # open | in_progress | reopened | resolved | closed
    requirement_id: str = ""

    @property
    def is_open(self) -> bool:
        return self.status in OPEN_DEFECT_STATUSES


OPEN_DEFECT_STATUSES = frozenset({"open", "in_progress", "reopened"})
DEFECT_SEVERITIES = ("critical", "high", "medium", "low")
DEFECT_STATUSES = ("open", "in_progress", "reopened", "resolved", "closed")


@dataclass(frozen=True)
class TraceMapping:
    requirement_id: str
    requirement_title: str
    test_id: str


@dataclass
class Evidence:
    """Everything ingested for one analysis, plus collected input problems."""

    runs: list[Run] = field(default_factory=list)
    defects: list[Defect] | None = None  # None = not supplied (≠ supplied, empty)
    traceability: list[TraceMapping] | None = None
    problems: list = field(default_factory=list)  # list[InputProblem]
