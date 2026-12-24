"""Exact lineup aliases expose regularization-dependent attribution."""
import unittest
from matchpulse.evaluation import ridge_plus_minus_report
from matchpulse.contracts import ContractError

class RidgeAliasTests(unittest.TestCase):
    def test_duplicate_and_signed_lineup_effects_match_collapsed_solution(self):
        x=[-2.,-1.,1.,2.]
        report=ridge_plus_minus_report([[v,v,-v,0.] for v in x],x,10.)
        group,=report['alias_groups']
        self.assertEqual(group['columns'],[0,1,2])
        self.assertEqual(group['signs'],[1,1,-1])
        self.assertAlmostEqual(group['effective_penalty'],10/3)
        # Orthogonal projection onto the aliased direction yields scalar ridge.
        self.assertAlmostEqual(group['combined_effect'],10/(10+10/3))
        self.assertEqual(report['unobserved_columns'],[3])
        for v in report['coefficients'][:2]: self.assertAlmostEqual(v,.25)
        self.assertAlmostEqual(report['coefficients'][2],-.25)

    def test_aliases_are_exact_not_approximate_or_complete_rank_claims(self):
        report=ridge_plus_minus_report([[1.,1.],[2.,2.+1e-9],[3.,3.]], [1.,2.,3.])
        self.assertEqual(report['alias_groups'],[])
        self.assertEqual(report['scope'],'exact-signed-column-aliases-only')
        with self.assertRaises(ContractError):ridge_plus_minus_report([[1.,2.]],[],10)
