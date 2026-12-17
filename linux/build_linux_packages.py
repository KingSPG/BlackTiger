#!/usr/bin/env python3
"""
Build Electron v45.7.0 Linux Desktop Installers inside `Desktop/linux/`:
1. Native 64-bit Linux ELF launcher binary (`workshop-cms`) via `gcc`
2. Real installable Debian/Ubuntu `.deb` package (`workshop-cms_6.9.0_amd64.deb`) via `dpkg-deb`
3. Self-contained ELF `WorkshopCMS.AppDir` + `WorkshopCMS-6.9.0-x86_64.AppImage` bundle
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import urllib.request
import zipfile
from pathlib import Path

LINUX_DIR = Path(__file__).resolve().parent
ROOT_DIR = LINUX_DIR.parent.parent
APP_VERSION = "6.9.0"

ELECTRON_VERSION = "45.7.0"
ELECTRON_LINUX_URL = f"https://github.com/electron/electron/releases/download/v{ELECTRON_VERSION}/electron-v{ELECTRON_VERSION}-linux-x64.zip"
ELECTRON_LINUX_CACHE = Path(tempfile.gettempdir()) / f"electron-v{ELECTRON_VERSION}-linux-x64.zip"

EXCLUDED_TOP = {"Desktop", "node_modules", ".git", "__pycache__"}


def _ensure_electron_linux_zip() -> Path:
    if not ELECTRON_LINUX_CACHE.is_file() or ELECTRON_LINUX_CACHE.stat().st_size < 40_000_000:
        print(f"[Workshop Linux Builder] Downloading Electron v{ELECTRON_VERSION} linux-x64...")
        urllib.request.urlretrieve(ELECTRON_LINUX_URL, str(ELECTRON_LINUX_CACHE))
    return ELECTRON_LINUX_CACHE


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


def _copy_runtime_tree(dest_app_dir: Path) -> None:
    dest_app_dir.mkdir(parents=True, exist_ok=True)
    base_ignore = shutil.ignore_patterns(
        "__pycache__",
        "*.pyc",
        "*.pyo",
        "*.db",
        "*.db-wal",
        "*.db-shm",
        "*.sqlite",
        "*.sqlite3",
        ".env",
        ".env.*",
        "*.log",
        "node_modules",
    )

    def _filtered_ignore(directory: str, names: list[str]) -> set[str]:
        ignored = set(base_ignore(directory, names))
        rel = Path(directory).resolve()
        if rel == (ROOT_DIR / "Tunnel").resolve():
            ignored.update({"logs", "bin"})
        if rel == (ROOT_DIR / "ws-content").resolve():
            ignored.update({"cache", "tmp", "sessions", "backups", "db-config.json", "db-profiles.json"})
        if "release-artifacts" in rel.parts:
            ignored.update({n for n in names if n.endswith((".exe", ".dmg", ".AppImage", ".deb", ".apk", ".zip"))})
        return ignored

    for item in ROOT_DIR.iterdir():
        if item.name in EXCLUDED_TOP or item.name.startswith("."):
            continue
        dst = dest_app_dir / item.name
        if item.is_dir():
            shutil.copytree(item, dst, dirs_exist_ok=True, ignore=_filtered_ignore)
        elif item.is_file():
            if item.suffix in {".db", ".sqlite", ".sqlite3", ".log"} or item.name.startswith(".env"):
                continue
            shutil.copy2(item, dst)

    (dest_app_dir / "Desktop").mkdir(exist_ok=True)
    shutil.copy2(ROOT_DIR / "Desktop" / "workshop_desktop.py", dest_app_dir / "Desktop" / "workshop_desktop.py")


def _populate_electron_root(root_dir: Path, electron_zip: Path, icon_path: Path | None) -> None:
    _copy_runtime_tree(root_dir)
    el_dir = root_dir / "electron"
    app_dir = el_dir / "resources" / "app"
    _unpack_electron(electron_zip, el_dir)
    raw_el = el_dir / "electron"
    if raw_el.is_file():
        os.chmod(raw_el, 0o755)
    _copy_runtime_tree(app_dir)
    el_shell_src = ROOT_DIR / "Desktop" / "electron_shell"
    for fname in ("package.json", "main.cjs", "shell.html", "shell_preload.cjs", "splash.html"):
        src_f = el_shell_src / fname
        if src_f.is_file():
            shutil.copy2(src_f, app_dir / fname)
    if icon_path and icon_path.is_file():
        shutil.copy2(icon_path, app_dir / "icon.png")


_LINUX_ELF_LAUNCHER_C = r"""
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

