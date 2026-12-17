#!/usr/bin/env python3
"""
BLACK TIGER v4.0.0 - Universal Multi-OS Auto-Installer & Toolchain Bootstrapper
Supported OS: Windows 10/11, macOS, Linux, Android (Termux)
Public Repo: https://github.com/biswakosh/BlackTiger
"""
import os
import platform
import shutil
import subprocess
import sys
import webbrowser

REQUIRED_TOOLS = [
    ("python3", "Python 3.11+"),
    ("node", "Node.js 20 LTS"),
    ("git", "Git SCM"),
    ("nmap", "Nmap Network Security Scanner"),
    ("gcc", "C/C++ Compiler (gcc/g++)"),
]


def main() -> None:
    print(f"BLACK TIGER v4.0.0 Universal Installer ({platform.system()} {platform.machine()})")
    for cmd, name in REQUIRED_TOOLS:
        resolved = shutil.which(cmd)
        print(f"  [{'OK' if resolved else '--'}] {name}: {resolved or 'Not on PATH'}")

    app_root = os.path.dirname(os.path.abspath(__file__))
    req_file = os.path.join(app_root, "requirements.txt")
    if os.path.exists(req_file):
        subprocess.run([sys.executable, "-m", "pip", "install", "-r", req_file, "--quiet"], check=False)

    webbrowser.open("http://127.0.0.1:3000")
    if shutil.which("npm") and os.path.exists(os.path.join(app_root, "package.json")):
        subprocess.run(["npm", "start"], cwd=app_root, shell=(platform.system() == "Windows"))
    else:
        subprocess.run([sys.executable, "-m", "backend.api"], cwd=app_root)


if __name__ == "__main__":
    main()
