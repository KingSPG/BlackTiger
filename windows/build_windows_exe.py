#!/usr/bin/env python3
"""
Build self-contained 64-bit Windows Electron v45.7.0 desktop executables using
official Electron runtime, Python 3.12.8 embeddable runtime, MinGW-w64, and NSIS:
1. `WorkshopCMS.exe` — Self-contained silent portable Electron Windows executable
   (no browser tab opening; runs Workshop CMS inside an Electron native window frame).
2. `Workshop-CMS-Setup-6.9.0-x64.exe` — Complete NSIS Setup Installer bundling
   Electron v45.7.0 + Python 3.12.8 + DB driver wheels + Workshop CMS.
"""

from __future__ import annotations

import os
import shutil
import struct
import subprocess
import tempfile
import urllib.request
import zipfile
from pathlib import Path

WIN_DIR = Path(__file__).resolve().parent
ROOT_DIR = WIN_DIR.parent.parent
APP_VERSION = "6.9.0"

ELECTRON_VERSION = "45.7.0"
ELECTRON_WIN_URL = f"https://github.com/electron/electron/releases/download/v{ELECTRON_VERSION}/electron-v{ELECTRON_VERSION}-win32-x64.zip"
ELECTRON_WIN_CACHE = Path(tempfile.gettempdir()) / f"electron-v{ELECTRON_VERSION}-win32-x64.zip"

PY_EMBED_URL = "https://www.python.org/ftp/python/3.12.8/python-3.12.8-embed-amd64.zip"
PY_EMBED_CACHE = Path(tempfile.gettempdir()) / "workshop_python_3.12.8_embed_amd64.zip"
WHEELS_CACHE_DIR = Path(tempfile.gettempdir()) / "workshop_win_wheels"


def generate_ico() -> Path | None:
    png_path = ROOT_DIR / "public" / "assets" / "aistudio" / "workshop_ms_8a71a585.png"
    ico_path = WIN_DIR / "workshop.ico"
    if not png_path.is_file():
        return ico_path if ico_path.is_file() else None
    png_bytes = png_path.read_bytes()
    if len(png_bytes) < 24 or png_bytes[:8] != b"\x89PNG\r\n\x1a\n":
        return ico_path if ico_path.is_file() else None
    w, h = struct.unpack(">II", png_bytes[16:24])
    bw = 0 if w >= 256 else w
    bh = 0 if h >= 256 else h
    header = struct.pack("<HHH", 0, 1, 1)
    entry = struct.pack("<BBBBHHII", bw, bh, 0, 0, 1, 32, len(png_bytes), 22)
    ico_path.write_bytes(header + entry + png_bytes)
    return ico_path


