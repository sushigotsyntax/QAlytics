# Learning notes — testing, quality, and how I work

This repository has two halves. The first is a tool: it turns test
evidence (JUnit runs, a defects list, a requirements traceability
matrix) into an explainable release-readiness verdict. This folder is
the second half: the notes behind the tool — what testing and quality
analysis actually are, how to write test cases and bug reports that
other people can act on, how to find root causes, and how I think
about all of it.

## Who this is for

- **New testers and QAs** who can run a test but want the *why*
  underneath: fundamentals, test design, and the paperwork that makes
  testing useful to a team.
- **Developers and analysts** who write or review test evidence and
  want to read a verdict instead of a health score.
- **Future me**, when I need to explain a decision instead of just
  remembering that I made one.

You don't need a banking background. The examples are from payments
(SEPA transfers, ISO 20022 messages, IBANs, SCA) because that's the
world I test in, and because money movement makes vague testing
expensive very quickly. Every example is synthetic.

## Reading order

| # | Chapter | What you'll get |
|---|---|---|
| 00 | [How I work](00-how-i-work.md) | My approach, in first person — read this first, it colours everything else |
| 01 | [Testing fundamentals](01-testing-fundamentals.md) | QA vs QC vs testing, lifecycles, levels, types, principles, risk |
| 02 | [Test design techniques](02-test-design-techniques.md) | Equivalence partitioning, boundaries, decision tables, state transitions, pairwise, exploratory charters |
| 03 | [Writing test cases](03-writing-test-cases.md) | Anatomy of a good case, good vs bad side by side, one fully worked example |
| 04 | [Jira for testers](04-jira-for-testers.md) | Bug reports that get fixed, severity vs priority, linking, basic JQL |
| 05 | [Root cause analysis](05-root-cause-analysis.md) | 5 Whys, fishbone, defect clustering, RCA without blame |
| 06 | [Reading test evidence](06-reading-test-evidence.md) | Pass-rate traps, flaky tests, traceability, gate verdicts — using this repo's tool |

Copy-paste starting points live in [templates/](templates/):
[test case](templates/test-case.md) ·
[bug report](templates/bug-report.md) ·
[root cause analysis](templates/root-cause-analysis.md).

Chapters 02, 03 and 06 end with small exercises (answers hidden in
collapsed blocks). Do them — testing is a practical skill, and reading
about boundary values is not the same as picking them.

## How this connects to the tool

The notes and the tool teach the same lesson from two sides:

- The tool's sample data (`examples/sample-data/`) is a small
  synthetic payments regression: three runs, a **CONDITIONAL** verdict,
  a 91.3% latest pass rate, 2 flaky tests, one requirement with only
  failing evidence (`REQ-PAY-008`, instant payment timeout handling)
  and one with no evidence at all in the latest run (`REQ-PAY-012`,
  camt.054 debit notification).
- [Chapter 03](03-writing-test-cases.md) writes a real test case
  against one of those sample requirements.
- [Chapter 05](05-root-cause-analysis.md) runs a root cause analysis
  on the sample data's open high-severity defect, `DEF-101`.
- [Chapter 06](06-reading-test-evidence.md) is an exercise in reading
  the demo report itself — run the demo from the
  [main README](../../README.md#quickstart) first, then argue with it.

One rule runs through both halves: **missing evidence is not zero.**
A requirement nobody tested is not a requirement that passed, and a
defect list nobody supplied is not an empty defect list. If you take
one idea from these notes, take that one.

## A note on sources

Concepts here are aligned with the ISTQB foundation syllabus (I'm
ISTQB CTFL certified), but everything is written in my own words with
my own examples — no copied syllabus or textbook text. Where a
definition matters, I say what I mean by it in this repo, because
teams argue about words like "coverage" and "severity" precisely when
nobody wrote the definition down.
