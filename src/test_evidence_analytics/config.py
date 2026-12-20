"""Release-gate configuration: documented defaults, strict validation.

Unknown keys are rejected rather than ignored, so a typo in a threshold
name can never silently fall back to a default in a release decision.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, fields
from pathlib import Path

from .errors import InputErrorFatal

MAX_CONFIG_BYTES = 1 * 1024 * 1024


@dataclass(frozen=True)
class GateConfig:
    # Pass rate of the latest run: passed / (passed + failed + error).
    min_pass_rate: float = 0.95
    conditional_pass_rate: float = 0.90
    # Requirement coverage: requirements with >=1 passing mapped test in the
    # latest run / all requirements in the traceability file.
    min_requirement_coverage: float = 0.90
    conditional_requirement_coverage: float = 0.75
    # Open defects. Critical: fail above the max. High: warn from 1 up to
    # the max, fail above it.
    max_open_critical_defects: int = 0
    max_open_high_defects: int = 2
    # Flaky tests: warn from 1 up to the max, fail above it.
    max_flaky_tests: int = 2
    # Skipped ratio of the latest run: skipped / total.
    max_skipped_ratio: float = 0.10
    conditional_max_skipped_ratio: float = 0.20
    # Pass-rate drop from the previous run to the latest run (warn only).
    max_pass_rate_drop: float = 0.05
    # Missing evidence caps the verdict at CONDITIONAL when required.
    require_defect_evidence: bool = True
    require_traceability_evidence: bool = True

    def validate(self) -> None:
        problems: list[str] = []
        for name in (
            "min_pass_rate", "conditional_pass_rate",
            "min_requirement_coverage", "conditional_requirement_coverage",
            "max_skipped_ratio", "conditional_max_skipped_ratio",
            "max_pass_rate_drop",
        ):
            value = getattr(self, name)
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                problems.append(f"{name} must be a number")
            elif not 0.0 <= float(value) <= 1.0:
                problems.append(f"{name} must be between 0 and 1, got {value}")
        for name in ("max_open_critical_defects", "max_open_high_defects", "max_flaky_tests"):
            value = getattr(self, name)
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                problems.append(f"{name} must be a non-negative integer, got {value!r}")
        for name in ("require_defect_evidence", "require_traceability_evidence"):
            if not isinstance(getattr(self, name), bool):
                problems.append(f"{name} must be true or false")
        if not problems:
            if self.conditional_pass_rate > self.min_pass_rate:
                problems.append("conditional_pass_rate must be <= min_pass_rate")
            if self.conditional_requirement_coverage > self.min_requirement_coverage:
                problems.append(
                    "conditional_requirement_coverage must be <= min_requirement_coverage"
                )
            if self.conditional_max_skipped_ratio < self.max_skipped_ratio:
                problems.append("conditional_max_skipped_ratio must be >= max_skipped_ratio")
        if problems:
            raise InputErrorFatal("invalid gate configuration: " + "; ".join(problems))

    def to_dict(self) -> dict:
        return {f.name: getattr(self, f.name) for f in fields(self)}


def load_config(path: str | None) -> GateConfig:
    if path is None:
        config = GateConfig()
        config.validate()
        return config
    p = Path(path)
    try:
        raw = p.read_bytes()
    except OSError as exc:
        raise InputErrorFatal(f"cannot read config file {path}: {exc.strerror or exc}") from exc
    if len(raw) > MAX_CONFIG_BYTES:
        raise InputErrorFatal(f"config file {path} exceeds {MAX_CONFIG_BYTES} byte limit")
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise InputErrorFatal(f"config file {path} is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise InputErrorFatal(f"config file {path} must contain a JSON object")
    known = {f.name for f in fields(GateConfig)}
    unknown = sorted(set(data) - known)
    if unknown:
        raise InputErrorFatal(
            f"config file {path} has unknown keys: {', '.join(unknown)} "
            f"(known keys: {', '.join(sorted(known))})"
        )
    config = GateConfig(**data)
    config.validate()
    return config
