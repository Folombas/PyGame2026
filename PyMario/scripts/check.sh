#!/usr/bin/env bash
# PyMario local check script.
# Python unittest is always required. Blood contract checks are optional and
# skipped gracefully when the (pre-alpha, dev-only) `blood` CLI is not installed.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

echo "== Python unittest =="
python3 -m unittest discover -s tests

if command -v blood >/dev/null 2>&1; then
    echo "== Blood contract (optional dev tooling) =="
    (
        cd tools/blood
        blood check
        blood test
        blood run -- state.example.json
    )
else
    echo "blood CLI not found; skipping optional Blood contract checks."
fi

echo "All available checks passed."