int main(int argc, char **argv) {
    const char *app_root = "/opt/workshop-cms";
    if (getenv("APPDIR") != NULL) {
        static char buf[1024];
        snprintf(buf, sizeof(buf), "%s/usr/share/workshop-cms", getenv("APPDIR"));
        app_root = buf;
    }

    int force_cli = 0;
    const char *extra_flag = NULL;
    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "--version") == 0) {
            printf("Workshop CMS Electron Desktop 6.9.0 (Founder: Delowar Hossen)\n");
            return 0;
        }
        if (strcmp(argv[i], "--check") == 0 || strcmp(argv[i], "--no-gui") == 0) {
            force_cli = 1;
            extra_flag = argv[i];
        } else if (strcmp(argv[i], "--worldwide") == 0) {
            extra_flag = "--worldwide";
        }
    }

    const char *disp = getenv("DISPLAY");
    const char *way = getenv("WAYLAND_DISPLAY");
    if (!force_cli && ((disp && disp[0]) || (way && way[0]))) {
        char el_bin[1280];
        char el_app[1280];
        snprintf(el_bin, sizeof(el_bin), "%s/electron/electron", app_root);
        snprintf(el_app, sizeof(el_app), "%s/electron/resources/app", app_root);
        if (access(el_bin, X_OK) == 0 && access(el_app, R_OK) == 0) {
            execl(el_bin, "workshop-cms", "--no-sandbox", el_app, NULL);
        }
    }

    char script[1280];
    snprintf(script, sizeof(script), "%s/Desktop/workshop_desktop.py", app_root);
    if (access(script, R_OK) != 0) {
        fprintf(stderr, "Workshop CMS launcher missing at %s\n", script);
        return 1;
    }
    if (extra_flag) {
        execlp("python3", "python3", script, extra_flag, NULL);
    } else {
        execlp("python3", "python3", script, NULL);
    }
    perror("Failed to execute python3");
    return 1;
}
"""

_LINUX_APPIMAGE_STUB_C = r"""
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <unistd.h>

