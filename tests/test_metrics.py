"""Synthetic fixtures with exact targets, separate from the electrical evidence."""
import unittest

import numpy as np

from scripts.metrics import complex_ratio, crossings, loop_metrics, step_metrics, valid_axis
from scripts.spice import SpiceError


class FrequencyTests(unittest.TestCase):
    def test_analytic_two_pole_loop(self):
        f = np.geomspace(1e3, 1e7, 400)
        t = 10 / (1 + 1j * f / 1e5) ** 2
        outcome = loop_metrics(f, t)
        self.assertAlmostEqual(outcome["fc_hz"] / 300e3, 1.0, places=4)
        self.assertAlmostEqual(outcome["pm_deg"], 36.86989765, delta=0.002)
        self.assertIsNone(outcome["gain_margin_db"])

    def test_sampled_zero_keeps_both_sides(self):
        self.assertEqual(crossings([1, 2, 3], [1, 0, -1])[0],
                         {"at": 2.0, "direction": "down", "bracket": [0, 2]})

    def test_ceiling_and_no_sampled_crossing(self):
        result = loop_metrics([10, 100, 1000], [100+0j, 20+0j, 3+0j])
        self.assertEqual(result["status"], "unobserved")
        self.assertIsNone(result["pm_deg"])

    def test_multiple_crossings_are_ambiguous(self):
        result = loop_metrics([10, 100, 1000, 10000], [10+0j, .2+0j, 4+0j, .8+0j])
        self.assertEqual(result["status"], "ambiguous")
        self.assertEqual([item["direction"] for item in result["crossings"]], ["down", "up", "down"])
        self.assertIsNone(result["pm_deg"])

    def test_phase_continuity_and_wrong_sign(self):
        mag = np.asarray([100, 10, 1, 0.1])
        response = mag * np.exp(1j * np.deg2rad([0, -130, -185, -220]))
        result = loop_metrics([10, 100, 1000, 10000], response)
        self.assertAlmostEqual(result["pm_deg"], -5)
        self.assertFalse(loop_metrics([1, 10, 100], np.array([-9, -1, -.3], dtype=complex))["sign_valid"])

    def test_invalid_data_are_rejected(self):
        for invalid in ([1, 2, 2], [1, 3, 2], [1, 2, np.nan]):
            with self.assertRaises(SpiceError):
                valid_axis(invalid)
        with self.assertRaises(SpiceError):
            complex_ratio(np.array([1]), np.array([0]))


class TransientTests(unittest.TestCase):
    def example(self, late_out):
        time = np.linspace(0, 2.2e-6, 221)
        command = (time > 0.2005e-6) * 0.01
        out = (time >= 0.35e-6) * 0.01
        out[(time >= 0.48e-6) & (time < 0.67e-6)] = 0.0105
        if late_out:
            out[time > 2.14e-6] = 0.0105
        data = np.column_stack((time, command, out, out, out))
        targets = np.array([[0, 0, 0], [0, 0.01, 0.01]])
        return step_metrics(data, targets, 1)

    def test_settling_uses_last_band_entry(self):
        metric = self.example(late_out=False)
        self.assertGreater(metric["settling_s"], 0.4e-6)
        self.assertAlmostEqual(metric["overshoot_pct"], 5)

    def test_late_excursion_invalidates_earlier_entry(self):
        metric = self.example(late_out=True)
        self.assertEqual(metric["settling_status"], "unobserved")
        self.assertIsNone(metric["settling_s"])


if __name__ == "__main__":
    unittest.main()
