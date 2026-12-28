import unittest

from helpers import TempDirMixin, junit_xml, write
from test_evidence_analytics.config import GateConfig
from test_evidence_analytics.errors import InputErrorFatal
from test_evidence_analytics.gate import evaluate_gate
from test_evidence_analytics.metrics import compute_metrics
from test_evidence_analytics.models import Evidence, TraceMapping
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

    def test_nested_testsuite_failure_counted_once_and_gates(self):
        # Regression: a failing test in a nested suite used to be
        # invisible, yielding 100% pass / READY. Parent aggregates
        # already include the nested child and must not double-count.
        path = write(self.tmp, "nested.xml",
                     '<testsuites tests="2" failures="1">'
                     '<testsuite name="outer" tests="2" failures="1">'
                     '<testcase classname="C" name="ok"/>'
                     '<testsuite name="inner" tests="1" failures="1">'
                     '<testcase classname="C" name="bad">'
                     '<failure message="boom"/></testcase>'
                     "</testsuite></testsuite></testsuites>")
        problems = []
        run = parse_junit_file(path, problems)
        self.assertEqual(problems, [])
        self.assertEqual([(r.name, r.status) for r in run.results],
                         [("ok", TestStatus.PASSED), ("bad", TestStatus.FAILED)])
        self.assertEqual(run.suite_names, ("outer", "inner"))
        evidence = Evidence(runs=[run], defects=[],
                            traceability=[TraceMapping("REQ-1", "", "C::ok")],
                            problems=problems)
        metrics = compute_metrics(evidence)
        self.assertEqual(metrics["latest_run"]["failed"], 1)
        self.assertEqual(metrics["latest_run"]["pass_rate"], 0.5)
        gate = evaluate_gate(metrics, GateConfig(), len(problems))
        self.assertNotEqual(gate["verdict"], "READY")
        self.assertEqual(gate["verdict"], "NOT READY")

    def test_deeply_nested_and_wrapped_suites_each_testcase_once(self):
        path = write(self.tmp, "deep.xml",
                     '<testsuite name="root" tests="99" failures="99">'
                     '<testcase classname="C" name="a"/>'
                     "<testsuites>"
                     '<testsuite name="mid" tests="99">'
                     '<testcase classname="C" name="b"/>'
                     '<testsuite name="leaf">'
                     '<testcase classname="C" name="c">'
                     '<error message="x"/></testcase>'
                     "</testsuite></testsuite></testsuites>"
                     '<testcase classname="C" name="d"/>'
                     "</testsuite>")
        run = parse_junit_file(path, [])
        self.assertEqual([r.name for r in run.results], ["a", "b", "c", "d"])
        self.assertEqual(run.suite_names, ("root", "mid", "leaf"))
        self.assertEqual(run.results[2].status, TestStatus.ERROR)

    def test_default_namespace_parses_identically(self):
        path = write(self.tmp, "ns.xml",
                     '<testsuites xmlns="urn:example:junit">'
                     '<testsuite name="s" timestamp="2026-12-20T09:16:00">'
                     '<testcase classname="C" name="ok"/>'
                     '<testcase classname="C" name="bad">'
                     '<failure type="AssertionError" message="boom"/></testcase>'
                     '<testcase classname="C" name="err">'
                     '<error message="kaboom"/></testcase>'
                     '<testcase classname="C" name="skip">'
                     '<skipped message="later"/></testcase>'
                     "</testsuite></testsuites>")
        problems = []
        run = parse_junit_file(path, problems)
        self.assertEqual(problems, [])
        self.assertEqual(run.suite_names, ("s",))
        self.assertEqual(run.timestamp, "2026-12-20T09:16:00")
        self.assertEqual([(r.name, r.status) for r in run.results],
                         [("ok", TestStatus.PASSED), ("bad", TestStatus.FAILED),
                          ("err", TestStatus.ERROR), ("skip", TestStatus.SKIPPED)])
        self.assertEqual(run.results[1].failure_type, "AssertionError")
        self.assertEqual(run.results[1].failure_message, "boom")

    def test_prefixed_namespace_parses_identically(self):
        path = write(self.tmp, "prefixed.xml",
                     '<j:testsuites xmlns:j="urn:example:junit">'
                     '<j:testsuite name="s">'
                     '<j:testcase classname="C" name="ok"/>'
                     '<j:testcase classname="C" name="bad">'
                     '<j:failure message="boom"/></j:testcase>'
                     '<j:testcase classname="C" name="err">'
                     '<j:error message="kaboom"/></j:testcase>'
                     '<j:testcase classname="C" name="skip">'
                     '<j:skipped/></j:testcase>'
                     "</j:testsuite></j:testsuites>")
        problems = []
        run = parse_junit_file(path, problems)
        self.assertEqual(problems, [])
        self.assertEqual(run.suite_names, ("s",))
        self.assertEqual([(r.name, r.status) for r in run.results],
                         [("ok", TestStatus.PASSED), ("bad", TestStatus.FAILED),
                          ("err", TestStatus.ERROR), ("skip", TestStatus.SKIPPED)])

    def test_nested_namespaced_failure_counted_once_and_gates(self):
        # Regression shape: nested + namespaced failing test must not
        # vanish into 100% pass / READY.
        path = write(self.tmp, "nested-ns.xml",
                     '<testsuites xmlns="urn:example:junit" tests="2" failures="1">'
                     '<testsuite name="outer" tests="2" failures="1">'
                     '<testcase classname="C" name="ok"/>'
                     '<testsuite name="inner" tests="1" failures="1">'
                     '<testcase classname="C" name="bad">'
                     '<failure message="boom"/></testcase>'
                     "</testsuite></testsuite></testsuites>")
        problems = []
        run = parse_junit_file(path, problems)
        self.assertEqual(problems, [])
        self.assertEqual([(r.name, r.status) for r in run.results],
                         [("ok", TestStatus.PASSED), ("bad", TestStatus.FAILED)])
        self.assertEqual(run.suite_names, ("outer", "inner"))
        evidence = Evidence(runs=[run], defects=[],
                            traceability=[TraceMapping("REQ-1", "", "C::ok")],
                            problems=problems)
        metrics = compute_metrics(evidence)
        self.assertEqual(metrics["latest_run"]["failed"], 1)
        gate = evaluate_gate(metrics, GateConfig(), len(problems))
        self.assertEqual(gate["verdict"], "NOT READY")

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
                     "D2,Blocker alias,blocker,open\n"
                     "D3,Bad status,low,pending\n"
                     "D1,Duplicate,low,open\n"
                     ",No id,low,open\n")
        problems = []
        defects = parse_defects_csv(path, problems)
        # "blocker" is a recognised alias for critical, not a bad row;
        # "pending" is an unrecognised status, kept as unknown (below),
        # not skipped. Only the duplicate and id-less rows are skipped.
        self.assertEqual([d.defect_id for d in defects], ["D1", "D2", "D3"])
        self.assertEqual(defects[1].severity, "critical")
        self.assertEqual(defects[2].status, "unknown")
        self.assertEqual(defects[2].status_raw, "pending")
        self.assertEqual(len(problems), 3)
        self.assertTrue(all(p.source == path for p in problems))

    def test_blocker_alias_is_open_critical_and_not_ready(self):
        # Regression: severity "blocker" used to be skipped, so the
        # gate reported "0 critical defects" for an open blocker.
        junit = write(self.tmp, "run.xml", junit_xml(
            [("C", f"t{i}", "passed", 0.1, "") for i in range(20)]))
        path = write(self.tmp, "defects.csv",
                     "defect_id,title,severity,status\n"
                     "D1,Payments down,blocker,open\n")
        problems = []
        run = parse_junit_file(junit, problems)
        defects = parse_defects_csv(path, problems)
        self.assertEqual(problems, [])
        self.assertEqual(defects[0].severity, "critical")
        self.assertEqual(defects[0].severity_raw, "blocker")
        evidence = Evidence(runs=[run], defects=defects,
                            traceability=[TraceMapping("REQ-1", "", "C::t0")],
                            problems=problems)
        metrics = compute_metrics(evidence)
        self.assertEqual(metrics["defects"]["open_critical"], 1)
        gate = evaluate_gate(metrics, GateConfig(), len(problems))
        self.assertEqual(gate["verdict"], "NOT READY")
        g2 = next(r for r in gate["rules"] if r["rule_id"] == "G2")
        self.assertEqual(g2["outcome"], "fail")

    def test_severity_aliases_mapped(self):
        cases = {
            "BLOCKER": "critical", "major": "high", "normal": "medium",
            "moderate": "medium", "minor": "low", "trivial": "low",
            "sev1": "critical", "Sev-2": "high", "sev 3": "medium",
            "SEV4": "low", "P0": "critical", "p1": "high",
            "P2": "medium", "p3": "low",
            "critical": "critical", "High": "high",
        }
        rows = "".join(f"D{i},x,{label},open\n"
                       for i, label in enumerate(cases))
        path = write(self.tmp, "defects.csv",
                     "defect_id,title,severity,status\n" + rows)
        problems = []
        defects = parse_defects_csv(path, problems)
        self.assertEqual(problems, [])
        self.assertEqual([d.severity for d in defects], list(cases.values()))

    def test_unknown_open_severity_kept_named_and_caps_verdict(self):
        # Regression: an unrecognised open severity must never vanish
        # into "0 critical defects" / READY.
        junit = write(self.tmp, "run.xml", junit_xml(
            [("C", f"t{i}", "passed", 0.1, "") for i in range(20)]))
        path = write(self.tmp, "defects.csv",
                     "defect_id,title,severity,status\n"
                     "D1,Mystery defect,weird,open\n")
        problems = []
        run = parse_junit_file(junit, problems)
        defects = parse_defects_csv(path, problems)
        self.assertEqual(len(defects), 1)  # kept, not skipped
        self.assertEqual(defects[0].severity, "unknown")
        self.assertEqual(defects[0].severity_raw, "weird")
        self.assertEqual(len(problems), 1)
        self.assertIn("weird", problems[0].message)
        self.assertIn("D1", problems[0].message)
        evidence = Evidence(runs=[run], defects=defects,
                            traceability=[TraceMapping("REQ-1", "", "C::t0")],
                            problems=problems)
        metrics = compute_metrics(evidence)
        self.assertEqual(metrics["defects"]["open_critical"], 0)
        self.assertEqual(metrics["defects"]["open_unknown_severity"], 1)
        self.assertEqual(metrics["defects"]["open_unknown_severities"], ["weird"])
        # Cap must come from G2 itself, not only the G8 input warning:
        # evaluate with an input-problem count of 0.
        gate = evaluate_gate(metrics, GateConfig(), 0)
        self.assertEqual(gate["verdict"], "CONDITIONAL")
        g2 = next(r for r in gate["rules"] if r["rule_id"] == "G2")
        self.assertEqual(g2["outcome"], "warn")
        self.assertIn("weird", g2["reason"])
        self.assertIn("capped below READY", g2["reason"])

    def test_status_aliases_mapped_both_sides(self):
        # label -> (canonical status, counts as open)
        cases = {
            "open": ("open", True), "New": ("open", True),
            "TRIAGED": ("open", True), "In-Progress": ("in_progress", True),
            "in_progress": ("in_progress", True),
            "In Progress": ("in_progress", True),
            "Reopened": ("reopened", True),
            "resolved": ("resolved", False), "Fixed": ("resolved", False),
            "closed": ("closed", False), "Verified": ("closed", False),
            "DONE": ("closed", False), "wontfix": ("closed", False),
            "Won't Fix": ("closed", False),
            "won\u2019t-fix": ("closed", False),
            "Duplicate": ("closed", False), "Invalid": ("closed", False),
        }
        rows = "".join(f'D{i},x,low,"{label}"\n'
                       for i, label in enumerate(cases))
        path = write(self.tmp, "defects.csv",
                     "defect_id,title,severity,status\n" + rows)
        problems = []
        defects = parse_defects_csv(path, problems)
        self.assertEqual(problems, [])
        self.assertEqual([(d.status, d.is_open) for d in defects],
                         list(cases.values()))
        # Supplied alias label preserved for audit; canonical as-is.
        self.assertEqual(defects[1].status_raw, "New")
        self.assertEqual(defects[0].status_raw, "")

    def test_known_statuses_unchanged(self):
        path = write(self.tmp, "defects.csv",
                     "defect_id,title,severity,status\n"
                     "D1,x,low,open\nD2,x,low,in_progress\n"
                     "D3,x,low,reopened\nD4,x,low,resolved\n"
                     "D5,x,low,closed\n")
        problems = []
        defects = parse_defects_csv(path, problems)
        self.assertEqual(problems, [])
        self.assertEqual([d.status for d in defects],
                         ["open", "in_progress", "reopened",
                          "resolved", "closed"])
        self.assertEqual([d.is_open for d in defects],
                         [True, True, True, False, False])
        self.assertTrue(all(d.status_raw == "" for d in defects))

    def _gate_for_defects(self, defects_csv):
        junit = write(self.tmp, "run.xml", junit_xml(
            [("C", f"t{i}", "passed", 0.1, "") for i in range(20)]))
        path = write(self.tmp, "defects.csv", defects_csv)
        problems = []
        run = parse_junit_file(junit, problems)
        defects = parse_defects_csv(path, problems)
        evidence = Evidence(runs=[run], defects=defects,
                            traceability=[TraceMapping("REQ-1", "", "C::t0")],
                            problems=problems)
        metrics = compute_metrics(evidence)
        # Input-problem count 0: any cap must come from G2 itself,
        # not only the G8 input-quality warning.
        return defects, problems, metrics, evaluate_gate(
            metrics, GateConfig(), 0)

    def test_unknown_status_kept_named_and_caps_verdict(self):
        # Regression: an unrecognised status used to skip the row, so
        # a possibly-open defect vanished from the gate's view.
        defects, problems, metrics, gate = self._gate_for_defects(
            "defect_id,title,severity,status\n"
            "D1,Mystery defect,low,pending\n")
        self.assertEqual(len(defects), 1)  # kept, not skipped
        self.assertEqual(defects[0].status, "unknown")
        self.assertEqual(defects[0].status_raw, "pending")
        self.assertFalse(defects[0].is_open)  # not known-open either
        self.assertEqual(len(problems), 1)
        self.assertIn("pending", problems[0].message)
        self.assertIn("D1", problems[0].message)
        d = metrics["defects"]
        self.assertEqual(d["total"], 1)
        self.assertEqual(d["by_status"], {"unknown": 1})
        self.assertEqual(d["open_total"], 0)
        self.assertEqual(d["unknown_status"], 1)
        self.assertEqual(d["unknown_statuses"], ["pending"])
        self.assertEqual(d["unknown_status_defect_ids"], ["D1"])
        self.assertEqual(d["unknown_status_critical"], 0)
        self.assertEqual([x["defect_id"] for x in d["unknown_status_defects"]],
                         ["D1"])
        self.assertEqual(gate["verdict"], "CONDITIONAL")
        g2 = next(r for r in gate["rules"] if r["rule_id"] == "G2")
        self.assertEqual(g2["outcome"], "warn")
        self.assertIn("pending", g2["reason"])
        self.assertIn("capped below READY", g2["reason"])

    def test_critical_unknown_status_is_not_ready(self):
        # A critical defect whose status is unrecognised might still
        # be open: counted as potentially open against G2, so it can
        # never yield READY (here: NOT READY at the default maximum 0).
        defects, problems, metrics, gate = self._gate_for_defects(
            "defect_id,title,severity,status\n"
            "D1,Payments down,critical,pending\n")
        self.assertEqual(len(defects), 1)
        self.assertEqual(len(problems), 1)
        d = metrics["defects"]
        self.assertEqual(d["open_critical"], 0)  # not known-open...
        self.assertEqual(d["unknown_status_critical"], 1)
        self.assertEqual(d["unknown_status_critical_defect_ids"], ["D1"])
        self.assertNotEqual(gate["verdict"], "READY")
        self.assertEqual(gate["verdict"], "NOT READY")
        g2 = next(r for r in gate["rules"] if r["rule_id"] == "G2")
        self.assertEqual(g2["outcome"], "fail")
        self.assertEqual(g2["observed"], 1)  # potentially-open criticals
        self.assertIn("potentially open", g2["reason"])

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
