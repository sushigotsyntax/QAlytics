# QAlytics — QA analytics & test evidence

Two halves, one argument: *test evidence should be readable,
traceable, and honest about what it doesn't cover.*

1. **The tool** — turn test evidence (JUnit XML runs, a defects list,
   and a requirements traceability matrix) into an **explainable
   release-readiness verdict**: `READY`, `CONDITIONAL`, or
   `NOT READY`, with a written reason for every rule that was
   evaluated. Outputs are a machine-readable JSON summary and a
   standalone HTML report — the dashboard view — with no JavaScript
   and no external assets.
2. **The learning notes** — [docs/learning/](docs/learning/) is a
   small field guide for new testers and QAs: testing fundamentals,
   test design, writing test cases, Jira for testers, root cause
   analysis, and how I work. The chapters use this tool's synthetic
   sample data as their running example, so the theory and the
   evidence stay connected.

The report is deliberately **not** another QA dashboard with a health
score. A single blended number hides which signal is failing and
treats missing evidence as a green zero. Here, if you didn't supply
defect or traceability evidence, the verdict is capped at
`CONDITIONAL` and says why. The interesting questions are the
analyst's ones: *which requirements have passing evidence in the
latest run, which tests are flaky, what is still open, and can we
defend releasing on this?*

> Naming note: QAlytics started as "QA analytics dashboard". The
> dashboard view still exists (the HTML report), but a generic
> dashboard is the wrong artefact on its own: the point is test
> **evidence**, requirements **traceability**, and a release-readiness gate
> whose reasoning can be audited line by line — plus the learning
> notes that explain how that evidence gets created in the first
> place. The name stayed; the argument grew up.

## Learning notes

Start at [docs/learning/README.md](docs/learning/README.md) for who
they're for and the reading order. The chapters:

| # | Chapter |
|---|---|
| 00 | [How I work](docs/learning/00-how-i-work.md) — requirements-first, edge cases welcome, evidence over vibes |
| 01 | [Testing fundamentals](docs/learning/01-testing-fundamentals.md) — QA vs QC vs testing, levels, types, principles, risk |
| 02 | [Test design techniques](docs/learning/02-test-design-techniques.md) — partitions, boundaries, decision tables, state transitions |
| 03 | [Writing test cases](docs/learning/03-writing-test-cases.md) — anatomy, good vs bad, a worked pacs.008 example |
| 04 | [Jira for testers](docs/learning/04-jira-for-testers.md) — bug reports that get fixed, severity vs priority, JQL |
| 05 | [Root cause analysis](docs/learning/05-root-cause-analysis.md) — 5 Whys, fishbone, clustering, no blame |
| 06 | [Reading test evidence](docs/learning/06-reading-test-evidence.md) — pass-rate traps, flaky tests, arguing with the demo verdict |

Copy-paste [templates](docs/learning/templates/) for a
[test case](docs/learning/templates/test-case.md),
[bug report](docs/learning/templates/bug-report.md) and
[root cause analysis](docs/learning/templates/root-cause-analysis.md)
are included.

## Quickstart

Requires Python 3.11+. There are **no dependencies to install**
([ADR-0001](docs/adr/0001-standard-library-only.md)).

Run the demo on the synthetic banking/payments evidence in
`examples/sample-data/`:

```bash
PYTHONPATH=src python3 -m test_evidence_analytics \
  --junit examples/sample-data/run-2026-12-18.xml \
          examples/sample-data/run-2026-12-19.xml \
          examples/sample-data/run-2026-12-20.xml \
  --defects examples/sample-data/defects.csv \
  --traceability examples/sample-data/traceability.csv \
  --config examples/sample-data/gate-config.json \
  --json-out report.json --html-out report.html
```

Expected output (verified; CI asserts the verdict and headline numbers):

```text
Verdict: CONDITIONAL
Latest run run-2026-12-20: 21 passed, 2 failed, 0 error, 1 skipped (pass rate 91.3%)
  G1 WARN: Pass rate 91.3% is below the 95.0% minimum but at or above the 90.0% conditional floor (2 failed, 0 error in the latest run).
  G3 WARN: 1 open high-severity defect(s) within the tolerated maximum of 2; release only with an explicit risk acceptance.
  G4 WARN: Coverage 83.3% is below the 90.0% minimum but at or above the 75.0% conditional floor (10 of 12 requirements have a passing mapped test in the latest run; failing only: REQ-PAY-008; uncovered: REQ-PAY-012).
  G5 WARN: 2 flaky test(s) within the tolerated maximum of 2; flaky evidence weakens every other signal.
JSON summary: report.json
HTML report: report.html
```

