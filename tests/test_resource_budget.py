import unittest
from pathlib import Path
from unittest.mock import patch

from matchpulse.contracts import ContractError
from matchpulse.resources import PROJECT_LIMIT, guard


class ResourceBudgetTests(unittest.TestCase):
    def test_invalid_reservation_rejected_before_inventory(self):
        for value in (-1, 0.5, float("nan"), float("inf"), True, False, "1"):
            with self.subTest(value=value), patch("matchpulse.resources.inventory") as inventory:
                inventory.return_value = {"project_bytes": PROJECT_LIMIT, "volume_free_bytes": 10}
                with self.assertRaisesRegex(ContractError, "reservation"):
                    guard(Path("."), value)
                inventory.assert_not_called()

    def test_valid_reservation_honors_remaining_bytes(self):
        recorded = {"project_bytes": PROJECT_LIMIT - 1, "volume_free_bytes": 10}
        with patch("matchpulse.resources.inventory", return_value=recorded), patch("matchpulse.resources.platform.system", return_value="Linux"):
            self.assertEqual(guard(Path("."), 1), recorded)
            self.assertEqual(guard(Path("."), 0), recorded)
            with self.assertRaisesRegex(ContractError, "project storage budget"):
                guard(Path("."), 2)