WIN_ELECTRON_STARTER_C = r"""
#ifndef UNICODE
#define UNICODE
#endif
#ifndef _UNICODE
#define _UNICODE
#endif
#include <windows.h>
#include <shlwapi.h>
#include <stdio.h>

static int file_exists_w(const WCHAR *p) {
    if (!p || !p[0]) return 0;
    DWORD attr = GetFileAttributesW(p);
    return (attr != INVALID_FILE_ATTRIBUTES) && !(attr & FILE_ATTRIBUTE_DIRECTORY);
}

static int launch_exe_w(const WCHAR *exePath, const WCHAR *workDir) {
    WCHAR cmdLine[1536] = {0};
    _snwprintf_s(cmdLine, 1536, _TRUNCATE, L"\"%s\"", exePath);
    STARTUPINFOW si;
    PROCESS_INFORMATION pi;
    ZeroMemory(&si, sizeof(si));
    si.cb = sizeof(si);
    ZeroMemory(&pi, sizeof(pi));
    if (CreateProcessW(exePath, cmdLine, NULL, NULL, FALSE, 0, NULL, workDir, &si, &pi)) {
        CloseHandle(pi.hProcess);
        CloseHandle(pi.hThread);
        return 1;
    }
    return 0;
}

int WINAPI wWinMain(HINSTANCE hInstance, HINSTANCE hPrevInstance, LPWSTR lpCmdLine, int nCmdShow) {
    (void)hInstance; (void)hPrevInstance; (void)lpCmdLine; (void)nCmdShow;

    WCHAR exeDir[MAX_PATH] = {0};
    GetModuleFileNameW(NULL, exeDir, MAX_PATH);
    PathRemoveFileSpecW(exeDir);

    const WCHAR *roots[4] = { exeDir, NULL, NULL, NULL };
    WCHAR instDir[MAX_PATH] = {0};
    WCHAR portDir[MAX_PATH] = {0};
    WCHAR appData[MAX_PATH] = {0};
    if (GetEnvironmentVariableW(L"LOCALAPPDATA", appData, MAX_PATH) > 0) {
        _snwprintf_s(instDir, MAX_PATH, _TRUNCATE, L"%s\\WorkshopCMS", appData);
        _snwprintf_s(portDir, MAX_PATH, _TRUNCATE, L"%s\\WorkshopCMS-Portable\\v6.9.0", appData);
        roots[1] = instDir;
        roots[2] = portDir;
    }

    WCHAR electronExe[MAX_PATH] = {0};
    WCHAR electronWork[MAX_PATH] = {0};
    for (int i = 0; i < 3; i++) {
        if (!roots[i] || !roots[i][0]) continue;
        _snwprintf_s(electronExe, MAX_PATH, _TRUNCATE, L"%s\\electron\\WorkshopCMS-Electron.exe", roots[i]);
        if (file_exists_w(electronExe)) {
            _snwprintf_s(electronWork, MAX_PATH, _TRUNCATE, L"%s\\electron", roots[i]);
            if (launch_exe_w(electronExe, electronWork)) {
                return 0;
            }
        }
        _snwprintf_s(electronExe, MAX_PATH, _TRUNCATE, L"%s\\electron\\electron.exe", roots[i]);
        if (file_exists_w(electronExe)) {
            _snwprintf_s(electronWork, MAX_PATH, _TRUNCATE, L"%s\\electron", roots[i]);
            if (launch_exe_w(electronExe, electronWork)) {
                return 0;
            }
        }
    }

    MessageBoxW(
        NULL,
        L"Workshop CMS Electron Desktop runtime was not found.\n"
        L"Please run Workshop-CMS-Setup-6.9.0-x64.exe or WorkshopCMS.exe.",
        L"Workshop CMS v6.9.0",
        MB_OK | MB_ICONERROR
    );
    return 1;
}
"""


def _ensure_electron_zip() -> Path:
    if not ELECTRON_WIN_CACHE.is_file() or ELECTRON_WIN_CACHE.stat().st_size < 40_000_000:
        print(f"[Workshop Windows Builder] Downloading Electron v{ELECTRON_VERSION} win32-x64...")
        urllib.request.urlretrieve(ELECTRON_WIN_URL, str(ELECTRON_WIN_CACHE))
    return ELECTRON_WIN_CACHE


def _unpack_electron(zip_path: Path, dest_dir: Path) -> None:
    dest_dir.mkdir(parents=True, exist_ok=True)
    unzip_bin = shutil.which("unzip")
    if unzip_bin:
        subprocess.run([unzip_bin, "-q", "-o", str(zip_path), "-d", str(dest_dir)], check=True)
    else:
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(dest_dir)
    loc_dir = dest_dir / "locales"
    if loc_dir.is_dir():
        for pak in loc_dir.glob("*.pak"):
            if pak.name not in ("en-US.pak", "bn.pak"):
                pak.unlink(missing_ok=True)
    default_asar = dest_dir / "resources" / "default_app.asar"
    if default_asar.is_file():
        default_asar.unlink()


