# 03 — Writing test cases

A test case is a small contract: *given* this setup, *when* this
happens, *then* this exact result — written so that another person,
on another day, in another mood, executes the same test and reaches
the same verdict. If two testers can run your case and disagree about
whether it passed, the case isn't finished.

## Anatomy of a good test case

| Part | Why it exists |
|---|---|
| **ID** | So results, defects and traceability can point at it |
| **Title** | One line: condition + expected behaviour ("pacs.008 with missing creditor IBAN is rejected with reason code") |
| **Requirement link** | The `REQ-…` it provides evidence for — no link, no coverage claim |
| **Priority / risk** | What breaks if this behaviour is wrong |
| **Preconditions** | State that must exist first: account funded, beneficiary created, feature flag on, clock set before cut-off |
| **Test data** | Concrete values, not "a valid IBAN" — the actual IBAN, amount, currency, names |
| **Steps** | Numbered, one action each, no hidden decisions |
| **Expected result** | Observable and checkable: status, reason code, balance change, message emitted, audit entry — not "works correctly" |
| **Postconditions / cleanup** | What state the test leaves behind, especially for shared environments |

Two habits separate good cases from filler. First, **one case, one
verdict**: if a case checks five behaviours, a failure tells you
nothing about which one broke. Second, **expected results are
written before execution** — deciding what "correct" means after
seeing the output is how defects get rationalised into features.

## Good vs bad, side by side

**Bad:**

> Title: Test IBAN validation
> Steps: Enter an invalid IBAN and submit. Check error.
> Expected: Error shown.

What's wrong: which IBAN, invalid how (length? checksum? country?),
submitted where, which error, shown to whom, and does the payment
also get created anyway? Two testers will run two different tests.

**Good:**

> **ID:** TC-VAL-014 · **Requirement:** REQ-PAY-004 (IBAN validation)
> **Title:** Creditor IBAN with failed mod-97 checksum is rejected at
> submission; no payment is created
> **Preconditions:** Debtor account funded; channel session
> authenticated; no payment with idempotency key `tc-val-014` exists.
> **Test data:** Creditor IBAN `DE89370400440532013001` (valid format
> and length, checksum deliberately wrong), amount €10.00, creditor
> name "Ada Beispiel".
> **Steps:** 1. Submit SEPA credit transfer with the test data.
> 2. Open the payment list for the debtor account.
> **Expected:** 1. Submission rejected with an IBAN-checksum error
> naming the creditor IBAN field. 2. No payment created; debtor
> balance unchanged; audit log contains the rejection with a
> correlation ID.

Every claim in the expected result can be checked, and a failure
points at a specific behaviour. Note the test data is *designed*:
format-valid but checksum-invalid isolates one rule — that's
equivalence partitioning from [chapter 02](02-test-design-techniques.md)
doing quiet work.

## Preconditions, data, and expected results — the usual failure points

- **Preconditions are part of the test.** "Account has sufficient
  funds" is not a precondition; "debtor balance €1,000.00, no pending
  payments" is. If setup is long, reference a named fixture or data
  script instead of re-describing it — but name it, so it can be
  rebuilt.
- **Test data should be synthetic and safe.** Real customer IBANs,
  names or balances never belong in a test case, a screenshot, or a
  defect report. Invent data that exercises the rule; document *why*
  each value was chosen (boundary, partition representative).
- **Expected results include the negative space.** "Payment rejected"
  is half a result. The other half: no debit, no message emitted, no
  duplicate on retry, audit trail written. Money systems fail by
  doing the extra thing, not just by missing the main thing.
- **Make results observable.** If the only way to verify is "check
  the database", say which table/field or which log line and
  correlation ID. If it's genuinely unobservable, that's a testability
  defect worth raising.

## Traceability: cases earn their keep

Each case links to at least one requirement; each requirement should
have cases covering its partitions, boundaries and failure modes.
That mapping is what this repository's tool consumes as
`traceability.csv`: requirement → test. With it, "coverage" stops
being a vibe and becomes a list — covered and passing, failing-only,
skipped-only, or uncovered (no evidence at all). Without it, you have
a pile of executions and no argument.

Traceability also works forwards: when a requirement changes, the
linked cases are your impact analysis. When a defect is raised, link
it to the requirement and the case that found it, so the fix can be
confirmation-tested by re-running exactly that case.

## Fully worked example (from this repo's sample data)

The demo evidence in `examples/sample-data/` includes requirement
**REQ-PAY-003 — pacs.008 message validation**, covered by two tests,
one of which is
`payments.iso20022.Pacs008ValidationTest::pacs008_missing_creditor_iban_rejected`.
Here is that test written as a case a human could execute:

> **ID:** TC-ISO-003 · **Requirement:** REQ-PAY-003 (pacs.008 message
> validation) · **Priority:** High — a malformed interbank message
> must never reach clearing.
>
> **Title:** pacs.008 without creditor account IBAN is rejected at
> validation; no settlement instruction is emitted
>
> **Preconditions:** Message validation service running with the
> pacs.008 schema and business rules for the agreed version; a valid
> baseline pacs.008 message available as a template; audit logging
> enabled.
>
> **Test data:** Baseline message modified in exactly one place: the
> creditor account identification element (`CdtrAcct/Id/IBAN`) is
> removed. Everything else — debtor, amount €250.00, currency EUR,
> end-to-end ID `TC-ISO-003` — remains valid, so the missing IBAN is
> the only possible cause of rejection.
>
> **Steps:**
> 1. Submit the modified message to validation.
> 2. Check the validation response.
> 3. Check downstream: settlement instruction queue and audit log.
>
> **Expected results:**
> 1. Message rejected at validation (not accepted-then-failed later).
> 2. Rejection identifies the missing creditor account IBAN as the
>    reason — a generic "invalid message" is a failure of this case.
> 3. No settlement instruction emitted; audit log records the
>    rejection with the message ID and end-to-end ID `TC-ISO-003`.
>
> **Postconditions:** None — rejected messages leave no state; verify
> that claim rather than assuming it.

Notice the design choices: one mutation from a valid baseline
(isolates the rule), expected results covering response *and*
downstream silence, and IDs that make the evidence findable later.
When this case runs in automation, its result lands in a JUnit file,
the traceability matrix maps it to REQ-PAY-003, and the tool in this
repo can then say — with evidence — that REQ-PAY-003 is covered and
passing. That's the whole chain, from a sentence in a requirement to
a line in a release verdict.

A blank version of this structure is in
[templates/test-case.md](templates/test-case.md).

## Exercises

**1.** Rewrite this expected result so it's checkable: "The payment
should be processed quickly and the user informed."

<details>
<summary>Answer</summary>

Split it into observable claims with numbers from the requirement,
e.g.: "Payment status reaches `executed` within the instant-payment
time budget stated in the requirement; the channel shows the final
status and the end-to-end ID; a debit notification is emitted for the
debtor account." If the requirement doesn't state a time budget,
that's the real finding — raise it before writing the case.

</details>

**2.** A case titled "Test SCA" has 14 steps covering challenge
success, failure, lockout and exemption. What's wrong, and how do you
fix it?

<details>
<summary>Answer</summary>

One case, four verdicts: a failure won't say which behaviour broke,
and the traceability claim ("SCA covered") hides which parts have
evidence. Split into one case per behaviour, each linked to the SCA
requirement (in the sample data, REQ-PAY-005), each with its own
preconditions and expected result. Shared setup goes in a named
fixture, not copied steps.

</details>

Next: [Jira for testers](04-jira-for-testers.md) — where cases,
defects and requirements meet, and how to write a bug report that
gets fixed instead of bounced.
