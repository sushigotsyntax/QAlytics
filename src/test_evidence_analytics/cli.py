"""Command-line interface.

Exit codes: 0 = analysis completed (and gate not failed, or failure not
requested to fail the process); 1 = gate verdict NOT READY and
--fail-on-not-ready was given; 2 = usage / IO / fatal input error.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

from . import __version__
from .config import load_config
from .errors import InputErrorFatal
from .gate import evaluate_gate
from .history import (append_entry, build_entry, history_report,
                      load_history, serialise_history)
from .ingest_csv import parse_defects_csv, parse_traceability_csv
from .ingest_junit import parse_junit_files
from .logging_setup import configure_logging, log_event
from .metrics import compute_metrics
from .models import Evidence
from .report_html import render_html

SCHEMA_VERSION = 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="test-evidence-analytics",
        description=(
            "Analyse test evidence (JUnit XML runs, defects CSV, requirements "
            "traceability CSV) and produce an explainable release-readiness "
            "verdict with JSON and standalone HTML reports."
        ),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument(
        "--junit", nargs="+", required=True, metavar="FILE",
        help="JUnit XML files, oldest first; each file is one run and the "
             "last file is the latest run",
    )
    parser.add_argument("--defects", metavar="FILE",
                        help="defects CSV (defect_id,title,severity,status[,requirement_id])")
    parser.add_argument("--traceability", metavar="FILE",
                        help="traceability CSV (requirement_id,test_id[,requirement_title])")
    parser.add_argument("--config", metavar="FILE",
                        help="JSON gate-threshold config (defaults documented in README)")
    parser.add_argument("--json-out", metavar="FILE",
                        help="write JSON summary to FILE ('-' for stdout)")
    parser.add_argument("--html-out", metavar="FILE",
                        help="write standalone HTML report to FILE")
    parser.add_argument("--fail-on-not-ready", action="store_true",
                        help="exit 1 when the gate verdict is NOT READY")
    parser.add_argument("--history", metavar="FILE",
                        help="run-history JSON file: compare this analysis "
                             "against stored snapshots (trend, regressions, "
                             "gate history). File-based; no backend")
    parser.add_argument("--append-history", action="store_true",
                        help="append (or replace same-label) this analysis "
                             "in --history after comparing; creates the "
                             "file if missing")
    parser.add_argument("--history-label", metavar="LABEL",
                        help="entry id for this snapshot (default: latest "
                             "run label)")
    parser.add_argument("--history-limit", type=int, metavar="N",
                        help="only consider the last N stored entries for "
                             "trend/gate-history reporting")
    parser.add_argument("--verbose", action="store_true",
                        help="structured JSON logging to stderr")
    return parser


def analyse(args: argparse.Namespace) -> dict:
    logger = configure_logging(args.verbose)
    config = load_config(args.config)
    evidence = Evidence()
    evidence.runs = parse_junit_files(args.junit, evidence.problems)
    log_event(logger, "junit ingested", runs=len(evidence.runs),
              executions=sum(len(r.results) for r in evidence.runs))
    if args.defects:
        evidence.defects = parse_defects_csv(args.defects, evidence.problems)
        log_event(logger, "defects ingested", defects=len(evidence.defects))
    if args.traceability:
        evidence.traceability = parse_traceability_csv(args.traceability, evidence.problems)
        log_event(logger, "traceability ingested", mappings=len(evidence.traceability))
    if args.append_history and not args.history:
        raise InputErrorFatal("--append-history requires --history FILE")
    if args.history_limit is not None and args.history_limit < 1:
        raise InputErrorFatal("--history-limit must be at least 1")
    metrics = compute_metrics(evidence)
    gate = evaluate_gate(metrics, config, len(evidence.problems))
    log_event(logger, "gate evaluated", verdict=gate["verdict"],
              input_problems=len(evidence.problems))
    history_section = None
    if args.history:
        history = load_history(args.history, allow_missing=args.append_history)
        entry = build_entry(evidence, metrics, gate, label=args.history_label)
        appended = None
        if args.append_history:
            appended = append_entry(history, entry)
            _write_atomic(args.history, serialise_history(history))
        history_section = {"file": args.history, **history_report(
            history, entry, appended=appended, limit=args.history_limit)}
        log_event(logger, "history compared",
                  entries=history_section["entries_stored"], appended=appended)
    return {
        "schema_version": SCHEMA_VERSION,
        "tool": "test-evidence-analytics",
        "tool_version": __version__,
        "inputs": {
            "junit_files": list(args.junit),
            "defects_file": args.defects,
            "traceability_file": args.traceability,
            "config_file": args.config,
            "history_file": args.history,
        },
        "metrics": metrics,
        "gate": gate,
        "history": history_section,
        "input_errors": [p.to_dict() for p in evidence.problems],
    }


def _write_atomic(path: str, content: str) -> None:
    target = Path(path)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(dir=str(target.parent), prefix=target.name + ".")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(content)
            os.chmod(tmp_name, 0o644)  # mkstemp creates 0600; reports are shareable
            os.replace(tmp_name, target)
        except BaseException:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise
    except OSError as exc:
        raise InputErrorFatal(f"cannot write output {path}: {exc.strerror or exc}") from exc


def _summary_lines(report: dict) -> list[str]:
    latest = report["metrics"]["latest_run"]
    rate = latest["pass_rate"]
    rate_text = "n/a" if rate is None else f"{rate * 100:.1f}%"
    lines = [
        f"Verdict: {report['gate']['verdict']}",
        f"Latest run {latest['label']}: {latest['passed']} passed, "
        f"{latest['failed']} failed, {latest['error']} error, "
        f"{latest['skipped']} skipped (pass rate {rate_text})",
    ]
    for rule in report["gate"]["rules"]:
        if rule["outcome"] in ("warn", "fail"):
            lines.append(f"  {rule['rule_id']} {rule['outcome'].upper()}: {rule['reason']}")
    regression = report["metrics"].get("regression_vs_previous_run")
    if regression and regression["counts"]["new_failures"]:
        lines.append(
            f"Regressions vs {regression['previous_run']}: "
            f"{regression['counts']['new_failures']} new failure(s), "
            f"{regression['counts']['fixed']} fixed, "
            f"{regression['counts']['still_failing']} still failing")
    history = report.get("history")
    if history:
        comparison = history.get("comparison_vs_previous")
        if comparison:
            delta = comparison["deltas"]["pass_rate_delta"]
            delta_text = "n/a" if delta is None else f"{delta * 100:+.1f} pts"
            lines.append(
                f"History: {history['entries_stored']} entr"
                f"{'y' if history['entries_stored'] == 1 else 'ies'} stored; "
                f"pass rate {delta_text} vs {comparison['baseline_entry']}, "
                f"{comparison['regression']['counts']['new_failures']} new failure(s)")
        if history.get("appended"):
            lines.append(f"History {history['appended']}: {history['current_entry_id']}")
    if report["input_errors"]:
        lines.append(f"Input problems: {len(report['input_errors'])} (see report)")
    return lines


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        report = analyse(args)
        json_text = json.dumps(report, indent=2, sort_keys=True) + "\n"
        wrote_file = False
        if args.json_out == "-":
            sys.stdout.write(json_text)
            wrote_file = True  # JSON on stdout replaces the human summary
        elif args.json_out:
            _write_atomic(args.json_out, json_text)
            wrote_file = True
        if args.html_out:
            _write_atomic(args.html_out, render_html(report))
            wrote_file = True
        if not wrote_file:
            sys.stdout.write(json_text)
        elif args.json_out != "-":
            for line in _summary_lines(report):
                print(line)
            if args.json_out:
                print(f"JSON summary: {args.json_out}")
            if args.html_out:
                print(f"HTML report: {args.html_out}")
    except InputErrorFatal as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.fail_on_not_ready and report["gate"]["verdict"] == "NOT READY":
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
