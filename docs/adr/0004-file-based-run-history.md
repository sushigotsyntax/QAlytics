# ADR-0004: File-based run history, still no backend

Status: accepted

## Context

ADR-0003 accepted "no history beyond the runs supplied" for v1 and said
that if history were needed later it should arrive as an explicit
evidence store with its own ADR, not a bolted-on database. The roadmap
item was a `--previous-report` comparison to diff verdicts between
releases. The questions history must answer are analyst questions:
what regressed, what got fixed, is the trend improving, and how has
the gate verdict moved?

## Decision

History is one JSON document the user owns — `--history FILE` to
compare, `--append-history` to snapshot the current analysis into it.
Each entry stores the latest run's counts, per-test worst statuses,
flaky list, open-defect and coverage headlines, and the gate verdict
with every rule outcome. No database, no server, no live Jira/CI
integration; the file can be committed, attached as a CI artefact, or
kept beside the evidence.

Semantics, deliberately explicit:

- Entry id defaults to the latest run label (`--history-label`
  overrides). Appending an existing id **replaces** that entry, so a
  CI re-run updates its snapshot instead of duplicating it.
- Comparison baseline is the last stored entry that is not the current
  one, so append-then-compare still compares against the previous
  distinct snapshot.
- A **new failure** passed in the baseline and failed/errored now. A
  test failing now that was absent before is a *new test failing*,
  reported separately — not dressed up as a regression.
- Malformed history is **fatal** (exit 2), never silently reset:
  destroying stored evidence to make a run pass would be the exact
  dishonesty this tool exists to prevent.
- No wall-clock timestamps are invented; entries carry the JUnit run's
  own timestamp when present, keeping output deterministic.

## Consequences

- Trend, regression and gate-history reporting work anywhere files do,
  including air-gapped CI, with zero dependencies preserved.
- Trade-off accepted: concurrent appends from parallel jobs can race
  (last writer wins); the file is a snapshot log, not a transactional
  store. Serialise appends in CI if that matters.
- History is only as honest as the evidence appended to it; entries
  record `runs_analysed` and missing defect/coverage evidence stays
  `null`, never zero.
