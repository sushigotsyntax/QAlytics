import unittest

from helpers import make_evidence, make_run
from test_evidence_analytics.metrics import (
    compute_metrics,
    failure_clusters,
    flaky_tests,
    normalise_message,
    per_run_metrics,
)


class PassRateTests(unittest.TestCase):
    def test_skipped_excluded_from_denominator(self):
        run = make_run("r1", [("a", "passed"), ("b", "passed"),
                              ("c", "failed"), ("d", "skipped"), ("e", "skipped")])
        metrics = per_run_metrics([run])[0]
        self.assertEqual(metrics["total"], 5)
        self.assertEqual(metrics["executed"], 3)
        self.assertAlmostEqual(metrics["pass_rate"], 2 / 3)
        self.assertAlmostEqual(metrics["skipped_ratio"], 2 / 5)

    def test_error_counts_against_pass_rate(self):
        run = make_run("r1", [("a", "passed"), ("b", "error")])
        self.assertAlmostEqual(per_run_metrics([run])[0]["pass_rate"], 0.5)

    def test_all_skipped_pass_rate_is_none_not_zero_or_hundred(self):
        run = make_run("r1", [("a", "skipped"), ("b", "skipped")])
        self.assertIsNone(per_run_metrics([run])[0]["pass_rate"])

    def test_empty_run(self):
        metrics = per_run_metrics([make_run("r1", [])])[0]
        self.assertIsNone(metrics["pass_rate"])
        self.assertIsNone(metrics["skipped_ratio"])


class FlakyTests(unittest.TestCase):
    def test_pass_then_fail_across_runs_is_flaky(self):
        runs = [make_run("r1", [("a", "passed"), ("b", "passed")]),
                make_run("r2", [("a", "failed"), ("b", "passed")])]
        flaky = flaky_tests(runs)
        self.assertEqual([f["test_id"] for f in flaky], ["a"])
        self.assertEqual(flaky[0]["passed_in"], ["r1"])
        self.assertEqual(flaky[0]["failed_in"], ["r2"])
        self.assertEqual(flaky[0]["last_status"], "failed")

    def test_always_failing_is_not_flaky(self):
        runs = [make_run("r1", [("a", "failed")]), make_run("r2", [("a", "error")])]
        self.assertEqual(flaky_tests(runs), [])

    def test_pass_and_fail_within_single_run_only_is_not_flaky(self):
        runs = [make_run("r1", [("a", "passed"), ("a", "failed")])]
        self.assertEqual(flaky_tests(runs), [])

    def test_skipped_does_not_make_flaky(self):
        runs = [make_run("r1", [("a", "passed")]), make_run("r2", [("a", "skipped")])]
        self.assertEqual(flaky_tests(runs), [])


class ClusterTests(unittest.TestCase):
    def test_normalise_collapses_digits_and_hex(self):
        self.assertEqual(
            normalise_message("Timeout after 10023 ms for id deadbeef42"),
            normalise_message("timeout after 9987 ms for id cafebabe99"),
        )

    def test_clusters_group_latest_run_and_list_runs_affected(self):
        runs = [make_run("r1", [("a", "failed")]),
                make_run("r2", [("a", "failed"), ("b", "failed"), ("c", "passed")])]
        clusters = failure_clusters(runs)
        self.assertEqual(len(clusters), 1)  # same type + normalised message
        self.assertEqual(clusters[0]["count_latest_run"], 2)
        self.assertEqual(clusters[0]["runs_affected"], ["r1", "r2"])
        self.assertEqual(sorted(clusters[0]["test_ids"]), ["a", "b"])


class SlowestAndOverallTests(unittest.TestCase):
    def test_slowest_from_latest_run_only(self):
        runs = [make_run("r1", [("old_slow", "passed", 99.0)]),
                make_run("r2", [("a", "passed", 1.0), ("b", "passed", 5.0)])]
        metrics = compute_metrics(make_evidence(runs))
        self.assertEqual([s["test_id"] for s in metrics["slowest_tests_latest_run"]],
                         ["b", "a"])
        self.assertEqual(metrics["overall"]["runs"], 2)
        self.assertEqual(metrics["overall"]["total_executions"], 3)


if __name__ == "__main__":
    unittest.main()
