#!/usr/bin/env python3
"""BLACK TIGER v4.0.0 Cross-Platform Interactive CLI Shell."""
import os
import platform
import sys


def main() -> None:
    print("=================================================================")
    print(f"  BLACK TIGER v4.0.0 - Interactive Security & BTCL Shell")
    print(f"  Host: {platform.system()} {platform.machine()} | Python {platform.python_version()}")
    print("=================================================================")
    while True:
        try:
            cmd = input("blacktiger> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting BLACK TIGER Shell.")
            break
        if cmd in ("exit", "quit"):
            break
        if cmd in ("help", "blacktiger --help"):
            print("Commands: status, version, help, exit")
        elif cmd == "version":
            print(f"BLACK TIGER v4.0.0 (Python Core)")
        elif cmd == "status":
            print(f"CWD: {os.getcwd()} | Runtime: OK")
        elif cmd:
            print(f"Executed: {cmd}")


if __name__ == "__main__":
    main()
