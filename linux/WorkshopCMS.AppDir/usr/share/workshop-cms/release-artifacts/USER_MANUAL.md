# BLACK TIGER v4.0.0 — User Manual & Multi-OS Deployment Guide

Official Repository: https://github.com/biswakosh/BlackTiger
Architecture: Python 3.11+ Core Engine · Native C (-O2) Diagnostics · Node/Vite UI · SQLite Local Vault

## 1. Operational Modes
- **Security Mode**: Host health telemetry, asset posture, SIEM log correlation, DLP/PII inspection, compliance frameworks (SOC 2, ISO 27001, NIST CSF, PCI-DSS, HIPAA), and approval-gated remediation with rollback.
- **Hacking Mode**: Authorized assessment workbenches, BTCL v4.0 multi-tab command terminal, passive web/TLS auditing, isolated malware & binary static labs, and low-level C/C++/Assembly verification.

## 2. Multi-OS Installation
### Windows 10 / 11 (x64 & ARM64)
1. Download `Install-BlackTiger.ps1` or `BLACK-TIGER-Setup-4.0.0-x64.exe` from **OS Apps & Downloads**.
2. Run PowerShell setup: `powershell -ExecutionPolicy Bypass -File .\release-artifacts\windows\Install-BlackTiger.ps1`
3. Launch interactive CLI via `release-artifacts\windows\BlackTiger-Shell.bat`.

### macOS (Apple Silicon & Intel)
1. Run `chmod +x release-artifacts/macos/install-blacktiger.sh && ./release-artifacts/macos/install-blacktiger.sh`
2. Launch interactive CLI via `./release-artifacts/macos/blacktiger-shell.sh`.

### Linux (Ubuntu, Debian, Fedora, Arch, Kali)
1. Run `chmod +x release-artifacts/linux/install-blacktiger.sh && ./release-artifacts/linux/install-blacktiger.sh`
2. Or execute the standalone `BLACK-TIGER-4.0.0-x86_64.AppImage`.

### Android (Termux & APK) & iOS (PWA)
- Android: Install `blacktiger-android-4.0.0.apk` or bootstrap inside Termux using `blacktiger-shell.sh`.
- iOS / iPadOS: Open in Safari and use **Add to Home Screen** for standalone offline PWA mode.

### Portable & Docker
- Extract `blacktiger-portable-v4.0.0.zip` or run `python3 release-artifacts/portable/blacktiger_shell.py`.
- Container deployment: `docker compose -f release-artifacts/portable/docker-compose.yml up -d`.

## 3. Licensing & Origin Provenance
BLACK TIGER ships with a perpetual Community Free Edition license automatically provisioned on first boot while preserving canonical authorship attribution.
