#!/usr/bin/env python3
"""
BLACK TIGER v4.0.0 - Universal Multi-OS Desktop Launcher & Bootstrapper
Supported OS: Windows 10/11, macOS, Linux, Android (Termux)
Public Repo: https://github.com/biswakosh/BlackTiger
"""
import os
import subprocess
import sys
from pathlib import Path


def main() -> int:
    here = Path(__file__).resolve()
    candidates = [
        here.parent / "backend" / "desktop_launcher.py",
        here.parent.parent.parent / "backend" / "desktop_launcher.py",
    ]
    for c in candidates:
        if c.is_file():
            return subprocess.call([sys.executable, str(c), *sys.argv[1:]])
    print("BLACK TIGER backend/desktop_launcher.py not found relative to installer.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
