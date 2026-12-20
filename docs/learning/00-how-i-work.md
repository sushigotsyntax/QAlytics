# 00 — How I work

Hi, I'm Manvi — Sushi, if we've met. I'm an analyst test engineer in
banking and payments, ISTQB CTFL certified, and I spend my days in the
gap between what a requirement *says* and what a system *does*. This
chapter is how my brain approaches that gap. Everything else in these
notes — and the tool in this repository — is downstream of it.

## Requirements first, always

Before I test anything, I want to know what "correct" is supposed to
look like, in writing, with an ID on it. Not because I love paperwork
(okay, a little), but because a test without a requirement is just an
opinion with steps. When a requirement is vague — "the payment should
be processed quickly", "invalid IBANs are rejected" — that vagueness
*is* the first defect, and it's cheaper to raise it against the
document than against the release.

So my first pass over any feature is questions, not test cases: What
exactly happens at the cut-off time? Rejected with what reason code,
shown where, logged how? What does the customer see, what does
operations see, what does the audit trail say? Half of testing is
making the requirement finish its sentences.

## Edge cases welcome

My GitHub bio says "edge cases welcome" and I mean it as a working
method. The happy path is the one path everyone already believes in.
The interesting behaviour lives at the boundaries: the amount exactly
at the limit, the payment submitted one second after cut-off, the
creditor name that is one character too long for the message field,
the retry that arrives while the original is still in flight. If a
system is going to embarrass us in production, it will do it at an
edge — so that's where I go looking first.

This isn't pessimism. It's respect for the domain. In payments, an
edge case isn't a weird input; it's somebody's rent arriving late.

## Evidence over vibes

I don't trust a green dashboard, and I don't trust my own "it felt
fine when I clicked through it". I trust evidence: a test that ran,
against a known build, with a recorded result, traceable to a
requirement. If someone asks "can we release?", the honest answer is
never a percentage — it's a list: these requirements have passing
evidence, this one only has failing evidence, this one has *no*
evidence, these defects are still open, and here is the risk you'd be
accepting. That's exactly the verdict format the tool in this repo
produces, and it's not an accident.

## Missing evidence is not zero

This is the hill I will die on, politely, in every release meeting.
If nobody ran the camt.054 notification tests, the correct statement
is "we have no evidence", not "no failures". Tools that silently
convert missing data into green zeros are how untested features ship
with everyone's sincere belief that they were tested. Whenever I
report a number, I try to also report what the number *doesn't*
cover. Whenever I build a report, missing input gets labelled as
missing — see how this repo's gate caps the verdict at CONDITIONAL
when defect or traceability evidence isn't supplied at all.

## Traceability is a kindness to your future self

Every test case I write names the requirement it covers. Every defect
I raise names the requirement it violates. It feels like overhead on
day one and like a superpower on day ninety, when someone asks "if we
change the SCA exemption threshold, what breaks?" and the answer is a
query instead of an archaeological dig. Traceability is also what
turns "we tested a lot" into "we tested *these things*" — the only
version of that sentence worth saying.

## Read the verdict, not the score

A single health score — 87%, amber — tells you nothing you can act
on. Which signal is weak? Is it weak because tests failed, or because
tests didn't run, or because two tests are flaky and nobody believes
them any more? I would rather have eight small rules, each with its
observed value, its threshold, and a sentence explaining itself, than
one blended number with a colour. When you read any report I produce,
read the reasons. The verdict is just the headline; the reasoning is
the article.

## Root cause, not blame

When something breaks, my reflex is "why did the system allow this,
and why didn't we catch it?" — in that order, and about the system,
not the person. A defect always has two stories: how it got in, and
how it got *past us*. The second story is usually the more valuable
one, because fixing it protects every future change, not just this
one. Chapter 05 is my whole approach to this.

## Deliberate, not vibe-coded

I build and test the same way: understand the business concept, then
the architecture, then the realistic failure modes, then implement,
then prove it. Rushed work that *looks* finished — a dashboard with
no definitions, a test suite with no traceability, a report with
invented numbers — is worse than honest unfinished work, because it
borrows confidence it hasn't earned. I'd rather ship a small thing
whose every claim I can defend than a big thing I have to apologise
for in the release meeting.

That's the brain. The rest of these notes are the techniques it uses.
Start with [fundamentals](01-testing-fundamentals.md), or jump
straight to [reading test evidence](06-reading-test-evidence.md) if
you want to see the philosophy applied to this repo's own demo report.

— Manvi 🍣