int main(int argc, char **argv) {
    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "--version") == 0) {
            printf("Workshop CMS AppImage 6.9.0\n");
            return 0;
        }
    }
    const char *marker = "\n__WS_TAR_ARCHIVE_START__\n";
    const size_t mlen = strlen(marker);

    char self_path[1024] = {0};
    ssize_t n = readlink("/proc/self/exe", self_path, sizeof(self_path) - 1);
    if (n <= 0) return 1;
    self_path[n] = '\0';

    FILE *fp = fopen(self_path, "rb");
    if (!fp) return 1;

    size_t buf_cap = 65536;
    unsigned char *buf = (unsigned char *)malloc(buf_cap + mlen + 1);
    if (!buf) { fclose(fp); return 1; }

    long marker_end = -1;
    long file_pos = 0;
    size_t carry = 0;
    while (1) {
        size_t r = fread(buf + carry, 1, buf_cap, fp);
        if (r == 0) break;
        size_t total = carry + r;
        for (size_t i = 0; i + mlen <= total; i++) {
            if (memcmp(buf + i, marker, mlen) == 0) {
                marker_end = file_pos - (long)carry + (long)i + (long)mlen;
                break;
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
        free(buf);
        fclose(fp);
        return 1;
    }

    const char *tmpdir = getenv("TMPDIR");
    if (!tmpdir || !tmpdir[0]) tmpdir = "/tmp";
    char extract_dir[1280];
    snprintf(extract_dir, sizeof(extract_dir), "%s/workshop-cms-appimage-6.9.0", tmpdir);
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
    snprintf(apprun, sizeof(apprun), "%s/WorkshopCMS.AppDir/AppRun", extract_dir);
    char **new_argv = (char **)calloc((size_t)argc + 1, sizeof(char *));
    new_argv[0] = apprun;
    for (int i = 1; i < argc; i++) new_argv[i] = argv[i];
    execv(apprun, new_argv);
    return 1;
}
"""


def build_native_launcher(out_bin: Path) -> bool:
    gcc = shutil.which("gcc")
    if not gcc:
        return False
    with tempfile.TemporaryDirectory() as td:
        src_p = Path(td) / "launcher.c"
        src_p.write_text(_LINUX_ELF_LAUNCHER_C, encoding="utf-8")
        subprocess.run([gcc, "-O2", str(src_p), "-o", str(out_bin)], check=True)
    os.chmod(out_bin, 0o755)
    return True


def build_deb(elf_bin: Path, electron_zip: Path, icon_path: Path | None) -> Path | None:
    dpkg_deb = shutil.which("dpkg-deb")
    if not dpkg_deb:
        return None

    stage = LINUX_DIR / "_deb_stage"
    if stage.exists():
        shutil.rmtree(stage)

    try:
        (stage / "DEBIAN").mkdir(parents=True)
        (stage / "usr" / "local" / "bin").mkdir(parents=True)
        (stage / "usr" / "share" / "applications").mkdir(parents=True)
        (stage / "usr" / "share" / "pixmaps").mkdir(parents=True)
        opt_app = stage / "opt" / "workshop-cms"
        _populate_electron_root(opt_app, electron_zip, icon_path)

        shutil.copy2(elf_bin, stage / "usr" / "local" / "bin" / "workshop-cms")
        os.chmod(stage / "usr" / "local" / "bin" / "workshop-cms", 0o755)

        if icon_path and icon_path.is_file():
            shutil.copy2(icon_path, stage / "usr" / "share" / "pixmaps" / "workshop-cms.png")

        (stage / "usr" / "share" / "applications" / "workshop-cms.desktop").write_text(
            "[Desktop Entry]\n"
            "Type=Application\n"
            "Name=Workshop CMS\n"
            "Comment=Self-host websites and applications worldwide from your desktop\n"
            "Exec=/usr/local/bin/workshop-cms\n"
            "Icon=workshop-cms\n"
            "Terminal=false\n"
            "Categories=Development;Network;WebDevelopment;\n",
            encoding="utf-8",
        )
        (stage / "DEBIAN" / "control").write_text(
            f"Package: workshop-cms\n"
            f"Version: {APP_VERSION}\n"
            "Section: web\n"
            "Priority: optional\n"
            "Architecture: amd64\n"
            "Depends: python3\n"
            "Maintainer: Delowar Hossen <delowarhossenpathan@gmail.com>\n"
            "Description: Workshop CMS Electron Desktop & Worldwide Publishing Suite\n",
            encoding="utf-8",
        )
        deb_out = LINUX_DIR / f"workshop-cms_{APP_VERSION}_amd64.deb"
        subprocess.run([dpkg_deb, "-Zgzip", "--build", str(stage), str(deb_out)], check=True)
        return deb_out
    finally:
        if stage.exists():
            shutil.rmtree(stage, ignore_errors=True)


def build_appdir_and_appimage(elf_bin: Path, electron_zip: Path, icon_path: Path | None) -> tuple[Path, Path | None]:
    appdir = LINUX_DIR / "WorkshopCMS.AppDir"
    if appdir.exists():
        shutil.rmtree(appdir)

    (appdir / "usr" / "bin").mkdir(parents=True)
    share_dir = appdir / "usr" / "share" / "workshop-cms"
    _populate_electron_root(share_dir, electron_zip, icon_path)
    shutil.copy2(elf_bin, appdir / "usr" / "bin" / "workshop-cms")
    os.chmod(appdir / "usr" / "bin" / "workshop-cms", 0o755)

    if icon_path and icon_path.is_file():
        shutil.copy2(icon_path, appdir / "workshop-cms.png")

    (appdir / "workshop-cms.desktop").write_text(
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Workshop CMS\n"
        "Exec=workshop-cms\n"
        "Icon=workshop-cms\n"
        "Categories=Development;Network;\n",
        encoding="utf-8",
    )

    apprun = appdir / "AppRun"
    apprun.write_text(
        '#!/usr/bin/env bash\n'
        'HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"\n'
        'export APPDIR="$HERE"\n'
        'exec "$HERE/usr/bin/workshop-cms" "$@"\n',
        encoding="utf-8",
    )
    os.chmod(apprun, 0o755)

    appimage_out = LINUX_DIR / f"WorkshopCMS-{APP_VERSION}-x86_64.AppImage"
    appimagetool = shutil.which("appimagetool")
    if appimagetool:
        subprocess.run([appimagetool, str(appdir), str(appimage_out)], check=True)
        return appdir, appimage_out

    gcc = shutil.which("gcc")
    if gcc:
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            stub_c = td_p / "stub.c"
            stub_bin = td_p / "stub"
            tar_gz = td_p / "appdir.tar.gz"
            stub_c.write_text(_LINUX_APPIMAGE_STUB_C, encoding="utf-8")
            subprocess.run([gcc, "-O2", str(stub_c), "-o", str(stub_bin)], check=True)
            subprocess.run(
                ["tar", "-czf", str(tar_gz), "-C", str(LINUX_DIR), "WorkshopCMS.AppDir"],
                check=True,
                env={**os.environ, "GZIP": "-1"},
            )
            marker = b"\n__WS_TAR_ARCHIVE_START__\n"
            with open(appimage_out, "wb") as out_fh:
                out_fh.write(stub_bin.read_bytes())
                out_fh.write(marker)
                with open(tar_gz, "rb") as tar_fh:
                    shutil.copyfileobj(tar_fh, out_fh, length=1024 * 1024)
        os.chmod(appimage_out, 0o755)
        return appdir, appimage_out

    return appdir, appimage_out


def main() -> int:
    icon_src = ROOT_DIR / "public" / "assets" / "aistudio" / "workshop_ms_8a71a585.png"
    elf_bin = LINUX_DIR / "workshop-cms"
    if not build_native_launcher(elf_bin):
        print("Warning: gcc not found; skipping native ELF compilation.")
        return 1

    electron_zip = _ensure_electron_linux_zip()
    icon_p = icon_src if icon_src.is_file() else None
    deb_out = build_deb(elf_bin, electron_zip, icon_p)
    appdir, appimage_out = build_appdir_and_appimage(elf_bin, electron_zip, icon_p)
    print(f"Built ELF binary : {elf_bin}")
    if deb_out:
        print(f"Built .deb pkg   : {deb_out}")
    print(f"Built AppDir     : {appdir}")
    if appimage_out:
        print(f"Built AppImage   : {appimage_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