The demo data tells a small story on purpose: three payments-regression
runs (SEPA credit transfer, pacs.008 validation, IBAN checks, SCA,
sanctions screening, instant payments, FX rounding) improving from
94.7% → 86.4% → 91.3%, a persistently failing instant-payment timeout
test with an open high-severity defect, two flaky tests (SCA exemption,
FX rounding), one requirement with only failing evidence
(`REQ-PAY-008`) and one with no evidence at all (`REQ-PAY-012`,
camt.054 debit notification). Nothing is all-green, and the verdict is
`CONDITIONAL` — releasable only if those named risks are accepted.

Open `report.html` in a browser, or inspect `report.json`. Generated
reports are git-ignored; regenerate them with the command above.

To use it on your own evidence:

```bash
PYTHONPATH=src python3 -m test_evidence_analytics \
  --junit path/to/run-oldest.xml path/to/run-latest.xml \
  --defects path/to/defects.csv \
  --traceability path/to/traceability.csv \
  --json-out report.json --html-out report.html \
  --fail-on-not-ready   # exit 1 if the verdict is NOT READY (for CI)
```

### Run history (optional, file-based)

History is a JSON file you own — no backend, no database
([ADR-0004](docs/adr/0004-file-based-run-history.md)). Compare this
analysis against stored snapshots, and append it for next time:

```bash
cp examples/sample-data/history.json /tmp/history.json
PYTHONPATH=src python3 -m test_evidence_analytics \
  --junit examples/sample-data/run-2026-12-18.xml \
          examples/sample-data/run-2026-12-19.xml \
          examples/sample-data/run-2026-12-20.xml \
  --defects examples/sample-data/defects.csv \
  --traceability examples/sample-data/traceability.csv \
  --history /tmp/history.json --append-history \
  --json-out report.json --html-out report.html
# History: 3 entries stored; pass rate +4.9 pts vs run-2026-12-19, 0 new failure(s)
```

Each entry snapshots counts, per-test worst statuses, flaky tests,
open-defect/coverage headlines and the gate verdict with every rule
outcome. The report then shows trend deltas, regression classification
(new failures vs fixed vs still failing vs new tests failing),
verdict movement and changed gate rules. Appending an existing entry
id replaces it (CI re-runs update, not duplicate); `--history-label`
names an entry, `--history-limit N` windows trend reporting, and a
malformed history file is fatal rather than silently reset. Even
without a history file, two or more supplied runs get a
regression-vs-previous-run section.

Optionally `pip install .` provides the `test-evidence-analytics`
console command with the same flags. With no `--json-out`/`--html-out`,
the JSON summary is printed to stdout. `--verbose` adds structured JSON
logging on stderr.

Exit codes: `0` analysis completed · `1` verdict `NOT READY` and
`--fail-on-not-ready` given · `2` usage, IO, or fatal input error.

## Inputs

### JUnit XML (`--junit`, one or more, oldest first)

Each file is one run; **the order you supply files defines the trend,
and the last file is the latest run**. The run label is the file name
without extension (suite names repeat across runs, so they are kept as
metadata, along with the `testsuite` timestamp when present). Standard
`testsuites`/`testsuite`/`testcase` structure; a test's identity is
`classname::name`. `failure`/`error`/`skipped` child elements set the
status (precedence error > failure > skipped); anything else counts
as passed. **Nested `testsuite` elements are recursed into** (some
producers nest suites inside suites): every `testcase` element in the
file is counted exactly once, wherever it sits. Suite-level aggregate
attributes (`tests=`, `failures=` …) are never used for counting, so a
parent suite whose aggregates already include its nested children
cannot double-count them — and a failing test in a nested suite cannot
be silently dropped. **Namespaced documents parse identically**:
default (`xmlns="..."`) and prefixed (`<j:testsuite>`) namespaces are
stripped from element tags at every level (suites, testcases and
`failure`/`error`/`skipped` children, nested suites included).

Security: files over 10 MiB are rejected, and any document containing a
`DOCTYPE` or `ENTITY` declaration is rejected before parsing (XXE /
entity-expansion protection — legitimate JUnit output never needs one).

### Defects CSV (`--defects`, optional but recommended)

```csv
defect_id,title,severity,status,requirement_id
DEF-101,Instant payment gateway timeout not surfaced to channel,high,open,REQ-PAY-008
```

