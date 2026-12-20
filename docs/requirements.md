# Requirements

Written before the implementation, in the style this project is about:
every requirement has an ID, and the traceability demo in
`examples/sample-data/` shows the same discipline applied to a payments
system. Requirement IDs here are `TEA-FR-*` (functional) and `TEA-NFR-*`
(non-functional) so they cannot be confused with the sample `REQ-PAY-*`
requirements in the demo data.

## Functional

| ID | Requirement |
|---|---|
| TEA-FR-01 | Ingest one or more JUnit XML files; each file is one run, supplied oldest first, and the last file is the latest run. |
| TEA-FR-02 | Derive each run's label from its file name (suite names repeat across runs) and its timestamp/suite names from `testsuite` attributes when present. |
| TEA-FR-03 | Ingest a defects CSV (`defect_id,title,severity,status[,requirement_id]`) with severity/status validation. |
| TEA-FR-04 | Ingest a requirements-traceability CSV (`requirement_id,test_id[,requirement_title]`) mapping requirements to tests. |
| TEA-FR-05 | Collect row/element-level input problems instead of crashing where safe, and surface every one in the output. Missing headers, malformed XML and unreadable files are fatal with a clear message. |
| TEA-FR-06 | Report totals (passed/failed/error/skipped), pass rate with an explicit denominator, per-run trend, flaky tests across runs, slowest tests in the latest run, and failure clusters. |
| TEA-FR-07 | Report defect counts by severity/status and the open critical/high counts. |
| TEA-FR-08 | Report requirement coverage plus uncovered, failing-only and skipped-only requirements. |
| TEA-FR-09 | Evaluate a configurable release-readiness gate producing READY / CONDITIONAL / NOT READY, with an explicit reason for every rule evaluated. |
| TEA-FR-10 | Emit a machine-readable JSON summary with stable keys and a standalone HTML report with no external assets. |
| TEA-FR-11 | Support CI use: exit non-zero on NOT READY when requested, with distinct exit codes for gate failure vs usage/IO/input errors. |
| TEA-FR-12 | Ship synthetic sample evidence (banking/payments) demonstrating a non-trivial verdict, with the expected outcome documented and verified. |
| TEA-FR-13 | Ship a learning section (`docs/learning/`) for new testers/QAs — how the author works, testing fundamentals, test design techniques, writing test cases, Jira for testers, root cause analysis, and reading test evidence — in original wording (ISTQB-aligned concepts, no copied syllabus text), with exercises and copy-paste templates, using the synthetic sample evidence as the running example and linked from the README. |

## Non-functional

| ID | Requirement |
|---|---|
| TEA-NFR-01 | Python 3.11+ standard library only; zero runtime dependencies (ADR-0001). |
| TEA-NFR-02 | Reject XML containing DOCTYPE/ENTITY declarations (XXE / entity-expansion protection) and enforce input size limits. |
| TEA-NFR-03 | Escape all interpolated data in the HTML report; evidence strings must never become markup. |
| TEA-NFR-04 | Deterministic output for identical inputs (no wall-clock timestamps in reports; stable key ordering). |
| TEA-NFR-05 | Structured JSON logging to stderr behind `--verbose`; quiet by default. |
| TEA-NFR-06 | Accessible, print-friendly HTML: semantic structure, table captions and header scopes, no JavaScript. |
| TEA-NFR-07 | Honest scope: no invented metrics, no claims beyond the supplied evidence; missing evidence is reported as missing, never as zero. |
| TEA-NFR-08 | Meaningful automated tests covering metric definitions, gate verdicts, ingestion failures, HTML escaping and CLI exit codes; CI on Python 3.11 and 3.12. |

## Explicitly out of scope for v1

- Live integrations (CI servers, Jira, test-management tools) — files are
  the input contract (ADR-0003). The learning notes *about* using Jira
  (TEA-FR-13) are documentation, not an integration.
- Historical storage/database or a web dashboard. This is a CLI/library
  tool that produces a point-in-time verdict from supplied evidence.
- Code-coverage ingestion, performance-test analysis, and defect-ageing
  analytics (candidates for the roadmap in the README, not v1 promises).
