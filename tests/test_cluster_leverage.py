import itertools
import unittest
from math import fsum

from matchpulse.evaluation import cluster_bootstrap


class ClusterLeverageTest(unittest.TestCase):
    def test_exact_resampling_and_omission(self):
        values = [-.04]*100 + [.12]*15
        labels = ['dense']*100 + ['small-a']*5 + ['small-b']*5 + ['small-c']*5
        report = cluster_bootstrap(values, labels)['cluster_leverage']
        self.assertAlmostEqual(report['equal_group_mean'], .08)
        self.assertAlmostEqual(report['largest_row_share'], 100/115)
        self.assertAlmostEqual(report['leave_one_out']['dense'], .12)
        self.assertTrue(report['sign_reversal_without_group'])
        blocks = [[-.04]*100] + [[.12]*5]*3
        samples = sorted(fsum(v for i in seq for v in blocks[i])/sum(len(blocks[i]) for i in seq)
                         for seq in itertools.product(range(4), repeat=4))
        self.assertEqual(report['exact_bootstrap']['resamples'], len(samples))
        self.assertAlmostEqual(report['exact_bootstrap']['lower'], samples[int(.025*len(samples))])
        self.assertAlmostEqual(report['exact_bootstrap']['upper'], samples[int(.975*len(samples))])
        self.assertAlmostEqual(report['largest_group_omission_probability'], 81/256)

    def test_balanced_constant_and_large_group_controls(self):
        report = cluster_bootstrap([.1]*15, [str(i//3) for i in range(15)])['cluster_leverage']
        self.assertAlmostEqual(report['equal_group_mean'], .1)
        self.assertFalse(report['sign_reversal_without_group'])
        self.assertEqual(report['exact_bootstrap']['resamples'], 5**5)
        self.assertTrue(all(abs(v-.1)<1e-14 for v in report['leave_one_out'].values()))

    def test_multinomial_exact_interval_matches_ordered_reference(self):
        for k in range(2, 7):
            with self.subTest(groups=k):
                blocks = [[(i-2)/16]*(i+1) for i in range(k)]
                values = [v for block in blocks for v in block]
                groups = [str(i) for i, block in enumerate(blocks) for _ in block]
                totals = list(map(fsum, blocks))
                ordered = sorted(fsum(totals[i] for i in picks)/sum(len(blocks[i]) for i in picks)
                                 for picks in itertools.product(range(k), repeat=k))
                exact = cluster_bootstrap(values, groups)['cluster_leverage']['exact_bootstrap']
                self.assertEqual(exact['resamples'], len(ordered))
                self.assertEqual(exact['lower'], ordered[int(.025*len(ordered))])
                self.assertEqual(exact['upper'], ordered[int(.975*len(ordered))])

    def test_eight_groups_exact_but_nine_are_bounded(self):
        eight = cluster_bootstrap([.1]*8, list(map(str, range(8))))['cluster_leverage']['exact_bootstrap']
        self.assertEqual(eight['resamples'], 8**8)
        self.assertEqual(eight['occupancy_patterns'], 6435)
        self.assertAlmostEqual(eight['lower'], .1)
        self.assertAlmostEqual(eight['upper'], .1)
        self.assertIsNone(cluster_bootstrap([.1]*9, list(map(str, range(9))))['cluster_leverage']['exact_bootstrap'])
