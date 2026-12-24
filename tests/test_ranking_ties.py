import itertools
import unittest
from fractions import Fraction

from matchpulse.verify_training import rank_discrimination_audit


class RankingTies(unittest.TestCase):
    def test_all_tied_permutations_are_identical(self):
        reports = [rank_discrimination_audit([(0.5, y, 0) for y in perm])
                   for perm in set(itertools.permutations([1, 1, 0, 0, 0, 0]))]
        self.assertTrue(all(r == reports[0] for r in reports))
        self.assertAlmostEqual(reports[0][0]['threshold_ap'], 1/3)
        self.assertEqual(reports[0][0]['roc_auc'], 0.5)
        self.assertEqual(reports[0][0]['positive_negative_ties'], 8)

    def test_auc_matches_pairwise_oracle_and_rounding_exposes_ties(self):
        rows = [(0.501, 1, 0), (0.502, 0, 0), (0.6, 1, 0), (0.4, 0, 0)]
        result = rank_discrimination_audit(rows)
        for grid in result:
            def quantize(p):
                return p if grid['decimals'] is None else round(p, grid['decimals'])
            pos = [quantize(p) for p,y,_ in rows if y]
            neg = [quantize(p) for p,y,_ in rows if not y]
            oracle = sum(Fraction(1) if p>n else Fraction(1,2) if p==n else Fraction(0) for p in pos for n in neg)/4
            self.assertAlmostEqual(grid['roc_auc'], float(oracle))
            self.assertEqual(grid['positive_negative_ties'],sum(p==n for p in pos for n in neg))
        self.assertEqual(result[0]['positive_negative_ties'],0)
        self.assertGreater(result[1]['positive_negative_ties'],0)

    def test_single_class_and_invalid_values(self):
        for grid in rank_discrimination_audit([(0.2,0,0),(0.7,0,1)]):
            self.assertIsNone(grid['roc_auc'])
            self.assertIsNone(grid['threshold_ap'])
        with self.assertRaises(ValueError):
            rank_discrimination_audit([(float('nan'),1,0)])
