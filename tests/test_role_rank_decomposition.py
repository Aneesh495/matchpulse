import random
import unittest

from matchpulse.verify_training import role_rank_decomposition


class RoleRankDecompositionTests(unittest.TestCase):
    def test_group_rank_preserved_but_global_rank_changes(self):
        rows = [(.1, 1, 0), (.2, 0, 0), (.3, 0, 0),
                (.8, 1, 1), (.9, 1, 1), (.7, 0, 1)]
        base = role_rank_decomposition(rows)
        flipped = role_rank_decomposition([(p + .65 if r == 0 else p - .65, y, r)
                                           for p, y, r in rows])
        self.assertEqual(base["within_role_auc"], flipped["within_role_auc"])
        self.assertGreater(base["pooled_auc"], flipped["pooled_auc"])
        self.assertEqual(base["within_pairs"] + base["cross_pairs"], 9)
        self.assertAlmostEqual(base["pooled_auc"],
                               (base["within_role_auc"] * base["within_pairs"]
                                + base["cross_role_auc"] * base["cross_pairs"]) / 9)

    def test_seeded_pair_oracle_and_undefined(self):
        rng = random.Random(420)
        for _ in range(30):
            rows = [(rng.randrange(5)/4, rng.randrange(2), rng.randrange(3))
                    for _ in range(20)]
            report = role_rank_decomposition(rows)
            pairs = [(int(a > b) + .5 * int(a == b), r == s)
                     for a, y, r in rows if y
                     for b, z, s in rows if not z]
            for key, values in [("pooled_auc", [v for v, _ in pairs]),
                                ("within_role_auc", [v for v, same in pairs if same]),
                                ("cross_role_auc", [v for v, same in pairs if not same])]:
                if values:
                    self.assertAlmostEqual(report[key], sum(values)/len(values))
                else:
                    self.assertIsNone(report[key])
        self.assertIsNone(role_rank_decomposition([(.2, 1, 0)])["pooled_auc"])
        self.assertIsNone(role_rank_decomposition([(.2, 1, 0), (.2, 0, 1)])["within_role_auc"])
        with self.assertRaises(ValueError):
            role_rank_decomposition([(.2, 1, 9)])
