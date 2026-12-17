#!/usr/bin/env bash
set -euo pipefail
echo "=== BLACK TIGER v4.0.0 Linux Installer ==="
if command -v apt-get >/dev/null 2>&1; then
  echo "[*] Debian/Ubuntu detected. Ensure python3, nodejs, npm, gcc, and nmap are installed."
elif command -v dnf >/dev/null 2>&1; then
  echo "[*] Fedora/RHEL detected."
elif command -v pacman >/dev/null 2>&1; then
  echo "[*] Arch Linux detected."
fi
python3 -m pip install -r requirements.txt --quiet || true
echo "[OK] BLACK TIGER Linux setup complete."
