# ADR-0003: Files (JUnit XML + CSV) as the input contract

Status: accepted (v1)

## Context

Test evidence lives in CI servers, test-management tools and defect
trackers, each with its own API and auth model. Integrating with any of
them in v1 would make the project about connectors instead of analysis,
and would tie a portfolio tool to systems the reader cannot inspect.

## Decision

The input contract is files that every toolchain can already produce:
JUnit XML for test runs (the de facto interchange format emitted by
pytest, JUnit, NUnit, Go, Rust and most CI systems), and two small,
documented CSV formats for defects and requirements traceability. One
JUnit file is one run; run order is the order files are supplied.

## Consequences

- Anyone can try the tool on their own evidence in minutes, and the
  sample data in `examples/` is fully inspectable synthetic evidence.
- The analysis core is testable without mocks of external services.
- Trade-off accepted: no live sync, no history beyond the runs supplied.
  If history is needed later, it should be added as an explicit evidence
  store with its own ADR, not by bolting a database onto v1.
- CSV formats are deliberately minimal and strict (required headers,
  validated vocabularies) so export mistakes surface as input problems
  instead of silently wrong metrics.
