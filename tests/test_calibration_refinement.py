import unittest

from matchpulse.verify_training import calibration_refinement_audit


class CalibrationRefinementTests(unittest.TestCase):
    def test_opposed_score_errors_reappear_after_refinement(self):
        rows = [(0.21, int(i < 50), 0) for i in range(100)] + [(0.29, 0, 0)] * 100
        report = calibration_refinement_audit(rows)
        self.assertEqual([r["bins"] for r in report], [5, 10, 20, 40])
        for actual, expected in zip(report, [0, 0, .29, .29]):
            self.assertAlmostEqual(actual["ece"], expected)
            self.assertEqual(actual["observations"], 200)
        self.assertEqual([r["minimum_occupied_support"] for r in report], [200, 200, 100, 100])

    def test_exact_calibration_and_endpoint_support(self):
        rows = [(0.21, int(i < 21), 0) for i in range(100)] + [
            (0.29, int(i < 29), 0) for i in range(100)]
        for row in calibration_refinement_audit(rows):
            self.assertAlmostEqual(row["ece"], 0)
        result = calibration_refinement_audit([(0., 0, 0), (1., 1, 1)])
        self.assertEqual([r["occupied_bins"] for r in result], [2]*4)
        self.assertEqual([r["ece"] for r in result], [0]*4)

    def test_rejects_invalid_or_empty_rows(self):
        for rows in ([], [(float("nan"), 0, 0)], [(0.5, 2, 0)]):
            with self.assertRaises(ValueError):
                calibration_refinement_audit(rows)
