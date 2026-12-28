import contextlib
import io
import json
import unittest
from pathlib import Path

from helpers import TempDirMixin, junit_xml, write
from test_evidence_analytics.cli import main

PASSING = junit_xml([(f"C{i}", f"test_{i}", "passed", 0.1, "") for i in range(10)])
FAILING = junit_xml([("C", "test_ok", "passed", 0.1, ""),
                     ("C", "test_bad", "failed", 0.1, "boom")])


class CliTests(TempDirMixin, unittest.TestCase):
    def run_cli(self, argv):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = main(argv)
        return code, stdout.getvalue(), stderr.getvalue()

    def test_json_to_stdout_by_default(self):
        path = write(self.tmp, "run.xml", PASSING)
        code, out, _ = self.run_cli(["--junit", path])
        self.assertEqual(code, 0)
        report = json.loads(out)
        self.assertEqual(report["schema_version"], 1)
        self.assertEqual(report["metrics"]["latest_run"]["passed"], 10)
        # No defect/traceability evidence -> capped at CONDITIONAL.
        self.assertEqual(report["gate"]["verdict"], "CONDITIONAL")

    def test_writes_json_and_html_files_with_summary(self):
        path = write(self.tmp, "run.xml", PASSING)
        json_out = f"{self.tmp}/out/report.json"
        html_out = f"{self.tmp}/out/report.html"
        code, out, _ = self.run_cli(
            ["--junit", path, "--json-out", json_out, "--html-out", html_out])
        self.assertEqual(code, 0)
        self.assertIn("Verdict:", out)
        self.assertTrue(Path(json_out).exists())
        html = Path(html_out).read_text(encoding="utf-8")
        self.assertIn("Test evidence report", html)
        self.assertNotIn("<script", html)  # standalone: no JS dependency

    def test_fail_on_not_ready_exit_1_only_when_requested(self):
        path = write(self.tmp, "run.xml", FAILING)
        defects = write(self.tmp, "defects.csv",
                        "defect_id,title,severity,status\nD1,x,critical,open\n")
        trace = write(self.tmp, "trace.csv", "requirement_id,test_id\nREQ-1,C::test_ok\n")
        argv = ["--junit", path, "--defects", defects, "--traceability", trace]
        code, out, _ = self.run_cli(argv)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["gate"]["verdict"], "NOT READY")
        code, _, _ = self.run_cli(argv + ["--fail-on-not-ready"])
        self.assertEqual(code, 1)

    def test_missing_input_file_exit_2(self):
        code, _, err = self.run_cli(["--junit", f"{self.tmp}/nope.xml"])
        self.assertEqual(code, 2)
        self.assertIn("error:", err)

    def test_xxe_input_exit_2(self):
        path = write(self.tmp, "evil.xml",
                     '<!DOCTYPE x [<!ENTITY e SYSTEM "file:///etc/passwd">]>'
                     "<testsuites/>")
        code, _, err = self.run_cli(["--junit", path])
        self.assertEqual(code, 2)
        self.assertIn("rejected", err)

    def test_usage_error_exit_2(self):
        with self.assertRaises(SystemExit) as ctx:
            with contextlib.redirect_stderr(io.StringIO()):
                main([])  # --junit is required
        self.assertEqual(ctx.exception.code, 2)

    def test_verbose_logs_json_to_stderr(self):
        path = write(self.tmp, "run.xml", PASSING)
        code, _, err = self.run_cli(["--junit", path, "--verbose"])
        self.assertEqual(code, 0)
        lines = [json.loads(line) for line in err.strip().splitlines()]
        self.assertTrue(any(line["message"] == "gate evaluated" for line in lines))
        self.assertTrue(all("level" in line and "ts" in line for line in lines))

    def test_deterministic_output(self):
        path = write(self.tmp, "run.xml", PASSING)
        _, first, _ = self.run_cli(["--junit", path])
        _, second, _ = self.run_cli(["--junit", path])
        self.assertEqual(first, second)


class UnknownStatusSurfaceTests(TempDirMixin, unittest.TestCase):
    def test_unknown_status_in_json_and_html(self):
        path = write(self.tmp, "run.xml", PASSING)
        defects = write(self.tmp, "defects.csv",
                        "defect_id,title,severity,status\n"
                        "D1,Payments down,critical,pending\n")
        trace = write(self.tmp, "trace.csv",
                      "requirement_id,test_id\nREQ-1,C0::test_0\n")
        html_out = f"{self.tmp}/report.html"
        json_out = f"{self.tmp}/report.json"
        with contextlib.redirect_stdout(io.StringIO()):
            code = main(["--junit", path, "--defects", defects,
                         "--traceability", trace, "--html-out", html_out,
                         "--json-out", json_out])
        self.assertEqual(code, 0)
        report = json.loads(Path(json_out).read_text(encoding="utf-8"))
        self.assertEqual(report["gate"]["verdict"], "NOT READY")
        d = report["metrics"]["defects"]
        self.assertEqual(d["by_status"], {"unknown": 1})
        self.assertEqual(d["unknown_status"], 1)
        self.assertEqual(d["unknown_statuses"], ["pending"])
        html = Path(html_out).read_text(encoding="utf-8")
        self.assertIn("unknown status", html)
        self.assertIn("pending", html)
        self.assertIn("unrecognised status", html)


class HtmlEscapingTests(TempDirMixin, unittest.TestCase):
    def test_malicious_strings_are_escaped_everywhere(self):
        evil = '<script>alert("x")</script>'
        # XML-escape for the fixture file itself; the parser hands the raw
        # string back, and the HTML renderer must neutralise it.
        import xml.sax.saxutils as sax
        escaped = sax.escape(evil).replace('"', "&quot;")
        xml = junit_xml([("C", escaped, "failed", 0.1, escaped)])
        path = write(self.tmp, "run.xml", xml)
        defects = write(self.tmp, "defects.csv",
                        'defect_id,title,severity,status\nD1,"<img src=x onerror=alert(1)>",high,open\n')
        html_out = f"{self.tmp}/report.html"
        with contextlib.redirect_stdout(io.StringIO()):
            code = main(["--junit", path, "--defects", defects,
                         "--html-out", html_out])
        self.assertEqual(code, 0)
        html = Path(html_out).read_text(encoding="utf-8")
        self.assertNotIn("<script>alert", html)
        self.assertNotIn("<img src=x", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertIn("&lt;img", html)


if __name__ == "__main__":
    unittest.main()
