# ADR-0001: Python standard library only

Status: accepted (v1)

## Context

This is a CLI/library tool that reads files, computes metrics and writes
reports. It is not a web application and has no database. The author's
other projects deliberately use heavier stacks where they belong (for
example a banking system with a web framework and a relational
database); copying that stack here would be cargo-culting, not design.

## Decision

Python 3.11+ standard library only. Zero runtime dependencies.
`pyproject.toml` declares `dependencies = []`; tests run with
`unittest` (and remain pytest-compatible by naming).

## Consequences

- Runs anywhere Python does, with no installation step required
  (`PYTHONPATH=src python -m test_evidence_analytics ...`) and no
  network access needed in CI.
- No supply-chain surface for a tool whose inputs are untrusted
  evidence files.
- Trade-off accepted: XML/CSV/HTML handling is hand-rolled on top of
  `xml.etree`, `csv` and `html.escape`, so the security properties
  (DOCTYPE/ENTITY rejection, output escaping) are this project's
  responsibility and are covered by explicit tests.
- If a future version needs a real templating engine or richer XML
  support, that is a new ADR, not a quiet dependency addition.
