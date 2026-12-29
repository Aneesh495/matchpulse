import csv
import io
import unittest

from matchpulse.browser import BrowserReplay, export_csv
from matchpulse.contracts import ContractError
from matchpulse.demo import MATCH_ID


class BrowserReplayTests(unittest.TestCase):
    def test_original_fixture_versioned_transfers_and_read_only_boundary(self):
        replay = BrowserReplay()
        self.assertEqual(replay.request("state", {})["seq"], 0)
        final = replay.request("step", {"finish": True})
        self.assertFalse(final["done"])
        self.assertEqual(final["snapshot"]["matches"][0]["score"], [1, 0])
        self.assertEqual(len(final["snapshot"]["ticker"]), 23)
        self.assertEqual(replay.request("match", {"id": MATCH_ID, "version": 28})["score"], [1, 0])
        self.assertEqual(replay.request("match", {"id": MATCH_ID, "version": 30})["score"], [0, 0])
        self.assertTrue(replay.request("step", {})["done"])
        self.assertEqual(len(replay.request("history", {"id": "demo-p9"})["transactions"]), 1)
        self.assertEqual(len(replay.request("compare", {"ids": ["demo-p9", "demo-p1"]})["players"]), 2)
        rows = list(csv.DictReader(io.StringIO(replay.request("csv", {}))))
        self.assertEqual(len(rows), 23)
        self.assertTrue(all(row["mode"] == "synthetic" for row in rows))
        with self.assertRaises(ContractError):
            replay.request("step", {})
        with self.assertRaises(ContractError):
            replay.request("ingest", {})
        self.assertEqual(BrowserReplay().request("state", {})["seq"], 0)

    def test_csv_preserves_numeric_negative_and_escapes_formula_text(self):
        row = {"name": " =bad", "median": 1, "delta": -2, "interval": [1, 3]}
        parsed = next(csv.DictReader(io.StringIO(export_csv([row]))))
        self.assertEqual(parsed["name"], "' =bad")
        self.assertEqual(parsed["delta"], "-2")
        self.assertEqual(parsed["interval_low"], "1")


if __name__ == "__main__":
    unittest.main()
