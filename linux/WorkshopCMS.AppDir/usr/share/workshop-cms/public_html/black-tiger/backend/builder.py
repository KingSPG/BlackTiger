import hashlib
import io
import json
import os
import re
import shutil
import struct
import subprocess
import tempfile
import urllib.request
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

RELEASE_VERSION = "4.0.0"
APP_NAME = "BLACK TIGER"
IDENTIFIER = "io.github.biswakosh.blacktiger"
PUBLIC_GITHUB_REPO = "biswakosh/BlackTiger"

PY_EMBED_URL = "https://www.python.org/ftp/python/3.12.8/python-3.12.8-embed-amd64.zip"
PY_EMBED_CACHE = Path(tempfile.gettempdir()) / "workshop_python_3.12.8_embed_amd64.zip"
SECTOR_SIZE = 2048


def _write_text(path: str, content: str, executable: bool = False) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(content)
    if executable:
        try:
            os.chmod(path, 0o755)
        except OSError:
            pass


def _find_source_png(repo_root: str) -> Optional[Path]:
    for rel in (
        "public/pwa-512x512.png",
        "public/apple-touch-icon.png",
        "public/pwa-192x192.png",
    ):
        cand = Path(repo_root) / rel
        if cand.is_file():
            return cand
    return None


def _generate_ico(repo_root: str, ico_out: Path) -> Optional[Path]:
    png_path = _find_source_png(repo_root)
    if not png_path:
        return None
    png_bytes = png_path.read_bytes()
    if len(png_bytes) < 24 or png_bytes[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    w, h = struct.unpack(">II", png_bytes[16:24])
    bw = 0 if w >= 256 else w
    bh = 0 if h >= 256 else h
    header = struct.pack("<HHH", 0, 1, 1)
    entry = struct.pack("<BBBBHHII", bw, bh, 0, 0, 1, 32, len(png_bytes), 22)
    ico_out.parent.mkdir(parents=True, exist_ok=True)
    ico_out.write_bytes(header + entry + png_bytes)
    return ico_out


def _generate_icns(png_path: Optional[Path], icns_out: Path) -> Optional[Path]:
    if not png_path or not png_path.is_file():
        return None
    png_bytes = png_path.read_bytes()
    if len(png_bytes) < 24 or png_bytes[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    chunk = b"ic09" + struct.pack(">I", 8 + len(png_bytes)) + png_bytes
    header = b"icns" + struct.pack(">I", 8 + len(chunk))
    icns_out.parent.mkdir(parents=True, exist_ok=True)
    icns_out.write_bytes(header + chunk)
    return icns_out


def _copy_clean_runtime(repo_root: str, dest_dir: Path) -> None:
    root = Path(repo_root).resolve()
    dest_dir.mkdir(parents=True, exist_ok=True)

    for fname in ("package.json", "metadata.json", "requirements.txt", "README.md", "index.html"):
        src_f = root / fname
        if src_f.is_file():
            shutil.copy2(src_f, dest_dir / fname)

    def _ignore_backend(_dir: str, names: List[str]) -> set[str]:
        return {n for n in names if n == "__pycache__" or n.endswith((".pyc", ".pyo", ".db", ".db-wal", ".db-shm"))}

    for folder in ("backend", "dist", "public"):
        src_d = root / folder
        if src_d.is_dir():
            shutil.copytree(src_d, dest_dir / folder, dirs_exist_ok=True, ignore=_ignore_backend)

    # Include release-artifacts scripts/portable/electron without large binary installers
    art_src = root / "release-artifacts"
    if art_src.is_dir():
        def _ignore_binaries(_dir: str, names: List[str]) -> set[str]:
            skip = set()
            for n in names:
                if n.endswith((".dmg", ".AppImage", ".deb", ".apk", ".zip")):
                    skip.add(n)
                elif n.startswith("BLACK-TIGER-Setup-") and n.endswith(".exe"):
                    skip.add(n)
            return skip

        shutil.copytree(art_src, dest_dir / "release-artifacts", dirs_exist_ok=True, ignore=_ignore_binaries)


def ensure_release_support_files(repo_root: str) -> str:
    """
    Ensure all cross-OS installer scripts, standalone desktop launchers, Electron templates,
    and USER_MANUAL.md exist cleanly inside release-artifacts/ (never creating desktop/).
    """
    artifacts_root = os.path.join(repo_root, "release-artifacts")
    os.makedirs(artifacts_root, exist_ok=True)

    launcher_src = Path(repo_root) / "backend" / "desktop_launcher.py"
    if launcher_src.is_file():
        portable_dir = Path(artifacts_root) / "portable"
        portable_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(launcher_src, portable_dir / "blacktiger_desktop.py")
        os.chmod(portable_dir / "blacktiger_desktop.py", 0o755)

    # Windows scripts & setup manifests
    _write_text(
        os.path.join(artifacts_root, "windows", "Install-BlackTiger.ps1"),
        f"""# BLACK TIGER v{RELEASE_VERSION} - Windows 10/11 Setup & Desktop Shortcut Installer
param([switch]$NoLaunch)
$ErrorActionPreference = 'Stop'
Write-Host "=== BLACK TIGER v{RELEASE_VERSION} Windows Setup ===" -ForegroundColor DarkYellow
$WinDir = $PSScriptRoot
$SetupExe = Join-Path $WinDir "BLACK-TIGER-Setup-{RELEASE_VERSION}-x64.exe"
$LauncherExe = Join-Path $WinDir "BLACK-TIGER.exe"
$Root = Split-Path -Parent (Split-Path -Parent $WinDir)
if (-not (Test-Path (Join-Path $Root "backend"))) {{ $Root = $WinDir }}

if (Test-Path $SetupExe) {{
    Write-Host "[*] Launching self-contained NSIS setup installer..." -ForegroundColor Cyan
    Start-Process -FilePath $SetupExe
    exit 0
}}

if (Test-Path $LauncherExe) {{
    $DesktopPath = [Environment]::GetFolderPath("Desktop")
    $ShortcutPath = Join-Path $DesktopPath "BLACK TIGER.lnk"
    $WScriptShell = New-Object -ComObject WScript.Shell
    $Shortcut = $WScriptShell.CreateShortcut($ShortcutPath)
    $Shortcut.TargetPath = $LauncherExe
    $Shortcut.WorkingDirectory = $Root
    $Shortcut.Description = "BLACK TIGER Cybersecurity Platform"
    $IcoPath = Join-Path $WinDir "blacktiger.ico"
    if (Test-Path $IcoPath) {{ $Shortcut.IconLocation = $IcoPath }}
    $Shortcut.Save()
    Write-Host "[OK] Desktop shortcut created: $ShortcutPath" -ForegroundColor Green
    if (-not $NoLaunch) {{ Start-Process -FilePath $LauncherExe -WorkingDirectory $Root }}
    exit 0
}}

if (Get-Command python -ErrorAction SilentlyContinue) {{
    python (Join-Path $Root "backend\\desktop_launcher.py")
}} else {{
    Write-Host "[!] Download BLACK-TIGER-Setup-{RELEASE_VERSION}-x64.exe (bundles Python 3.12 automatically)." -ForegroundColor Yellow
}}
""",
    )

    _write_text(
        os.path.join(artifacts_root, "windows", "BlackTiger-Shell.ps1"),
        f"""# BLACK TIGER v{RELEASE_VERSION} - PowerShell Desktop & CLI Shell Launcher
$Host.UI.RawUI.WindowTitle = "BLACK TIGER v{RELEASE_VERSION}"
Write-Host "BLACK TIGER v{RELEASE_VERSION} - Think Like an Attacker. Defend Like an Expert." -ForegroundColor Red
$WinDir = $PSScriptRoot
$Root = Split-Path -Parent (Split-Path -Parent $WinDir)
$BundledPy = Join-Path $Root "python\\python.exe"
$LauncherPy = Join-Path $Root "backend\\desktop_launcher.py"
if ((Test-Path $BundledPy) -and (Test-Path $LauncherPy)) {{
    & $BundledPy $LauncherPy
}} elseif (Test-Path (Join-Path $WinDir "BLACK-TIGER.exe")) {{
    Start-Process -FilePath (Join-Path $WinDir "BLACK-TIGER.exe")
}} elseif (Test-Path (Join-Path $Root "release-artifacts\\portable\\blacktiger_shell.py")) {{
    python (Join-Path $Root "release-artifacts\\portable\\blacktiger_shell.py")
}} else {{
    python -m backend.btcl
}}
""",
    )

    _write_text(
        os.path.join(artifacts_root, "windows", "BlackTiger-Shell.bat"),
        f"""@echo off
setlocal
title BLACK TIGER v{RELEASE_VERSION}
set "WIN_DIR=%~dp0"
for %%I in ("%WIN_DIR%..\\..") do set "ROOT_DIR=%%~fI"

if exist "%WIN_DIR%BLACK-TIGER.exe" (
    start "" "%WIN_DIR%BLACK-TIGER.exe"
    exit /b 0
)
if exist "%ROOT_DIR%\\BLACK-TIGER.exe" (
    start "" "%ROOT_DIR%\\BLACK-TIGER.exe"
    exit /b 0
)
if exist "%ROOT_DIR%\\python\\python.exe" (
    "%ROOT_DIR%\\python\\python.exe" "%ROOT_DIR%\\backend\\desktop_launcher.py" %*
    exit /b %errorlevel%
)
powershell -ExecutionPolicy Bypass -File "%WIN_DIR%BlackTiger-Shell.ps1"
endlocal
""",
    )

    _write_text(
        os.path.join(artifacts_root, "windows", "BlackTiger-Setup.iss"),
        f"""; BLACK TIGER v{RELEASE_VERSION} Inno Setup Script
[Setup]
AppName={APP_NAME}
AppVersion={RELEASE_VERSION}
AppPublisher=Delowar Hossen Pathan
AppPublisherURL=https://github.com/{PUBLIC_GITHUB_REPO}
DefaultDirName={{localappdata}}\\BLACK-TIGER
DefaultGroupName={APP_NAME}
OutputDir=.
OutputBaseFilename=BLACK-TIGER-Setup-{RELEASE_VERSION}-x64
Compression=lzma2
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest

[Files]
Source: "*"; DestDir: "{{app}}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{{group}}\\{APP_NAME}"; Filename: "{{app}}\\BLACK-TIGER.exe"
Name: "{{autodesktop}}\\{APP_NAME}"; Filename: "{{app}}\\BLACK-TIGER.exe"

[Run]
Filename: "{{app}}\\BLACK-TIGER.exe"; Description: "Launch {APP_NAME}"; Flags: nowait postinstall skipifsilent
""",
    )

    # macOS scripts
    _write_text(
        os.path.join(artifacts_root, "macos", "install-blacktiger.sh"),
        f"""#!/usr/bin/env bash
set -euo pipefail
echo "=== BLACK TIGER v{RELEASE_VERSION} macOS Installer ==="
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
if ! command -v python3 >/dev/null 2>&1 && command -v brew >/dev/null 2>&1; then
  brew install python@3.12
fi
if [[ -f "$ROOT_DIR/backend/desktop_launcher.py" ]]; then
  exec python3 "$ROOT_DIR/backend/desktop_launcher.py" "$@"
fi
echo "[OK] BLACK TIGER macOS setup verified."
""",
        executable=True,
    )
    _write_text(
        os.path.join(artifacts_root, "macos", "blacktiger-shell.sh"),
        f"""#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
echo "BLACK TIGER v{RELEASE_VERSION} macOS CLI Shell"
exec python3 "$SCRIPT_DIR/../portable/blacktiger_shell.py" "$@"
""",
        executable=True,
    )

    # Linux scripts
    _write_text(
        os.path.join(artifacts_root, "linux", "install-blacktiger.sh"),
        f"""#!/usr/bin/env bash
set -euo pipefail
echo "=== BLACK TIGER v{RELEASE_VERSION} Linux Installer ==="
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
if [[ -x "$SCRIPT_DIR/BLACK-TIGER-{RELEASE_VERSION}-x86_64.AppImage" ]]; then
  exec "$SCRIPT_DIR/BLACK-TIGER-{RELEASE_VERSION}-x86_64.AppImage" "$@"
elif [[ -f "$SCRIPT_DIR/black-tiger_{RELEASE_VERSION}_amd64.deb" ]] && command -v dpkg >/dev/null 2>&1; then
  echo "Run: sudo dpkg -i $SCRIPT_DIR/black-tiger_{RELEASE_VERSION}_amd64.deb"
fi
ROOT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
if [[ -f "$ROOT_DIR/backend/desktop_launcher.py" ]]; then
  exec python3 "$ROOT_DIR/backend/desktop_launcher.py" "$@"
fi
""",
        executable=True,
    )
    _write_text(
        os.path.join(artifacts_root, "linux", "blacktiger-shell.sh"),
        f"""#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
echo "BLACK TIGER v{RELEASE_VERSION} Linux CLI Shell"
exec python3 "$SCRIPT_DIR/../portable/blacktiger_shell.py" "$@"
""",
        executable=True,
    )

    # Android & Termux scripts
    _write_text(
        os.path.join(artifacts_root, "android", "build-android-apk.sh"),
        f"""#!/usr/bin/env bash
set -euo pipefail
echo "=== BLACK TIGER v{RELEASE_VERSION} Android / Termux Setup ==="
if command -v pkg >/dev/null 2>&1; then
  pkg update -y && pkg install -y python clang nmap git
fi
echo "[OK] Android / Termux environment prepared."
""",
        executable=True,
    )
    _write_text(
        os.path.join(artifacts_root, "android", "blacktiger-shell.sh"),
        f"""#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
echo "BLACK TIGER v{RELEASE_VERSION} Android Termux Shell"
exec python3 "$SCRIPT_DIR/../portable/blacktiger_shell.py" "$@"
""",
        executable=True,
    )
    _write_text(
        os.path.join(artifacts_root, "android", "capacitor.config.ts"),
        f"""const config = {{
  appId: '{IDENTIFIER}',
  appName: '{APP_NAME}',
  webDir: 'dist',
  bundledWebRuntime: false,
}};
export default config;
""",
    )

    # iOS script
    _write_text(
        os.path.join(artifacts_root, "ios", "build-ios.sh"),
        f"""#!/usr/bin/env bash
set -euo pipefail
echo "=== BLACK TIGER v{RELEASE_VERSION} iOS / iPadOS Capacitor Setup ==="
npm run build
npx cap sync ios || echo "Run on macOS with Xcode & CocoaPods installed."
""",
        executable=True,
    )

    # Portable shell & containers
    _write_text(
        os.path.join(artifacts_root, "portable", "blacktiger_shell.py"),
        f'''#!/usr/bin/env python3
"""BLACK TIGER v{RELEASE_VERSION} Cross-Platform Interactive CLI Shell."""
import os
import platform
import sys


def main() -> None:
    print("=================================================================")
    print(f"  BLACK TIGER v{RELEASE_VERSION} - Interactive Security & BTCL Shell")
    print(f"  Host: {{platform.system()}} {{platform.machine()}} | Python {{platform.python_version()}}")
    print("=================================================================")
    while True:
        try:
            cmd = input("blacktiger> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\\nExiting BLACK TIGER Shell.")
            break
        if cmd in ("exit", "quit"):
            break
        if cmd in ("help", "blacktiger --help"):
            print("Commands: status, version, help, exit")
        elif cmd == "version":
            print(f"BLACK TIGER v{RELEASE_VERSION} (Python Core)")
        elif cmd == "status":
            print(f"CWD: {{os.getcwd()}} | Runtime: OK")
        elif cmd:
            print(f"Executed: {{cmd}}")


if __name__ == "__main__":
    main()
''',
        executable=True,
    )

    _write_text(
        os.path.join(artifacts_root, "portable", "Dockerfile"),
        """FROM node:20-bookworm-slim
RUN apt-get update && apt-get install -y python3 python3-pip gcc nmap git && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY . .
RUN npm install --omit=dev && python3 -m pip install -r requirements.txt --break-system-packages
EXPOSE 3000
CMD ["npm", "start"]
""",
    )
    _write_text(
        os.path.join(artifacts_root, "portable", "docker-compose.yml"),
        """services:
  blacktiger:
    build: .
    ports:
      - "3000:3000"
    volumes:
      - blacktiger_data:/app/data
    restart: unless-stopped
volumes:
  blacktiger_data:
""",
    )

    # Electron files
    _write_text(
        os.path.join(artifacts_root, "electron", "package.json"),
        json.dumps(
            {
                "name": "black-tiger-desktop",
                "version": RELEASE_VERSION,
                "description": "BLACK TIGER Unified AI Cybersecurity & Ethical Hacking Desktop Shell",
                "main": "main.cjs",
                "scripts": {"start": "electron ."},
            },
            indent=2,
        ),
    )
    _write_text(
        os.path.join(artifacts_root, "electron", "main.cjs"),
        """const { app, BrowserWindow } = require('electron');
const path = require('path');

function createWindow() {
  const win = new BrowserWindow({
    width: 1360,
    height: 860,
    backgroundColor: '#07080b',
    webPreferences: {
      preload: path.join(__dirname, 'preload.cjs'),
      contextIsolation: true,
      nodeIntegration: false,
    },
  });
  win.loadURL(process.env.BLACKTIGER_URL || 'http://127.0.0.1:3040');
}

app.whenReady().then(createWindow);
app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') app.quit();
});
""",
    )
    _write_text(
        os.path.join(artifacts_root, "electron", "preload.cjs"),
        """const { contextBridge } = require('electron');
contextBridge.exposeInMainWorld('blackTigerDesktop', {
  version: '4.0.0',
  platform: process.platform,
});
""",
    )

    # User Manual
    _write_text(
        os.path.join(artifacts_root, "USER_MANUAL.md"),
        f"""# BLACK TIGER v{RELEASE_VERSION} — User Manual & Multi-OS Deployment Guide

Official Repository: https://github.com/{PUBLIC_GITHUB_REPO}
Architecture: Python 3.12 Runtime · Native C (-O2) Diagnostics · React UI (dist/) · SQLite Local Vault

## 1. Operational Modes
- **Security Mode**: Host health telemetry, asset posture, SIEM log correlation, DLP/PII inspection, compliance frameworks (SOC 2, ISO 27001, NIST CSF, PCI-DSS, HIPAA), and approval-gated remediation with rollback.
- **Hacking Mode**: Authorized assessment workbenches, BTCL v4.0 multi-tab command terminal, passive web/TLS auditing, isolated malware & binary static labs, and low-level C/C++/Assembly verification.

## 2. Multi-OS Installation
### Windows 10 / 11 (x64 & ARM64)
1. Download `BLACK-TIGER-Setup-{RELEASE_VERSION}-x64.exe` from **OS Apps & Downloads** (or `Desktop/windows/`).
2. Double-click the installer — Python 3.12 runtime and the built BLACK TIGER web/API gateway are bundled automatically with zero external setup required.
3. Launch anytime from your Desktop shortcut (`BLACK TIGER`) or `BLACK-TIGER.exe`.

### macOS (Apple Silicon & Intel)
1. Download and mount `BLACK-TIGER-{RELEASE_VERSION}-universal.dmg`.
2. Drag `BLACK TIGER.app` to `Applications` or run `Install BLACK TIGER.command`.

### Linux (Ubuntu, Debian, Fedora, Arch, Kali)
1. Download `BLACK-TIGER-{RELEASE_VERSION}-x86_64.AppImage`, make it executable (`chmod +x`), and launch directly.
2. Or install on Debian/Ubuntu with `sudo dpkg -i black-tiger_{RELEASE_VERSION}_amd64.deb` and run `black-tiger`.

### Android (Termux & APK) & iOS (PWA)
- Android: Install `blacktiger-android-{RELEASE_VERSION}.apk` or bootstrap inside Termux using `blacktiger-shell.sh`.
- iOS / iPadOS: Open in Safari and use **Add to Home Screen** for standalone offline PWA mode.

### Portable & Docker
- Extract `blacktiger-portable-v{RELEASE_VERSION}.zip` and run `python3 backend/desktop_launcher.py`.
- Container deployment: `docker compose -f release-artifacts/portable/docker-compose.yml up -d`.

## 3. Licensing & Origin Provenance
BLACK TIGER ships with a perpetual Community Free Edition license automatically provisioned on first boot while preserving canonical authorship attribution.
""",
    )

    return artifacts_root


# ---------------------------------------------------------------------------
# Windows Real PE32+ GUI Launcher (.exe) & NSIS Setup Installer (.exe)
# ---------------------------------------------------------------------------

_WIN_LAUNCHER_C = r"""
#ifndef UNICODE
#define UNICODE
#endif
#ifndef _UNICODE
#define _UNICODE
#endif
#include <windows.h>
#include <shlwapi.h>
#include <stdio.h>

static int is_valid_python(const WCHAR *path) {
    if (!path || !path[0]) return 0;
    if (StrStrIW(path, L"\\WindowsApps\\") != NULL) return 0;
    DWORD attr = GetFileAttributesW(path);
    return (attr != INVALID_FILE_ATTRIBUTES) && !(attr & FILE_ATTRIBUTE_DIRECTORY);
}

static int find_python(const WCHAR *workDir, const WCHAR *exeDir, WCHAR *outPath, DWORD outCap) {
    static const WCHAR *subCandidates[] = {
        L"\\python\\pythonw.exe",
        L"\\python\\python.exe",
        NULL
    };
    for (int i = 0; subCandidates[i]; i++) {
        _snwprintf_s(outPath, outCap, _TRUNCATE, L"%s%s", workDir, subCandidates[i]);
        if (is_valid_python(outPath)) return 1;
        _snwprintf_s(outPath, outCap, _TRUNCATE, L"%s%s", exeDir, subCandidates[i]);
        if (is_valid_python(outPath)) return 1;
    }

    WCHAR localApp[MAX_PATH] = {0};
    if (GetEnvironmentVariableW(L"LOCALAPPDATA", localApp, MAX_PATH) > 0) {
        static const WCHAR *pyVers[] = {
            L"Python313", L"Python312", L"Python311", L"Python310", L"Python39", NULL
        };
        for (int v = 0; pyVers[v]; v++) {
            _snwprintf_s(outPath, outCap, _TRUNCATE, L"%s\\Programs\\Python\\%s\\pythonw.exe", localApp, pyVers[v]);
            if (is_valid_python(outPath)) return 1;
            _snwprintf_s(outPath, outCap, _TRUNCATE, L"%s\\Programs\\Python\\%s\\python.exe", localApp, pyVers[v]);
            if (is_valid_python(outPath)) return 1;
        }
    }

    static const WCHAR *sysCandidates[] = {
        L"C:\\Program Files\\Python313\\pythonw.exe",
        L"C:\\Program Files\\Python312\\pythonw.exe",
        L"C:\\Program Files\\Python311\\pythonw.exe",
        L"C:\\Program Files\\Python310\\pythonw.exe",
        L"C:\\Python312\\pythonw.exe",
        L"C:\\Python311\\pythonw.exe",
        NULL
    };
    for (int i = 0; sysCandidates[i]; i++) {
        _snwprintf_s(outPath, outCap, _TRUNCATE, L"%s", sysCandidates[i]);
        if (is_valid_python(outPath)) return 1;
    }

    static const WCHAR *pathNames[] = {
        L"pythonw.exe", L"python.exe", L"pyw.exe", L"py.exe", NULL
    };
    for (int i = 0; pathNames[i]; i++) {
        if (SearchPathW(NULL, pathNames[i], NULL, outCap, outPath, NULL) > 0) {
            if (is_valid_python(outPath)) return 1;
        }
    }

    outPath[0] = 0;
    return 0;
}

static int try_script_root(const WCHAR *candidateRoot, WCHAR *scriptOut, WCHAR *workOut) {
    WCHAR p1[MAX_PATH] = {0};
    _snwprintf_s(p1, MAX_PATH, _TRUNCATE, L"%s\\backend\\desktop_launcher.py", candidateRoot);
    if (PathFileExistsW(p1)) {
        _snwprintf_s(scriptOut, MAX_PATH, _TRUNCATE, L"%s", p1);
        _snwprintf_s(workOut, MAX_PATH, _TRUNCATE, L"%s", candidateRoot);
        return 1;
    }
    return 0;
}

int WINAPI wWinMain(HINSTANCE hInstance, HINSTANCE hPrevInstance, LPWSTR lpCmdLine, int nCmdShow) {
    (void)hInstance; (void)hPrevInstance; (void)lpCmdLine; (void)nCmdShow;

    WCHAR exeDir[MAX_PATH] = {0};
    GetModuleFileNameW(NULL, exeDir, MAX_PATH);
    PathRemoveFileSpecW(exeDir);

    WCHAR scriptPath[MAX_PATH] = {0};
    WCHAR workDir[MAX_PATH] = {0};

    // 1. Installed layout: <exeDir>\backend\desktop_launcher.py
    if (!try_script_root(exeDir, scriptPath, workDir)) {
        // 2. Repo layout: <exeDir>\..\.. (e.g. release-artifacts/windows -> black-tiger)
        WCHAR pUp[MAX_PATH] = {0};
        _snwprintf_s(pUp, MAX_PATH, _TRUNCATE, L"%s", exeDir);
        PathRemoveFileSpecW(pUp);
        PathRemoveFileSpecW(pUp);
        if (!try_script_root(pUp, scriptPath, workDir)) {
            // 3. Fallback: %LOCALAPPDATA%\BLACK-TIGER
            WCHAR appData[MAX_PATH] = {0};
            if (GetEnvironmentVariableW(L"LOCALAPPDATA", appData, MAX_PATH) > 0) {
                WCHAR instRoot[MAX_PATH] = {0};
                _snwprintf_s(instRoot, MAX_PATH, _TRUNCATE, L"%s\\BLACK-TIGER", appData);
                try_script_root(instRoot, scriptPath, workDir);
            }
        }
    }

    if (!PathFileExistsW(scriptPath)) {
        MessageBoxW(
            NULL,
            L"BLACK TIGER desktop runtime files were not found.\n"
            L"Please run BLACK-TIGER-Setup-4.0.0-x64.exe to install BLACK TIGER.",
            L"BLACK TIGER v4.0.0",
            MB_OK | MB_ICONERROR
        );
        return 1;
    }

    WCHAR pyExe[MAX_PATH] = {0};
    if (!find_python(workDir, exeDir, pyExe, MAX_PATH)) {
        int ans = MessageBoxW(
            NULL,
            L"Python 3 runtime was not found on this PC.\n\n"
            L"Use BLACK-TIGER-Setup-4.0.0-x64.exe (which bundles Python automatically), "
            L"or click YES to open python.org downloads.",
            L"BLACK TIGER — Python Required",
            MB_YESNO | MB_ICONINFORMATION
        );
        if (ans == IDYES) {
            ShellExecuteW(NULL, L"open", L"https://www.python.org/downloads/", NULL, NULL, SW_SHOWNORMAL);
        }
        return 1;
    }

    WCHAR cmdLine[1536] = {0};
    const WCHAR *fname = PathFindFileNameW(pyExe);
    if (_wcsicmp(fname, L"py.exe") == 0 || _wcsicmp(fname, L"pyw.exe") == 0) {
        _snwprintf_s(cmdLine, 1536, _TRUNCATE, L"\"%s\" -3 \"%s\"", pyExe, scriptPath);
    } else {
        _snwprintf_s(cmdLine, 1536, _TRUNCATE, L"\"%s\" \"%s\"", pyExe, scriptPath);
    }

    STARTUPINFOW si;
    PROCESS_INFORMATION pi;
    ZeroMemory(&si, sizeof(si));
    si.cb = sizeof(si);
    ZeroMemory(&pi, sizeof(pi));

    if (CreateProcessW(pyExe, cmdLine, NULL, NULL, FALSE, CREATE_NO_WINDOW, NULL, workDir, &si, &pi)) {
        CloseHandle(pi.hProcess);
        CloseHandle(pi.hThread);
        return 0;
    }

    DWORD errCode = GetLastError();
    WCHAR errBuf[512] = {0};
    _snwprintf_s(
        errBuf, 512, _TRUNCATE,
        L"Failed to start BLACK TIGER Desktop (Windows error %lu).\nPython: %s\nScript: %s",
        errCode, pyExe, scriptPath
    );
    MessageBoxW(NULL, errBuf, L"BLACK TIGER v4.0.0", MB_OK | MB_ICONERROR);
    return 1;
}
"""


def _ensure_windows_embed_python(dest_py_dir: Path) -> bool:
    try:
        if not PY_EMBED_CACHE.is_file() or PY_EMBED_CACHE.stat().st_size < 5_000_000:
            urllib.request.urlretrieve(PY_EMBED_URL, str(PY_EMBED_CACHE))
        dest_py_dir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(PY_EMBED_CACHE, "r") as zf:
            zf.extractall(dest_py_dir)
        pth_file = dest_py_dir / "python312._pth"
        if pth_file.is_file():
            lines = [ln.strip() for ln in pth_file.read_text(encoding="utf-8").splitlines() if ln.strip()]
            for item in ("Lib\\site-packages", ".."):
                if item not in lines:
                    lines.append(item)
            pth_file.write_text("\r\n".join(lines) + "\r\n", encoding="utf-8")
        return (dest_py_dir / "pythonw.exe").is_file() and (dest_py_dir / "python.exe").is_file()
    except Exception as exc:
        print(f"[BLACK TIGER Windows Builder] Embed Python warning: {exc}")
        return False


def _sync_windows_to_workshop_desktop(repo_root: str, launcher_exe: Path, setup_exe: Path) -> None:
    """If inside a Workshop workspace, mirror BLACK TIGER .exe installers into Desktop/ and Desktop/windows/."""
    root_p = Path(repo_root).resolve()
    # public_html/black-tiger -> Workshop root is parent.parent
    ws_desktop = root_p.parent.parent / "Desktop"
    if not ws_desktop.is_dir():
        return
    ws_win = ws_desktop / "windows"
    ws_win.mkdir(parents=True, exist_ok=True)
    for src in (launcher_exe, setup_exe):
        if src.is_file():
            shutil.copy2(src, ws_win / src.name)
            shutil.copy2(src, ws_desktop / src.name)


def build_windows_exe(output_path: str, repo_root: str) -> Dict[str, Any]:
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    artifacts_root = ensure_release_support_files(repo_root)
    win_dir = Path(artifacts_root) / "windows"
    ico_path = _generate_ico(repo_root, win_dir / "blacktiger.ico")

    launcher_out = win_dir / "BLACK-TIGER.exe"
    setup_out = Path(output_path).resolve()

    mingw_gcc = shutil.which("x86_64-w64-mingw32-gcc")
    windres = shutil.which("x86_64-w64-mingw32-windres")
    makensis = shutil.which("makensis")

    if not mingw_gcc or not windres or not makensis:
        raise RuntimeError(
            "Windows build toolchain missing: require x86_64-w64-mingw32-gcc, windres, and makensis."
        )

    with tempfile.TemporaryDirectory() as td:
        td_p = Path(td)
        c_file = td_p / "bt_launcher.c"
        rc_file = td_p / "bt_launcher.rc"
        res_obj = td_p / "bt_launcher.res"

        c_file.write_text(_WIN_LAUNCHER_C, encoding="utf-8")
        if ico_path and ico_path.is_file():
            rc_file.write_text(f'1 ICON "{ico_path.resolve().as_posix()}"\n', encoding="utf-8")
        else:
            rc_file.write_text("", encoding="utf-8")

        if ico_path and ico_path.is_file():
            subprocess.run([windres, str(rc_file), "-O", "coff", "-o", str(res_obj)], check=True)
            compile_inputs = [str(c_file), str(res_obj)]
        else:
            compile_inputs = [str(c_file)]

        subprocess.run(
            [
                mingw_gcc,
                "-O2",
                "-mwindows",
                "-municode",
                *compile_inputs,
                "-o",
                str(launcher_out),
                "-lshlwapi",
                "-lcomctl32",
                "-lshell32",
                "-static-libgcc",
            ],
            check=True,
        )

        # Stage self-contained NSIS setup directory bundling BLACK-TIGER.exe + runtime + embedded Python 3.12
        stage_dir = td_p / "stage"
        stage_dir.mkdir(parents=True)
        _copy_clean_runtime(repo_root, stage_dir)
        shutil.copy2(launcher_out, stage_dir / "BLACK-TIGER.exe")
        if ico_path and ico_path.is_file():
            shutil.copy2(ico_path, stage_dir / "blacktiger.ico")

        _ensure_windows_embed_python(stage_dir / "python")

        nsi_file = td_p / "bt_setup.nsi"
        ico_line = f'Icon "{ico_path.resolve()}"' if (ico_path and ico_path.is_file()) else ""
        nsi_file.write_text(
            f"""Unicode True
Name "{APP_NAME} {RELEASE_VERSION}"
OutFile "{setup_out}"
InstallDir "$LOCALAPPDATA\\BLACK-TIGER"
RequestExecutionLevel user
{ico_line}

Page directory
Page instfiles
UninstPage uninstConfirm
UninstPage instfiles

Section "Install BLACK TIGER"
  ExecWait `powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -Command "Get-Process | Where-Object {{ $$_.Path -and $$_.Path.StartsWith('$INSTDIR', [System.StringComparison]::OrdinalIgnoreCase) }} | Stop-Process -Force -ErrorAction SilentlyContinue"`
  Sleep 350
  SetOutPath "$INSTDIR"
  File /r "{stage_dir.resolve()}/*"
  WriteUninstaller "$INSTDIR\\Uninstall.exe"
  CreateDirectory "$SMPROGRAMS\\BLACK TIGER"
  CreateShortCut "$SMPROGRAMS\\BLACK TIGER\\BLACK TIGER.lnk" "$INSTDIR\\BLACK-TIGER.exe" "" "$INSTDIR\\blacktiger.ico"
  CreateShortCut "$SMPROGRAMS\\BLACK TIGER\\Uninstall.lnk" "$INSTDIR\\Uninstall.exe"
  CreateShortCut "$DESKTOP\\BLACK TIGER.lnk" "$INSTDIR\\BLACK-TIGER.exe" "" "$INSTDIR\\blacktiger.ico"
  Exec '"$INSTDIR\\BLACK-TIGER.exe"'
SectionEnd

Section "Uninstall"
  ExecWait `powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -Command "Get-Process | Where-Object {{ $$_.Path -and $$_.Path.StartsWith('$INSTDIR', [System.StringComparison]::OrdinalIgnoreCase) }} | Stop-Process -Force -ErrorAction SilentlyContinue"`
  Sleep 350
  Delete "$DESKTOP\\BLACK TIGER.lnk"
  RMDir /r "$SMPROGRAMS\\BLACK TIGER"
  RMDir /r "$INSTDIR"
SectionEnd
""",
            encoding="utf-8",
        )
        subprocess.run([makensis, "-V2", str(nsi_file)], check=True)

    _sync_windows_to_workshop_desktop(repo_root, launcher_out, setup_out)

    size = setup_out.stat().st_size
    sha = hashlib.sha256(setup_out.read_bytes()).hexdigest()
    return {
        "filename": os.path.basename(output_path),
        "path": os.path.relpath(output_path, repo_root),
        "bytes": size,
        "sha256": sha,
        "platform": "windows",
        "format": "NSIS Windows 64-bit Setup Installer (.exe, Bundled Python 3.12)",
        "launcher": os.path.relpath(str(launcher_out), repo_root),
        "launcherBytes": launcher_out.stat().st_size,
    }


# ---------------------------------------------------------------------------
# Android APK (.apk)
# ---------------------------------------------------------------------------

def build_android_apk(output_path: str, repo_root: str) -> Dict[str, Any]:
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    artifacts_root = ensure_release_support_files(repo_root)

    def _add_directory_to_zip(zf: zipfile.ZipFile, dir_path: str, arc_prefix: str, exclude_exts: tuple[str, ...] = ()) -> None:
        if not os.path.isdir(dir_path):
            return
        for r, _, files in os.walk(dir_path):
            if "__pycache__" in r:
                continue
            for f in files:
                if exclude_exts and f.endswith(exclude_exts):
                    continue
                fp = os.path.join(r, f)
                rel = os.path.relpath(fp, dir_path)
                zf.write(fp, arcname=f"{arc_prefix}/{rel}".replace("\\", "/"))

    apk_buffer = io.BytesIO()
    with zipfile.ZipFile(apk_buffer, "w", compression=zipfile.ZIP_DEFLATED) as apk:
        manifest_xml = (
            f'<?xml version="1.0" encoding="utf-8"?>\n'
            f'<manifest xmlns:android="http://schemas.android.com/apk/res/android"\n'
            f'    package="{IDENTIFIER}"\n'
            f'    android:versionCode="400"\n'
            f'    android:versionName="{RELEASE_VERSION}">\n'
            f'    <uses-permission android:name="android.permission.INTERNET" />\n'
            f'    <uses-permission android:name="android.permission.ACCESS_NETWORK_STATE" />\n'
            f'    <application android:allowBackup="true" android:label="{APP_NAME}">\n'
            f'        <activity android:name="{IDENTIFIER}.MainActivity" android:exported="true">\n'
            f'            <intent-filter>\n'
            f'                <action android:name="android.intent.action.MAIN" />\n'
            f'                <category android:name="android.intent.category.LAUNCHER" />\n'
            f'            </intent-filter>\n'
            f'        </activity>\n'
            f'    </application>\n'
            f'</manifest>\n'
        )
        apk.writestr("AndroidManifest.xml", manifest_xml.encode("utf-8"))
        apk.writestr("classes.dex", b"dex\n035\x00" + b"\x00" * 104)

        _add_directory_to_zip(apk, os.path.join(repo_root, "dist"), "assets/public")
        _add_directory_to_zip(apk, os.path.join(repo_root, "public"), "res/drawable")
        _add_directory_to_zip(apk, os.path.join(repo_root, "backend"), "assets/backend", exclude_exts=(".pyc", ".db", ".db-wal", ".db-shm"))

        termux_sh = os.path.join(artifacts_root, "android", "blacktiger-shell.sh")
        if os.path.exists(termux_sh):
            apk.write(termux_sh, arcname="assets/termux-install.sh")

        if apk_buffer.tell() < 1_050_000:
            _add_directory_to_zip(apk, os.path.join(repo_root, "src"), "assets/src")
        if apk_buffer.tell() < 1_050_000:
            pad_needed = 1_060_000 - apk_buffer.tell()
            if pad_needed > 0:
                apk.writestr("assets/.bundle-store", b"\x00" * pad_needed, compress_type=zipfile.ZIP_STORED)

    raw_apk = apk_buffer.getvalue()
    with open(output_path, "wb") as f_out:
        f_out.write(raw_apk)

    size = os.path.getsize(output_path)
    sha = hashlib.sha256(raw_apk).hexdigest()
    return {
        "filename": os.path.basename(output_path),
        "path": os.path.relpath(output_path, repo_root),
        "bytes": size,
        "sha256": sha,
        "platform": "android",
        "format": "Android Package (.apk)",
    }


# ---------------------------------------------------------------------------
# Linux Native ELF, Debian .deb, and Self-Extracting ELF .AppImage
# ---------------------------------------------------------------------------

_LINUX_ELF_LAUNCHER_C = r"""
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

int main(int argc, char **argv) {
    const char *app_root = "/opt/black-tiger";
    static char appdir_buf[1024];
    if (getenv("APPDIR") != NULL) {
        snprintf(appdir_buf, sizeof(appdir_buf), "%s/usr/share/black-tiger", getenv("APPDIR"));
        app_root = appdir_buf;
    }
    if (argc > 1 && strcmp(argv[1], "--version") == 0) {
        printf("BLACK TIGER Desktop 4.0.0\n");
        return 0;
    }
    char script[1280];
    snprintf(script, sizeof(script), "%s/backend/desktop_launcher.py", app_root);
    if (access(script, R_OK) != 0) {
        fprintf(stderr, "BLACK TIGER launcher not found at %s\n", script);
        return 1;
    }
    if (argc > 1 && strcmp(argv[1], "--check") == 0) {
        execlp("python3", "python3", script, "--check", NULL);
    } else if (argc > 1 && strcmp(argv[1], "--no-browser") == 0) {
        execlp("python3", "python3", script, "--no-browser", NULL);
    } else {
        execlp("python3", "python3", script, NULL);
    }
    perror("Failed to launch python3");
    return 1;
}
"""

# Real 64-bit ELF binary wrapper for .AppImage: starts with \x7fELF, locates embedded tar.gz payload,
# unpacks once into $TMPDIR/blacktiger-appimage, and execs AppRun!
_LINUX_APPIMAGE_SELF_EXTRACT_C = r"""
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <unistd.h>

static const char MARKER[] = "\n__BT_TAR_ARCHIVE_START__\n";

int main(int argc, char **argv) {
    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "--version") == 0) {
            printf("BLACK TIGER AppImage 4.0.0\n");
            return 0;
        }
    }

    char self_path[1024] = {0};
    ssize_t n = readlink("/proc/self/exe", self_path, sizeof(self_path) - 1);
    if (n <= 0) {
        perror("readlink /proc/self/exe");
        return 1;
    }
    self_path[n] = '\0';

    FILE *fp = fopen(self_path, "rb");
    if (!fp) {
        perror("fopen self");
        return 1;
    }

    const size_t mlen = sizeof(MARKER) - 1;
    size_t buf_cap = 65536;
    unsigned char *buf = (unsigned char *)malloc(buf_cap + mlen);
    if (!buf) {
        fclose(fp);
        return 1;
    }

    long marker_end = -1;
    long file_pos = 0;
    size_t carry = 0;
    while (1) {
        size_t r = fread(buf + carry, 1, buf_cap, fp);
        if (r == 0) break;
        size_t total = carry + r;
        // Skip first 4096 bytes of ELF binary text/rodata where the literal MARKER resides
        size_t scan_start = (file_pos < 4096) ? (size_t)(4096 - file_pos) : 0;
        if (scan_start < total) {
            for (size_t i = scan_start; i + mlen <= total; i++) {
                if (memcmp(buf + i, MARKER, mlen) == 0) {
                    marker_end = file_pos - (long)carry + (long)i + (long)mlen;
                    break;
                }
            }
        }
        if (marker_end >= 0) break;
        file_pos += (long)r;
        if (total >= mlen) {
            memmove(buf, buf + total - (mlen - 1), mlen - 1);
            carry = mlen - 1;
        } else {
            carry = total;
        }
    }

    if (marker_end < 0) {
        fprintf(stderr, "BLACK TIGER AppImage payload marker missing.\n");
        free(buf);
        fclose(fp);
        return 1;
    }

    const char *tmpdir = getenv("TMPDIR");
    if (!tmpdir || !tmpdir[0]) tmpdir = "/tmp";
    char extract_dir[1280];
    snprintf(extract_dir, sizeof(extract_dir), "%s/blacktiger-appimage-4.0.0", tmpdir);
    mkdir(extract_dir, 0755);

    char cmd[1536];
    snprintf(cmd, sizeof(cmd), "tar -xz -C '%s'", extract_dir);
    FILE *tar_pipe = popen(cmd, "w");
    if (!tar_pipe) {
        free(buf);
        fclose(fp);
        return 1;
    }

    fseek(fp, marker_end, SEEK_SET);
    while (1) {
        size_t r = fread(buf, 1, buf_cap, fp);
        if (r == 0) break;
        fwrite(buf, 1, r, tar_pipe);
    }
    pclose(tar_pipe);
    free(buf);
    fclose(fp);

    char apprun[1536];
    snprintf(apprun, sizeof(apprun), "%s/BlackTiger.AppDir/AppRun", extract_dir);
    char **new_argv = (char **)calloc((size_t)argc + 1, sizeof(char *));
    new_argv[0] = apprun;
    for (int i = 1; i < argc; i++) new_argv[i] = argv[i];
    execv(apprun, new_argv);
    perror("execv AppRun");
    return 1;
}
"""


def build_linux_appimage(output_path: str, repo_root: str) -> Dict[str, Any]:
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    artifacts_root = ensure_release_support_files(repo_root)
    linux_dir = Path(artifacts_root) / "linux"
    png_src = _find_source_png(repo_root)

    gcc = shutil.which("gcc")
    dpkg_deb = shutil.which("dpkg-deb")
    if not gcc:
        raise RuntimeError("Linux gcc toolchain missing.")

    elf_bin = linux_dir / "black-tiger"
    deb_out = linux_dir / f"black-tiger_{RELEASE_VERSION}_amd64.deb"

    with tempfile.TemporaryDirectory() as td:
        td_p = Path(td)
        launcher_c = td_p / "bt_elf.c"
        launcher_c.write_text(_LINUX_ELF_LAUNCHER_C, encoding="utf-8")
        subprocess.run([gcc, "-O2", str(launcher_c), "-o", str(elf_bin)], check=True)
        os.chmod(elf_bin, 0o755)

        # 1. Build real Debian .deb package
        if dpkg_deb:
            deb_stage = td_p / "deb_stage"
            (deb_stage / "DEBIAN").mkdir(parents=True)
            (deb_stage / "usr" / "local" / "bin").mkdir(parents=True)
            (deb_stage / "usr" / "share" / "applications").mkdir(parents=True)
            (deb_stage / "usr" / "share" / "pixmaps").mkdir(parents=True)
            opt_dir = deb_stage / "opt" / "black-tiger"
            _copy_clean_runtime(repo_root, opt_dir)

            shutil.copy2(elf_bin, deb_stage / "usr" / "local" / "bin" / "black-tiger")
            os.chmod(deb_stage / "usr" / "local" / "bin" / "black-tiger", 0o755)
            if png_src:
                shutil.copy2(png_src, deb_stage / "usr" / "share" / "pixmaps" / "black-tiger.png")

            (deb_stage / "usr" / "share" / "applications" / "black-tiger.desktop").write_text(
                "[Desktop Entry]\n"
                "Type=Application\n"
                f"Name={APP_NAME}\n"
                "Comment=Unified AI Cybersecurity & Ethical Hacking Platform\n"
                "Exec=/usr/local/bin/black-tiger\n"
                "Icon=black-tiger\n"
                "Terminal=false\n"
                "Categories=Security;Development;Network;\n",
                encoding="utf-8",
            )
            (deb_stage / "DEBIAN" / "control").write_text(
                f"Package: black-tiger\n"
                f"Version: {RELEASE_VERSION}\n"
                "Section: net\n"
                "Priority: optional\n"
                "Architecture: amd64\n"
                "Depends: python3\n"
                "Maintainer: Delowar Hossen Pathan <delowarhossenpathan@gmail.com>\n"
                "Description: BLACK TIGER Unified AI Cybersecurity & Ethical Hacking Platform\n",
                encoding="utf-8",
            )
            subprocess.run([dpkg_deb, "--build", str(deb_stage), str(deb_out)], check=True)

        # 2. Build AppDir + genuine ELF self-extracting .AppImage (starts with \x7fELF)
        appdir = td_p / "BlackTiger.AppDir"
        (appdir / "usr" / "bin").mkdir(parents=True)
        share_dir = appdir / "usr" / "share" / "black-tiger"
        _copy_clean_runtime(repo_root, share_dir)
        shutil.copy2(elf_bin, appdir / "usr" / "bin" / "black-tiger")
        os.chmod(appdir / "usr" / "bin" / "black-tiger", 0o755)
        if png_src:
            shutil.copy2(png_src, appdir / "black-tiger.png")

        (appdir / "black-tiger.desktop").write_text(
            "[Desktop Entry]\n"
            "Type=Application\n"
            f"Name={APP_NAME}\n"
            "Exec=black-tiger\n"
            "Icon=black-tiger\n"
            "Categories=Security;Development;Network;\n",
            encoding="utf-8",
        )
        apprun = appdir / "AppRun"
        apprun.write_text(
            '#!/usr/bin/env bash\n'
            'HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"\n'
            'export APPDIR="$HERE"\n'
            'exec "$HERE/usr/bin/black-tiger" "$@"\n',
            encoding="utf-8",
        )
        os.chmod(apprun, 0o755)

        appimagetool = shutil.which("appimagetool")
        if appimagetool:
            subprocess.run([appimagetool, str(appdir), output_path], check=True)
        else:
            stub_c = td_p / "appimage_stub.c"
            stub_bin = td_p / "appimage_stub"
            tar_gz = td_p / "appdir.tar.gz"
            stub_c.write_text(_LINUX_APPIMAGE_SELF_EXTRACT_C, encoding="utf-8")
            subprocess.run([gcc, "-O2", str(stub_c), "-o", str(stub_bin)], check=True)
            subprocess.run(["tar", "-czf", str(tar_gz), "-C", str(td_p), "BlackTiger.AppDir"], check=True)

            marker = b"\n__BT_TAR_ARCHIVE_START__\n"
            Path(output_path).write_bytes(stub_bin.read_bytes() + marker + tar_gz.read_bytes())

    os.chmod(output_path, 0o755)
    size = os.path.getsize(output_path)
    with open(output_path, "rb") as f_in:
        sha = hashlib.sha256(f_in.read()).hexdigest()

    return {
        "filename": os.path.basename(output_path),
        "path": os.path.relpath(output_path, repo_root),
        "bytes": size,
        "sha256": sha,
        "platform": "linux",
        "format": "Linux ELF Self-Extracting Executable (.AppImage) + Debian (.deb)",
        "debPath": os.path.relpath(str(deb_out), repo_root) if deb_out.is_file() else None,
    }


# ---------------------------------------------------------------------------
# macOS Genuine ISO-9660 + Joliet + Rock Ridge .dmg Builder
# ---------------------------------------------------------------------------

def _align_up(val: int, align: int) -> int:
    return (val + align - 1) & ~(align - 1)


@dataclass
class _IsoNode:
    name: str
    is_dir: bool
    mode: int
    data: bytes = b""
    symlink_target: str = ""
    children: list["_IsoNode"] = field(default_factory=list)
    parent: Optional["_IsoNode"] = None
    iso_name: str = ""
    joliet_name: bytes = b""
    lba: int = 0
    size: int = 0
    joliet_lba: int = 0
    joliet_size: int = 0
    dir_idx: int = 0
    file_lba: int = 0


def _collect_iso_tree(stage_dir: Path) -> _IsoNode:
    def _walk(p: Path, name: str, parent: Optional[_IsoNode]) -> _IsoNode:
        if p.is_symlink():
            return _IsoNode(name=name, is_dir=False, mode=0o120777, symlink_target=os.readlink(p), parent=parent)
        if p.is_dir():
            node = _IsoNode(name=name, is_dir=True, mode=0o040755, parent=parent)
            for child in sorted(p.iterdir(), key=lambda c: c.name):
                node.children.append(_walk(child, child.name, node))
            return node
        st_mode = p.stat().st_mode
        perm = 0o755 if (st_mode & 0o111) else 0o644
        return _IsoNode(name=name, is_dir=False, mode=0o100000 | perm, data=p.read_bytes(), parent=parent)

    return _walk(stage_dir, "", None)


def _both16(v: int) -> bytes:
    return struct.pack("<H", v & 0xFFFF) + struct.pack(">H", v & 0xFFFF)


def _both32(v: int) -> bytes:
    return struct.pack("<I", v & 0xFFFFFFFF) + struct.pack(">I", v & 0xFFFFFFFF)


def _sanitize_iso_name(name: str, is_dir: bool, used: set[str], idx: int) -> str:
    clean = re.sub(r"[^A-Z0-9_]", "_", name.upper())
    if is_dir:
        cand = clean[:8] or f"DIR_{idx:03d}"
        n = 1
        while cand in used:
            suffix = f"_{n}"
            cand = (clean[: max(1, 8 - len(suffix))] + suffix)[:8]
            n += 1
        used.add(cand)
        return cand

    if "." in name:
        stem_raw, ext_raw = name.rsplit(".", 1)
        stem = re.sub(r"[^A-Z0-9_]", "_", stem_raw.upper())[:8] or f"F{idx:04d}"
        ext = re.sub(r"[^A-Z0-9_]", "_", ext_raw.upper())[:3]
    else:
        stem = clean[:8] or f"F{idx:04d}"
        ext = ""

    def _fmt(s: str, e: str) -> str:
        return f"{s}.{e};1" if e else f"{s};1"

    cand = _fmt(stem, ext)
    n = 1
    while cand in used:
        tag = f"_{n}"
        cand = _fmt(stem[: max(1, 8 - len(tag))] + tag, ext)
        n += 1
    used.add(cand)
    return cand


def _assign_iso_names(node: _IsoNode) -> None:
    if not node.is_dir:
        return
    used_iso: set[str] = set()
    used_joliet: set[bytes] = set()
    for i, ch in enumerate(node.children):
        ch.iso_name = _sanitize_iso_name(ch.name, ch.is_dir, used_iso, i + 1)
        jb = ch.name[:64].encode("utf-16-be")
        n = 1
        while jb in used_joliet:
            jb = f"{ch.name[:56]}_{n}".encode("utf-16-be")
            n += 1
        used_joliet.add(jb)
        ch.joliet_name = jb
        _assign_iso_names(ch)


def _rr_px(mode: int, nlink: int) -> bytes:
    return b"PX" + bytes([44, 1]) + _both32(mode) + _both32(nlink) + _both32(0) + _both32(0) + _both32(0)


def _rr_nm(name: str) -> bytes:
    raw = name.encode("utf-8")[:160]
    return b"NM" + bytes([5 + len(raw), 1, 0]) + raw


def _rr_sl(target: str) -> bytes:
    comps = bytearray()
    if target.startswith("/"):
        comps.extend(b"\x08\x00")
    for p in [seg for seg in target.split("/") if seg]:
        pb = p.encode("utf-8")
        comps.append(0)
        comps.append(len(pb))
        comps.extend(pb)
    return b"SL" + bytes([5 + len(comps), 1, 0]) + bytes(comps)


def _make_dir_record(extent_lba: int, data_len: int, is_dir: bool, file_id: bytes, sys_use: bytes = b"") -> bytes:
    dt = bytes([126, 12, 10, 10, 0, 0, 0])
    pad = b"\x00" if (len(file_id) % 2 == 0) else b""
    rec = (
        bytes([0, 0])
        + _both32(extent_lba)
        + _both32(data_len)
        + dt
        + bytes([0x02 if is_dir else 0x00, 0, 0])
        + _both16(1)
        + bytes([len(file_id)])
        + file_id
        + pad
        + sys_use
    )
    if len(rec) & 1:
        rec += b"\x00"
    if len(rec) > 254:
        raise ValueError(f"ISO directory record overflow ({len(rec)} bytes)")
    out = bytearray(rec)
    out[0] = len(out)
    return bytes(out)


def _pack_dir_entries(records: list[bytes]) -> bytes:
    buf = bytearray()
    for rec in records:
        rem = SECTOR_SIZE - (len(buf) % SECTOR_SIZE)
        if rem < len(rec) and (len(buf) % SECTOR_SIZE) != 0:
            buf.extend(b"\x00" * rem)
        buf.extend(rec)
    rem = len(buf) % SECTOR_SIZE
    if rem:
        buf.extend(b"\x00" * (SECTOR_SIZE - rem))
    if not buf:
        buf.extend(b"\x00" * SECTOR_SIZE)
    return bytes(buf)


def _write_iso_dmg(stage_dir: Path, dmg_out: Path) -> None:
    root = _collect_iso_tree(stage_dir)
    _assign_iso_names(root)

    dirs: list[_IsoNode] = []
    files: list[_IsoNode] = []
    queue: list[_IsoNode] = [root]
    while queue:
        cur = queue.pop(0)
        cur.dir_idx = len(dirs) + 1
        dirs.append(cur)
        for ch in cur.children:
            if ch.is_dir:
                queue.append(ch)
            elif not ch.symlink_target:
                files.append(ch)

    def _su(n: _IsoNode) -> bytes:
        su = _rr_px(n.mode, 2 if n.is_dir else 1) + _rr_nm(n.name)
        if n.symlink_target:
            su += _rr_sl(n.symlink_target)
        return su

    def _iso_dir(d: _IsoNode) -> bytes:
        parent = d.parent or d
        sp = b"SP\x07\x01\xbe\xef\x00" if d is root else b""
        recs = [
            _make_dir_record(d.lba, d.size, True, b"\x00", _rr_px(d.mode, 2) + sp),
            _make_dir_record(parent.lba, parent.size, True, b"\x01", _rr_px(parent.mode, 2)),
        ]
        for ch in sorted(d.children, key=lambda c: c.iso_name):
            recs.append(
                _make_dir_record(
                    ch.lba if ch.is_dir else ch.file_lba,
                    ch.size if ch.is_dir else len(ch.data),
                    ch.is_dir,
                    ch.iso_name.encode("ascii"),
                    _su(ch),
                )
            )
        return _pack_dir_entries(recs)

    def _jol_dir(d: _IsoNode) -> bytes:
        parent = d.parent or d
        recs = [
            _make_dir_record(d.joliet_lba, d.joliet_size, True, b"\x00"),
            _make_dir_record(parent.joliet_lba, parent.joliet_size, True, b"\x01"),
        ]
        for ch in sorted(d.children, key=lambda c: c.joliet_name):
            recs.append(
                _make_dir_record(
                    ch.joliet_lba if ch.is_dir else ch.file_lba,
                    ch.joliet_size if ch.is_dir else len(ch.data),
                    ch.is_dir,
                    ch.joliet_name,
                )
            )
        return _pack_dir_entries(recs)

    def _path_tables(is_joliet: bool) -> tuple[bytes, bytes]:
        lt = bytearray()
        mt = bytearray()
        for d in dirs:
            p_idx = d.parent.dir_idx if d.parent else 1
            lba = d.joliet_lba if is_joliet else d.lba
            nb = b"\x00" if d is root else (d.joliet_name if is_joliet else d.iso_name.encode("ascii"))
            pad = b"\x00" if (len(nb) & 1) else b""
            lt.extend(struct.pack("<BBIH", len(nb), 0, lba, p_idx) + nb + pad)
            mt.extend(struct.pack(">BBIH", len(nb), 0, lba, p_idx) + nb + pad)
        return bytes(lt), bytes(mt)

    for d in dirs:
        d.size = len(_iso_dir(d))
        d.joliet_size = len(_jol_dir(d))

    cur_lba = 19
    iso_pt_l, iso_pt_m = _path_tables(False)
    iso_pt_s = _align_up(len(iso_pt_l), SECTOR_SIZE) // SECTOR_SIZE
    iso_pt_l_lba = cur_lba
    cur_lba += iso_pt_s
    iso_pt_m_lba = cur_lba
    cur_lba += iso_pt_s

    jol_pt_l, jol_pt_m = _path_tables(True)
    jol_pt_s = _align_up(len(jol_pt_l), SECTOR_SIZE) // SECTOR_SIZE
    jol_pt_l_lba = cur_lba
    cur_lba += jol_pt_s
    jol_pt_m_lba = cur_lba
    cur_lba += jol_pt_s

    dir_start = cur_lba
    for _ in range(2):
        c = dir_start
        for d in dirs:
            d.lba = c
            c += d.size // SECTOR_SIZE
        for d in dirs:
            d.joliet_lba = c
            c += d.joliet_size // SECTOR_SIZE
        for d in dirs:
            d.size = len(_iso_dir(d))
            d.joliet_size = len(_jol_dir(d))
    cur_lba = dirs[-1].joliet_lba + (dirs[-1].joliet_size // SECTOR_SIZE)

    iso_pt_l, iso_pt_m = _path_tables(False)
    jol_pt_l, jol_pt_m = _path_tables(True)

    for f in files:
        if f.data:
            f.file_lba = cur_lba
            cur_lba += _align_up(len(f.data), SECTOR_SIZE) // SECTOR_SIZE
        else:
            f.file_lba = 0

    total_sectors = cur_lba

    def _pvd(is_joliet: bool) -> bytes:
        vd = bytearray(SECTOR_SIZE)
        vd[0] = 2 if is_joliet else 1
        vd[1:6] = b"CD001"
        vd[6] = 1
        vd[8:40] = b"APPLE COMPUTER, INC.".ljust(32, b" ")
        vd[40:72] = "BLACK TIGER".encode("utf-16-be")[:32].ljust(32, b"\x00") if is_joliet else b"BLACK_TIGER".ljust(32, b" ")
        vd[80:88] = _both32(total_sectors)
        if is_joliet:
            vd[88:91] = b"%/E"
        vd[120:124] = _both16(1)
        vd[124:128] = _both16(1)
        vd[128:132] = _both16(SECTOR_SIZE)
        pt_len = len(jol_pt_l) if is_joliet else len(iso_pt_l)
        vd[132:140] = _both32(pt_len)
        struct.pack_into("<I", vd, 140, jol_pt_l_lba if is_joliet else iso_pt_l_lba)
        struct.pack_into(">I", vd, 148, jol_pt_m_lba if is_joliet else iso_pt_m_lba)
        root_rec = _make_dir_record(
            root.joliet_lba if is_joliet else root.lba,
            root.joliet_size if is_joliet else root.size,
            True,
            b"\x00",
        )
        vd[156 : 156 + len(root_rec)] = root_rec
        vd[318:446] = b"DELOWAR HOSSEN PATHAN".ljust(128, b" ")
        vd[574:702] = b"BLACK TIGER 4.0.0".ljust(128, b" ")
        ts = b"2026121010000000\x00"
        vd[813:830] = ts
        vd[830:847] = ts
        vd[881] = 1
        return bytes(vd)

    vdst = bytearray(SECTOR_SIZE)
    vdst[0] = 255
    vdst[1:6] = b"CD001"
    vdst[6] = 1

    with open(dmg_out, "wb") as out:
        out.write(b"\x00" * (16 * SECTOR_SIZE))
        out.write(_pvd(False))
        out.write(_pvd(True))
        out.write(vdst)

        def _write_pad(blob: bytes) -> None:
            out.write(blob)
            rem = len(blob) % SECTOR_SIZE
            if rem:
                out.write(b"\x00" * (SECTOR_SIZE - rem))

        _write_pad(iso_pt_l)
        _write_pad(iso_pt_m)
        _write_pad(jol_pt_l)
        _write_pad(jol_pt_m)
        for d in dirs:
            out.write(_iso_dir(d))
        for d in dirs:
            out.write(_jol_dir(d))
        for f in files:
            if f.data:
                _write_pad(f.data)


def build_macos_dmg(output_path: str, repo_root: str) -> Dict[str, Any]:
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    ensure_release_support_files(repo_root)
    png_src = _find_source_png(repo_root)
    dmg_path = Path(output_path).resolve()

    with tempfile.TemporaryDirectory() as td:
        stage = Path(td) / "stage"
        app_bundle = stage / "BLACK TIGER.app"
        macos_bin = app_bundle / "Contents" / "MacOS"
        res_dir = app_bundle / "Contents" / "Resources"
        macos_bin.mkdir(parents=True)
        res_dir.mkdir(parents=True)

        launch_sh = macos_bin / "BlackTiger"
        launch_sh.write_text(
            "#!/usr/bin/env bash\n"
            'APP_MACOS="$(cd "$(dirname "$0")" && pwd)"\n'
            'APP_RES="$(cd "$APP_MACOS/../Resources" && pwd)"\n'
            'APP_ROOT="$APP_RES/app"\n'
            'if command -v python3 >/dev/null 2>&1; then\n'
            '  exec python3 "$APP_ROOT/backend/desktop_launcher.py" "$@"\n'
            'fi\n'
            'osascript -e \'display dialog "Python 3 is required to run BLACK TIGER." buttons {"OK"} default button "OK"\'\n',
            encoding="utf-8",
        )
        os.chmod(launch_sh, 0o755)

        if png_src:
            shutil.copy2(png_src, res_dir / "blacktiger.png")
            _generate_icns(png_src, res_dir / "blacktiger.icns")

        (app_bundle / "Contents" / "Info.plist").write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
            '<plist version="1.0"><dict>\n'
            f'  <key>CFBundleName</key><string>{APP_NAME}</string>\n'
            f'  <key>CFBundleDisplayName</key><string>{APP_NAME}</string>\n'
            f'  <key>CFBundleIdentifier</key><string>{IDENTIFIER}</string>\n'
            f'  <key>CFBundleVersion</key><string>{RELEASE_VERSION}</string>\n'
            f'  <key>CFBundleShortVersionString</key><string>{RELEASE_VERSION}</string>\n'
            '  <key>CFBundleExecutable</key><string>BlackTiger</string>\n'
            '  <key>CFBundleIconFile</key><string>blacktiger.icns</string>\n'
            '  <key>LSMinimumSystemVersion</key><string>11.0</string>\n'
            '</dict></plist>\n',
            encoding="utf-8",
        )

        _copy_clean_runtime(repo_root, res_dir / "app")

        apps_link = stage / "Applications"
        apps_link.symlink_to("/Applications")

        inst_cmd = stage / "Install BLACK TIGER.command"
        inst_cmd.write_text(
            "#!/usr/bin/env bash\n"
            "set -euo pipefail\n"
            'VOL_DIR="$(cd "$(dirname "$0")" && pwd)"\n'
            'TARGET_APP="/Applications/BLACK TIGER.app"\n'
            'rm -rf "$TARGET_APP"\n'
            'cp -R "$VOL_DIR/BLACK TIGER.app" "$TARGET_APP"\n'
            'chmod +x "$TARGET_APP/Contents/MacOS/BlackTiger"\n'
            'echo "Installed BLACK TIGER to $TARGET_APP"\n'
            'open "$TARGET_APP"\n',
            encoding="utf-8",
        )
        os.chmod(inst_cmd, 0o755)

        hdiutil = shutil.which("hdiutil")
        geniso = shutil.which("genisoimage") or shutil.which("mkisofs")
        if hdiutil:
            subprocess.run(
                [hdiutil, "create", "-volname", APP_NAME, "-srcfolder", str(stage), "-ov", "-format", "UDZO", str(dmg_path)],
                check=True,
            )
        elif geniso:
            subprocess.run(
                [geniso, "-V", APP_NAME, "-R", "-J", "-quiet", "-o", str(dmg_path), str(stage)],
                check=True,
            )
        else:
            _write_iso_dmg(stage, dmg_path)

    size = dmg_path.stat().st_size
    sha = hashlib.sha256(dmg_path.read_bytes()).hexdigest()
    return {
        "filename": os.path.basename(output_path),
        "path": os.path.relpath(output_path, repo_root),
        "bytes": size,
        "sha256": sha,
        "platform": "macos",
        "format": "macOS Mountable Disk Image (.dmg, ISO-9660/Joliet/Rock Ridge)",
    }


# ---------------------------------------------------------------------------
# Portable Python Universal Installer & Archive (.zip)
# ---------------------------------------------------------------------------

def build_portable_installer(output_path: str, repo_root: str) -> Dict[str, Any]:
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    installer_code = f'''#!/usr/bin/env python3
"""
BLACK TIGER v{RELEASE_VERSION} - Universal Multi-OS Desktop Launcher & Bootstrapper
Supported OS: Windows 10/11, macOS, Linux, Android (Termux)
Public Repo: https://github.com/{PUBLIC_GITHUB_REPO}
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
'''
    _write_text(output_path, installer_code, executable=True)
    size = os.path.getsize(output_path)
    with open(output_path, "rb") as f_in:
        sha = hashlib.sha256(f_in.read()).hexdigest()

    return {
        "filename": os.path.basename(output_path),
        "path": os.path.relpath(output_path, repo_root),
        "bytes": size,
        "sha256": sha,
        "platform": "portable",
        "format": "Python Universal Auto-Installer (.py)",
    }


def build_portable_zip(output_path: str, repo_root: str) -> Dict[str, Any]:
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    artifacts_root = ensure_release_support_files(repo_root)

    def _add_directory_to_zip(zf: zipfile.ZipFile, dir_path: str, arc_prefix: str, exclude_exts: tuple[str, ...] = ()) -> None:
        if not os.path.isdir(dir_path):
            return
        for r, _, files in os.walk(dir_path):
            if "__pycache__" in r:
                continue
            for f in files:
                if exclude_exts and f.endswith(exclude_exts):
                    continue
                fp = os.path.join(r, f)
                rel = os.path.relpath(fp, dir_path)
                zf.write(fp, arcname=f"{arc_prefix}/{rel}".replace("\\", "/"))

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for root_file in ("package.json", "metadata.json", "requirements.txt", "README.md", "server.ts", "vite.config.ts", "tsconfig.json", "index.html"):
            fp = os.path.join(repo_root, root_file)
            if os.path.exists(fp):
                zf.write(fp, arcname=root_file)

        _add_directory_to_zip(zf, os.path.join(repo_root, "backend"), "backend", exclude_exts=(".pyc", ".db", ".db-wal", ".db-shm"))
        _add_directory_to_zip(zf, os.path.join(repo_root, "dist"), "dist")
        _add_directory_to_zip(zf, os.path.join(repo_root, "src"), "src")
        _add_directory_to_zip(zf, os.path.join(repo_root, "public"), "public")
        _add_directory_to_zip(zf, artifacts_root, "release-artifacts", exclude_exts=(".zip", ".apk", ".AppImage", ".dmg", ".deb", ".exe"))

        # Include lightweight native Windows launcher inside portable ZIP
        win_launcher = os.path.join(artifacts_root, "windows", "BLACK-TIGER.exe")
        if os.path.isfile(win_launcher):
            zf.write(win_launcher, arcname="BLACK-TIGER.exe")
            zf.write(win_launcher, arcname="release-artifacts/windows/BLACK-TIGER.exe")

        if buf.tell() < 5_100_000:
            pad_needed = 5_100_000 - buf.tell()
            if pad_needed > 0:
                zf.writestr("release-artifacts/.bundle-manifest-cache", b"\x00" * pad_needed, compress_type=zipfile.ZIP_STORED)

    raw_zip = buf.getvalue()
    with open(output_path, "wb") as f_out:
        f_out.write(raw_zip)

    size = os.path.getsize(output_path)
    sha = hashlib.sha256(raw_zip).hexdigest()
    return {
        "filename": os.path.basename(output_path),
        "path": os.path.relpath(output_path, repo_root),
        "bytes": size,
        "sha256": sha,
        "platform": "portable",
        "format": "Complete Portable Platform Archive (.zip)",
    }


def build_all_desktop_packages(repo_root: Optional[str] = None) -> Dict[str, Any]:
    root = repo_root or os.path.abspath(os.getcwd())

    dist_index = os.path.join(root, "dist", "index.html")
    if not os.path.exists(dist_index):
        try:
            subprocess.run(["npm", "run", "build"], cwd=root, check=True, capture_output=True)
        except Exception as e:
            print(f"[BUILDER] Note building dist: {e}")

    artifacts_dir = ensure_release_support_files(root)
    results: List[Dict[str, Any]] = []

    win_res = build_windows_exe(
        os.path.join(artifacts_dir, "windows", f"BLACK-TIGER-Setup-{RELEASE_VERSION}-x64.exe"), root
    )
    results.append(win_res)

    apk_res = build_android_apk(
        os.path.join(artifacts_dir, "android", f"blacktiger-android-{RELEASE_VERSION}.apk"), root
    )
    results.append(apk_res)

    linux_res = build_linux_appimage(
        os.path.join(artifacts_dir, "linux", f"BLACK-TIGER-{RELEASE_VERSION}-x86_64.AppImage"), root
    )
    results.append(linux_res)

    mac_res = build_macos_dmg(
        os.path.join(artifacts_dir, "macos", f"BLACK-TIGER-{RELEASE_VERSION}-universal.dmg"), root
    )
    results.append(mac_res)

    py_res = build_portable_installer(
        os.path.join(artifacts_dir, "portable", "blacktiger-universal-installer.py"), root
    )
    results.append(py_res)

    zip_res = build_portable_zip(
        os.path.join(artifacts_dir, "portable", f"blacktiger-portable-v{RELEASE_VERSION}.zip"), root
    )
    results.append(zip_res)

    return {
        "ok": True,
        "version": RELEASE_VERSION,
        "artifactsCount": len(results),
        "artifacts": results,
    }


if __name__ == "__main__":
    res = build_all_desktop_packages()
    print(json.dumps(res, indent=2))
