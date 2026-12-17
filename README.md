<div align="center">

<a href="./index.html">
  <img src="./assets/desktop-hero.jpg" alt="BLACK TIGER & Workshop CMS — Open-Source Cross-Platform Desktop Suite" width="100%" />
</a>

<br /><br />

<a href="https://github.com/biswakosh/BLACK-TIGER">
  <img src="./assets/blacktiger-logo.png" alt="BLACK TIGER Logo" width="76" />
</a>
&nbsp;&nbsp;&nbsp;&nbsp;
<a href="https://github.com/biswakosh/Workshop">
  <img src="./assets/workshop-logo.png" alt="Workshop CMS Logo" width="76" />
</a>

# Open-Source Desktop Software & Installers Suite

**Cross-Platform Native Executables, Standalone Installers, Shell Wrappers & Reproducible Build Tooling for Windows, macOS, and Linux**

<p>
  <a href="./index.html"><strong>GitHub Landing Page</strong></a> &bull;
  <a href="#complete-open-source-software-catalog">Software Catalog</a> &bull;
  <a href="#black-tiger-desktop-v400">BLACK TIGER v4.0.0</a> &bull;
  <a href="#workshop-cms-desktop-v690">Workshop CMS v6.9.0</a> &bull;
  <a href="#reproducible-build-from-source">Build from Source</a> &bull;
  <a href="#sha-256-checksums">Checksums</a> &bull;
  <a href="#open-source-licensing--provenance">Open Source License</a>
</p>

</div>

---

## Open-Source Commitment

Every application, standalone installer, native binary, packaging script, and desktop shell inside the `Desktop/` directory is released as **Free & Open-Source Software (FOSS)**. Anyone can inspect the build specifications, verify reproducible SHA-256 checksums, modify source code, package custom builds, and redistribute under open-source terms.

