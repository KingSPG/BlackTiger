import hashlib
import os
from typing import Any, Dict, List

PUBLIC_GITHUB_REPO = "biswakosh/BlackTiger"
PUBLIC_GITHUB_URL = f"https://github.com/{PUBLIC_GITHUB_REPO}"
PUBLIC_RELEASES_URL = f"{PUBLIC_GITHUB_URL}/releases"
PUBLIC_CLONE_COMMAND = f"git clone {PUBLIC_GITHUB_URL}.git"
RELEASE_VERSION = "4.0.0"

_ALLOWED_PREFIXES = (
    "release-artifacts/",
    "desktop/",
)
_ALLOWED_EXACT = (
    "README.md",
    ".github/workflows/release-builds.yml",
)

_MIME_MAP: Dict[str, str] = {
    ".exe": "application/vnd.microsoft.portable-executable",
    ".apk": "application/vnd.android.package-archive",
    ".AppImage": "application/x-executable",
    ".deb": "application/vnd.debian.binary-package",
    ".dmg": "application/x-apple-diskimage",
    ".zip": "application/zip",
    ".tar": "application/x-tar",
    ".gz": "application/gzip",
    ".py": "text/x-python",
    ".ps1": "text/plain",
    ".bat": "text/plain",
    ".sh": "text/x-sh",
    ".iss": "text/plain",
    ".json": "application/json",
    ".md": "text/markdown",
    ".ts": "text/typescript",
    ".js": "application/javascript",
}


def _normalize_rel_path(rel_path: str) -> str:
    cleaned = (rel_path or "").strip().replace("\\", "/").lstrip("/")
    if not cleaned or ".." in cleaned.split("/"):
        raise ValueError("Invalid release file path.")
    if cleaned not in _ALLOWED_EXACT and not any(cleaned.startswith(p) for p in _ALLOWED_PREFIXES):
        raise ValueError(f"Access restricted to release artifacts and documentation: '{cleaned}'.")
    return cleaned


def _resolve_disk_path(cleaned: str) -> str:
    """Resolve release path onto workspace disk, mapping legacy desktop/* paths onto release-artifacts/*."""
    root = os.path.abspath(os.getcwd())
    candidate = cleaned
    direct = os.path.abspath(os.path.join(root, candidate))
    if direct.startswith(root + os.sep) and os.path.isfile(direct):
        return direct
    if candidate.startswith("desktop/"):
        mapped = "release-artifacts/" + candidate[len("desktop/"):]
        mapped_abs = os.path.abspath(os.path.join(root, mapped))
        if mapped_abs.startswith(root + os.sep):
            return mapped_abs
    return direct


def _format_bytes(size: int) -> str:
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size / (1024 * 1024):.1f} MB"


def ensure_release_artifacts() -> None:
    """Lazily populate release-artifacts/ if not yet built on disk."""
    root = os.path.abspath(os.getcwd())
    sentinel = os.path.join(root, "release-artifacts", "portable", f"blacktiger-portable-v{RELEASE_VERSION}.zip")
    if not os.path.isfile(sentinel):
        from backend.builder import build_all_desktop_packages
        build_all_desktop_packages(root)


def _inspect_file_meta(rel_path: str) -> Dict[str, Any]:
    cleaned = _normalize_rel_path(rel_path)
    root = os.path.abspath(os.getcwd())
    target = _resolve_disk_path(cleaned)
    if not target.startswith(root + os.sep) or not os.path.isfile(target):
        return {
            "path": cleaned,
            "filename": os.path.basename(cleaned),
            "exists": False,
            "bytes": 0,
            "formattedSize": "0 B",
            "sha256": "",
        }
    with open(target, "rb") as fh:
        raw = fh.read()
    size = len(raw)
    return {
        "path": cleaned,
        "filename": os.path.basename(cleaned),
        "exists": True,
        "bytes": size,
        "formattedSize": _format_bytes(size),
        "sha256": hashlib.sha256(raw).hexdigest(),
    }


