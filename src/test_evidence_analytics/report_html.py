"""Standalone HTML report: no external assets, no JavaScript.

Every interpolated value passes through html.escape — test names, defect
titles and failure messages are attacker-controllable strings in real
evidence files and must never become markup.
"""

from __future__ import annotations

import html

_CSS = """
:root{--paper:#faf6ee;--ink:#1b2a4a;--lavender:#e6def5;--lavender-deep:#6b5b95;
--line:#d8d2e4;--pass:#1e6b4f;--warn:#8a5a00;--fail:#9b2226;--muted:#4a5570}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);
font-family:Georgia,'Times New Roman',serif;line-height:1.55}
main{max-width:960px;margin:0 auto;padding:2rem 1.25rem 3rem}
h1{font-size:2rem;margin:.2rem 0 .4rem}
h2{font-size:1.3rem;margin:2.2rem 0 .6rem;border-bottom:2px solid var(--lavender);
padding-bottom:.3rem}
.mono{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
font-size:.78rem;letter-spacing:.08em;text-transform:uppercase;color:var(--lavender-deep)}
.verdict{border:2px solid var(--ink);border-radius:10px;padding:1rem 1.25rem;
margin:1.2rem 0;background:#fffdf7}
.verdict strong{font-size:1.5rem;letter-spacing:.02em}
.verdict.ready{border-color:var(--pass)} .verdict.conditional{border-color:var(--warn)}
.verdict.not-ready{border-color:var(--fail)}
.cards{display:flex;flex-wrap:wrap;gap:.75rem;margin:1rem 0}
.card{background:#fffdf7;border:1px solid var(--line);border-radius:10px;
padding:.8rem 1rem;min-width:140px;flex:1}
.card .value{font-size:1.6rem;font-weight:bold}
table{border-collapse:collapse;width:100%;margin:.6rem 0 1rem;background:#fffdf7}
caption{text-align:left;font-style:italic;color:var(--muted);padding:.3rem 0}
th,td{border:1px solid var(--line);padding:.45rem .6rem;text-align:left;
vertical-align:top;font-size:.95rem}
th{background:var(--lavender)}
.outcome{font-family:ui-monospace,Menlo,Consolas,monospace;font-size:.8rem;
text-transform:uppercase;letter-spacing:.06em;white-space:nowrap}
.outcome.pass{color:var(--pass)} .outcome.warn{color:var(--warn)}
.outcome.fail{color:var(--fail)} .outcome.not_evaluated{color:var(--muted)}
code{font-family:ui-monospace,Menlo,Consolas,monospace;font-size:.88em;
overflow-wrap:anywhere}
.muted{color:var(--muted)} ul{padding-left:1.2rem}
footer{margin-top:2.5rem;border-top:1px solid var(--line);padding-top:.8rem}
@media print{body{background:#fff}main{max-width:none}
.verdict,.card,table{break-inside:avoid}}
"""


def _e(value: object) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def _pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value * 100:.1f}%"


def _table(caption: str, headers: list[str], rows: list[list[str]]) -> str:
    head = "".join(f'<th scope="col">{_e(h)}</th>' for h in headers)
    body = "".join(
        "<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>" for row in rows
    )
    return (f"<table><caption>{_e(caption)}</caption><thead><tr>{head}</tr></thead>"
            f"<tbody>{body}</tbody></table>")


def _signed_pct_points(value) -> str:
    return "n/a" if value is None else f"{value * 100:+.1f} pts"


def _regression_table(caption: str, regression: dict) -> str:
    labels = [
        ("New failures (regressions)", "new_failures"),
        ("Fixed", "fixed"),
        ("Still failing", "still_failing"),
        ("Newly skipped", "newly_skipped"),
        ("New tests failing", "new_tests_failing"),
        ("Removed tests", "removed_tests"),
    ]
    rows = [[label, _e(len(regression[key])),
             "<br>".join(f"<code>{_e(t)}</code>" for t in regression[key]) or "—"]
            for label, key in labels]
    return _table(caption, ["Category", "Count", "Tests"], rows)


