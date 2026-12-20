# 05 — Root cause analysis

Fixing a defect answers "how do we make this symptom stop?" Root
cause analysis (RCA) answers the better question: "why did the system
allow this, and why didn't we catch it — and what changes so the
*class* of defect stops?" RCA is where testing stops being bug
hunting and becomes quality engineering.

## Ground rules

- **Blameless.** RCA examines process, design and evidence, not
  people. "The developer forgot" is never a root cause; "nothing in
  the design, review or test suite made the timeout path visible" is.
  The moment RCA feels like blame, people stop bringing you defects.
- **Evidence-based.** Logs, timestamps, correlation IDs, the actual
  message, the actual test result. An RCA built on recollection is a
  story, not an analysis.
- **Two causes, always.** Every escaped defect has an *introduction*
  cause (how it got in) and an *escape* cause (how it got past
  reviews and tests). Fixing only the first guarantees a sequel.

## 5 Whys: follow the chain

Ask "why" repeatedly until the answer stops being about this incident
and starts being about the system. Five is a guideline, not a law —
stop when you reach something you can act on, and branch when a "why"
has two honest answers.

Worked example, using this repo's sample defect **DEF-101 — "Instant
payment gateway timeout not surfaced to channel"** (high severity,
open, linked to REQ-PAY-008; its test,
`instant_payment_timeout_handling`, is the failing-only evidence in
the demo report). The details below are a synthetic reconstruction
for teaching:

1. **Why did the payment stay in `pending`?** The gateway timed out
   and no final status was ever set.
2. **Why was no final status set?** The timeout handler logged the
   event but didn't transition the payment state or notify the
   channel.
3. **Why didn't the handler do that?** The requirement specified the
   happy path and explicit rejections, but never specified timeout
   behaviour — so it was implemented as "log and wait".
4. **Why did nobody catch the unspecified behaviour?** Test design
   covered success and rejection partitions; there was no
   state-transition test for the timeout event, because the state
   diagram itself had no timeout transition.
5. **Why was the state diagram incomplete?** Requirements review
   checked fields and validations, but had no checklist item for
   "every state has an exit for timeout, duplicate and late events".

Now the actions write themselves, and none of them is "be more
careful": specify timeout behaviour in the requirement (final status,
customer message, retry/idempotency rules); add the timeout
transition to the state model and a test for it; add the
timeout/duplicate/late-event item to the requirements-review
checklist so the *next* feature inherits the lesson.

## Fishbone (Ishikawa): when causes are plural

Some defects have several contributing causes across categories.
A fishbone diagram groups candidate causes so the team can see the
whole animal:

- **Requirements** — unspecified timeout behaviour (above).
- **Design** — no state transition for timeout; channel notification
  coupled to gateway response.
- **Code** — handler logs but doesn't transition state.
- **Test** — no timeout partition; gateway stub never simulated a
  hang, only fast failures.
- **Environment/data** — test gateway timeouts set far above
  production values, so the path was unreachable in testing.
- **Process** — review checklist missing failure-mode items; defect
  ageing not reviewed, so the open high-severity item sat quietly.

Use 5 Whys for a chain, fishbone for a crowd. Either way, end with
actions that have owners and dates, or you've produced literature.

## Defect clustering: RCA at portfolio level

One defect is an incident; a cluster is a message. Group defects by
module, requirement area, root-cause category, or the phase that
*should* have caught them, and patterns emerge: most escapes come
from one integration, or from requirements ambiguity, or from a test
environment that can't simulate failure. This repo's tool does a
small version of this — failure clusters group the latest run's
failures by normalised signature and show which runs each signature
appeared in. A signature that appears in every run is not flakiness;
it's a resident.

Clustering also aims your testing: defect density is rarely uniform
(principle 4 in [chapter 01](01-testing-fundamentals.md)), so the
cluster map is next release's test-design input.

## What a good RCA output looks like

Short, structured, and actionable. A template is in
[templates/root-cause-analysis.md](templates/root-cause-analysis.md);
the shape:

1. **Summary** — defect, impact, how it was detected.
2. **Timeline** — introduction, escape, detection, with evidence.
3. **Root cause(s)** — introduction cause and escape cause, stated
   about the system, not a person.
4. **Contributing factors** — the fishbone leftovers that made it
   likelier or harder to see.
5. **Corrective actions** — fix this defect; add the missing test.
6. **Preventive actions** — change the checklist, the stub, the
   review, the gate — the things that protect future changes.
7. **Verification** — how we'll know the actions worked (the new
   test passes; the cluster shrinks; the gate rule catches it).

If the preventive actions are all "remind the team", the RCA isn't
finished. Systems remember what people forget: checklists, stubs,
state diagrams, gate rules and tests are memory that doesn't go on
leave.

Next: [reading test evidence](06-reading-test-evidence.md) — putting
it all together on this repository's own demo report.
