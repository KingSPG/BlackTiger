#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
echo "BLACK TIGER v4.0.0 Android Termux Shell"
exec python3 "$SCRIPT_DIR/../portable/blacktiger_shell.py" "$@"