def _history_sections(report: dict, metrics: dict) -> list[str]:
    parts: list[str] = []
    regression = metrics.get("regression_vs_previous_run")
    parts.append("<h2>Regression vs previous run</h2>")
    if regression is None:
        parts.append("<p>Only one run supplied — no baseline, so no "
                     "regression claim is made.</p>")
    else:
        parts.append(_regression_table(
            f"{regression['latest_run']} compared with "
            f"{regression['previous_run']}. A new failure passed in the "
            "previous run and failed/errored in the latest; a new test "
            "failing is reported separately, not as a regression.",
            regression))
    history = report.get("history")
    if history:
        parts.append("<h2>Run history &amp; trend</h2>")
        comparison = history.get("comparison_vs_previous")
        if comparison:
            d = comparison["deltas"]
            parts.append(
                f"<p>Compared with stored entry "
                f"<code>{_e(comparison['baseline_entry'])}</code>: pass rate "
                f"{_e(_signed_pct_points(d['pass_rate_delta']))}, coverage "
                f"{_e(_signed_pct_points(d['coverage_delta']))}, open defects "
                f"{_e(d['open_defects_delta'] if d['open_defects_delta'] is not None else 'n/a')}, "
                f"verdict {_e(d['verdict_from'])} → {_e(d['verdict_to'])}.</p>")
            parts.append(_regression_table(
                "Latest analysis vs the previous stored history entry.",
                comparison["regression"]))
        else:
            parts.append("<p>No earlier stored entry to compare against yet.</p>")
        gate_hist = history["gate_history"]
        if gate_hist["verdict_sequence"]:
            parts.append(_table(
                "Gate verdict per stored entry, oldest first.",
                ["Entry", "Timestamp", "Verdict"],
                [[f"<code>{_e(v['entry_id'])}</code>", _e(v["timestamp"] or "—"),
                  _e(v["verdict"])] for v in gate_hist["verdict_sequence"]]))
            parts.append(
                f"<p>Current verdict {_e(gate_hist['current_verdict'])} "
                f"(streak {_e(gate_hist['current_verdict_streak'])}); "
                f"{_e(len(gate_hist['verdict_changes']))} verdict change(s) "
                "across stored history.</p>")
        if gate_hist["latest_rule_changes"]:
            parts.append(_table(
                "Gate rule outcomes that changed vs the previous entry.",
                ["Rule", "From", "To"],
                [[f"<code>{_e(c['rule_id'])}</code>", _e(c["from_outcome"] or "—"),
                  _e(c["to_outcome"] or "—")]
                 for c in gate_hist["latest_rule_changes"]]))
        if history["trend_deltas"]:
            parts.append(_table(
                "Trend deltas between consecutive stored entries.",
                ["From", "To", "Pass rate Δ", "Failed Δ", "Coverage Δ",
                 "Verdict"],
                [[f"<code>{_e(t['from_entry'])}</code>",
                  f"<code>{_e(t['to_entry'])}</code>",
                  _e(_signed_pct_points(t["pass_rate_delta"])),
                  _e(t["failed_delta"]),
                  _e(_signed_pct_points(t["coverage_delta"])),
                  _e(f"{t['verdict_from']} → {t['verdict_to']}")]
                 for t in history["trend_deltas"]]))
    return parts


