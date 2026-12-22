import contextlib
import io
import json
import unittest
from pathlib import Path

from helpers import TempDirMixin, junit_xml, make_evidence, make_run, write
from test_evidence_analytics.cli import main
from test_evidence_analytics.errors import InputErrorFatal
from test_evidence_analytics.gate import evaluate_gate
from test_evidence_analytics.config import GateConfig
from test_evidence_analytics.history import (
    append_entry, build_entry, compare_statuses, empty_history,
    gate_history, history_report, load_history, serialise_history,
    worst_statuses,
)
from test_evidence_analytics.metrics import compute_metrics, regression_vs_previous_run

RUN_A = junit_xml([("C", "test_ok", "passed", 0.1, ""),
                   ("C", "test_bad", "failed", 0.1, "boom"),
                   ("C", "test_gone", "passed", 0.1, "")])
RUN_B = junit_xml([("C", "test_ok", "failed", 0.1, "regressed"),
                   ("C", "test_bad", "passed", 0.1, ""),
                   ("C", "test_new", "failed", 0.1, "new and red")])


def entry_for(label, specs, verdict="CONDITIONAL"):
    evidence = make_evidence([make_run(label, specs)])
    metrics = compute_metrics(evidence)
    gate = evaluate_gate(metrics, GateConfig(), 0)
    gate = {**gate, "verdict": verdict}
    return build_entry(evidence, metrics, gate)


class CompareStatusesTests(unittest.TestCase):
    def test_classification(self):
        result = compare_statuses(
            {"a": "passed", "b": "failed", "c": "failed", "d": "passed",
             "e": "passed"},
            {"a": "failed", "b": "passed", "c": "error", "d": "skipped",
             "f": "failed"})
        self.assertEqual(result["new_failures"], ["a"])
        self.assertEqual(result["fixed"], ["b"])
        self.assertEqual(result["still_failing"], ["c"])
        self.assertEqual(result["newly_skipped"], ["d"])
        self.assertEqual(result["new_tests"], ["f"])
        self.assertEqual(result["new_tests_failing"], ["f"])
        self.assertEqual(result["removed_tests"], ["e"])

    def test_worst_status_wins_for_duplicates(self):
        run = make_run("r", [("C::t", "passed"), ("C::t", "error")])
        self.assertEqual(worst_statuses(run), {"C::t": "error"})

    def test_regression_vs_previous_run_needs_two_runs(self):
        self.assertIsNone(regression_vs_previous_run([make_run("a", [("t", "passed")])]))
        result = regression_vs_previous_run([
            make_run("a", [("t", "passed")]), make_run("b", [("t", "failed")])])
        self.assertEqual(result["new_failures"], ["t"])
        self.assertEqual(result["previous_run"], "a")


class HistoryFileTests(TempDirMixin, unittest.TestCase):
    def test_append_and_replace_same_label(self):
        history = empty_history()
        entry = entry_for("run-1", [("t", "passed")])
        self.assertEqual(append_entry(history, entry), "appended")
        self.assertEqual(append_entry(history, entry), "replaced")
        self.assertEqual(len(history["entries"]), 1)

    def test_round_trip_and_determinism(self):
        history = empty_history()
        append_entry(history, entry_for("run-1", [("t", "passed")]))
        path = write(self.tmp, "history.json", serialise_history(history))
        loaded = load_history(path)
        self.assertEqual(loaded["entries"][0]["entry_id"], "run-1")
        self.assertEqual(serialise_history(loaded), serialise_history(history))

    def test_missing_file_fatal_unless_appending(self):
        with self.assertRaises(InputErrorFatal):
            load_history(f"{self.tmp}/nope.json")
        self.assertEqual(load_history(f"{self.tmp}/nope.json",
                                      allow_missing=True)["entries"], [])

    def test_malformed_history_is_fatal_not_reset(self):
        for content in ("not json", '{"schema_version": 99, "entries": []}',
                        '{"schema_version": 1, "entries": [{"entry_id": "x"}]}'):
            path = write(self.tmp, "bad.json", content)
            with self.assertRaises(InputErrorFatal, msg=content):
                load_history(path)

    def test_duplicate_entry_ids_rejected(self):
        entry = entry_for("run-1", [("t", "passed")])
        path = write(self.tmp, "dup.json", serialise_history(
            {"schema_version": 1, "tool": "x", "entries": [entry, entry]}))
        with self.assertRaises(InputErrorFatal):
            load_history(path)


