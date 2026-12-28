import unittest

from helpers import make_evidence, make_run
from test_evidence_analytics.metrics import defect_metrics, traceability_metrics
from test_evidence_analytics.models import Defect, TraceMapping


class TraceabilityTests(unittest.TestCase):
    def setUp(self):
        self.run = make_run("r1", [
            ("pkg.Suite::test_ok", "passed"),
            ("pkg.Suite::test_bad", "failed"),
            ("pkg.Suite::test_skip", "skipped"),
        ])

    def metrics(self, mappings):
        return traceability_metrics(make_evidence([self.run], traceability=mappings))

    def test_coverage_states(self):
        result = self.metrics([
            TraceMapping("REQ-1", "covered", "pkg.Suite::test_ok"),
            TraceMapping("REQ-2", "failing", "pkg.Suite::test_bad"),
            TraceMapping("REQ-3", "skipped", "pkg.Suite::test_skip"),
            TraceMapping("REQ-4", "missing", "pkg.Suite::test_absent"),
        ])
        self.assertEqual(result["covered_passing"], ["REQ-1"])
        self.assertEqual(result["failing_only"], ["REQ-2"])
        self.assertEqual(result["skipped_only"], ["REQ-3"])
        self.assertEqual(result["uncovered"], ["REQ-4"])
        self.assertAlmostEqual(result["coverage"], 0.25)

    def test_one_passing_mapped_test_covers_requirement(self):
        result = self.metrics([
            TraceMapping("REQ-1", "", "pkg.Suite::test_bad"),
            TraceMapping("REQ-1", "", "pkg.Suite::test_ok"),
        ])
        self.assertEqual(result["covered_passing"], ["REQ-1"])
        self.assertEqual(result["failing_only"], [])

    def test_bare_name_mapping_resolves_when_unique(self):
        result = self.metrics([TraceMapping("REQ-1", "", "test_ok")])
        self.assertEqual(result["covered_passing"], ["REQ-1"])

    def test_ambiguous_bare_name_does_not_resolve(self):
        run = make_run("r1", [("a.Suite::test_x", "passed"),
                              ("b.Suite::test_x", "passed")])
        result = traceability_metrics(
            make_evidence([run], traceability=[TraceMapping("REQ-1", "", "test_x")]))
        self.assertEqual(result["uncovered"], ["REQ-1"])
        self.assertEqual(result["requirements"][0]["unresolved_test_ids"], ["test_x"])

    def test_no_traceability_supplied_is_none_not_zero(self):
        self.assertIsNone(traceability_metrics(make_evidence([self.run])))

    def test_empty_traceability_coverage_is_none(self):
        result = self.metrics([])
        self.assertEqual(result["total_requirements"], 0)
        self.assertIsNone(result["coverage"])


class DefectMetricsTests(unittest.TestCase):
    def test_counts_and_open_definition(self):
        defects = [
            Defect("D1", "a", "critical", "open"),
            Defect("D2", "b", "high", "in_progress"),
            Defect("D3", "c", "high", "resolved"),
            Defect("D4", "d", "low", "closed"),
            Defect("D5", "e", "medium", "reopened"),
        ]
        result = defect_metrics(make_evidence([make_run("r1", [])], defects=defects))
        self.assertEqual(result["total"], 5)
        self.assertEqual(result["open_total"], 3)
        self.assertEqual(result["open_critical"], 1)
        self.assertEqual(result["open_high"], 1)
        self.assertEqual([d["defect_id"] for d in result["open_defects"]],
                         ["D1", "D2", "D5"])  # severity order

    def test_unknown_severity_bucketed_counted_and_sorted(self):
        defects = [
            Defect("D1", "a", "high", "open"),
            Defect("D2", "b", "unknown", "open", severity_raw="weird"),
            Defect("D3", "c", "critical", "open"),
            Defect("D4", "d", "unknown", "closed", severity_raw="odd"),
        ]
        result = defect_metrics(make_evidence([make_run("r1", [])], defects=defects))
        self.assertEqual(result["by_severity"]["unknown"], 2)
        self.assertEqual(sum(result["by_severity"].values()), result["total"])
        self.assertEqual(result["open_unknown_severity"], 1)
        self.assertEqual(result["open_unknown_severities"], ["weird"])
        self.assertEqual(result["open_unknown_defect_ids"], ["D2"])
        # Unknown surfaces just below known critical, above high.
        self.assertEqual([d["defect_id"] for d in result["open_defects"]],
                         ["D3", "D2", "D1"])
        self.assertEqual(result["open_defects"][1]["severity_raw"], "weird")

    def test_no_defects_supplied_is_none(self):
        self.assertIsNone(defect_metrics(make_evidence([make_run("r1", [])])))


if __name__ == "__main__":
    unittest.main()