def _bundle_database_drivers(dest_py_dir: Path) -> None:
    WHEELS_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    whls = list(WHEELS_CACHE_DIR.glob("*.whl"))
    if not whls:
        try:
            print("[Workshop Windows Builder] Fetching Windows database driver wheels...")
            subprocess.run([
                "pip3", "download",
                "--only-binary=:all:",
                "--platform=win_amd64",
                "--python-version=312",
                "--dest", str(WHEELS_CACHE_DIR),
                "pymysql", "pg8000", "scramp", "pymssql", "oracledb"
            ], check=True, stdout=subprocess.DEVNULL)
            whls = list(WHEELS_CACHE_DIR.glob("*.whl"))
        except Exception as exc:
            print(f"[Workshop Windows Builder] Warning: could not download wheels: {exc}")

    site_pkgs = dest_py_dir / "Lib" / "site-packages"
    site_pkgs.mkdir(parents=True, exist_ok=True)
    for whl in whls:
        try:
            with zipfile.ZipFile(whl, "r") as zf:
                zf.extractall(site_pkgs)
        except Exception as exc:
            print(f"[Workshop Windows Builder] Warning extracting {whl.name}: {exc}")


def _ensure_embeddable_python(dest_py_dir: Path) -> bool:
    try:
        if not PY_EMBED_CACHE.is_file() or PY_EMBED_CACHE.stat().st_size < 5_000_000:
            print("[Workshop Windows Builder] Fetching Python 3.12.8 embeddable runtime...")
            urllib.request.urlretrieve(PY_EMBED_URL, str(PY_EMBED_CACHE))
        dest_py_dir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(PY_EMBED_CACHE, "r") as zf:
            zf.extractall(dest_py_dir)
        _bundle_database_drivers(dest_py_dir)
        pth_file = dest_py_dir / "python312._pth"
        if pth_file.is_file():
            lines = [ln.strip() for ln in pth_file.read_text(encoding="utf-8").splitlines() if ln.strip()]
            for item in ("Lib\\site-packages", ".."):
                if item not in lines:
                    lines.append(item)
            pth_file.write_text("\r\n".join(lines) + "\r\n", encoding="utf-8")
        return (dest_py_dir / "pythonw.exe").is_file() and (dest_py_dir / "python.exe").is_file()
    except Exception as exc:
        print(f"[Workshop Windows Builder] Warning: embeddable Python error ({exc}).")
        return False


def _stage_clean_runtime(stage_dir: Path) -> None:
    stage_dir.mkdir(parents=True, exist_ok=True)
    excluded_top = {"node_modules", ".git", "__pycache__", ".pytest_cache"}
    base_ignore = shutil.ignore_patterns(
        "__pycache__",
        "*.pyc",
        "*.pyo",
        "*.db",
        "*.db-wal",
        "*.db-shm",
        "*.sqlite",
        "*.sqlite3",
        "*.log",
        ".env",
        ".env.*",
        "node_modules",
    )

    def _filtered_ignore(directory: str, names: list[str]) -> set[str]:
        ignored = set(base_ignore(directory, names))
        rel = Path(directory).resolve()
        if rel == (ROOT_DIR / "Tunnel").resolve():
            ignored.update({"logs", "bin"})
        if rel == (ROOT_DIR / "ws-content").resolve():
            ignored.update({"cache", "tmp", "sessions", "backups", "db-config.json", "db-profiles.json"})
        if rel == (ROOT_DIR / "Desktop").resolve():
            ignored.update({
                "linux",
                "macos",
                "BLACK-TIGER-Setup-4.0.0-x64.exe",
                "BLACK-TIGER.exe",
                "WorkshopCMS.exe",
                "Workshop-CMS-Setup-6.9.0-x64.exe",
            })
        if rel == WIN_DIR.resolve():
            ignored.update({
                "dist",
                "build",
                "WorkshopCMS.exe",
                "Workshop-CMS-Setup-6.9.0-x64.exe",
                "Workshop-CMS-NSIS-Setup-x64.exe",
                "BLACK-TIGER-Setup-4.0.0-x64.exe",
                "BLACK-TIGER.exe",
            })
        if "release-artifacts" in rel.parts:
            ignored.update({n for n in names if n.endswith((".exe", ".dmg", ".AppImage", ".deb", ".apk", ".zip"))})
        return ignored

    for item in ROOT_DIR.iterdir():
        if item.name in excluded_top or item.name.startswith("."):
            continue
        dst = stage_dir / item.name
        if item.is_dir():
            shutil.copytree(item, dst, dirs_exist_ok=True, ignore=_filtered_ignore)
        elif item.is_file():
            if item.suffix in {".db", ".sqlite", ".sqlite3", ".log"} or item.name.startswith(".env"):
                continue
            shutil.copy2(item, dst)


