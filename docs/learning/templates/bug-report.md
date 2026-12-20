# Bug report template

Copy, fill every field, delete the guidance in brackets. Goal: a
developer reproduces it without messaging you.
(Background: [chapter 04](../04-jira-for-testers.md).)

---

**Title:** [Symptom + context, searchable.
e.g. "Instant payment gateway timeout not surfaced to channel; payment stuck in `pending`"]
**Severity:** [critical/high/medium/low — technical impact, with one-line justification]
**Priority:** [proposed urgency, with reason — frequency, workaround, deadline]
**Requirement violated:** [REQ-… / story link]
**Found by:** [test case ID / exploratory charter / production]

## Environment

- Build/version: [exact build]
- Environment: [test environment / staging / production]
- Configuration/flags: [anything non-default]
- Date/time + time zone: [with correlation ID if available]

## Preconditions and test data

- [Account/state setup, concrete synthetic data — attach message
  files and payloads, never real customer data]

## Steps to reproduce

1. [Minimal, deterministic steps]
2. […]
3. [If intermittent: rate, e.g. "3 of 10 attempts", and what varied]

## Expected result

[Quote the requirement. "Per REQ-…, the payment should …"]

## Actual result

[Plain statement of observed behaviour, including final state —
status, balances, messages emitted or missing.]

## Evidence

- [Logs with correlation IDs, timestamps]
- [Audit trail entries]
- [Screenshots/video for UI; attached request/response files]

## Impact

[Who is affected, how badly, any workaround. Money stuck / message
lost / cosmetic — say which.]

## Links

- Requirement: [link] · Test case: [link] · Related defects: [links]
