# Test case template

Copy, fill every field, delete the guidance in brackets. One case,
one verdict. (Background: [chapter 03](../03-writing-test-cases.md).)

---

**ID:** TC-XXX-000
**Title:** [Condition + expected behaviour, one line.
e.g. "pacs.008 with missing creditor IBAN is rejected with reason code"]
**Requirement:** [REQ-… this case provides evidence for]
**Priority / risk:** [High/Medium/Low — what breaks if this behaviour is wrong]
**Type / level:** [functional / non-functional · component / integration / system / acceptance]
**Technique:** [partition / boundary / decision table / state transition / exploratory…]

## Preconditions

- [State that must exist first: balances, flags, clock, fixtures by name]
- [What must *not* exist: e.g. no payment with this idempotency key]

## Test data

| Field | Value | Why this value |
|---|---|---|
| [e.g. Creditor IBAN] | [concrete synthetic value] | [boundary / partition it represents] |
| [Amount / currency] | | |
| [IDs: end-to-end, idempotency key] | | |

## Steps

1. [One action]
2. [One action]
3. [Check downstream state: queues, balances, audit log]

## Expected results

1. [Observable result for step 1: status, reason code, message]
2. [Negative space: what must *not* have happened — no debit, no
   duplicate, no message emitted]
3. [Audit/evidence: log entry, correlation ID, notification]

## Postconditions / cleanup

- [State left behind; cleanup steps if the environment is shared]

## Traceability

- Requirement: [link/ID] · Related cases: [IDs] · Defects found by
  this case: [IDs, added over time]