class HistoryReportTests(unittest.TestCase):
    def setUp(self):
        self.first = entry_for("run-1", [("a", "passed"), ("b", "failed")],
                               verdict="NOT READY")
        self.second = entry_for("run-2", [("a", "failed"), ("b", "passed")],
                                verdict="CONDITIONAL")

    def test_comparison_deltas_and_regression(self):
        history = empty_history()
        append_entry(history, self.first)
        report = history_report(history, self.second, appended=None)
        comparison = report["comparison_vs_previous"]
        self.assertEqual(comparison["baseline_entry"], "run-1")
        self.assertEqual(comparison["regression"]["new_failures"], ["a"])
        self.assertEqual(comparison["regression"]["fixed"], ["b"])
        self.assertTrue(comparison["deltas"]["verdict_changed"])

    def test_baseline_skips_current_entry_after_append(self):
        history = empty_history()
        append_entry(history, self.first)
        append_entry(history, self.second)
        report = history_report(history, self.second, appended="appended")
        self.assertEqual(report["comparison_vs_previous"]["baseline_entry"], "run-1")
        self.assertEqual(len(report["trend_deltas"]), 1)

    def test_gate_history_counts_streak_and_changes(self):
        result = gate_history([self.first, self.second, self.second])
        self.assertEqual(result["verdict_counts"]["NOT READY"], 1)
        self.assertEqual(result["current_verdict_streak"], 2)
        self.assertEqual(len(result["verdict_changes"]), 1)

    def test_limit_windows_trend(self):
        history = empty_history()
        for entry in (self.first, self.second,
                      entry_for("run-3", [("a", "passed")])):
            append_entry(history, entry)
        report = history_report(history, self.second, appended=None, limit=2)
        self.assertEqual(report["gate_history"]["entries"], 2)
        self.assertEqual(len(report["trend_deltas"]), 1)


class HistoryCliTests(TempDirMixin, unittest.TestCase):
    def run_cli(self, argv):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = main(argv)
        return code, stdout.getvalue(), stderr.getvalue()

    def test_append_then_compare_flow(self):
        run_a = write(self.tmp, "run-a.xml", RUN_A)
        run_b = write(self.tmp, "run-b.xml", RUN_B)
        history = f"{self.tmp}/history.json"
        code, out, _ = self.run_cli(
            ["--junit", run_a, "--history", history, "--append-history"])
        self.assertEqual(code, 0)
        report = json.loads(out)
        self.assertEqual(report["history"]["appended"], "appended")
        self.assertIsNone(report["history"]["comparison_vs_previous"])
        self.assertTrue(Path(history).exists())

        code, out, _ = self.run_cli(
            ["--junit", run_a, run_b, "--history", history, "--append-history",
             "--history-label", "release-2"])
        self.assertEqual(code, 0)
        report = json.loads(out)
        comparison = report["history"]["comparison_vs_previous"]
        self.assertEqual(comparison["regression"]["new_failures"], ["C::test_ok"])
        self.assertEqual(comparison["regression"]["fixed"], ["C::test_bad"])
        self.assertEqual(report["metrics"]["regression_vs_previous_run"]
                         ["new_tests_failing"], ["C::test_new"])
        stored = json.loads(Path(history).read_text())
        self.assertEqual([e["entry_id"] for e in stored["entries"]],
                         ["run-a", "release-2"])

    def test_history_without_append_does_not_write(self):
        run_a = write(self.tmp, "run-a.xml", RUN_A)
        history = f"{self.tmp}/history.json"
        code, _, err = self.run_cli(["--junit", run_a, "--history", history])
        self.assertEqual(code, 2)  # missing file, not appending
        self.assertFalse(Path(history).exists())

    def test_append_without_history_flag_exit_2(self):
        run_a = write(self.tmp, "run-a.xml", RUN_A)
        code, _, err = self.run_cli(["--junit", run_a, "--append-history"])
        self.assertEqual(code, 2)
        self.assertIn("--append-history requires --history", err)

    def test_html_has_history_and_regression_sections(self):
        run_a = write(self.tmp, "run-a.xml", RUN_A)
        run_b = write(self.tmp, "run-b.xml", RUN_B)
        history = f"{self.tmp}/history.json"
        html_out = f"{self.tmp}/report.html"
        self.run_cli(["--junit", run_a, "--history", history, "--append-history",
                      "--json-out", f"{self.tmp}/r.json"])
        code, _, _ = self.run_cli(
            ["--junit", run_a, run_b, "--history", history,
             "--html-out", html_out, "--json-out", f"{self.tmp}/r2.json"])
        self.assertEqual(code, 0)
        html = Path(html_out).read_text(encoding="utf-8")
        self.assertIn("Regression vs previous run", html)
        self.assertIn("Run history", html)
        self.assertIn("C::test_ok", html)

    def test_no_history_section_without_flag(self):
        run_a = write(self.tmp, "run-a.xml", RUN_A)
        code, out, _ = self.run_cli(["--junit", run_a])
        self.assertEqual(code, 0)
        self.assertIsNone(json.loads(out)["history"])


if __name__ == "__main__":
    unittest.main()
