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
    # Canonical severity: critical | high | medium | low, or "unknown"
    # when the supplied label was not recognised (never silently dropped
    # or guessed into a known severity — see ingest_csv / gate G2).
    severity: str
    # Canonical status: open | in_progress | reopened (open side) or
    # resolved | closed (closed side), or "unknown" when the supplied
    # label was not recognised (never silently dropped or guessed into
    # a known status — see ingest_csv / gate G2).
    status: str
    requirement_id: str = ""
    # Severity label exactly as supplied, when it differed from the
    # canonical value (an alias such as "blocker", or an unrecognised
    # label such as "weird"); "" when supplied canonically / unknown.
    severity_raw: str = ""
    # Status label exactly as supplied, same convention as severity_raw
    # (an alias such as "New"/"won't fix", or unrecognised "pending").
    status_raw: str = ""

    @property
    def is_open(self) -> bool:
        return self.status in OPEN_DEFECT_STATUSES

    @property
    def severity_is_unknown(self) -> bool:
        # Any non-canonical value counts, not just the "unknown"
        # sentinel, so directly-constructed Defects are gated too.
        return self.severity not in DEFECT_SEVERITIES

    @property
    def severity_label(self) -> str:
        """Label to name in warnings: the supplied label if we have it."""
        return self.severity_raw or self.severity or "(blank)"

    @property
    def status_is_unknown(self) -> bool:
        # Any non-canonical value counts, not just the "unknown"
        # sentinel, so directly-constructed Defects are gated too.
        # Unknown is neither known-open (is_open stays False) nor
        # known-closed: metrics/gate treat it as potentially open.
        return self.status not in DEFECT_STATUSES

    @property
    def status_label(self) -> str:
        """Label to name in warnings: the supplied label if we have it."""
        return self.status_raw or self.status or "(blank)"


OPEN_DEFECT_STATUSES = frozenset({"open", "in_progress", "reopened"})
DEFECT_SEVERITIES = ("critical", "high", "medium", "low")
UNKNOWN_SEVERITY = "unknown"
DEFECT_STATUSES = ("open", "in_progress", "reopened", "resolved", "closed")
UNKNOWN_STATUS = "unknown"

# Common status vocabularies from other trackers, mapped onto the
# canonical statuses. Keys are normalised (lower-case, everything
# non-alphanumeric removed — spaces, hyphens, underscores, apostrophes)
# before lookup, so "In Progress", "in-progress", "IN_PROGRESS" all hit
# "inprogress" and "won't fix" / "wontfix" both hit "wontfix".
# Open side (counts as open): open, in_progress, reopened. Closed side
# (does not): resolved, closed. "fixed" lands on resolved (fix applied,
# awaiting verification — still not open, matching resolved semantics);
# verified/done and the closed-ish wontfix/duplicate/invalid land on
# closed. Anything not canonical and not listed here is NOT guessed:
# it is kept as UNKNOWN_STATUS and gated explicitly (gate rule G2),
# because an unrecognised status might mean the defect is still open.
DEFECT_STATUS_ALIASES = {
    # Open side.
    "open": "open",
    "new": "open",
    "triaged": "open",
    "inprogress": "in_progress",
    "reopened": "reopened",
    # Closed side.
    "resolved": "resolved",
    "fixed": "resolved",
    "closed": "closed",
    "verified": "closed",
    "done": "closed",
    "wontfix": "closed",
    "duplicate": "closed",
    "invalid": "closed",
}


def normalise_status(raw: str) -> str | None:
    """Canonical status for a supplied label, or None if unrecognised."""
    key = "".join(ch for ch in raw.strip().lower() if ch.isalnum())
    return DEFECT_STATUS_ALIASES.get(key)

# Common severity vocabularies from other trackers, mapped onto the
# canonical scale. Keys are normalised (lower-case, spaces/hyphens/
# underscores removed) before lookup, so "Sev-1", "sev 1" and "SEV1"
# all hit "sev1". The mapping is deliberately fail-safe at the top end:
# a label a tracker uses for its most severe defects ("blocker", "P0",
# "sev1") lands on critical, never on something the gate tolerates.
# Anything not canonical and not listed here is NOT guessed: it is kept
# as UNKNOWN_SEVERITY and gated explicitly (gate rule G2).
DEFECT_SEVERITY_ALIASES = {
    # Jira/Bugzilla-style scale: blocker > critical > major > normal
    # > minor > trivial.
    "blocker": "critical",
    "blocking": "critical",
    "crit": "critical",
    "major": "high",
    "normal": "medium",
    "moderate": "medium",
    "minor": "low",
    "trivial": "low",
    # Numbered severity scales, 1 = most severe.
    "sev1": "critical",
    "sev2": "high",
    "sev3": "medium",
    "sev4": "low",
    "severity1": "critical",
    "severity2": "high",
    "severity3": "medium",
    "severity4": "low",
    # P-scale labels found in the severity column of some exports,
    # 0 = most severe. (Severity and priority are different things —
    # see docs/learning/04-jira-for-testers.md — but a P0 written in
    # the severity column plainly means "most severe", and mapping it
    # to critical errs toward NOT READY, never toward a false READY.)
    "p0": "critical",
    "p1": "high",
    "p2": "medium",
    "p3": "low",
}


def normalise_severity(raw: str) -> str | None:
    """Canonical severity for a supplied label, or None if unrecognised."""
    key = "".join(ch for ch in raw.strip().lower() if ch.isalnum())
    if key in DEFECT_SEVERITIES:
        return key
    return DEFECT_SEVERITY_ALIASES.get(key)


def severity_rank(severity: str) -> float:
    """Sort rank, most severe first. Unknown sits just below known
    critical (it might be one) and above high, so it surfaces."""
    if severity in DEFECT_SEVERITIES:
        return float(DEFECT_SEVERITIES.index(severity))
    return 0.5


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
