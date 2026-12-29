"""Test both preview and publication mode with a temporary RFD and an ordinary page, without changing the working tree."""
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

SITE = Path(__file__).resolve().parents[1]
REPO = SITE.parent
FIXTURE = """---
rfd: "9999"
title: Temporary RFD fixture
status: Discussion
revision: "0.1"
url: "/rfd/9999/"
---
# Temporary RFD fixture

## Fixture heading

Used only in a temporary build to verify page-relative source links.
"""


PAGE_FIXTURE = """---
title: Ordinary page fixture
url: "/about-fixture/"
---
# Ordinary page fixture

## Fixture heading

This is ordinary content, not a request for discussion.
"""


def main():
    with tempfile.TemporaryDirectory(prefix="freely-hugo-modes-") as dest:
        candidate = Path(dest)
        shutil.copytree(SITE, candidate / "site", ignore=shutil.ignore_patterns("public", ".hugo_build.lock", ".hugo_cache", "__pycache__", "resources"))
        shutil.copytree(REPO / "rfd", candidate / "rfd")
        fixture = candidate / "rfd/9999-ci-fixture.md"
        if fixture.exists():
            raise RuntimeError("Fixture path already exists")
        fixture.write_text(FIXTURE, encoding="utf-8")
        page_fixture = candidate / "site/content/about-fixture.md"
        if page_fixture.exists():
            raise RuntimeError("Ordinary page fixture path already exists")
        page_fixture.write_text(PAGE_FIXTURE, encoding="utf-8")
        config = candidate / "site/hugo.toml"
        original = config.read_text()
        for mode in ("true", "false"):
            updated, count = re.subn(r"(?m)^([ \t]*)preview[ \t]*=[ \t]*(true|false)[ \t]*$", rf"\g<1>preview = {mode}", original)
            if count != 1:
                raise RuntimeError("Expected exactly one params.preview setting")
            config.write_text(updated, encoding="utf-8")
            output = candidate / "site/public"
            if output.exists():
                shutil.rmtree(output)
            subprocess.run(["hugo", "--source", str(candidate / "site"), "--gc", "--minify"], check=True)
            subprocess.run([sys.executable, str(candidate / "site/scripts/check_build.py"), "--require-fixture"], check=True)
        print("Both preview and publication modes passed for all pages, including a temporary RFD and an ordinary page.")


if __name__ == "__main__":
    main()
