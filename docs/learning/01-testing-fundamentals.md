# 01 — Testing fundamentals

The vocabulary chapter. These words get used interchangeably in
meetings, which is exactly how a team ends up believing testing
happened when only checking happened. Definitions here are aligned
with ISTQB foundation concepts, in my own words, with payments
examples throughout.

## QA, QC and testing are three different things

- **Quality assurance (QA)** is about the *process*: are we building
  the thing in a way that makes defects unlikely? Standards, reviews,
  entry criteria, retrospectives. QA asks "how do we stop this class
  of bug from existing?"
- **Quality control (QC)** is about the *product*: does this specific
  build meet its requirements? Inspections, measurements, and testing
  itself live here. QC asks "is this artefact good enough?"
- **Testing** is one QC activity: executing (or statically examining)
  a system to find defects and to give stakeholders evidence about
  quality. Testing does not *create* quality; it reveals information
  so people can decide.

A useful mental model: QA designs the kitchen so food poisoning is
hard; QC tastes the soup; testing is the tasting. A team with only
testing has tasters but no kitchen discipline. A team with only QA
has beautiful process documents and untested soup.

## Where testing sits in the lifecycle

Two lifecycles run in parallel:

- The **SDLC** (software development lifecycle) — requirements,
  design, build, test, release, operate, in whatever shape your team
  uses (waterfall, V-model, agile iterations).
- The **STLC** (software testing lifecycle) — the tester's own loop
  inside it: analyse requirements → plan → design test cases → set up
  environment and data → execute → report and close.

The point that matters: test *analysis* starts when requirements
exist, not when code exists. In payments work, the most expensive
defects I've seen were requirement defects — an unspecified cut-off
behaviour, a missing reason code — discovered during execution, when
fixing them meant rework. Reading the requirement critically on day
one is testing. It just doesn't need a running system.

In agile teams the STLC compresses into each iteration, but it doesn't
disappear. "We test continuously" still means somebody analyses,
designs, executes and reports — just in smaller loops.

## Test levels: testing at different altitudes

| Level | What it examines | Payments example |
|---|---|---|
| Component (unit) | One module in isolation | IBAN mod-97 checksum function |
| Integration | Interfaces between components | Payment service calling the sanctions-screening service |
| System | The whole product against requirements | End-to-end SEPA credit transfer, debit to credit |
| Acceptance | Fitness for the business/user | Operations confirms the cut-off rejection message is understandable |

Each level catches defects the others can't. A perfect checksum
function (component) can still be wired to the wrong field
(integration), in a flow that debits before screening (system), with
a rejection message no customer understands (acceptance).

## Test types: testing different qualities

Levels say *where*; types say *what quality* you're probing:

- **Functional** — does it do the right thing? (Transfer executes,
  limit enforced, duplicate submission returns the original result.)
- **Non-functional** — does it do it well enough? Performance (instant
  payment within its time budget), security (SCA challenge can't be
  bypassed), usability, reliability, compatibility.
- **Structural / white-box** — based on the code's internal structure
  (branch coverage of the fee calculation).
- **Change-related** — confirmation testing (re-check a fixed defect)
  and regression testing (make sure the fix didn't break its
  neighbours).

Regression deserves emphasis in banking: the system is mostly *old
behaviour that must not change*. A large share of my testing life is
proving that yesterday's correct behaviour survived today's change.

## Seven principles worth internalising

1. **Testing shows defects exist; it never proves they don't.**
   A passing suite means "no defect found by these tests", not
   "correct". Report it that way.
2. **Exhaustive testing is impossible.** Every amount, every IBAN,
   every timestamp can't be tried. That's why test design techniques
   (chapter 02) and risk analysis exist — to choose *well*.
3. **Earlier is cheaper.** A requirement ambiguity caught in review
   costs a comment. Caught in production, it costs an incident.
4. **Defects cluster.** A few modules produce most defects — usually
   the ones with complex rules or recent churn. Aim testing there.
   (Chapter 05 uses clustering for root cause analysis.)
5. **Tests wear out.** Run the same suite forever and it stops finding
   new defects — the system adapts around it, in effect. Refresh
   cases, add exploratory sessions, retire dead tests.
6. **Testing is context-dependent.** Testing a payment gateway is not
   testing a marketing page. Risk, regulation and failure cost set
   the rigour.
7. **"No defects found" isn't the goal.** A flawless system that
   solves the wrong problem — the wrong cut-off rule, perfectly
   implemented — is still a failure. Validation (right product) sits
   above verification (product built right).

## Risk-based testing: choosing where to look

Since exhaustive testing is impossible, effort follows risk:
**risk = likelihood of failure × impact if it does**. A duplicate
payment (money moves twice) outranks a misaligned statement export,
even if the export is more likely to be wrong. In practice:

- List the product risks (double debit, lost payment, screening
  bypass, wrong FX rounding, notification never sent).
- Rank them with the business — impact is their call, likelihood is
  partly yours.
- Allocate design and execution effort to the top of the list, and
  *say out loud* what you're deprioritising. Untested-by-decision is
  fine. Untested-by-accident is not.

## Entry and exit criteria

Testing needs a start line and a finish line, agreed before emotions
are involved:

- **Entry criteria** — what must be true before execution starts:
  requirements baselined, build deployed to a known environment, test
  data available, smoke tests passing.
- **Exit criteria** — what must be true before we call it done:
  planned tests executed, no open critical defects, requirement
  coverage at the agreed level, known risks documented and accepted
  by a named human.

This repository's release-readiness gate makes the exit criteria
executable: pass rate, open critical/high defects, requirement coverage, flaky
tests, skipped ratio — each rule reporting its reasoning instead of
hiding inside a score. Chapter 06 walks through reading one.

## Static vs dynamic testing

Not all testing executes code. **Static testing** examines artefacts
without running them: requirement reviews, design walkthroughs,
static analysis of code, checking a pacs.008 sample message against
the schema by eye. It's the cheapest defect removal there is, and in
a regulated domain it's often where auditors look first. Dynamic
testing (executing) then confirms behaviour; static testing prevents
whole categories of surprise.

Next: [test design techniques](02-test-design-techniques.md) — how to
choose a small set of tests that covers a big space of behaviour.
