import unittest

from helpers import TempDirMixin, junit_xml, write
from test_evidence_analytics.errors import InputErrorFatal
from test_evidence_analytics.ingest_csv import (
    parse_defects_csv,
    parse_traceability_csv,
)
from test_evidence_analytics.ingest_junit import parse_junit_file, parse_junit_files
from test_evidence_analytics.models import TestStatus


class JUnitIngestTests(TempDirMixin, unittest.TestCase):
    def test_parses_statuses_label_and_timestamp(self):
        path = write(self.tmp, "run-a.xml", junit_xml([
            ("pkg.Suite", "test_ok", "passed", 0.5, ""),
            ("pkg.Suite", "test_bad", "failed", 1.5, "nope"),
            ("pkg.Suite", "test_err", "error", 0.1, "kaboom"),
            ("pkg.Suite", "test_skip", "skipped", 0.0, "later"),
        ], suite_name="payments", timestamp="2026-12-20T09:16:00"))
        problems = []
        run = parse_junit_file(path, problems)
        self.assertEqual(problems, [])
        self.assertEqual(run.label, "run-a")  # file stem, not repeating suite name
        self.assertEqual(run.timestamp, "2026-12-20T09:16:00")
        self.assertEqual(run.suite_names, ("payments",))
        self.assertEqual([r.status for r in run.results],
                         [TestStatus.PASSED, TestStatus.FAILED,
                          TestStatus.ERROR, TestStatus.SKIPPED])
        self.assertEqual(run.results[0].test_id, "pkg.Suite::test_ok")

    def test_single_testsuite_root_accepted(self):
        path = write(self.tmp, "one.xml",
                     '<testsuite name="s"><testcase classname="C" name="t"/></testsuite>')
        run = parse_junit_file(path, [])
        self.assertEqual(len(run.results), 1)
        self.assertIsNone(run.timestamp)

    def test_xxe_doctype_rejected(self):
        path = write(self.tmp, "evil.xml",
                     '<?xml version="1.0"?><!DOCTYPE testsuites '
                     '[<!ENTITY xxe SYSTEM "file:///etc/passwd">]>'
                     '<testsuites><testsuite name="s">'
                     '<testcase classname="C" name="&xxe;"/></testsuite></testsuites>')
        with self.assertRaises(InputErrorFatal) as ctx:
            parse_junit_file(path, [])
        self.assertIn("DOCTYPE", str(ctx.exception))

    def test_billion_laughs_entity_rejected(self):
        path = write(self.tmp, "laughs.xml",
                     '<!DOCTYPE lolz [<!ENTITY lol "lol">]>'
                     '<testsuites><testsuite name="s"/></testsuites>')
        with self.assertRaises(InputErrorFatal):
            parse_junit_file(path, [])

    def test_malformed_xml_is_fatal_with_clear_message(self):
        path = write(self.tmp, "bad.xml", "<testsuites><testsuite")
        with self.assertRaises(InputErrorFatal) as ctx:
            parse_junit_file(path, [])
        self.assertIn("not well-formed", str(ctx.exception))

    def test_wrong_root_is_fatal(self):
        path = write(self.tmp, "bad.xml", "<html><body/></html>")
        with self.assertRaises(InputErrorFatal):
            parse_junit_file(path, [])

    def test_missing_file_is_fatal(self):
        with self.assertRaises(InputErrorFatal):
            parse_junit_file(f"{self.tmp}/nope.xml", [])

    def test_unnamed_testcase_and_bad_time_collected_not_fatal(self):
        path = write(self.tmp, "run.xml",
                     '<testsuite name="s">'
                     '<testcase classname="C"/>'
                     '<testcase classname="C" name="t" time="abc"/>'
                     "</testsuite>")
        problems = []
        run = parse_junit_file(path, problems)
        self.assertEqual(len(run.results), 1)
        self.assertEqual(run.results[0].duration_seconds, 0.0)
        self.assertEqual(len(problems), 2)

    def test_duplicate_file_stems_disambiguated(self):
        import pathlib
        sub = pathlib.Path(self.tmp) / "sub"
        sub.mkdir()
        a = write(self.tmp, "run.xml", junit_xml([("C", "t", "passed", 0.1, "")]))
        b = write(str(sub), "run.xml", junit_xml([("C", "t", "passed", 0.1, "")]))
        runs = parse_junit_files([a, b], [])
        self.assertEqual([r.label for r in runs], ["run", "run (2)"])


class CsvIngestTests(TempDirMixin, unittest.TestCase):
    def test_defects_happy_path_and_normalisation(self):
        path = write(self.tmp, "defects.csv",
                     "defect_id,title,severity,status,requirement_id\n"
                     "D1,Broken thing,HIGH,In Progress,REQ-1\n"
                     "D2,Other,low,closed,\n")
        problems = []
        defects = parse_defects_csv(path, problems)
        self.assertEqual(problems, [])
        self.assertEqual(defects[0].severity, "high")
        self.assertEqual(defects[0].status, "in_progress")
        self.assertTrue(defects[0].is_open)
        self.assertFalse(defects[1].is_open)

    def test_defect_bad_rows_collected_good_rows_kept(self):
        path = write(self.tmp, "defects.csv",
                     "defect_id,title,severity,status\n"
                     "D1,Ok,high,open\n"
                     "D2,Bad severity,blocker,open\n"
                     "D3,Bad status,low,pending\n"
                     "D1,Duplicate,low,open\n"
                     ",No id,low,open\n")
        problems = []
        defects = parse_defects_csv(path, problems)
        self.assertEqual([d.defect_id for d in defects], ["D1"])
        self.assertEqual(len(problems), 4)
        self.assertTrue(all(p.source == path for p in problems))

    def test_missing_header_column_is_fatal(self):
        path = write(self.tmp, "defects.csv", "id,title\nD1,x\n")
        with self.assertRaises(InputErrorFatal) as ctx:
            parse_defects_csv(path, [])
        self.assertIn("missing required column", str(ctx.exception))

    def test_empty_csv_is_fatal(self):
        path = write(self.tmp, "defects.csv", "")
        with self.assertRaises(InputErrorFatal):
            parse_defects_csv(path, [])

    def test_traceability_duplicates_and_conflicting_titles(self):
        path = write(self.tmp, "trace.csv",
                     "requirement_id,requirement_title,test_id\n"
                     "REQ-1,First title,C::t1\n"
                     "REQ-1,First title,C::t1\n"
                     "REQ-1,Different title,C::t2\n"
                     "REQ-2,,C::t3\n")
        problems = []
        mappings = parse_traceability_csv(path, problems)
        self.assertEqual(len(mappings), 3)
        self.assertEqual(len(problems), 2)
        self.assertEqual(mappings[1].requirement_title, "First title")


if __name__ == "__main__":
    unittest.main()
