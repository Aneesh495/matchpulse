"""Create a self-contained static browser edition using the authored fixture only."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist" / "pages"
ASSETS = DIST / "assets"
RUNTIME = "https://cdn.jsdelivr.net/pyodide/v0.27.7/full/"
SOURCES = ("__init__.py", "contracts.py", "storage.py", "identity.py", "context.py", "ratings.py",
           "valuation.py", "engine.py", "demo.py", "rpc.py", "browser.py")


def main():
    manifest = json.loads((ROOT / "scripts/pyodide-runtime.json").read_text())
    cache = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist" / "pyodide-cache"
    cache.mkdir(parents=True, exist_ok=True)
    if DIST.exists():
        shutil.rmtree(DIST)
    (ASSETS / "pyodide").mkdir(parents=True)
    (ASSETS / "python").mkdir()
    for name, expected in manifest.items():
        source = cache / name
        if not source.is_file() or hashlib.sha256(source.read_bytes()).hexdigest() != expected:
            subprocess.run(["curl", "--fail", "--silent", "--show-error", "--location", "--retry", "2",
                            "--max-time", "240", RUNTIME + name, "-o", str(source)], check=True)
        if hashlib.sha256(source.read_bytes()).hexdigest() != expected:
            raise SystemExit(f"Pinned runtime digest mismatch: {name}")
        shutil.copyfile(source, ASSETS / "pyodide" / name)
    for name in SOURCES:
        shutil.copyfile(ROOT / "matchpulse" / name, ASSETS / "python" / name)
    for name in ("app.js", "browser.js", "format.js", "research.js", "types.js", "style.css"):
        shutil.copyfile(ROOT / "dist/assets" / name, ASSETS / name)
    shutil.copyfile(ROOT / "web/browser-worker.js", ASSETS / "browser-worker.js")
    html = (ROOT / "dist/index.html").read_text().replace('<html lang="en">','<html lang="en" data-mode="browser">')
    html = html.replace('href="/assets/', 'href="./assets/').replace('src="/assets/', 'src="./assets/')
    html = html.replace("Connecting to Matchpulse...", "Loading the local fictional replay engine…")
    (DIST / "index.html").write_text(html)
    (DIST / ".nojekyll").touch()
    print(f"Built browser-local replay using {len(SOURCES)} original Python source files and pinned SQLite WASM.")


if __name__ == "__main__":
    main()
