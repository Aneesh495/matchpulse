import tempfile
import unittest
from pathlib import Path
from matchpulse.storage import Store
from matchpulse.engine import Engine
from matchpulse.demo import packet,deliveries,later_deal,step,MATCH_ID


class Walkthrough(unittest.TestCase):
    def test_full_path_and_restart(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"state.db"
            s=Store(path);e=Engine(s);e.seed(packet())
            seen=[]
            for ev in deliveries():
                result=e.ingest(ev);seen.append(result["snapshot"])
            self.assertIn([1,0],[r["score"] for r in seen])
            self.assertEqual(e.match(MATCH_ID)["score"],[1,0])
            self.assertEqual(len(e.ticker()),23)
            self.assertIsNone(next(p for p in e.match(MATCH_ID)["players"] if p["id"]=="demo-p24")["rating"])
            self.assertGreater(next(p for p in e.match(MATCH_ID)["players"] if p["id"]=="demo-p1")["contribution"],0)
            e.deal(later_deal())
            self.assertEqual(e.history("demo-p9")["transactions"][0]["guaranteed"],19e6)
            before=e.snapshot();s.close()
            s=Store(path);e=Engine(s);self.assertEqual(before,e.snapshot());s.close()

    def test_steps_are_idempotent_after_finish(self):
        s=Store(":memory:");e=Engine(s);e.seed(packet())
        step(e,True);a=step(e);b=step(e)
        self.assertTrue(a["done"]);self.assertEqual(a["snapshot"],b["snapshot"])
        s.close()

class CompletedCorrections(unittest.TestCase):
    def test_revised_completion_retracts_estimates(self):
        s=Store(':memory:');e=Engine(s);e.seed(packet())
        for ev in deliveries():e.ingest(ev)
        end=deliveries()[-1]
        revised={**end,'revision':2,'received_at':'2024-06-09T00:00:00Z','payload':{'interrupted':True}}
        e.ingest(revised)
        self.assertTrue(all(x['status']=='unavailable' for x in e.ticker()))
        self.assertIsNone(e.ticker()[0]['median'])
        self.assertEqual(e.match(MATCH_ID,version=37)['status'],'finished')
        self.assertIn('ticker-retraction',[r['kind'] for r in s.stream()]);s.close()

    def test_corrected_completed_match_does_not_compound_prior(self):
        s=Store(':memory:');e=Engine(s);e.seed(packet())
        for ev in deliveries():e.ingest(ev)
        prior={x['person_id']:x for x in e.ticker()}
        goal=next(x for x in deliveries() if x['event_id']=='goal-final' and x['revision']==2)
        revised={**goal,'revision':3,'received_at':'2024-06-09T00:00:00Z','payload':{**goal['payload'],'reason':'metadata-only correction'}}
        e.ingest(revised)
        for x in e.ticker():
            self.assertEqual(x['median'],prior[x['person_id']]['median']);self.assertEqual(x['delta'],0)
        s.close()


class ReplayCLI(unittest.TestCase):
    def test_invalid_speed_does_not_create_a_store(self):
        import subprocess
        import sys

        with tempfile.TemporaryDirectory() as directory:
            for speed in ("nan", "inf", "0"):
                with self.subTest(speed=speed):
                    path = Path(directory) / f"{speed}.db"
                    result = subprocess.run(
                        [sys.executable, "-m", "matchpulse.cli", "replay",
                         "--db", str(path), "--speed", speed],
                        capture_output=True, text=True, check=False,
                    )
                    self.assertEqual(result.returncode, 1)
                    self.assertIn("finite positive replay speed required", result.stderr)
                    self.assertFalse(path.exists())

    def test_unreadable_event_input_does_not_create_a_store(self):
        import subprocess
        import sys

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bad = root / "bad.jsonl"
            bad.write_text("{not JSON}\n")
            for command, source in (("ingest", bad), ("replay", root / "missing.jsonl")):
                with self.subTest(command=command):
                    db = root / f"{command}.db"
                    result = subprocess.run(
                        [sys.executable, "-m", "matchpulse.cli", command,
                         "--db", str(db), "--input", str(source)],
                        capture_output=True, text=True, check=False,
                    )
                    self.assertEqual(result.returncode, 1)
                    self.assertIn('"status":"failed"', result.stderr)
                    self.assertFalse(db.exists())

    def test_replay_accepts_default_seconds_and_rejects_bad_clock_before_writes(self):
        import json
        import subprocess
        import sys

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            start = [dict(event) for event in deliveries()[:2]]
            for event in start:
                event.pop("second", None)
            events = root / "events.jsonl"

            def replay(rows, db):
                events.write_text("".join(json.dumps(row) + "\n" for row in rows))
                return subprocess.run(
                    [sys.executable, "-m", "matchpulse.cli", "replay",
                     "--db", str(db), "--input", str(events)],
                    capture_output=True, text=True, timeout=15, check=False,
                )

            good_db = root / "valid.db"
            good = replay(start, good_db)
            self.assertEqual(good.returncode, 0, good.stderr)
            self.assertTrue(good_db.is_file())
            self.assertIsInstance(json.loads(good.stdout), dict)

            for value, diagnostic in (
                ("bad clock", "second"), (2000, "single replay wait exceeds 60 seconds"),
            ):
                with self.subTest(second=value):
                    bad_db = root / "invalid.db"
                    bad = replay([start[0], {**start[1], "second": value,
                                  "kind": "pass", "payload": {}}], bad_db)
                    self.assertEqual(bad.returncode, 1, bad.stderr)
                    reason = json.loads(bad.stderr)["reason"]
                    self.assertIn(diagnostic, reason)
                    self.assertFalse(bad_db.exists())
