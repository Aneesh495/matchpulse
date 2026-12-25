import random
import unittest

from matchpulse.verify_training import role_holdout_sensitivity


class RoleHoldoutSensitivityTests(unittest.TestCase):
    def test_exact_pair_removal_matches_independent_direct_oracle(self):
        rng = random.Random(835)
        for _ in range(40):
            rows = [(rng.randrange(11)/10, rng.randrange(2), rng.randrange(4))
                    for _ in range(45)]
            result = role_holdout_sensitivity(rows)
            for item in result["without_role"]:
                role = item["role"]
                pairs = [int(a > b) + .5 * int(a == b)
                         for a, y, r in rows if y and r != role
                         for b, z, s in rows if not z and s != role]
                self.assertEqual(item["remaining_pairs"], len(pairs))
                if pairs:
                    self.assertAlmostEqual(item["auc"], sum(pairs)/len(pairs))
                else:
                    self.assertIsNone(item["auc"])

    def test_single_role_and_direction_reversal(self):
        rows = [(.9, 1, 0)]*15 + [(.1, 0, 0)]*15 + [(.2, 1, 1), (.8, 0, 1)]
        out = role_holdout_sensitivity(rows)
        self.assertGreater(out["pooled_auc"], .5)
        self.assertEqual(out["without_role"][0]["auc"], 0.)
        self.assertTrue(out["without_role"][0]["crosses_half"])
        one = role_holdout_sensitivity([(.4, 1, 0), (.3, 0, 0)])
        self.assertIsNone(one["without_role"][0]["auc"])
        self.assertIsNone(one["max_absolute_change"])
        with self.assertRaises(ValueError):
            role_holdout_sensitivity([(.2, 1, 9)])
