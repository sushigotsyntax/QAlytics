# ADR-0002: Explainable release-readiness gate over a health score

Status: accepted (v1)

## Context

The obvious design for "testing health" tooling is a dashboard with a
single score or traffic light. That is exactly what this project
refuses to be: a blended score hides which signal is failing, cannot be
argued with in a release meeting, and quietly treats missing evidence
as a green zero. The author's primary direction is systems analysis —
requirements, traceability and defensible decisions — so the verdict
has to read like an analyst's assessment, not a gauge.

## Decision

Eight explicit rules (pass rate, open critical/high defects, requirement
coverage, flakiness, skipped ratio, trend, evidence quality). Every rule
reports observed value, threshold, outcome (pass/warn/fail/not
evaluated) and a human-readable reason — including rules that pass.
Verdict: any fail → NOT READY; else any warn → CONDITIONAL; else READY.
Thresholds are configurable via JSON, with unknown keys rejected.
Missing defect/traceability evidence caps the verdict at CONDITIONAL by
default, because "we didn't look" is not "there is nothing".

## Consequences

- A release decision can be audited line by line from the JSON or HTML
  report, and disagreements become threshold changes, not arguments
  about a score.
- CONDITIONAL is a first-class outcome meaning "release only with the
  named risks explicitly accepted", which matches how releases actually
  happen.
- Trade-off accepted: no single number to trend on a wallboard. The
  per-rule observed values in the JSON are the trendable series instead.