def get_binary_release_file(rel_path: str) -> Dict[str, Any]:
    ensure_release_artifacts()
    cleaned = _normalize_rel_path(rel_path)
    root = os.path.abspath(os.getcwd())
    target = _resolve_disk_path(cleaned)
    if not target.startswith(root + os.sep):
        raise ValueError("Path traversal blocked.")
    if not os.path.isfile(target):
        raise FileNotFoundError(f"Release artifact not found: {cleaned}")
    with open(target, "rb") as fh:
        raw = fh.read()
    ext = os.path.splitext(cleaned)[1]
    mime_type = _MIME_MAP.get(ext, "application/octet-stream")
    return {
        "path": cleaned,
        "filename": os.path.basename(cleaned),
        "bytes": raw,
        "size": len(raw),
        "formattedSize": _format_bytes(len(raw)),
        "mime_type": mime_type,
        "sha256": hashlib.sha256(raw).hexdigest(),
    }


def read_release_file(rel_path: str) -> Dict[str, Any]:
    ensure_release_artifacts()
    cleaned = _normalize_rel_path(rel_path)
    root = os.path.abspath(os.getcwd())
    target = _resolve_disk_path(cleaned)
    if not target.startswith(root + os.sep):
        raise ValueError("Path traversal blocked.")
    if not os.path.isfile(target):
        raise FileNotFoundError(f"Release artifact not found: {cleaned}")
    with open(target, "rb") as fh:
        raw = fh.read()
    content = raw.decode("utf-8", errors="replace")
    return {
        "path": cleaned,
        "filename": os.path.basename(cleaned),
        "bytes": len(raw),
        "formattedSize": _format_bytes(len(raw)),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "content": content,
    }


def get_user_manual_payload() -> Dict[str, Any]:
    ensure_release_artifacts()
    try:
        return read_release_file("release-artifacts/USER_MANUAL.md")
    except FileNotFoundError:
        return read_release_file("README.md")


def rebuild_all_releases() -> Dict[str, Any]:
    from backend.builder import build_all_desktop_packages
    return build_all_desktop_packages()


