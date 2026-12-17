#!/usr/bin/env bash
set -euo pipefail
echo "=== BLACK TIGER v4.0.0 Linux Installer ==="
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
if [[ -x "$SCRIPT_DIR/BLACK-TIGER-4.0.0-x86_64.AppImage" ]]; then
  exec "$SCRIPT_DIR/BLACK-TIGER-4.0.0-x86_64.AppImage" "$@"
elif [[ -f "$SCRIPT_DIR/black-tiger_4.0.0_amd64.deb" ]] && command -v dpkg >/dev/null 2>&1; then
  echo "Run: sudo dpkg -i $SCRIPT_DIR/black-tiger_4.0.0_amd64.deb"
fi
ROOT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
if [[ -f "$ROOT_DIR/backend/desktop_launcher.py" ]]; then
  exec python3 "$ROOT_DIR/backend/desktop_launcher.py" "$@"
fi
