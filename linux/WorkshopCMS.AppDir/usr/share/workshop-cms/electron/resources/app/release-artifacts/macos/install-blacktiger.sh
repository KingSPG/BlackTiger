#!/usr/bin/env bash
set -euo pipefail
echo "=== BLACK TIGER v4.0.0 macOS Installer ==="
if command -v brew >/dev/null 2>&1; then
  brew list python@3.12 >/dev/null 2>&1 || brew install python@3.12 node nmap
fi
python3 -m pip install -r requirements.txt --quiet || true
echo "[OK] BLACK TIGER macOS setup complete."
