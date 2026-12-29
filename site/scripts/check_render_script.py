"""Regression test the Mermaid authoring script without Node.js or a browser."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess
import tempfile

SITE = Path(__file__).resolve().parents[1]
REPO = SITE.parent
STUB = r"""#!/usr/bin/env python3
from pathlib import Path
import json, os, sys
args = sys.argv[1:]
with open(os.environ["NPX_CALLS"], "a") as f:
    f.write(json.dumps(args) + "\n")
if os.environ.get("NPX_FAIL") == "1":
    sys.exit(42)
assert args[:5] == ["--yes", "--package", "@mermaid-js/mermaid-cli@11.12.0", "--", "mmdc"]
if "MERMAID_CHROME_PATH" in os.environ:
    settings = json.loads(Path(args[args.index("-p") + 1]).read_text())
    assert settings["executablePath"] == os.environ["MERMAID_CHROME_PATH"]
    assert os.environ["PUPPETEER_SKIP_DOWNLOAD"] == "true"
else:
    assert "-p" not in args
assert Path(args[args.index("-i") + 1]).is_file()
assert Path(args[args.index("-c") + 1]).is_file()
Path(args[args.index("-o") + 1]).write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1"/>\n')
"""


def main():
    with tempfile.TemporaryDirectory(prefix="freely render test ") as d:
        root = Path(d)
        scripts = root / "site/scripts"
        scripts.mkdir(parents=True)
        script = scripts / "render_diagrams.sh"
        shutil.copy2(SITE / "scripts/render_diagrams.sh", script)
        diagrams = root / "rfd/diagrams"
        diagrams.mkdir(parents=True)
        for source in (REPO / "rfd/diagrams").glob("*.mmd"):
            shutil.copy2(source, diagrams)
        shutil.copy2(REPO / "rfd/diagrams/mermaid-config.json", diagrams)
        stub = root / "npx"
        stub.write_text(STUB)
        stub.chmod(0o755)
        log = root / "calls.jsonl"
        sources = sorted(diagrams.glob("*.mmd"))
        assert sources, "No Mermaid source fixtures"
        env = dict(os.environ)
        env.pop("MERMAID_CHROME_PATH", None)
        env["PATH"] = str(root) + os.pathsep + env["PATH"]
        env["NPX_CALLS"] = str(log)
        env.pop("NPX_FAIL", None)
        bash = os.environ.get("FREELY_BASH", "bash")
        for browser in (None, "/Applications/Chrome with spaces.app/Contents/MacOS/Chrome"):
            log.write_text("")
            for svg in diagrams.glob("*.svg"):
                svg.unlink()
            trial = env.copy()
            if browser:
                trial["MERMAID_CHROME_PATH"] = browser
            subprocess.run([bash, str(script)], env=trial, check=True)
            calls = [json.loads(line) for line in log.read_text().splitlines()]
            assert len(calls) == len(sources), "Renderer failed to invoke every source"
            for source in sources:
                expected = hashlib.sha256(source.read_bytes() + b"\0" + (diagrams / "mermaid-config.json").read_bytes()).hexdigest()
                assert source.with_suffix(".svg").read_text().startswith(f"<!-- Mermaid source+config SHA-256: {expected} -->")
        for svg in diagrams.glob("*.svg"):
            svg.unlink()
        log.write_text("")
        failed = subprocess.run([bash, str(script)], env={**env, "NPX_FAIL": "1"})
        assert failed.returncode == 42, f"Renderer failure must propagate: {failed.returncode}"
        assert not list(diagrams.glob("*.svg")), "Failed render wrote an export"
        assert len(log.read_text().splitlines()) == 1, "Renderer continued after failure"
    print("Diagram authoring script passed: default browser, explicit browser, paths with spaces, and failure propagation.")


if __name__ == "__main__":
    main()
