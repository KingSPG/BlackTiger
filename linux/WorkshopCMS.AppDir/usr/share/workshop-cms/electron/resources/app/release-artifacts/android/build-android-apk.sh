#!/usr/bin/env bash
set -euo pipefail
echo "=== BLACK TIGER v4.0.0 Android / Termux Setup ==="
if command -v pkg >/dev/null 2>&1; then
  pkg update -y && pkg install -y python nodejs git clang nmap
fi
echo "[OK] Android / Termux environment prepared."
