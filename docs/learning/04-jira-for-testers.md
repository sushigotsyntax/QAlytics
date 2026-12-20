# 04 — Jira for testers

Jira is where requirements, test work and defects become visible to
the whole team — or where they go to be ignored in a well-organised
way. The difference is almost entirely in how issues are written and
linked. (Everything here is generic Jira practice; your project's
workflow, fields and conventions win over any blog post, including
this one.)

## Issue types and workflow, briefly

Typical types you'll touch:

- **Epic / Story / Task** — the work and the requirement. A story
  should carry acceptance criteria; those criteria are your test
  design input.
- **Bug** — a defect: observed behaviour that violates a requirement
  or reasonable expectation.
- **Test-related issues** — some projects track test design/execution
  as tasks or use a test-management app (Xray, Zephyr and friends)
  that adds Test, Test Execution and similar types. The principles
  below apply either way.

A common bug workflow: `Open → In Progress → Resolved → Verified →
Closed`, with `Reopened` when verification fails. Two tester habits
make workflows work: only move an issue when the state is *true*
("Resolved" means a fix exists in a named build, not "someone looked
at it"), and always comment *why* on transitions — especially
reopenings, with the build and evidence.

## Writing a bug report that gets fixed

A developer reading your bug should be able to reproduce it without
messaging you. The anatomy:

- **Title:** symptom + context, searchable. "Instant payment gateway timeout
  not surfaced to channel; payment stuck in `pending`" beats
  "Payment issue". (That title is `DEF-101` in this repo's sample
  data, and it works because it names the failure and the visible
  state.)
- **Environment/build:** where, which version, which configuration.
  "Works on my machine" dies here.
- **Preconditions and test data:** account state, amounts, the exact
  synthetic IBAN/message used. Attach the message file, not a
  screenshot of it.
- **Steps to reproduce:** numbered, minimal, deterministic. If it's
  intermittent, say so honestly and give the rate ("3 of 10 attempts")
  and what varied.
- **Expected vs actual:** quote the requirement for expected; state
  actual plainly. "Expected: rejection with reason code X per
  REQ-PAY-008. Actual: no response; status remains `pending` after
  the timeout budget."
- **Evidence:** logs with correlation IDs, timestamps, the audit
  trail entry, screenshots/video for UI. Evidence turns "I saw a bug"
  into "here is the bug, pinned".
- **Impact:** who is affected and how badly — money stuck, message
  lost, cosmetic wording. This drives priority.
- **Links:** requirement, test case that found it, related defects.

A blank version: [templates/bug-report.md](templates/bug-report.md).

### Severity vs priority — different axes, don't merge them

- **Severity** = technical impact of the defect itself. A duplicate
  debit is critical severity even if it happens once a year.
- **Priority** = how urgently the business wants it fixed, given
  severity, frequency, workarounds, deadlines and risk appetite.

A low-severity wording defect on a regulatory message can be high
priority before an audit. A critical-severity defect behind a
disabled feature flag can wait a sprint. When you raise a bug, argue
severity from evidence and let priority be a negotiation — but state
both, separately, with reasons.

## Linking: the quiet superpower

Links are traceability inside Jira:

- Bug → **relates to / violates** the requirement story.
- Bug → **found by** the test case (or execution) that exposed it.
- Fix → **verified by** re-running that same test case
  (confirmation testing), then regression around it.
- Duplicate bugs → link and close as duplicate, keeping the best
  report as the survivor.

With links, questions like "which requirements have open defects?"
and "what do we re-test for this fix?" become queries. Without them,
they're meetings. This repo's tool consumes the same idea as CSVs:
defects carry a `requirement_id`, traceability maps requirements to
tests — Jira links are where that data is born.

## Basic JQL every tester should know

JQL (Jira Query Language) powers search, filters and dashboards.
Generic examples — adapt project keys and field names to yours:

```text
project = PAY AND type = Bug AND statusCategory != Done
```
Open bugs in the project. (`statusCategory` groups statuses into
To Do / In Progress / Done, so it survives workflow renames.)

```text
project = PAY AND type = Bug AND priority in (Highest, High)
  AND statusCategory != Done ORDER BY created ASC
```
The scary list, oldest first — ageing high-priority bugs are a
release-risk conversation.

```text
project = PAY AND type = Bug AND reporter = currentUser()
  AND status = Resolved
```
Fixes waiting for *your* verification.

```text
project = PAY AND type = Bug AND created >= -14d
  AND labels = regression
```
Regression defects found in the last two weeks — a quality trend,
not just a count.

```text
issue in linkedIssues(PAY-123) AND type = Bug
```
Bugs linked to a given story — the requirement's defect picture.

Save useful queries as filters, share them with the team, and put
the release-relevant ones on a dashboard. A dashboard is only as
honest as its queries: "open bugs" that quietly excludes a status is
the Jira version of missing-evidence-as-zero.

## What gets fixed fast vs bounced

**Fixed fast:** reproducible in minutes, minimal steps, exact data,
expected behaviour quoted from a requirement, evidence attached,
impact stated, one defect per issue.

**Bounced:** "sometimes fails", no build, no data, three defects in
one ticket, expected behaviour that's actually a new feature request,
screenshots of logs instead of logs, severity inflation (everything
is critical, so nothing is).

Two more habits. First, **re-test before you reopen**: confirm the
fix build, re-run the original case exactly, and comment with the
result either way. Second, **close the loop in the ticket**: when a
bug is verified, the comment "verified on build X, case TC-… passed,
regression suite Y green" is future evidence. The ticket becomes part
of the audit trail, not just a to-do item.

Next: [root cause analysis](05-root-cause-analysis.md) — what to do
when the same kind of defect keeps coming back.
