#!/usr/bin/env bash
# Mermaid is an authoring tool only. Hugo serves the checked-in SVG exports.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
diagrams="$root/rfd/diagrams"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
# Positional parameters expand safely even when empty on macOS Bash 3.2.
set --
# Reuse an installed browser when available; otherwise Puppeteer installs its own.
if [[ -n "${MERMAID_CHROME_PATH:-}" ]]; then
  export PUPPETEER_SKIP_DOWNLOAD=true
  python3 - "$MERMAID_CHROME_PATH" "$tmp/puppeteer.json" <<'PY'
import json, sys
with open(sys.argv[2], "w") as output:
    json.dump({"executablePath": sys.argv[1], "args": ["--no-sandbox", "--disable-dev-shm-usage"]}, output)
PY
  set -- -p "$tmp/puppeteer.json"
fi
for source in "$diagrams"/*.mmd; do
  name="$(basename "$source" .mmd)"
  npx --yes --package @mermaid-js/mermaid-cli@11.12.0 -- mmdc \
    -i "$source" -o "$tmp/$name.svg" -c "$diagrams/mermaid-config.json" \
    -b '#fffdf7' "$@"
  python3 - "$source" "$diagrams/mermaid-config.json" "$tmp/$name.svg" "$diagrams/$name.svg" <<'PY'
import hashlib, pathlib, sys
source, config, rendered, target = map(pathlib.Path, sys.argv[1:])
digest = hashlib.sha256(source.read_bytes() + b"\0" + config.read_bytes()).hexdigest()
svg = rendered.read_text(encoding="utf-8")
# Prefix the export with the hash of both the canonical source and its configuration.
target.write_text(f"<!-- Mermaid source+config SHA-256: {digest} -->\n" + svg, encoding="utf-8")
PY
done
