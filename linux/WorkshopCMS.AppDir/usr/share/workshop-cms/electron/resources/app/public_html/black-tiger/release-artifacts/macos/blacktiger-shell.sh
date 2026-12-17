#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
echo "BLACK TIGER v4.0.0 macOS CLI Shell"
exec python3 "$SCRIPT_DIR/../portable/blacktiger_shell.py" "$@"
