import unittest

from matchpulse.verify_training import threshold_prevalence_audit


class ThresholdPrevalenceTests(unittest.TestCase):
    def test_fixed_rates_precision_changes(self):
        rows = [(0.9, 1, 0), (0.8, 1, 0), (0.7, 1, 0), (0.1, 1, 0),
                (0.6, 0, 1), (0.3, 0, 1), (0.2, 0, 1), (0.1, 0, 1)]
        result = threshold_prevalence_audit(rows)
        self.assertEqual(result["true_positive_rate"], .75)
        self.assertEqual(result["false_positive_rate"], .25)
        self.assertAlmostEqual(result["scenarios"][0]["precision"], .25)
        self.assertAlmostEqual(result["scenarios"][1]["precision"], .75)
        self.assertAlmostEqual(result["scenarios"][2]["precision"], 27/28)
        self.assertAlmostEqual(result["scenarios"][0]["selection_rate"], .3)

    def test_missing_support_and_no_selected_rows(self):
        result = threshold_prevalence_audit([(.1, 1, 0), (.2, 0, 1)])
        self.assertTrue(all(row["precision"] is None for row in result["scenarios"]))
        result = threshold_prevalence_audit([(.8, 1, 0)])
        self.assertIsNone(result["false_positive_rate"])
        self.assertTrue(all(row["precision"] is None for row in result["scenarios"]))
        with self.assertRaises(ValueError):
            threshold_prevalence_audit([(float("nan"), 1, 0)])
