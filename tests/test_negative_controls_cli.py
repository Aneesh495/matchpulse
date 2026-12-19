"""The negative-controls script should explain bad invocations without a traceback."""

from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "negative-controls.py"


def run_script(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=30,
    )


class NegativeControlsCliTests(unittest.TestCase):
    def test_help_prints_usage(self) -> None:
        result = run_script("--help")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("usage:", result.stdout)
        self.assertNotIn("Traceback", result.stderr)

    def test_missing_arguments_print_usage(self) -> None:
        result = run_script()
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("usage:", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_missing_evidence_directory_is_reported(self) -> None:
        result = run_script("/tmp/matchpulse-missing-evidence", "controls-missing")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertIn("missing evidence directory", result.stderr)


if __name__ == "__main__":
    unittest.main()
