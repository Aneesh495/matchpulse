"""Independent role calibration audit over known frozen held-out predictions."""
import unittest

class RoleCalibrationAuditTests(unittest.TestCase):
    def test_opposing_role_errors_and_potential_tampering(self):
        from matchpulse.verify_training import role_calibration_audit
        rows = [(0.5, y, role) for role, ys in ((0,[1]*7+[0]*3),(1,[1]*3+[0]*7))
                for y in ys]
        result = role_calibration_audit(rows)
        self.assertAlmostEqual(result["pooled_ece"], 0)
        self.assertAlmostEqual(result["role_weighted_ece"], .2)
        self.assertAlmostEqual(result["gap"], .2)
        self.assertEqual(result["roles"]["0"][2]["n"], 10)
        self.assertAlmostEqual(result["roles"]["0"][2]["frequency"], .7)
        self.assertAlmostEqual(result["roles"]["1"][2]["frequency"], .3)
        self.assertIsNone(result["roles"]["0"][0]["frequency"])

    def test_invalid_or_same_group_control(self):
        from matchpulse.verify_training import role_calibration_audit
        control = role_calibration_audit([(0., 0, 0), (1., 1, 0)])
        self.assertEqual(control["gap"], 0)
        self.assertEqual(control["roles"]["0"][4]["n"], 1)
        for rows in ([],[(.2,2,0)],[(1.1,1,0)],[(.5,1,8)],[(.5,0,True)]):
            with self.assertRaises(ValueError):
                role_calibration_audit(rows)