`severity` ∈ `critical|high|medium|low`; `status` ∈
`open|in_progress|reopened|resolved|closed` (the first three count as
open, the last two are the closed side). `requirement_id` is optional.

Common severity vocabularies from other trackers are mapped onto that
scale (case/separator-insensitive): `blocker` → critical, `major` →
high, `normal`/`moderate` → medium, `minor`/`trivial` → low,
`sev1`–`sev4` → critical/high/medium/low, and `P0`–`P3` →
critical/high/medium/low (a P0 written in the severity column plainly
means "most severe"; the mapping errs toward `NOT READY`, never toward
a false `READY`). The supplied label is preserved as `severity_raw` in
the JSON/HTML open-defect list, so the mapping is auditable.

A severity label that is **still unrecognised is never skipped and
never guessed**: the defect is kept with severity `unknown`, an input
problem names the supplied value, defect metrics report
`open_unknown_severity` / `open_unknown_severities` alongside the
critical/high counts, and while any such defect is open gate rule G2
warns explicitly and caps the verdict below `READY` — an open defect
of unknown severity might be a blocker under a label this tool does
not know, so it must not read as "0 critical defects".

Common status vocabularies are mapped the same way
(case/space/hyphen/underscore/apostrophe-insensitive, supplied label
preserved as `status_raw`): open side — `new`/`triaged` → `open`,
`in-progress`/`in_progress`/`in progress` → `in_progress`, `reopened`
→ `reopened`; closed side — `fixed` → `resolved` (fix applied,
awaiting verification), `verified`/`done` → `closed`, and the
closed-ish `wontfix`/`won't fix`/`duplicate`/`invalid` → `closed`.
A status label that is **still unrecognised is likewise never skipped
and never guessed**: the defect is kept with status `unknown` (counted
in `by_status` under `unknown`, neither counted open nor assumed
closed), an input problem names the defect and supplied value, defect
metrics report `unknown_status` / `unknown_statuses` /
`unknown_status_defect_ids` (plus `unknown_status_critical` and its
ids), and gate rule G2 — the same rule that gates unknown severity —
warns explicitly and caps the verdict below `READY`, because the
defect might still be open. A **critical** defect with unknown status
is counted as potentially open against G2's
`max_open_critical_defects` threshold (G2's observed value is
known-open plus potentially-open criticals), so at the default maximum
of 0 it yields `NOT READY`, never `READY`.

### Traceability CSV (`--traceability`, optional but recommended)

```csv
requirement_id,requirement_title,test_id
REQ-PAY-003,pacs.008 message validation,payments.iso20022.Pacs008ValidationTest::pacs008_message_validates_against_schema
```

One row per requirement → test mapping. `test_id` should be the full
`classname::name`; a bare test name is accepted when it matches exactly
one test in the latest run. `requirement_title` is optional.

### Gate config (`--config`, optional JSON)

Any subset of the keys in the gate table below; omitted keys use the
documented defaults. Unknown keys are rejected — a typo must never
silently fall back to a default in a release decision.
`examples/sample-data/gate-config.json` shows the full default set.

Bad rows in CSVs and odd elements in XML are **collected and reported**
(in `input_errors`, the HTML report, and gate rule G8), not silently
dropped and not fatal — with the exceptions above: a defect with an
unrecognised severity or status is kept as `unknown` and gated, not
skipped.
Missing headers, malformed XML, and unreadable files are fatal with a
clear message (exit 2).

## Metric definitions

Definitions live in `src/test_evidence_analytics/metrics.py` and are
mirrored here; if they ever disagree, the code and its tests win and
this file is the bug.

- **Pass rate** = `passed / (passed + failed + error)`. Skipped tests
  are excluded from the denominator — they produced no evidence either
  way — and reported separately, with their own gate rule. If nothing
  executed, the pass rate is `null`, never 0% or 100%.
- **Flaky test** = passed in at least one run and failed/errored in a
  *different* run. Always-failing is broken, not flaky; passing and
  failing within one run (duplicate test ids) alone does not qualify.
- **Failure clusters** (latest run) group failures/errors by type and
  normalised message (digits and long hex collapsed, so
  `timeout after 10023 ms` and `timeout after 9987 ms` cluster
  together), annotated with every run the signature appeared in.