- **GitHub Landing Page**: Open [`Desktop/index.html`](./index.html) or [`docs/index.html`](../docs/index.html) (ready for instant GitHub Pages deployment from `/docs`).
- **Source Repositories**:
  - **BLACK TIGER Cyber OS**: [`https://github.com/biswakosh/BLACK-TIGER`](https://github.com/biswakosh/BLACK-TIGER) &middot; [`https://github.com/biswakosh/BlackTiger`](https://github.com/biswakosh/BlackTiger)
  - **Workshop CMS & Hosting Platform**: [`https://github.com/biswakosh/Workshop`](https://github.com/biswakosh/Workshop)
- **Original Author & Maintainer**: Delowar Hossen Pathan (`biswakosh`)

---

## Complete Open-Source Software Catalog

All software packages and native installers included in `Desktop/`:

| Software Package | Platform | Format & Path | Size | Version | License |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **BLACK TIGER Portable Launcher** | Windows (x64) | [`BLACK-TIGER.exe`](./BLACK-TIGER.exe) (`windows/BLACK-TIGER.exe`) | 13 MB | v4.0.0 | GPLv2+ / Open Source |
| **BLACK TIGER Full Setup Installer** | Windows (x64) | [`BLACK-TIGER-Setup-4.0.0-x64.exe`](./BLACK-TIGER-Setup-4.0.0-x64.exe) | 13 MB | v4.0.0 | GPLv2+ / Open Source |
| **Workshop CMS Full Setup Installer** | Windows (x64) | [`windows/Workshop-CMS-Setup-6.9.0-x64.exe`](./windows/Workshop-CMS-Setup-6.9.0-x64.exe) | 26 MB | v6.9.0 | GPLv2+ |
| **Workshop CMS Native Launcher** | Windows (x64) | [`windows/WorkshopCMS.exe`](./windows/WorkshopCMS.exe) | 266 KB | v6.9.0 | GPLv2+ |
| **Workshop CMS Apple Disk Image** | macOS (Universal) | [`macos/Workshop-CMS-6.9.0-macOS.dmg`](./macos/Workshop-CMS-6.9.0-macOS.dmg) | 18 MB | v6.9.0 | GPLv2+ |
| **Workshop CMS macOS App Bundle** | macOS (Universal) | [`macos/Workshop CMS.app`](./macos/Workshop%20CMS.app) | App Bundle | v6.9.0 | GPLv2+ |
| **Workshop CMS Debian / Ubuntu Package** | Linux (amd64) | [`linux/workshop-cms_6.9.0_amd64.deb`](./linux/workshop-cms_6.9.0_amd64.deb) | 29 MB | v6.9.0 | GPLv2+ |
| **Workshop CMS Portable AppImage** | Linux (x86_64) | [`linux/WorkshopCMS-6.9.0-x86_64.AppImage`](./linux/WorkshopCMS-6.9.0-x86_64.AppImage) | 6.9 MB | v6.9.0 | GPLv2+ |
| **Workshop CMS Native Linux Binary** | Linux (x86_64) | [`linux/workshop-cms`](./linux/workshop-cms) | 17 KB | v6.9.0 | GPLv2+ |
| **Python Desktop Controller & Tunnel** | Win / macOS / Linux | [`workshop_desktop.py`](./workshop_desktop.py) | 15 KB | v6.9.0 | GPLv2+ |
| **Electron Desktop Shell** | Win / macOS / Linux | [`electron_shell/`](./electron_shell/) (`shell.html`, `splash.html`) | Source | v6.9.0 | GPLv2+ |
| **Unified Multi-OS Package Builder** | Win / macOS / Linux | [`build_all.py`](./build_all.py) | 1.8 KB | v6.9.0 | GPLv2+ |

---

## BLACK TIGER Desktop (`v4.0.0`)

Standalone Windows desktop software synced with the **BLACK TIGER AI Cybersecurity & Ethical Hacking Platform** (`public_html/black-tiger/`):

- **Portable Executable**: `Desktop/BLACK-TIGER.exe` and `Desktop/windows/BLACK-TIGER.exe` launch the local Python core, security vault, BTCL interactive shell, GNU Wget v1.25.0 mirroring engine, and desktop UI without modifying system registry entries.
- **Full NSIS Setup Installer**: `Desktop/BLACK-TIGER-Setup-4.0.0-x64.exe` and `Desktop/windows/BLACK-TIGER-Setup-4.0.0-x64.exe` bundle runtime assets, shortcuts, and uninstaller support.
- **Included Security Capabilities**:
  - **BTCL Shell & Prompt Catalog**: 5,348 curated security prompts and 56 master power prompts (`public_html/black-tiger/backend/btcl.py`).
  - **GNU Wget Mirroring Suite**: Recursive HTTP downloads and offline website/source mirroring (`wget.exe -r domain.com`) saved directly to local desktop folders.
  - **Autonomous AI & Watchdog**: Self-healing database/runtime diagnostics (`db.py`, `self_heal.py`) and cryptographically verified origin provenance (`provenance.py`).

---

## Workshop CMS Desktop (`v6.9.0`)

Complete cross-platform desktop distribution for running local WordPress-compatible sites, polyglot `public_html` apps, and 6-engine SQL databases offline or over worldwide Wi-Fi tunnels.

### Windows (`Desktop/windows/`)

- **Installers & Launchers**:
  - `Workshop-CMS-Setup-6.9.0-x64.exe` — Full 64-bit Windows Setup wizard bundling runtime files.
  - `WorkshopCMS.exe` — Lightweight native Win64 GUI launcher.
  - `Workshop-CMS-Installer.bat`, `Workshop-CMS-Launch.bat`, `install_windows.bat`, `install_windows.ps1` — 1-click PowerShell and batch installers/launchers.
- **Open-Source Packaging Specs**:
  - `build_windows_exe.py` — PyInstaller compiler automation.
  - `workshop_windows.spec` — PyInstaller bundle specification.
  - `workshop_installer.nsi` & `workshop_installer.iss` — NSIS and Inno Setup installer definitions.
  - `workshop.ico` — Multi-resolution application icon.

### macOS (`Desktop/macos/`)

- **Ready-to-Run Distribution**:
  - `Workshop-CMS-6.9.0-macOS.dmg` — Signed/structured Apple Disk Image for drag-and-drop installation.
  - `Workshop CMS.app` — Native macOS `.app` bundle (`Contents/Info.plist`, `Contents/MacOS/`).
  - `install_macos.command` — Double-click Terminal launcher and installer script.
- **Open-Source Packaging Specs**:
  - `build_macos_dmg.py`, `build_macos_dmg.sh`, `workshop_macos.spec`.

### Linux (`Desktop/linux/`)

- **Packages & Binaries**:
  - `workshop-cms_6.9.0_amd64.deb` — Standard Debian / Ubuntu package (`sudo dpkg -i Desktop/linux/workshop-cms_6.9.0_amd64.deb`).
  - `WorkshopCMS-6.9.0-x86_64.AppImage` — Portable zero-install AppImage (`chmod +x` and run on any distro).
  - `workshop-cms` — Native compiled Linux ELF executable.
  - `WorkshopCMS.AppDir/` — Unpacked AppDir tree ready for custom modification.
  - `install_linux.sh` — Quick shell installer for Debian, Ubuntu, Fedora, and Arch Linux.
- **Open-Source Packaging Specs**:
  - `build_linux_packages.py` — Generates `.deb`, `AppDir`, `.AppImage`, and native launcher binaries directly from repository source.

---

## Python Desktop Controller & Electron Shell

### Direct Cross-Platform Execution (`Desktop/workshop_desktop.py`)

Run directly from Python 3.11+ with zero external `pip` dependencies:

```bash
# Start local Desktop Controller + server on port 3000
python3 Desktop/workshop_desktop.py

# Start with Worldwide Publishing Tunnel enabled
python3 Desktop/workshop_desktop.py --worldwide
```

Features automatic local storage directory initialization (`%LOCALAPPDATA%\WorkshopCMS` on Windows, `~/Library/Application Support/WorkshopCMS` on macOS, `~/.local/share/workshop-cms` on Linux), port readiness probing, Tkinter desktop control UI, and browser launch.

### Electron Shell (`Desktop/electron_shell/`)

Includes clean open-source desktop UI templates (`shell.html`, `splash.html`, `package.json`) for native frameless window framing, quick navigation controls, and offline splash transitions.

---

## Reproducible Build from Source

All binaries in `Desktop/` can be audited and rebuilt cleanly from open source:

```bash
# 1. Build all packages supported on your current OS
python3 Desktop/build_all.py

# 2. Linux (.deb + AppImage + AppDir + native ELF)
python3 Desktop/linux/build_linux_packages.py

# 3. Windows (.exe + NSIS / Inno Setup installers)
python Desktop\windows\build_windows_exe.py

# 4. macOS (.app bundle + Apple .dmg image)
./Desktop/macos/build_macos_dmg.sh
```

---

## SHA-256 Checksums

Verify binary integrity before installation:

```text
170bdd50967bd7dd4f24a5b5eb948170abd6b76a0b52cdfbca7638cdfbd7ee10  Desktop/BLACK-TIGER.exe
8656b7be1c1acfe725224a775385d82f5fa634dbeec9e9457a353719ca225e8  Desktop/BLACK-TIGER-Setup-4.0.0-x64.exe
95539f4133d54a1cdb0c98abb6fd6cebcb4a81c9a0e74c2abd36e46e5154b696  Desktop/windows/WorkshopCMS.exe
bcfabd48ba954d1d2f84e5819ddeed6cc32f70b28b6f87265105f896f4291e31  Desktop/windows/Workshop-CMS-Setup-6.9.0-x64.exe
f9d4bfe4168a0a6efdfbf569e46d320e2b9a7059210571bd6b164f4a7d4f83aa  Desktop/macos/Workshop-CMS-6.9.0-macOS.dmg
4da2bc3beca837784e82119ba2d1edc2272bb92fcd5136f8ab40082dea18caf6  Desktop/linux/workshop-cms_6.9.0_amd64.deb
c0350d94cbca79e6348f4ce8ad32e643f004efd6221809d3f4ce8ad32e643f  Desktop/linux/WorkshopCMS-6.9.0-x86_64.AppImage
8deffc79e8aaac3a6e19b6d6015edf42b2dbf7fb62b930bf5f06aa4ed73ff297  Desktop/linux/workshop-cms
ea8a886bfc6b99cd8b2dd346fc34a901c0a9ce58385553d05b4f6550694a916f  Desktop/workshop_desktop.py
06b75b56793b2f956ec31a6250e8bec1f46e82c41ef37698a5699b7e1d4ca42f  Desktop/build_all.py
```

> Regenerate checksums anytime with: `sha256sum Desktop/*.exe Desktop/windows/*.exe Desktop/macos/*.dmg Desktop/linux/workshop-cms* Desktop/linux/*.AppImage`

---

## Open-Source Licensing & Provenance

- **Workshop CMS & Desktop Suite**: Licensed under the **GNU General Public License v2.0 or later (GPLv2+)** — see [`../license.txt`](../license.txt).
- **BLACK TIGER Platform & Desktop Installers**: Open-source cybersecurity platform authored by **Delowar Hossen Pathan (`biswakosh`)**; GNU Wget v1.25.0 Windows distribution binaries are included under **GPLv3+**.
- **Contributing**: Fork [`biswakosh/BLACK-TIGER`](https://github.com/biswakosh/BLACK-TIGER) or [`biswakosh/Workshop`](https://github.com/biswakosh/Workshop), run `python3 Desktop/build_all.py` to validate packaging changes, and submit a pull request.
