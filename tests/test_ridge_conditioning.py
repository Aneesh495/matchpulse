"""Known difference-direction ridge solution, independent of raw Gram products."""
import math
import unittest
from matchpulse.evaluation import ridge_plus_minus


class ConditioningTests(unittest.TestCase):
    def test_common_mode_column_cancellation(self):
        signs = [-1., 1.] * 32
        # The sum direction and contrast direction are exactly orthogonal.
        # y = sign, so beta=[k,-k] with k=2*n/(4*n+2*penalty).
        penalty = 0.5
        expected = 2 * len(signs) / (4 * len(signs) + 2 * penalty)
        for offset in (1., 1e4, 1e8, 1e10):
            design = [[offset + z, offset - z] for z in signs]
            with self.subTest(offset=offset):
                beta = ridge_plus_minus(design, signs, penalty)
                self.assertAlmostEqual(beta[0], expected, delta=1e-5)
                self.assertAlmostEqual(beta[1], -expected, delta=1e-5)
                for row,z in zip(design, signs):
                    self.assertAlmostEqual(math.fsum(a*b for a,b in zip(row,beta)), 2*expected*z, delta=1e-4)

    def test_collinear_player_columns_have_unique_regularized_solution(self):
        # Identical on/off player indicator columns; symmetry and ridge penalty
        # require identical coefficients even with a very small regularizer.
        signs = [-1., 1.] * 8
        for penalty in (1e-8, 1e-12, 1e-20):
            b = ridge_plus_minus([[z,z] for z in signs], signs, penalty)
            expected = len(signs) / (2*len(signs)+penalty)
            self.assertAlmostEqual(b[0], expected, places=6)
            self.assertAlmostEqual(b[1], expected, places=6)
