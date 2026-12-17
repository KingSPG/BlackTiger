# BLACK TIGER v4.0.0 — User Manual & Multi-OS Deployment Guide

Official Repository: https://github.com/biswakosh/BlackTiger
Architecture: Python 3.12 Runtime · Native C (-O2) Diagnostics · React UI (dist/) · SQLite Local Vault

## 1. Operational Modes
- **Security Mode**: Host health telemetry, asset posture, SIEM log correlation, DLP/PII inspection, compliance frameworks (SOC 2, ISO 27001, NIST CSF, PCI-DSS, HIPAA), and approval-gated remediation with rollback.
- **Hacking Mode**: Authorized assessment workbenches, BTCL v4.0 multi-tab command terminal, passive web/TLS auditing, isolated malware & binary static labs, and low-level C/C++/Assembly verification.

## 2. Multi-OS Installation
### Windows 10 / 11 (x64 & ARM64)
1. Download `BLACK-TIGER-Setup-4.0.0-x64.exe` from **OS Apps & Downloads** (or `Desktop/windows/`).
2. Double-click the installer — Python 3.12 runtime and the built BLACK TIGER web/API gateway are bundled automatically with zero external setup required.
3. Launch anytime from your Desktop shortcut (`BLACK TIGER`) or `BLACK-TIGER.exe`.

### macOS (Apple Silicon & Intel)
1. Download and mount `BLACK-TIGER-4.0.0-universal.dmg`.
2. Drag `BLACK TIGER.app` to `Applications` or run `Install BLACK TIGER.command`.

### Linux (Ubuntu, Debian, Fedora, Arch, Kali)
1. Download `BLACK-TIGER-4.0.0-x86_64.AppImage`, make it executable (`chmod +x`), and launch directly.
2. Or install on Debian/Ubuntu with `sudo dpkg -i black-tiger_4.0.0_amd64.deb` and run `black-tiger`.

### Android (Termux & APK) & iOS (PWA)
- Android: Install `blacktiger-android-4.0.0.apk` or bootstrap inside Termux using `blacktiger-shell.sh`.
- iOS / iPadOS: Open in Safari and use **Add to Home Screen** for standalone offline PWA mode.

### Portable & Docker
- Extract `blacktiger-portable-v4.0.0.zip` and run `python3 backend/desktop_launcher.py`.
- Container deployment: `docker compose -f release-artifacts/portable/docker-compose.yml up -d`.

## 3. Licensing & Origin Provenance
BLACK TIGER ships with a perpetual Community Free Edition license automatically provisioned on first boot while preserving canonical authorship attribution.
