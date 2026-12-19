from pathlib import Path
import argparse
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from matchpulse.negative_controls import controls
from matchpulse.verify import VerificationError


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run semantic negative controls against a completed evidence bundle."
    )
    parser.add_argument("evidence", help="Evidence directory to check")
    parser.add_argument("run_id", help="Run id used for the negative-control output directory")
    args = parser.parse_args()

    root = Path.cwd()
    (root / ".agent-local").mkdir(exist_ok=True)
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    try:
        result = controls(Path(args.evidence), root, commit, root / "evidence" / args.run_id)
    except (VerificationError, OSError, ValueError) as exc:
        print(f"negative-controls: {exc}", file=sys.stderr)
        return 1
    print(result["status"], result["rejected"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
