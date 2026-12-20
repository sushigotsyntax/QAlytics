# 02 — Test design techniques

Exhaustive testing is impossible, so test design is the art of
choosing a small set of cases that stands a good chance of finding
the defects that matter. These are the techniques I reach for most,
each with a payments example. They're black-box techniques — based on
specified behaviour, not on reading the code — which makes them the
analyst's toolkit.

## Equivalence partitioning: one test per "kind" of input

Divide inputs into groups (partitions) that the system should treat
the same way, then test one representative from each. If the rule is
"instant payments up to €15,000" (a synthetic limit for this example),
the partitions are:

- amount ≤ 0 (invalid)
- 0 < amount ≤ 15,000 (valid)
- amount > 15,000 (invalid for instant; maybe routed to regular SEPA)

Three tests now cover a space of millions of amounts — *if* the
partitioning is right. The skill is in spotting hidden partitions:
currency (EUR vs non-EUR), debtor account type, first payment to a
new beneficiary vs known one. Every condition in the requirement is a
potential partition boundary.

## Boundary value analysis: defects live at the edges

Programmers write `<` where they meant `≤`. So for every boundary,
test on it and either side of it. For the €15,000 instant limit:

`14,999.99` · `15,000.00` · `15,000.01`

And for the lower edge: `0.00` · `0.01` · `-0.01`. The same habit
applies to lengths (creditor name at 69/70/71 characters when a field
truncates at 70 — the sample data in this repo has a resolved defect
about exactly that), times (one second before cut-off, at cut-off,
one second after), and counts (the 1st, 2nd and *n*th retry).

Boundary analysis is equivalence partitioning with suspicion. It's
also where my "edge cases welcome" instinct comes from: the middle of
a partition is where systems behave; the edges are where they
confess.

## Decision tables: when conditions combine

When behaviour depends on a *combination* of conditions, enumerate
the combinations. Example: should an SCA challenge be required?

| Amount above threshold | Trusted beneficiary | Exemption applies | Challenge? |
|---|---|---|---|
| Yes | — | No | Yes |
| Yes | — | Yes | No (exemption wins — verify!) |
| No | Yes | — | No |
| No | No | No | Depends on risk rules — **requirement gap?** |

Building the table forces the questions a paragraph of requirements
hides: which condition wins when they conflict, and which combination
nobody specified. Each column becomes at least one test case. If the
table has 32 columns, collapse the ones where a condition can't
influence the outcome (the "—" cells), and prioritise by risk.

## State transition testing: behaviour with a memory

Payments have lifecycles: `received → validated → screened → executed
→ settled`, with branches to `rejected`, `on hold`, `returned`.
State transition testing models the states and the events that move
between them, then tests:

- every valid transition (hold released after screening clears),
- invalid transitions (a settled payment must not become "rejected";
  a rejected payment must not execute when the screening result
  arrives late),
- the sneaky ones: duplicate events (the same status update twice),
  out-of-order events (settlement confirmation before execution
  acknowledgement), and timeouts (no screening response — hold,
  reject, or proceed? The requirement must say).

Draw the state diagram even if nobody gave you one. If you can't draw
it, you've found a requirements defect, which is a fine day's work.

## Pairwise testing: combinations without explosion

When several parameters interact — currency × channel × payment type
× beneficiary type — testing every combination explodes
combinatorially. Pairwise (all-pairs) testing observes that most
interaction defects involve two parameters, so it covers every *pair*
of values at least once, in far fewer cases. You don't need the maths
to start: list parameters and values, generate or hand-build a set
where each pair appears, and sanity-check the result. Reach for it in
configuration-heavy areas (message variants, channel × product
matrices); don't use it to shrink a set that was already small.

## Error guessing and exploratory charters

Experience is a technique too. Error guessing is structured suspicion:
empty fields, nulls, duplicate submissions, idempotency keys reused
with different amounts, lowercase IBAN country codes (another defect
from this repo's sample data), amounts with three decimal places,
names with characters the message charset can't carry.

Exploratory testing gives that suspicion a charter and a timebox
instead of a script:

> **Charter:** Explore duplicate-submission behaviour around the
> idempotency key, with network retries and double-clicks, to discover
> whether a payment can ever execute twice. **Timebox:** 45 minutes.
> **Notes:** record every attempt, timestamp, and the correlation ID
> from the audit log.

The charter states a mission, not steps; the tester designs and
executes simultaneously and reports what was covered and found.
Exploratory sessions are where I find the defects nobody wrote a
requirement about. They complement scripted cases; they don't replace
the traceability that scripted cases provide.

## Choosing techniques

| Situation | Reach for |
|---|---|
| Input ranges, limits, lengths | Equivalence partitioning + boundaries |
| Rules with interacting conditions | Decision table |
| Lifecycles, statuses, workflows | State transitions |
| Many parameters, combinatorial blow-up | Pairwise |
| New/changed area, vague requirements | Exploratory charter |
| "What would a tired developer get wrong?" | Error guessing |

Techniques combine: a decision table whose amount column uses boundary
values, executed inside a state-transition scenario, is a normal
Tuesday.

## Exercises

**1.** A daily payment limit is €50,000. List boundary values for a
single payment amount, assuming amounts have two decimal places.

<details>
<summary>Answer</summary>

Around the upper boundary: `49,999.99`, `50,000.00`, `50,000.01`.
Around zero: `-0.01`, `0.00`, `0.01`. Bonus suspicion: a payment that
is individually under the limit but pushes the *daily total* over it —
that's a different partition (accumulated state), and it needs its
own test with preconditions that set up earlier payments.

</details>

**2.** An IBAN field must accept valid IBANs and reject invalid ones.
Name four partitions beyond "valid/invalid".

<details>
<summary>Answer</summary>

Examples: wrong length for the country; correct length but failed
mod-97 checksum; lowercase country code; spaces in the grouped
format (`DE89 3704 …`) vs electronic format; unsupported country;
empty/null; non-alphanumeric characters. Each partition deserves a
representative test, and the expected result should name the
rejection reason, not just "error".

</details>

**3.** Cut-off is 16:00 for same-day execution. Which timestamps do
you test, and what else do you ask?

<details>
<summary>Answer</summary>

`15:59:59`, `16:00:00`, `16:00:01` — and then the questions: whose
clock (channel, gateway, core banking)? Which timezone, and what
happens on daylight-saving change days? Is the timestamp submission
time or validation-completion time? What does the customer see for a
16:00:01 submission — rejection, or next-day execution with a clear
message? The boundary values find the defect; the questions find the
requirement gap.

</details>

Next: [writing test cases](03-writing-test-cases.md) — turning a
designed test into a case another human can execute and trust.
