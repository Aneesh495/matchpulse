import unittest
from matchpulse.contracts import ContractError
from matchpulse.evaluation import threshold_transition_audit


class ThresholdTransitionTests(unittest.TestCase):
    def test_strict_monotone_forecast_changes_decisions(self):
        p = [.4, .6, .7, .9]
        r = threshold_transition_audit(p, [x*x for x in p], [0, 1, 0, 1])
        self.assertEqual(r["downward"], {"negative": 1, "positive": 1})
        self.assertEqual(r["upward"], {"negative": 0, "positive": 0})
        self.assertEqual(r["net_correct_change"], 0)
        self.assertEqual(r["original_selected"] - r["revised_selected"], 2)
        self.assertEqual(r["unchanged"], 2)

    def test_all_transition_types_and_inclusion_at_threshold(self):
        result = threshold_transition_audit([.1, .2, .7, .8, .5],
                                            [.5, .9, .1, .2, .5],
                                            [1, 0, 0, 1, 1])
        self.assertEqual(result["upward"], {"positive": 1, "negative": 1})
        self.assertEqual(result["downward"], {"positive": 1, "negative": 1})
        self.assertEqual(result["net_correct_change"], result["revised_correct"] - result["original_correct"])
        self.assertEqual(result["unchanged"], 1)

    def test_rejects_fractional_labels_and_invalid_threshold(self):
        for labels, threshold in [([.5, 1], .5), ([0, 1], float("nan")), ([0, 1], 2)]:
            with self.assertRaises(ContractError):
                threshold_transition_audit([.1, .9], [.2, .8], labels, threshold)