def get_distribution_catalog() -> Dict[str, Any]:
    ensure_release_artifacts()
    platforms_spec: List[Dict[str, Any]] = [
        {
            "id": "windows",
            "name": "Windows 10 / 11 (x64 & ARM64)",
            "targets": "NSIS Setup (.exe, Bundled Python 3.12) + Native Win64 Launcher (.exe)",
            "releaseArtifactName": f"BLACK-TIGER-Setup-{RELEASE_VERSION}-x64.exe",
            "primaryBinaryPath": f"release-artifacts/windows/BLACK-TIGER-Setup-{RELEASE_VERSION}-x64.exe",
            "secondaryBinaryPath": "release-artifacts/windows/BLACK-TIGER.exe",
            "installerScriptPath": "release-artifacts/windows/Install-BlackTiger.ps1",
            "additionalFiles": [
                f"release-artifacts/windows/BLACK-TIGER-Setup-{RELEASE_VERSION}-x64.exe",
                "release-artifacts/windows/BLACK-TIGER.exe",
                "release-artifacts/windows/Install-BlackTiger.ps1",
                "release-artifacts/windows/BlackTiger-Shell.ps1",
                "release-artifacts/windows/BlackTiger-Shell.bat",
                "release-artifacts/windows/BlackTiger-Setup.iss",
                "release-artifacts/electron/package.json",
            ],
            "quickCommand": "powershell -ExecutionPolicy Bypass -File .\\release-artifacts\\windows\\Install-BlackTiger.ps1",
            "shellCommand": "powershell -ExecutionPolicy Bypass -File .\\release-artifacts\\windows\\BlackTiger-Shell.ps1",
            "buildBinaryCommand": "python -m backend.builder",
            "bundledDependencies": [
                "Bundled Python 3.12.8 x64 runtime (zero prerequisites)",
                "Native Win64 GUI launcher (BLACK-TIGER.exe)",
                "Built React UI (dist/) + Python Core HTTP gateway",
                "Desktop & Start Menu shortcuts + Uninstaller",
            ],
            "notes": "Self-contained 64-bit Windows NSIS installer bundling Python 3.12, the full BLACK TIGER UI, and BLACK-TIGER.exe with zero external prerequisites required.",
        },
        {
            "id": "macos",
            "name": "macOS (Apple Silicon & Intel)",
            "targets": "Mountable Disk Image (.dmg) + BLACK TIGER.app + CLI Shell",
            "releaseArtifactName": f"BLACK-TIGER-{RELEASE_VERSION}-universal.dmg",
            "primaryBinaryPath": f"release-artifacts/macos/BLACK-TIGER-{RELEASE_VERSION}-universal.dmg",
            "installerScriptPath": "release-artifacts/macos/install-blacktiger.sh",
            "additionalFiles": [
                f"release-artifacts/macos/BLACK-TIGER-{RELEASE_VERSION}-universal.dmg",
                "release-artifacts/macos/install-blacktiger.sh",
                "release-artifacts/macos/blacktiger-shell.sh",
                "release-artifacts/electron/package.json",
                "release-artifacts/electron/main.cjs",
            ],
            "quickCommand": "chmod +x release-artifacts/macos/install-blacktiger.sh && ./release-artifacts/macos/install-blacktiger.sh",
            "shellCommand": "chmod +x release-artifacts/macos/blacktiger-shell.sh && ./release-artifacts/macos/blacktiger-shell.sh",
            "buildBinaryCommand": "python3 -m backend.builder",
            "bundledDependencies": [
                "Mountable ISO-9660 + Joliet + Rock Ridge .dmg",
                "BLACK TIGER.app bundle + native icon (.icns)",
                "Drag-and-drop Applications shortcut",
                "1-click Install BLACK TIGER.command",
            ],
            "notes": "Universal macOS disk image containing BLACK TIGER.app, Applications drag-install link, and standalone Python gateway launcher.",
        },
        {
            "id": "linux",
            "name": "Linux (Ubuntu, Debian, Fedora, Arch)",
            "targets": "ELF Standalone (.AppImage) + Debian Package (.deb) + Shell Setup",
            "releaseArtifactName": f"BLACK-TIGER-{RELEASE_VERSION}-x86_64.AppImage",
            "primaryBinaryPath": f"release-artifacts/linux/BLACK-TIGER-{RELEASE_VERSION}-x86_64.AppImage",
            "secondaryBinaryPath": f"release-artifacts/linux/black-tiger_{RELEASE_VERSION}_amd64.deb",
            "installerScriptPath": "release-artifacts/linux/install-blacktiger.sh",
            "additionalFiles": [
                f"release-artifacts/linux/BLACK-TIGER-{RELEASE_VERSION}-x86_64.AppImage",
                f"release-artifacts/linux/black-tiger_{RELEASE_VERSION}_amd64.deb",
                "release-artifacts/linux/install-blacktiger.sh",
                "release-artifacts/linux/blacktiger-shell.sh",
                "release-artifacts/electron/package.json",
                "release-artifacts/electron/main.cjs",
            ],
            "quickCommand": f"chmod +x release-artifacts/linux/BLACK-TIGER-{RELEASE_VERSION}-x86_64.AppImage && ./release-artifacts/linux/BLACK-TIGER-{RELEASE_VERSION}-x86_64.AppImage",
            "shellCommand": "chmod +x release-artifacts/linux/blacktiger-shell.sh && ./release-artifacts/linux/blacktiger-shell.sh",
            "buildBinaryCommand": "python3 -m backend.builder",
            "bundledDependencies": [
                "Native x86_64 ELF self-extracting AppImage",
                "Installable Debian/Ubuntu .deb package",
                "SQLite local core & built React UI (dist/)",
                "Freedesktop menu entry & CLI shell",
            ],
            "notes": "Genuine x86-64 ELF self-extracting AppImage and Debian/Ubuntu .deb package with standalone desktop gateway.",
        },
        {
            "id": "android",
            "name": "Android 9+ (APK, Termux Engine & PWA)",
            "targets": ".apk Package (Capacitor) + Termux Engine + Offline PWA",
            "releaseArtifactName": f"blacktiger-android-{RELEASE_VERSION}.apk",
            "primaryBinaryPath": f"release-artifacts/android/blacktiger-android-{RELEASE_VERSION}.apk",
            "installerScriptPath": "release-artifacts/android/build-android-apk.sh",
            "additionalFiles": [
                f"release-artifacts/android/blacktiger-android-{RELEASE_VERSION}.apk",
                "release-artifacts/android/build-android-apk.sh",
                "release-artifacts/android/blacktiger-shell.sh",
                "release-artifacts/android/capacitor.config.ts",
            ],
            "quickCommand": "chmod +x release-artifacts/android/build-android-apk.sh && ./release-artifacts/android/build-android-apk.sh",
            "shellCommand": "chmod +x release-artifacts/android/blacktiger-shell.sh && ./release-artifacts/android/blacktiger-shell.sh",
            "buildBinaryCommand": "./release-artifacts/android/build-android-apk.sh --termux",
            "bundledDependencies": [
                "Capacitor Android runtime manifest",
                "Termux Python 3 + Node.js + Clang script",
                "Termux interactive CLI shell",
                "Offline Workbox PWA manifest & SQLite",
            ],
            "notes": "Android APK package with bundled Termux bootstrap script and offline PWA assets for mobile security workflows.",
        },
        {
            "id": "ios",
            "name": "iOS & iPadOS 15+ (IPA & Safari PWA)",
            "targets": "Xcode Capacitor Script + Standalone Home-Screen PWA",
            "releaseArtifactName": f"BLACK-TIGER-iOS-{RELEASE_VERSION}.ipa",
            "primaryBinaryPath": "release-artifacts/ios/build-ios.sh",
            "installerScriptPath": "release-artifacts/ios/build-ios.sh",
            "additionalFiles": [
                "release-artifacts/ios/build-ios.sh",
                "release-artifacts/android/capacitor.config.ts",
            ],
            "quickCommand": "chmod +x release-artifacts/ios/build-ios.sh && ./release-artifacts/ios/build-ios.sh",
            "shellCommand": "Connect via Safari PWA or SSH Terminal Client",
            "buildBinaryCommand": "Open ios/App/App.xcworkspace in Xcode on macOS",
            "bundledDependencies": [
                "Capacitor iOS Swift bridge setup",
                "Offline Service Worker & Home-Screen mode",
                "Encrypted local action queue & cache",
            ],
            "notes": "Xcode Capacitor sync script and Safari standalone Home Screen PWA configuration for iPhone and iPad.",
        },
        {
            "id": "portable",
            "name": "Portable Python CLI & Complete ZIP Bundle",
            "targets": "Standalone ZIP (.zip) + Universal Python Setup + Docker OCI",
            "releaseArtifactName": f"blacktiger-portable-v{RELEASE_VERSION}.zip",
            "primaryBinaryPath": f"release-artifacts/portable/blacktiger-portable-v{RELEASE_VERSION}.zip",
            "secondaryBinaryPath": "release-artifacts/portable/blacktiger-universal-installer.py",
            "installerScriptPath": "release-artifacts/portable/blacktiger_shell.py",
            "additionalFiles": [
                f"release-artifacts/portable/blacktiger-portable-v{RELEASE_VERSION}.zip",
                "release-artifacts/portable/blacktiger-universal-installer.py",
                "release-artifacts/portable/blacktiger_shell.py",
                "release-artifacts/portable/Dockerfile",
                "release-artifacts/portable/docker-compose.yml",
            ],
            "quickCommand": "python3 release-artifacts/portable/blacktiger_shell.py",
            "shellCommand": "python3 release-artifacts/portable/blacktiger_shell.py",
            "buildBinaryCommand": "python3 -m backend.builder",
            "bundledDependencies": [
                "Self-contained offline platform archive (.zip)",
                "Universal Python bootstrapper script (.py)",
                "Dockerfile & Docker Compose manifest",
                "Prebuilt production React UI (dist/)",
                "Persistent SQLite data store support",
            ],
            "notes": "Complete standalone portable ZIP archive, universal Python bootstrapper, and Docker deployment files for zero-install execution.",
        },
    ]

    enriched_platforms: List[Dict[str, Any]] = []
    ready_binaries_count = 0
    for p in platforms_spec:
        file_metas = [_inspect_file_meta(fp) for fp in p["additionalFiles"]]
        primary_script_meta = _inspect_file_meta(p["installerScriptPath"])
        primary_bin_path = p.get("primaryBinaryPath", p["installerScriptPath"])
        primary_bin_meta = _inspect_file_meta(primary_bin_path)
        if primary_bin_meta.get("exists"):
            ready_binaries_count += 1

        secondary_bin_path = p.get("secondaryBinaryPath")
        secondary_bin_meta = _inspect_file_meta(secondary_bin_path) if secondary_bin_path else None

        enriched_platforms.append(
            {
                **p,
                "fileMeta": primary_script_meta,
                "primaryBinaryMeta": primary_bin_meta,
                "secondaryBinaryMeta": secondary_bin_meta,
                "downloadUrl": f"/api/releases/download?path={primary_bin_path}",
                "scriptDownloadUrl": f"/api/releases/download?path={p['installerScriptPath']}",
                "files": file_metas,
                "githubReleasesUrl": PUBLIC_RELEASES_URL,
            }
        )

    manual_meta = _inspect_file_meta("release-artifacts/USER_MANUAL.md")
    ci_meta = _inspect_file_meta(".github/workflows/release-builds.yml")
    electron_files = [
        _inspect_file_meta("release-artifacts/electron/package.json"),
        _inspect_file_meta("release-artifacts/electron/main.cjs"),
        _inspect_file_meta("release-artifacts/electron/preload.cjs"),
        _inspect_file_meta("README.md"),
    ]

    command_shells = [
        {
            "os": "Windows",
            "title": "PowerShell Interactive Shell",
            "filename": "BlackTiger-Shell.ps1",
            "path": "release-artifacts/windows/BlackTiger-Shell.ps1",
            "launchCommand": "powershell -ExecutionPolicy Bypass -File .\\release-artifacts\\windows\\BlackTiger-Shell.ps1",
            "meta": _inspect_file_meta("release-artifacts/windows/BlackTiger-Shell.ps1"),
        },
        {
            "os": "Windows",
            "title": "One-Click Batch Launcher",
            "filename": "BlackTiger-Shell.bat",
            "path": "release-artifacts/windows/BlackTiger-Shell.bat",
            "launchCommand": ".\\release-artifacts\\windows\\BlackTiger-Shell.bat",
            "meta": _inspect_file_meta("release-artifacts/windows/BlackTiger-Shell.bat"),
        },
        {
            "os": "macOS",
            "title": "macOS Terminal CLI Shell",
            "filename": "blacktiger-shell.sh",
            "path": "release-artifacts/macos/blacktiger-shell.sh",
            "launchCommand": "chmod +x release-artifacts/macos/blacktiger-shell.sh && ./release-artifacts/macos/blacktiger-shell.sh",
            "meta": _inspect_file_meta("release-artifacts/macos/blacktiger-shell.sh"),
        },
        {
            "os": "Linux",
            "title": "Linux Bash Command Shell",
            "filename": "blacktiger-shell.sh",
            "path": "release-artifacts/linux/blacktiger-shell.sh",
            "launchCommand": "chmod +x release-artifacts/linux/blacktiger-shell.sh && ./release-artifacts/linux/blacktiger-shell.sh",
            "meta": _inspect_file_meta("release-artifacts/linux/blacktiger-shell.sh"),
        },
        {
            "os": "Android",
            "title": "Android Termux Shell",
            "filename": "blacktiger-shell.sh",
            "path": "release-artifacts/android/blacktiger-shell.sh",
            "launchCommand": "chmod +x release-artifacts/android/blacktiger-shell.sh && ./release-artifacts/android/blacktiger-shell.sh",
            "meta": _inspect_file_meta("release-artifacts/android/blacktiger-shell.sh"),
        },
        {
            "os": "Universal",
            "title": "Cross-Platform Python 3 Shell",
            "filename": "blacktiger_shell.py",
            "path": "release-artifacts/portable/blacktiger_shell.py",
            "launchCommand": "python3 release-artifacts/portable/blacktiger_shell.py",
            "meta": _inspect_file_meta("release-artifacts/portable/blacktiger_shell.py"),
        },
    ]

    enriched_command_shells = [
        {
            **cs,
            "downloadUrl": f"/api/releases/download?path={cs['path']}",
        }
        for cs in command_shells
    ]

    return {
        "version": RELEASE_VERSION,
        "publicRepo": PUBLIC_GITHUB_REPO,
        "publicRepoUrl": PUBLIC_GITHUB_URL,
        "releasesUrl": PUBLIC_RELEASES_URL,
        "cloneCommand": PUBLIC_CLONE_COMMAND,
        "platformCount": len(enriched_platforms),
        "readyBinariesCount": ready_binaries_count,
        "allBinariesReady": ready_binaries_count >= 5,
        "platforms": enriched_platforms,
        "commandShells": enriched_command_shells,
        "electronFiles": electron_files,
        "ciWorkflow": ci_meta,
        "userManual": manual_meta,
    }
