# 06 — Reading test evidence

Everything in these notes converges here: given a pile of test
results, defects and traceability, what can you honestly claim — and
should this release go out? This chapter uses the tool in this
repository and its synthetic demo data. Run the demo first (see the
[main README](../../README.md)); you should get a
**CONDITIONAL** verdict, latest run 21 passed / 2 failed / 0 errors /
1 skipped, pass rate **91.3%**.

## Pass-rate traps

Pass rate feels like *the* number. It is, at best, one number with
fine print:

- **What's the denominator?** This tool defines pass rate as
  `passed / (passed + failed + error)` — skipped tests excluded,
  because they produced no evidence either way, and reported
  separately with their own gate rule. A tool that silently includes
  skipped tests in the denominator (or worse, counts them as passes)
  is grading its own homework. Always ask for the definition.
- **Pass rate hides *which* tests failed.** 91.3% where the failures
  are a statement-export pagination test and a wording check is a
  different release from 91.3% where the failures are instant-payment
  timeout handling. Read the failure list, not just the rate.
- **Pass rate hides what's missing.** Tests that didn't run don't
  lower the rate. A suite can be 100% green over half the
  requirements. That's why coverage-by-requirement exists alongside
  the rate — and why missing evidence must never render as zero
  problems.
- **Trend beats snapshot.** The demo runs go 94.7% → 86.4% → 91.3%.
  Improving, but the middle dip and the still-failing test say the
  story isn't "fixed"; it's "recovering, with a resident failure".
  The gate's trend rule (G7) exists to catch a latest run that
  quietly got worse than the one before.

## Flaky tests: evidence that argues with itself

A flaky test passes and fails on the same code across runs. The demo
has **2**: the SCA low-value exemption test and the FX half-even
rounding test (each also has a matching open medium defect in the
sample data — DEF-103 and DEF-102 — which is how flakiness should be
tracked: as defects, not as weather).

Why flaky tests are worse than failing tests:

- A failing test is information. A flaky test is *noise wearing the
  uniform of information* — teams learn to ignore red, and then real
  failures hide in the ignored pile.
- Flakiness often signals a real race: timing, ordering, shared
  state, an exemption evaluated against a moving threshold. In
  payments, "sometimes challenges, sometimes doesn't" is a customer
  experience defect even when every individual run looks explainable.
- Quarantining a flaky test without a defect and an owner is just
  deleting evidence. Quarantine *with* a defect, a deadline, and the
  gate still counting it — that's management.

Note the definition matters here too: this tool calls a test flaky
only if it passed in one run and failed or hit an error in a
*different* run. A test that always fails is broken, not flaky — the demo's instant-payment
timeout test fails consistently, which is honest, actionable
evidence.

## Coverage vs traceability

"Coverage" is the most abused word in testing. Keep the claims
separate:

- **Code coverage** — which lines/branches executed. Useful for
  finding dead code and untested branches; says nothing about whether
  the *right* behaviour was asserted.
