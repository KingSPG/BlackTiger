#!/usr/bin/env bash
set -euo pipefail
echo "=== BLACK TIGER v4.0.0 macOS Installer ==="
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
if ! command -v python3 >/dev/null 2>&1 && command -v brew >/dev/null 2>&1; then
  brew install python@3.12
fi
if [[ -f "$ROOT_DIR/backend/desktop_launcher.py" ]]; then
  exec python3 "$ROOT_DIR/backend/desktop_launcher.py" "$@"
fi
echo "[OK] BLACK TIGER macOS setup verified."