def main() -> int:
    ico_path = generate_ico()
    mingw_gcc = shutil.which("x86_64-w64-mingw32-gcc")
    windres = shutil.which("x86_64-w64-mingw32-windres")
    makensis = shutil.which("makensis")

    if not mingw_gcc or not windres or not makensis:
        print("Error: MinGW-w64 (x86_64-w64-mingw32-gcc / windres) and makensis are required.")
        return 1

    electron_zip = _ensure_electron_zip()
    exe_out = WIN_DIR / "WorkshopCMS.exe"
    setup_out = WIN_DIR / f"Workshop-CMS-Setup-{APP_VERSION}-x64.exe"

    with tempfile.TemporaryDirectory() as td:
        td_p = Path(td)
        rc_file = td_p / "ws_icon.rc"
        res_obj = td_p / "ws_icon.res"
        res_inputs: list[str] = []
        if ico_path and ico_path.is_file():
            rc_file.write_text(f'1 ICON "{ico_path.resolve().as_posix()}"\n', encoding="utf-8")
            subprocess.run([windres, str(rc_file), "-O", "coff", "-o", str(res_obj)], check=True)
            res_inputs = [str(res_obj)]

        # 1. Compile native Win64 Electron starter stub
        starter_c = td_p / "ws_starter.c"
        starter_exe = td_p / "WorkshopCMS.exe"
        starter_c.write_text(WIN_ELECTRON_STARTER_C, encoding="utf-8")
        subprocess.run(
            [
                mingw_gcc, "-O2", "-mwindows", "-municode",
                str(starter_c), *res_inputs,
                "-o", str(starter_exe),
                "-lshlwapi", "-lshell32", "-static-libgcc",
            ],
            check=True,
        )

        # 2. Assemble self-contained Electron v45.7.0 desktop payload
        stage_dir = td_p / "stage"
        el_dir = stage_dir / "electron"
        app_dir = el_dir / "resources" / "app"
        _unpack_electron(electron_zip, el_dir)
        raw_el = el_dir / "electron.exe"
        if raw_el.is_file():
            shutil.move(str(raw_el), str(el_dir / "WorkshopCMS-Electron.exe"))

        _stage_clean_runtime(app_dir)
        el_shell_src = ROOT_DIR / "Desktop" / "electron_shell"
        for fname in ("package.json", "main.cjs", "shell.html", "shell_preload.cjs", "splash.html"):
            src_f = el_shell_src / fname
            if src_f.is_file():
                shutil.copy2(src_f, app_dir / fname)

        icon_png = ROOT_DIR / "public" / "assets" / "aistudio" / "workshop_ms_8a71a585.png"
        if icon_png.is_file():
            shutil.copy2(icon_png, app_dir / "icon.png")

        has_py = _ensure_embeddable_python(app_dir / "python")
        print(f"Bundled Windows Python 3.12 runtime: {has_py}")

        shutil.copy2(starter_exe, stage_dir / "WorkshopCMS.exe")
        if ico_path and ico_path.is_file():
            shutil.copy2(ico_path, stage_dir / "workshop.ico")

        ico_line = f'Icon "{ico_path.resolve()}"' if (ico_path and ico_path.is_file()) else ""

        # 3. Full NSIS Setup Wizard (Workshop-CMS-Setup-6.9.0-x64.exe)
        nsi_setup = td_p / "ws_setup.nsi"
        nsi_setup.write_text(
            f"""Unicode True
SetCompressor zlib
Name "Workshop CMS {APP_VERSION} Desktop"
OutFile "{setup_out.resolve()}"
InstallDir "$LOCALAPPDATA\\WorkshopCMS"
RequestExecutionLevel user
{ico_line}

Page directory
Page instfiles
UninstPage uninstConfirm
UninstPage instfiles

Section "Install Workshop CMS Electron Desktop"
  ExecWait `powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -Command "Get-Process | Where-Object {{ $$_.Path -and $$_.Path.StartsWith('$INSTDIR', [System.StringComparison]::OrdinalIgnoreCase) }} | Stop-Process -Force -ErrorAction SilentlyContinue"`
  Sleep 400
  SetOutPath "$INSTDIR"
  File /r "{stage_dir.resolve()}/*"
  WriteUninstaller "$INSTDIR\\Uninstall.exe"
  CreateDirectory "$SMPROGRAMS\\Workshop CMS"
  CreateShortCut "$SMPROGRAMS\\Workshop CMS\\Workshop CMS.lnk" "$INSTDIR\\WorkshopCMS.exe" "" "$INSTDIR\\workshop.ico"
  CreateShortCut "$SMPROGRAMS\\Workshop CMS\\Uninstall.lnk" "$INSTDIR\\Uninstall.exe"
  CreateShortCut "$DESKTOP\\Workshop CMS.lnk" "$INSTDIR\\WorkshopCMS.exe" "" "$INSTDIR\\workshop.ico"
  Exec '"$INSTDIR\\WorkshopCMS.exe"'
SectionEnd

Section "Uninstall"
  ExecWait `powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -Command "Get-Process | Where-Object {{ $$_.Path -and $$_.Path.StartsWith('$INSTDIR', [System.StringComparison]::OrdinalIgnoreCase) }} | Stop-Process -Force -ErrorAction SilentlyContinue"`
  Sleep 400
  Delete "$DESKTOP\\Workshop CMS.lnk"
  RMDir /r "$SMPROGRAMS\\Workshop CMS"
  RMDir /r "$INSTDIR"
SectionEnd
""",
            encoding="utf-8",
        )
        subprocess.run([makensis, "-V2", str(nsi_setup)], check=True)
        print(f"Built Electron NSIS setup    : {setup_out} ({setup_out.stat().st_size} bytes)")

        # 4. Self-contained Single-File Silent Portable Electron EXE (WorkshopCMS.exe)
        (stage_dir / "version.stamp").write_text(f"{APP_VERSION}-electron-{ELECTRON_VERSION}\n", encoding="utf-8")
        nsi_portable = td_p / "ws_portable.nsi"
        nsi_portable.write_text(
            f"""Unicode True
SetCompressor zlib
SilentInstall silent
Name "Workshop CMS {APP_VERSION}"
OutFile "{exe_out.resolve()}"
InstallDir "$LOCALAPPDATA\\WorkshopCMS-Portable\\v{APP_VERSION}"
RequestExecutionLevel user
{ico_line}

Section "Launch Workshop CMS Portable Electron"
  IfFileExists "$EXEDIR\\electron\\WorkshopCMS-Electron.exe" 0 +3
    Exec '"$EXEDIR\\electron\\WorkshopCMS-Electron.exe"'
    Quit
  IfFileExists "$INSTDIR\\electron\\WorkshopCMS-Electron.exe" 0 +4
    IfFileExists "$INSTDIR\\version.stamp" 0 +3
      Exec '"$INSTDIR\\WorkshopCMS.exe"'
      Quit
  SetOutPath "$INSTDIR"
  File /r "{stage_dir.resolve()}/*"
  Exec '"$INSTDIR\\WorkshopCMS.exe"'
SectionEnd
""",
            encoding="utf-8",
        )
        subprocess.run([makensis, "-V2", str(nsi_portable)], check=True)
        print(f"Built portable Electron .exe : {exe_out} ({exe_out.stat().st_size} bytes)")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
