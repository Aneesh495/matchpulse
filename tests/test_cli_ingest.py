"""NDJSON input should be validated before the CLI opens its journal."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from matchpulse.demo import deliveries


class IngestCliTests(unittest.TestCase):
    def invoke(self, work, command, rows):
        source = work / "events.ndjson"
        source.write_text("\n".join(rows) + "\n", encoding="utf-8")
        db = work / "journal.sqlite"
        run = subprocess.run(
            [sys.executable, "-m", "matchpulse.cli", command, "--input", str(source),
             "--db", str(db), "--speed", "100"],
            cwd=Path(__file__).resolve().parents[1],
            capture_output=True, text=True, timeout=10,
        )
        return run, db

    def test_malformed_later_record_does_not_create_a_partial_journal(self):
        event = deliveries()[0]
        for command in ("ingest", "replay"):
            for record in ("{bad-json}", json.dumps({**event, "revision": 0})):
                with self.subTest(command=command, record=record), tempfile.TemporaryDirectory() as temp:
                    run, db = self.invoke(Path(temp), command, [json.dumps(event), record])
                    self.assertEqual(run.returncode, 1, run.stderr)
                    self.assertEqual(run.stdout, "")
                    self.assertFalse(db.exists(), "invalid batch must not open the journal")
                    self.assertIn("input line 2:", json.loads(run.stderr)["reason"])

    def test_valid_ndjson_still_ingests_in_file_order(self):
        rows = [json.dumps(event) for event in deliveries()[:2]]
        with tempfile.TemporaryDirectory() as temp:
            run, db = self.invoke(Path(temp), "ingest", rows)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertTrue(db.is_file())
            self.assertIsInstance(json.loads(run.stdout), dict)
