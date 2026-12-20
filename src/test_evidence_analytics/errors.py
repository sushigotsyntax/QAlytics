"""Error types and collected (non-fatal) input problems."""

from __future__ import annotations

from dataclasses import dataclass


class InputErrorFatal(Exception):
    """A fatal input/IO problem. The CLI maps this to exit code 2."""


@dataclass(frozen=True)
class InputProblem:
    """A non-fatal, row/element-level problem collected during ingestion.

    Ingestion continues past these where it is safe to do so, but every
    problem is surfaced in the JSON/HTML output and considered by the
    release gate, so evidence quality problems are never silently hidden.
    """

    source: str
    location: str
    message: str

    def to_dict(self) -> dict:
        return {"source": self.source, "location": self.location, "message": self.message}