- **Slowest tests** = top 10 by reported duration in the latest run.
- **Requirement coverage** = requirements with ≥1 mapped test passing in
  the latest run / all requirements in the traceability file. Also
  reported: **failing-only** (mapped tests present, none passing, ≥1
  failed/error), **skipped-only**, and **uncovered** (no mapped test
  present in the latest run — missing evidence).
- **New failure (regression)** = passed in the compared run/entry,
  failed/errored now. A failing test that wasn't there before is a
  *new test failing*, reported separately — not a regression claim.
  Also classified: fixed, still failing, newly skipped, removed.
- **Missing ≠ zero.** If no defects/traceability file is supplied, those
  sections are `null` in JSON and the gate says the evidence is missing.

## Release-readiness gate

| Rule | Check | Default thresholds |
|---|---|---|
| G1 | Latest pass rate | pass ≥ 95% · warn ≥ 90% · fail below (`min_pass_rate`, `conditional_pass_rate`) |
| G2 | Open critical defects | fail above 0 (`max_open_critical_defects`, counting critical defects with unrecognised status as potentially open); warn (verdict capped below `READY`) while any open defect has an unrecognised severity or any defect has an unrecognised status |
| G3 | Open high defects | pass at 0 · warn up to 2 · fail above (`max_open_high_defects`) |
| G4 | Requirement coverage | pass ≥ 90% · warn ≥ 75% · fail below (`min_requirement_coverage`, `conditional_requirement_coverage`) |
| G5 | Flaky tests | pass at 0 · warn up to 2 · fail above (`max_flaky_tests`) |
| G6 | Skipped ratio, latest run | pass ≤ 10% · warn ≤ 20% · fail above (`max_skipped_ratio`, `conditional_max_skipped_ratio`) |
| G7 | Pass-rate drop vs previous run | warn if drop > 5 points (`max_pass_rate_drop`); not evaluated with <2 runs |
| G8 | Input evidence quality | warn if any input problems were collected |

Plus `require_defect_evidence` / `require_traceability_evidence`
(default `true`): missing evidence caps the verdict at `CONDITIONAL`.
Verdict: any fail → `NOT READY`; else any warn → `CONDITIONAL`; else
`READY`. Every rule reports its observed value, threshold and reason —
see [ADR-0002](docs/adr/0002-explainable-release-gate.md) for why there
is no health score.

## Architecture

Layered CLI: ingestion (`ingest_junit`, `ingest_csv`, `config`) →
domain models → pure metric functions (`metrics`) → explainable gate
(`gate`) → JSON/HTML renderers. Full picture in
[docs/architecture.md](docs/architecture.md); requirements in
[docs/requirements.md](docs/requirements.md); decisions in
[docs/adr/](docs/adr/) (standard-library-only, explainable gate,
files-as-input-contract). The [learning notes](docs/learning/) are
documentation only — they add no code paths and no dependencies.

## Tests

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

94 tests covering metric definitions (including skipped handling and
flakiness edge cases), all three gate verdicts, traceability states,
nested and namespaced (default/prefixed) JUnit suites, defect-severity
and defect-status aliases, unknown-severity and unknown-status gating,
XXE rejection, malformed CSV/XML handling, HTML escaping of hostile
strings, config validation, determinism, history append/compare/regression classification, and CLI exit codes. CI runs
the suite plus the demo smoke test on Python 3.11 and 3.12.

## Honest scope and limitations

- This analyses **supplied evidence files**; it does not run tests or
  connect to CI/Jira/test-management tools
  ([ADR-0003](docs/adr/0003-files-as-input-contract.md)). History is a
  JSON file you append to explicitly — concurrent appends from
  parallel jobs can race (last writer wins), and history is only as
  honest as the evidence appended to it.
- Coverage here means *requirements with passing evidence*, not code
  coverage. The two are different claims and this tool only makes one.
- Flakiness needs ≥2 runs to mean anything; with one run it reports
  none, and rule G7 is not evaluated. The report says so rather than
  implying stability.
- Failure clustering is textual normalisation, not root-cause analysis.
- All sample data is synthetic. No real system, employer, or customer
  data appears anywhere in this repository.

## Roadmap (not promises)

- Optional code-coverage evidence (e.g. Cobertura XML) as a separate,
  clearly-labelled signal — never blended into requirement coverage.
- Defect ageing (opened/closed dates) if the CSV contract grows them.

## Licence

MIT — see [LICENSE](LICENSE). Sample data is synthetic and included for
demonstration.

The QAlytics name, logo and artwork in `assets/` are © 2026 Manvi Singh, all rights reserved; the MIT licence covers the code, not the marks.
