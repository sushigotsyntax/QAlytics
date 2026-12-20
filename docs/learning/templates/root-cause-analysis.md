# Root cause analysis template

Copy, fill every field, delete the guidance in brackets. Blameless,
evidence-based, two causes: how it got in, and how it got past us.
(Background: [chapter 05](../05-root-cause-analysis.md).)

---

**Defect:** [ID + title, link]
**Requirement:** [REQ-…]
**Impact:** [who/what was affected, for how long]
**Detected by:** [test case / monitoring / customer / audit — and when]

## Summary

[Three sentences: what happened, impact, current status.]

## Timeline

| When | Event | Evidence |
|---|---|---|
| [date/build] | Defect introduced | [commit/change link] |
| | Escaped review/testing | [what was checked, what wasn't] |
| | Detected | [log, report, ticket] |
| | Fixed / verified | [build, confirmation test] |

## Root cause — introduction

[Why the system allowed the defect to be created. About the system,
not a person. Follow the 5 Whys chain and record it.]

1. Why …? —
2. Why …? —
3. Why …? —
4. Why …? —
5. Why …? —

## Root cause — escape

[Why reviews/tests didn't catch it: missing partition, stub that
couldn't simulate the failure, checklist gap, evidence nobody read.]

## Contributing factors

- Requirements: […]
- Design: […]
- Code: […]
- Test: […]
- Environment/data: […]
- Process: […]

## Corrective actions (fix this defect)

| Action | Owner | Due | Status |
|---|---|---|---|
| [Fix + confirmation test case ID] | | | |

## Preventive actions (stop the class)

| Action | Owner | Due | Status |
|---|---|---|---|
| [Checklist / stub / state diagram / gate rule / new test design] | | | |

## Verification

[How we'll know it worked: new test passes, cluster shrinks, gate
catches a recurrence. Date to re-check.]
