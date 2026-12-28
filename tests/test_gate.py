import unittest

from helpers import make_evidence, make_run
from test_evidence_analytics.config import GateConfig
from test_evidence_analytics.gate import evaluate_gate
from test_evidence_analytics.metrics import compute_metrics
from test_evidence_analytics.models import Defect, TraceMapping


def verdict_for(runs, defects=None, traceability=None, config=None, problems=0):
    metrics = compute_metrics(make_evidence(runs, defects, traceability))
    return evaluate_gate(metrics, config or GateConfig(), problems)


def passing_run(label="r1", count=20):
    return make_run(label, [(f"t{i}", "passed") for i in range(count)])


FULL_TRACE = [TraceMapping("REQ-1", "req", "t0")]
NO_DEFECTS = []


class VerdictTests(unittest.TestCase):
    def test_ready_when_everything_passes(self):
        gate = verdict_for([passing_run()], defects=NO_DEFECTS, traceability=FULL_TRACE)
        self.assertEqual(gate["verdict"], "READY")
        self.assertTrue(all(r["reason"] for r in gate["rules"]))

    def test_conditional_on_open_high_defect(self):
        defects = [Defect("D1", "x", "high", "open")]
        gate = verdict_for([passing_run()], defects=defects, traceability=FULL_TRACE)
        self.assertEqual(gate["verdict"], "CONDITIONAL")
        rule = next(r for r in gate["rules"] if r["rule_id"] == "G3")
        self.assertEqual(rule["outcome"], "warn")

    def test_not_ready_on_open_critical_defect(self):
        defects = [Defect("D1", "x", "critical", "reopened")]
        gate = verdict_for([passing_run()], defects=defects, traceability=FULL_TRACE)
        self.assertEqual(gate["verdict"], "NOT READY")

    def test_unknown_open_severity_caps_below_ready(self):
        # Even a directly-constructed non-canonical severity (bypassing
        # CSV ingestion) must not read as "0 critical" / READY.
        defects = [Defect("D9", "x", "weird", "open")]
        gate = verdict_for([passing_run()], defects=defects,
                           traceability=FULL_TRACE)
        self.assertEqual(gate["verdict"], "CONDITIONAL")
        g2 = next(r for r in gate["rules"] if r["rule_id"] == "G2")
        self.assertEqual(g2["outcome"], "warn")
        self.assertIn("weird", g2["reason"])
        self.assertIn("D9", g2["reason"])

    def test_unknown_closed_severity_does_not_cap_via_g2(self):
        defects = [Defect("D9", "x", "unknown", "closed", severity_raw="weird")]
        gate = verdict_for([passing_run()], defects=defects,
                           traceability=FULL_TRACE)
        self.assertEqual(gate["verdict"], "READY")
        g2 = next(r for r in gate["rules"] if r["rule_id"] == "G2")
        self.assertEqual(g2["outcome"], "pass")

    def test_unknown_status_caps_below_ready(self):
        # Directly-constructed non-canonical status (bypassing CSV
        # ingestion) must not read as closed / READY.
        defects = [Defect("D9", "x", "low", "pending")]
        gate = verdict_for([passing_run()], defects=defects,
                           traceability=FULL_TRACE)
        self.assertEqual(gate["verdict"], "CONDITIONAL")
        g2 = next(r for r in gate["rules"] if r["rule_id"] == "G2")
        self.assertEqual(g2["outcome"], "warn")
        self.assertIn("pending", g2["reason"])
        self.assertIn("D9", g2["reason"])

    def test_critical_unknown_status_not_ready(self):
        defects = [Defect("D9", "x", "critical", "unknown",
                          status_raw="pending")]
        gate = verdict_for([passing_run()], defects=defects,
                           traceability=FULL_TRACE)
        self.assertEqual(gate["verdict"], "NOT READY")
        g2 = next(r for r in gate["rules"] if r["rule_id"] == "G2")
        self.assertEqual(g2["outcome"], "fail")

    def test_not_ready_on_low_pass_rate(self):
        run = make_run("r1", [("a", "passed"), ("b", "failed"), ("c", "failed")])
        gate = verdict_for([run], defects=NO_DEFECTS, traceability=[TraceMapping("R", "", "a")])
        self.assertEqual(gate["verdict"], "NOT READY")
        self.assertEqual(next(r for r in gate["rules"] if r["rule_id"] == "G1")["outcome"],
                         "fail")

    def test_missing_evidence_caps_at_conditional_by_default(self):
        gate = verdict_for([passing_run()])  # no defects, no traceability
        self.assertEqual(gate["verdict"], "CONDITIONAL")

    def test_missing_evidence_allowed_when_configured(self):
        config = GateConfig(require_defect_evidence=False,
                            require_traceability_evidence=False)
        gate = verdict_for([passing_run()], config=config)
        self.assertEqual(gate["verdict"], "READY")
        outcomes = {r["rule_id"]: r["outcome"] for r in gate["rules"]}
        self.assertEqual(outcomes["G2"], "not_evaluated")

    def test_all_skipped_latest_run_is_not_ready(self):
        run = make_run("r1", [("a", "skipped")])
        gate = verdict_for([run], defects=NO_DEFECTS, traceability=FULL_TRACE)
        self.assertEqual(gate["verdict"], "NOT READY")

    def test_input_problems_warn(self):
        gate = verdict_for([passing_run()], defects=NO_DEFECTS,
                           traceability=FULL_TRACE, problems=2)
        self.assertEqual(gate["verdict"], "CONDITIONAL")
        self.assertEqual(next(r for r in gate["rules"] if r["rule_id"] == "G8")["observed"], 2)

    def test_pass_rate_drop_warns(self):
        runs = [passing_run("r1", 20),
                make_run("r2", [(f"t{i}", "passed") for i in range(18)]
                         + [("x", "failed"), ("y", "failed")])]
        gate = verdict_for(runs, defects=NO_DEFECTS, traceability=FULL_TRACE)
        rule = next(r for r in gate["rules"] if r["rule_id"] == "G7")
        self.assertEqual(rule["outcome"], "warn")  # 100% -> 90% drop

    def test_too_many_flaky_fails(self):
        runs = [make_run("r1", [(f"t{i}", "passed") for i in range(10)]),
                make_run("r2", [(f"t{i}", "failed" if i < 3 else "passed")
                                for i in range(10)])]
        gate = verdict_for(runs, defects=NO_DEFECTS, traceability=FULL_TRACE)
        rule = next(r for r in gate["rules"] if r["rule_id"] == "G5")
        self.assertEqual(rule["outcome"], "fail")


if __name__ == "__main__":
    unittest.main()
