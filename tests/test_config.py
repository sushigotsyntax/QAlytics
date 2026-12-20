import unittest

from helpers import TempDirMixin, write
from test_evidence_analytics.config import GateConfig, load_config
from test_evidence_analytics.errors import InputErrorFatal


class ConfigTests(TempDirMixin, unittest.TestCase):
    def test_defaults(self):
        config = load_config(None)
        self.assertEqual(config, GateConfig())
        self.assertEqual(config.min_pass_rate, 0.95)
        self.assertEqual(config.max_open_critical_defects, 0)

    def test_partial_override(self):
        path = write(self.tmp, "gate.json", '{"min_pass_rate": 0.8, "conditional_pass_rate": 0.7}')
        config = load_config(path)
        self.assertEqual(config.min_pass_rate, 0.8)
        self.assertEqual(config.max_flaky_tests, GateConfig().max_flaky_tests)

    def test_unknown_key_rejected(self):
        path = write(self.tmp, "gate.json", '{"min_pass_rat": 0.8}')
        with self.assertRaises(InputErrorFatal) as ctx:
            load_config(path)
        self.assertIn("unknown keys", str(ctx.exception))

    def test_out_of_range_rejected(self):
        path = write(self.tmp, "gate.json", '{"min_pass_rate": 1.5}')
        with self.assertRaises(InputErrorFatal):
            load_config(path)

    def test_inverted_bands_rejected(self):
        path = write(self.tmp, "gate.json",
                     '{"min_pass_rate": 0.8, "conditional_pass_rate": 0.9}')
        with self.assertRaises(InputErrorFatal):
            load_config(path)

    def test_bool_is_not_a_number(self):
        path = write(self.tmp, "gate.json", '{"max_flaky_tests": true}')
        with self.assertRaises(InputErrorFatal):
            load_config(path)

    def test_invalid_json_rejected(self):
        path = write(self.tmp, "gate.json", "{nope")
        with self.assertRaises(InputErrorFatal):
            load_config(path)


if __name__ == "__main__":
    unittest.main()
