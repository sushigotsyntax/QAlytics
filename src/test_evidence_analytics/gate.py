"""Explainable release-readiness gate.

Every rule is evaluated and reported with its observed value, threshold
and a human-readable reason — including rules that pass — so the verdict
can be audited line by line instead of trusted as a single traffic light.

Verdict: any FAIL -> NOT READY; else any WARN (or required evidence
missing) -> CONDITIONAL; else READY.
"""

from __future__ import annotations

from dataclasses import dataclass

from .config import GateConfig

PASS, WARN, FAIL, NOT_EVALUATED = "pass", "warn", "fail", "not_evaluated"


@dataclass(frozen=True)
class RuleResult:
    rule_id: str
    description: str
    outcome: str
    observed: object
    threshold: object
    reason: str

    def to_dict(self) -> dict:
        return {
            "rule_id": self.rule_id,
            "description": self.description,
            "outcome": self.outcome,
            "observed": self.observed,
            "threshold": self.threshold,
            "reason": self.reason,
        }


def _pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value * 100:.1f}%"


def evaluate_gate(metrics: dict, config: GateConfig, input_problem_count: int) -> dict:
    rules: list[RuleResult] = []
    latest = metrics["latest_run"]
    per_run = metrics["per_run"]

    # G1 — latest pass rate
    rate = latest["pass_rate"]
    if rate is None:
        rules.append(RuleResult(
            "G1", "Latest run pass rate", FAIL, None, config.min_pass_rate,
            "No tests executed in the latest run (all skipped or empty), "
            "so there is no pass-rate evidence to release on."))
    elif rate >= config.min_pass_rate:
        rules.append(RuleResult(
            "G1", "Latest run pass rate", PASS, rate, config.min_pass_rate,
            f"Pass rate {_pct(rate)} meets the {_pct(config.min_pass_rate)} minimum "
            f"({latest['passed']} passed of {latest['executed']} executed; "
            f"{latest['skipped']} skipped excluded from the denominator)."))
    elif rate >= config.conditional_pass_rate:
        rules.append(RuleResult(
            "G1", "Latest run pass rate", WARN, rate, config.min_pass_rate,
            f"Pass rate {_pct(rate)} is below the {_pct(config.min_pass_rate)} minimum "
            f"but at or above the {_pct(config.conditional_pass_rate)} conditional floor "
            f"({latest['failed']} failed, {latest['error']} error in the latest run)."))
    else:
        rules.append(RuleResult(
            "G1", "Latest run pass rate", FAIL, rate, config.min_pass_rate,
            f"Pass rate {_pct(rate)} is below the {_pct(config.conditional_pass_rate)} "
            f"conditional floor ({latest['failed']} failed, {latest['error']} error "
            "in the latest run)."))

    # G2/G3 — open defects
    defects = metrics["defects"]
    if defects is None:
        outcome = WARN if config.require_defect_evidence else NOT_EVALUATED
        rules.append(RuleResult(
            "G2", "Open critical defects", outcome, None,
            config.max_open_critical_defects,
            "No defects file was supplied, so open critical defects cannot be "
            "ruled out." + (" Verdict capped at CONDITIONAL." if outcome == WARN else "")))
        rules.append(RuleResult(
            "G3", "Open high defects", outcome, None, config.max_open_high_defects,
            "No defects file was supplied, so open high defects cannot be ruled out."))
    else:
        crit = defects["open_critical"]
        unknown = defects.get("open_unknown_severity", 0)
        unknown_note = ""
        if unknown:
            labels = ", ".join(repr(s) for s in
                               defects.get("open_unknown_severities", [])) or "'unknown'"
            ids = ", ".join(defects.get("open_unknown_defect_ids", []))
            unknown_note = (
                f" {unknown} open defect(s) have unrecognised severity "
                f"({labels}" + (f"; {ids}" if ids else "") + ") and cannot be "
                "ruled out as critical, so the verdict is capped below READY "
                "until the severity is corrected to a recognised value.")
        # Unknown status is gated here too, mirroring unknown severity:
        # the defect might still be open, so any unknown status caps
        # the verdict below READY, and a critical defect with unknown
        # status counts toward this rule's threshold as potentially
        # open (observed = known-open + potentially-open criticals).
        unknown_status = defects.get("unknown_status", 0)
        unknown_status_critical = defects.get("unknown_status_critical", 0)
        status_note = ""
        if unknown_status:
            labels = ", ".join(repr(s) for s in
                               defects.get("unknown_statuses", [])) or "'unknown'"
            ids = ", ".join(defects.get("unknown_status_defect_ids", []))
            status_note = (
                f" {unknown_status} defect(s) have unrecognised status "
                f"({labels}" + (f"; {ids}" if ids else "") + ") and cannot be "
                "ruled out as still open, so the verdict is capped below "
                "READY until the status is corrected to a recognised value"
                + (f"; {unknown_status_critical} of them are critical and "
                   "counted as potentially open against this rule."
                   if unknown_status_critical else "."))
        potentially_open_critical = crit + unknown_status_critical
        if potentially_open_critical > config.max_open_critical_defects:
            outcome = FAIL
            if unknown_status_critical:
                reason = (
                    f"{crit} known open critical defect(s) plus "
                    f"{unknown_status_critical} critical defect(s) with "
                    "unrecognised status counted as potentially open; "
                    f"maximum allowed is {config.max_open_critical_defects}."
                    + unknown_note + status_note)
            else:
                reason = (f"{crit} open critical defect(s); maximum allowed is "
                          f"{config.max_open_critical_defects}." + unknown_note)
        elif unknown or unknown_status:
            # Never READY, and never a bare "0 critical", while an open
            # defect's severity is unrecognised (it might be a blocker
            # under a label this tool does not know) or any defect's
            # status is unrecognised (it might still be open).
            outcome = WARN
            reason = (f"{potentially_open_critical} open or potentially open "
                      "critical defect(s), within the maximum of "
                      f"{config.max_open_critical_defects}, but"
                      + unknown_note + status_note)
        else:
            outcome = PASS
            reason = (f"{crit} open critical defect(s); maximum allowed is "
                      f"{config.max_open_critical_defects}.")
        rules.append(RuleResult(
            "G2", "Open critical defects", outcome,
            potentially_open_critical, config.max_open_critical_defects, reason))
        high = defects["open_high"]
        if high == 0:
            outcome, reason = PASS, "No open high-severity defects."
        elif high <= config.max_open_high_defects:
            outcome = WARN
            reason = (f"{high} open high-severity defect(s) within the tolerated "
                      f"maximum of {config.max_open_high_defects}; release only with "
                      "an explicit risk acceptance.")
        else:
            outcome = FAIL
            reason = (f"{high} open high-severity defect(s) exceed the maximum "
                      f"of {config.max_open_high_defects}.")
        rules.append(RuleResult("G3", "Open high defects", outcome, high,
                                config.max_open_high_defects, reason))

    # G4 — requirement coverage
    trace = metrics["traceability"]
    if trace is None:
        outcome = WARN if config.require_traceability_evidence else NOT_EVALUATED
        rules.append(RuleResult(
            "G4", "Requirement coverage (latest run)", outcome, None,
            config.min_requirement_coverage,
            "No traceability file was supplied, so requirement coverage is unknown."
            + (" Verdict capped at CONDITIONAL." if outcome == WARN else "")))
    elif trace["coverage"] is None:
        rules.append(RuleResult(
            "G4", "Requirement coverage (latest run)", WARN, None,
            config.min_requirement_coverage,
            "Traceability file contained no requirements; coverage cannot be shown."))
    else:
        coverage = trace["coverage"]
        detail = (f"{len(trace['covered_passing'])} of {trace['total_requirements']} "
                  "requirements have a passing mapped test in the latest run")
        if trace["failing_only"]:
            detail += f"; failing only: {', '.join(trace['failing_only'])}"
        if trace["uncovered"]:
            detail += f"; uncovered: {', '.join(trace['uncovered'])}"
        if trace["skipped_only"]:
            detail += f"; skipped only: {', '.join(trace['skipped_only'])}"
        if coverage >= config.min_requirement_coverage:
            outcome = PASS
            reason = f"Coverage {_pct(coverage)} meets the {_pct(config.min_requirement_coverage)} minimum ({detail})."
        elif coverage >= config.conditional_requirement_coverage:
            outcome = WARN
            reason = (f"Coverage {_pct(coverage)} is below the "
                      f"{_pct(config.min_requirement_coverage)} minimum but at or above the "
                      f"{_pct(config.conditional_requirement_coverage)} conditional floor ({detail}).")
        else:
            outcome = FAIL
            reason = (f"Coverage {_pct(coverage)} is below the "
                      f"{_pct(config.conditional_requirement_coverage)} conditional floor ({detail}).")
        rules.append(RuleResult("G4", "Requirement coverage (latest run)", outcome,
                                coverage, config.min_requirement_coverage, reason))

    # G5 — flaky tests
    flaky_count = len(metrics["flaky_tests"])
    if flaky_count == 0:
        outcome, reason = PASS, "No flaky tests across the supplied runs."
    elif flaky_count <= config.max_flaky_tests:
        outcome = WARN
        reason = (f"{flaky_count} flaky test(s) within the tolerated maximum of "
                  f"{config.max_flaky_tests}; flaky evidence weakens every other signal.")
    else:
        outcome = FAIL
        reason = (f"{flaky_count} flaky test(s) exceed the maximum of "
                  f"{config.max_flaky_tests}; results are not trustworthy enough to release on.")
    rules.append(RuleResult("G5", "Flaky tests across runs", outcome, flaky_count,
                            config.max_flaky_tests, reason))

    # G6 — skipped ratio, latest run
    skipped_ratio = latest["skipped_ratio"]
    if skipped_ratio is None:
        rules.append(RuleResult("G6", "Skipped ratio (latest run)", WARN, None,
                                config.max_skipped_ratio,
                                "Latest run contains no tests at all."))
    elif skipped_ratio <= config.max_skipped_ratio:
        rules.append(RuleResult(
            "G6", "Skipped ratio (latest run)", PASS, skipped_ratio,
            config.max_skipped_ratio,
            f"{latest['skipped']} of {latest['total']} tests skipped "
            f"({_pct(skipped_ratio)}), within the {_pct(config.max_skipped_ratio)} maximum."))
    elif skipped_ratio <= config.conditional_max_skipped_ratio:
        rules.append(RuleResult(
            "G6", "Skipped ratio (latest run)", WARN, skipped_ratio,
            config.max_skipped_ratio,
            f"{latest['skipped']} of {latest['total']} tests skipped "
            f"({_pct(skipped_ratio)}), above the {_pct(config.max_skipped_ratio)} maximum "
            "but within the conditional limit; skipped tests are missing evidence."))
    else:
        rules.append(RuleResult(
            "G6", "Skipped ratio (latest run)", FAIL, skipped_ratio,
            config.max_skipped_ratio,
            f"{latest['skipped']} of {latest['total']} tests skipped "
            f"({_pct(skipped_ratio)}), above the conditional limit of "
            f"{_pct(config.conditional_max_skipped_ratio)}."))

    # G7 — pass-rate trend vs previous run
    if len(per_run) < 2 or per_run[-2]["pass_rate"] is None or rate is None:
        rules.append(RuleResult(
            "G7", "Pass-rate trend vs previous run", NOT_EVALUATED, None,
            config.max_pass_rate_drop,
            "Fewer than two runs with executed tests; no trend can be assessed."))
    else:
        drop = per_run[-2]["pass_rate"] - rate
        if drop <= config.max_pass_rate_drop:
            rules.append(RuleResult(
                "G7", "Pass-rate trend vs previous run", PASS, round(drop, 4),
                config.max_pass_rate_drop,
                f"Pass rate moved from {_pct(per_run[-2]['pass_rate'])} "
                f"({per_run[-2]['label']}) to {_pct(rate)} ({latest['label']}); "
                f"any drop is within the {_pct(config.max_pass_rate_drop)} tolerance."))
        else:
            rules.append(RuleResult(
                "G7", "Pass-rate trend vs previous run", WARN, round(drop, 4),
                config.max_pass_rate_drop,
                f"Pass rate dropped {_pct(drop)} from {_pct(per_run[-2]['pass_rate'])} "
                f"({per_run[-2]['label']}) to {_pct(rate)} ({latest['label']}), beyond "
                f"the {_pct(config.max_pass_rate_drop)} tolerance; investigate before release."))

    # G8 — evidence quality
    if input_problem_count == 0:
        rules.append(RuleResult("G8", "Input evidence quality", PASS, 0, 0,
                                "All supplied evidence parsed without row-level problems."))
    else:
        rules.append(RuleResult(
            "G8", "Input evidence quality", WARN, input_problem_count, 0,
            f"{input_problem_count} input problem(s) were collected during ingestion "
            "(see input_errors); affected rows were skipped, except defects with "
            "unrecognised severity or status, which are kept as 'unknown' and "
            "gated by G2 — never guessed into a known value."))

    outcomes = {r.outcome for r in rules}
    if FAIL in outcomes:
        verdict = "NOT READY"
    elif WARN in outcomes:
        verdict = "CONDITIONAL"
    else:
        verdict = "READY"
    return {
        "verdict": verdict,
        "rules": [r.to_dict() for r in rules],
        "config": config.to_dict(),
    }