def render_html(report: dict) -> str:
    metrics = report["metrics"]
    gate = report["gate"]
    latest = metrics["latest_run"]
    verdict = gate["verdict"]
    verdict_class = {"READY": "ready", "CONDITIONAL": "conditional"}.get(verdict, "not-ready")
    warn_fail = [r for r in gate["rules"] if r["outcome"] in ("warn", "fail")]

    parts: list[str] = []
    parts.append("<!DOCTYPE html>")
    parts.append('<html lang="en"><head><meta charset="utf-8">')
    parts.append('<meta name="viewport" content="width=device-width, initial-scale=1">')
    parts.append("<title>Test evidence report — release readiness</title>")
    parts.append(f"<style>{_CSS}</style></head><body><main>")
    parts.append('<p class="mono">test-evidence-analytics · release evidence</p>')
    parts.append("<h1>Test evidence report</h1>")
    parts.append(
        f'<p class="muted">Latest run: <code>{_e(latest["label"])}</code>'
        + (f' · {_e(latest["timestamp"])}' if latest["timestamp"] else "")
        + f' · {metrics["overall"]["runs"]} run(s) analysed. '
        "Pass rate = passed / (passed + failed + error); skipped tests are "
        "excluded from the denominator and reported separately.</p>"
    )

    parts.append(f'<section class="verdict {verdict_class}" aria-label="Release verdict">')
    parts.append(f'<p class="mono">release gate verdict</p><strong>{_e(verdict)}</strong>')
    if warn_fail:
        parts.append("<ul>" + "".join(
            f"<li><strong>{_e(r['rule_id'])} {_e(r['description'])}</strong> "
            f"({_e(r['outcome'])}): {_e(r['reason'])}</li>" for r in warn_fail
        ) + "</ul>")
    else:
        parts.append("<p>Every gate rule passed. See the full rule table below.</p>")
    parts.append("</section>")

    coverage = (metrics["traceability"] or {}).get("coverage")
    defects = metrics["defects"] or {}
    cards = [
        ("Pass rate (latest)", _pct(latest["pass_rate"])),
        ("Passed / executed", f"{latest['passed']} / {latest['executed']}"),
        ("Failed + error", str(latest["failed"] + latest["error"])),
        ("Skipped", str(latest["skipped"])),
        ("Flaky tests", str(len(metrics["flaky_tests"]))),
        ("Requirement coverage", _pct(coverage) if metrics["traceability"] else "no data"),
        ("Open critical / high",
         (f"{defects.get('open_critical', '—')} / {defects.get('open_high', '—')}"
          + (f" (+{defects['open_unknown_severity']} unknown severity)"
             if defects.get("open_unknown_severity") else "")
          + (f" (+{defects['unknown_status']} unknown status)"
             if defects.get("unknown_status") else ""))
         if metrics["defects"] else "no data"),
    ]
    parts.append('<section aria-label="Headline metrics"><div class="cards">')
    for label, value in cards:
        parts.append(f'<div class="card"><p class="mono">{_e(label)}</p>'
                     f'<p class="value">{_e(value)}</p></div>')
    parts.append("</div></section>")

    parts.append("<h2>Release gate — every rule, with reasons</h2>")
    parts.append(_table(
        "Each rule shows its observed value, threshold and reasoning, pass or fail.",
        ["Rule", "Outcome", "Observed", "Threshold", "Reason"],
        [[f"<code>{_e(r['rule_id'])}</code> {_e(r['description'])}",
          f'<span class="outcome {_e(r["outcome"])}">{_e(r["outcome"].replace("_", " "))}</span>',
          _e(_pct(r["observed"]) if isinstance(r["observed"], float) else r["observed"]),
          _e(_pct(r["threshold"]) if isinstance(r["threshold"], float) else r["threshold"]),
          _e(r["reason"])] for r in gate["rules"]],
    ))

    parts.append("<h2>Run trend</h2>")
    parts.append(_table(
        "Runs in the order supplied; the last row is the latest run.",
        ["Run", "Timestamp", "Total", "Passed", "Failed", "Error", "Skipped", "Pass rate"],
        [[f"<code>{_e(r['label'])}</code>", _e(r["timestamp"] or "—"), _e(r["total"]),
          _e(r["passed"]), _e(r["failed"]), _e(r["error"]), _e(r["skipped"]),
          _e(_pct(r["pass_rate"]))] for r in metrics["per_run"]],
    ))

    parts.append("<h2>Flaky tests</h2>")
    if metrics["flaky_tests"]:
        parts.append(_table(
            "Passed in at least one run and failed/errored in a different run.",
            ["Test", "Passed in", "Failed/errored in", "Last status"],
            [[f"<code>{_e(f['test_id'])}</code>", _e(", ".join(f["passed_in"])),
              _e(", ".join(f["failed_in"])), _e(f["last_status"])]
             for f in metrics["flaky_tests"]],
        ))
    else:
        parts.append("<p>No flaky tests across the supplied runs.</p>")

    parts.append("<h2>Failure clusters (latest run)</h2>")
    if metrics["failure_clusters_latest_run"]:
        parts.append(_table(
            "Failures grouped by error type and normalised message "
            "(digits and hashes collapsed).",
            ["Type", "Normalised message", "Count", "Tests", "Runs affected"],
            [[f"<code>{_e(c['failure_type'])}</code>",
              f"<code>{_e(c['normalised_message'])}</code>",
              _e(c["count_latest_run"]),
              "<br>".join(f"<code>{_e(t)}</code>" for t in c["test_ids"]),
              _e(", ".join(c["runs_affected"]))]
             for c in metrics["failure_clusters_latest_run"]],
        ))
    else:
        parts.append("<p>No failures or errors in the latest run.</p>")

    parts.append("<h2>Slowest tests (latest run)</h2>")
    parts.append(_table(
        "Top tests by reported duration in the latest run.",
        ["Test", "Status", "Duration (s)"],
        [[f"<code>{_e(s['test_id'])}</code>", _e(s["status"]),
          _e(f"{s['duration_seconds']:.3f}")]
         for s in metrics["slowest_tests_latest_run"]],
    ))

    parts.append("<h2>Defects</h2>")
    if metrics["defects"] is None:
        parts.append("<p>No defects file was supplied.</p>")
    else:
        d = metrics["defects"]
        unknown = d.get("open_unknown_severity", 0)
        unknown_status = d.get("unknown_status", 0)
        parts.append(
            f"<p>{_e(d['total'])} defect(s) supplied; {_e(d['open_total'])} open "
            f"({_e(d['open_critical'])} critical, {_e(d['open_high'])} high"
            + (f", {_e(unknown)} with unrecognised severity "
               f"({', '.join(_e(s) for s in d.get('open_unknown_severities', []))})"
               if unknown else "")
            + ")"
            + (f"; {_e(unknown_status)} with unrecognised status "
               f"({', '.join(_e(s) for s in d.get('unknown_statuses', []))}), "
               "treated as potentially open and gated below READY"
               if unknown_status else "")
            + ". "
            "By severity: " + _e(", ".join(f"{k} {v}" for k, v in d["by_severity"].items()))
            + ". By status: " + _e(", ".join(f"{k} {v}" for k, v in d["by_status"].items()))
            + ".</p>"
        )

        def defect_rows(rows):
            return [[f"<code>{_e(x['defect_id'])}</code>", _e(x["title"]),
                     _e(x["severity"] + (f" (supplied: {x['severity_raw']})"
                                         if x.get("severity_raw") else "")),
                     _e(x["status"] + (f" (supplied: {x['status_raw']})"
                                       if x.get("status_raw") else "")),
                     _e(x["requirement_id"] or "—")]
                    for x in rows]

        if d["open_defects"]:
            parts.append(_table(
                "Open defects, most severe first.",
                ["ID", "Title", "Severity", "Status", "Requirement"],
                defect_rows(d["open_defects"]),
            ))
        if d.get("unknown_status_defects"):
            parts.append(_table(
                "Defects with unrecognised status, most severe first — "
                "neither counted open nor assumed closed; gated as "
                "potentially open (rule G2).",
                ["ID", "Title", "Severity", "Status", "Requirement"],
                defect_rows(d["unknown_status_defects"]),
            ))

    parts.append("<h2>Requirements traceability</h2>")
    if metrics["traceability"] is None:
        parts.append("<p>No traceability file was supplied.</p>")
    else:
        t = metrics["traceability"]
        parts.append(
            f"<p>Coverage {_e(_pct(t['coverage']))}: "
            f"{_e(len(t['covered_passing']))} of {_e(t['total_requirements'])} requirements "
            "have at least one passing mapped test in the latest run.</p>"
        )
        parts.append(_table(
            "Requirement states in the latest run.",
            ["Requirement", "Title", "State", "Mapped tests", "Unresolved mappings"],
            [[f"<code>{_e(r['requirement_id'])}</code>", _e(r["title"] or "—"),
              _e(r["state"].replace("_", " ")),
              "<br>".join(f"<code>{_e(x)}</code>" for x in r["mapped_test_ids"]),
              "<br>".join(f"<code>{_e(x)}</code>" for x in r["unresolved_test_ids"]) or "—"]
             for r in t["requirements"]],
        ))

    parts.extend(_history_sections(report, metrics))

    parts.append("<h2>Input problems</h2>")
    if report["input_errors"]:
        parts.append(_table(
            "Row/element-level problems collected during ingestion. "
            "Affected rows were skipped, except defects with unrecognised "
            "severity or status, kept as 'unknown' and gated — never guessed.",
            ["Source", "Location", "Problem"],
            [[f"<code>{_e(p['source'])}</code>", _e(p["location"]), _e(p["message"])]
             for p in report["input_errors"]],
        ))
    else:
        parts.append("<p>None — all supplied evidence parsed cleanly.</p>")

    parts.append(
        "<footer><p class=\"muted\">Generated by test-evidence-analytics from the "
        "evidence files listed in the JSON summary. This report contains only "
        "what the supplied evidence shows; it makes no claim beyond it.</p></footer>"
    )
    parts.append("</main></body></html>")
    return "\n".join(parts) + "\n"