- **Requirement coverage (traceability)** — which requirements have
  passing test evidence. This is the claim a release decision needs,
  and the one this tool makes: in the demo, **83.3%** (10 of 12
  requirements), with the gaps named — `REQ-PAY-008` failing-only
  (tests exist, none passing) and `REQ-PAY-012` uncovered (its
  camt.054 test didn't appear in the latest run at all).

The named gaps are the point. "83.3%" alone invites a shrug;
"REQ-PAY-012 has no evidence and REQ-PAY-008's only evidence is a
failure with an open high-severity defect" invites a decision.

## Reading a gate verdict

The gate evaluates eight rules (pass rate, open critical defects,
open high-severity defects, requirement coverage, flaky count, skipped ratio, trend drop,
input quality) and reports each one's observed value, threshold and
reason. Verdict logic: any fail → **NOT READY**; else any warn →
**CONDITIONAL**; else **READY**. Missing defect or traceability
evidence caps the verdict at CONDITIONAL, because "we didn't look"
must not outrank "we looked and it's fine".

Reading the demo verdict like an analyst:

- **G1 WARN** — 91.3% is below the 95% bar but above the 90%
  conditional floor. Translation: releasable only if the specific
  failures are acceptable risks.
- **G3 WARN** — 1 open high-severity defect (DEF-101, the instant
  payment timeout), within the tolerated maximum of 2, but requiring
  explicit risk acceptance. Note G2 passes: no open critical defects. The
  severity split is doing real work here.
- **G4 WARN** — coverage 83.3%, gaps named above.
- **G5 WARN** — 2 flaky tests, at the tolerated maximum.
- Rules that pass (G2, G6, G7, G8) are reported too. A verdict that
  only lists problems teaches you to distrust silence.

CONDITIONAL does not mean "probably fine". It means: *these named
risks are the price of releasing now; a named human accepts them, or
we fix first.* If nobody will sign for DEF-101 and the REQ-PAY-012
evidence gap, the honest verdict for your release is NOT READY,
whatever the tool printed. The tool supplies the reasoning; the
decision stays human.

## History: regressions, fixes, and verdict movement

One run is a photograph; history is the film. With a history file
(`--history`, `--append-history` — a JSON file you own, no backend),
each analysis becomes a snapshot you can diff against the last one.
The demo ships a sample history with the 18 and 19 December runs;
appending the 20th shows pass rate **+4.9 points**, coverage up, the
verdict moving **NOT READY → CONDITIONAL**, and gate rules G1/G7
changing outcome. That is a recovery story with receipts.

Read the regression categories precisely, because each demands a
different response:

- **New failures** — passed before, failing now. This is the
  regression list; it goes to the top of the release conversation.
- **Fixed** — failing before, passing now. Verify the fix is real
  (a test edited to pass is not a fix), then celebrate briefly.
- **Still failing** — the resident failures. Age matters: a test
  failing for one run is a bug; failing for ten is a policy decision
  nobody admitted to making.
- **New tests failing** — absent before, red now. Not a regression;
  possibly a good new test finding an old bug. Don't let anyone
  merge this into the regression count to inflate or deflate it.
- **Newly skipped / removed** — evidence quietly shrinking. A suite
  can "improve" its pass rate by deleting its hardest tests; history
  makes that visible.

Gate history matters too: a verdict oscillating READY ↔ CONDITIONAL
every run usually means a threshold is being grazed, not that quality
is oscillating. And a long CONDITIONAL streak means named risks are
being carried release after release — ask who still owns them.

## Exercise: argue with the demo report

Run the demo, open `report.html` (or read `report.json`), and answer
before opening the answer key:

1. Which single fix would most improve the verdict, and which rules
   would it move?
2. The latest pass rate rose from 86.4% to 91.3%. Why doesn't the
   gate call this READY?
3. Suppose the traceability file hadn't been supplied. What verdict
   would you expect, and why is that the *right* behaviour?
4. A manager asks: "91.3% — so we're 91.3% tested, right?" Write the
   two-sentence correction.

<details>
<summary>Answer key</summary>

1. **Fix DEF-101 / the instant-payment timeout handling**
   (REQ-PAY-008). Its test passing would lift the pass rate (G1),
   remove the open high-severity defect (G3), and move REQ-PAY-008
   from failing-only to covered, lifting requirement coverage (G4).
   One root cause, three rules — that's defect clustering in action
   (chapter 05). The verdict would likely still be CONDITIONAL until
   the flaky tests (G5) and the REQ-PAY-012 evidence gap are dealt
   with, which is also the correct lesson: no single fix buys READY.
2. Because READY requires *every* rule to pass, not a good trend.
   Pass rate is still below the 95% bar (G1), a high-severity defect
   is open (G3), coverage is 83.3% with named gaps (G4), and 2 tests
   are flaky (G5). Trend (G7) passing means "not getting worse",
   which is necessary and nowhere near sufficient.
3. Still **CONDITIONAL at best** — missing traceability evidence caps
   the verdict, and the report says the evidence is missing rather
   than implying full coverage. That's right because without the
   matrix there is no basis for any coverage claim; a tool that
   upgraded the verdict when given *less* information would be
   rewarding ignorance.
4. Example: "91.3% is the share of executed tests that passed in the
   latest run — it says nothing about requirements with no tests.
   Requirement coverage is 83.3%, and the two gaps are named:
   REQ-PAY-008 has only failing evidence and REQ-PAY-012 has none."

</details>

## Where to go from here

- Re-read [how I work](00-how-i-work.md) — it should read differently
  now that you've seen the machinery.
- Take the [templates](templates/) into your next sprint: one test
  case, one bug report, one RCA, written to the standard in these
  chapters.
- Feed the tool your own evidence files. When the verdict annoys you,
  check whether it's wrong — or whether it's the first honest number
  the release has had.
