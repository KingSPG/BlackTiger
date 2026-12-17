# BLACK TIGER

**Think Like an Attacker. Defend Like an Expert.**

- **Public Open-Source & Release Repository**: https://github.com/biswakosh/BlackTiger
- **Founder & Architect**: Delowar Hossen Pathan (`delowarhossenpathan@gmail.com`)
- **Complete User Manual**: [`desktop/USER_MANUAL.md`](desktop/USER_MANUAL.md)

BLACK TIGER is a unified, AI-first cybersecurity, ethical hacking, and enterprise intelligence platform featuring two integrated workspaces inside a single application:

- **Security Mode** (Obsidian / Amber): Defensive monitoring, read-only local host health diagnostics, enterprise SIEM/DLP/Compliance (SOC 2, ISO 27001, NIST CSF, PCI-DSS, HIPAA), and human-approved remediation with rollback.
- **Hacking Mode** (Obsidian / Crimson): 17 scope-enforced assessment workbenches, multi-tab BTCL v4.0 terminal, compiled Native C binary scanner, C/C++/Assembly ELF disassembly labs, and isolated static malware research.
- **Autonomous Self-Healing & Offline PWA**: Continuous Python watchdog + online AI API auto-repair + AST-sandboxed Python capability synthesizer, plus full offline PWA support.

## Desktop & Mobile Multi-OS Installers (`/desktop/`)

Each installer in [`desktop/`](desktop/README.md) bundles or automatically installs all required runtimes (`Python 3.11+`, `Node.js 20 LTS`, dependencies, and production UI) so end users can install and launch BLACK TIGER directly:

- **Windows (`.exe` / `.ps1`)**: `desktop/windows/Install-BlackTiger.ps1`, `desktop/windows/BlackTiger-Setup.iss`, `desktop/electron/`
- **macOS (`.dmg` / `.app`)**: `desktop/macos/install-blacktiger.sh`, `desktop/electron/`
- **Linux (`.AppImage` / `.deb` / `.rpm`)**: `desktop/linux/install-blacktiger.sh`, `desktop/electron/`
- **Android (`.apk` / Termux)**: `desktop/android/build-android-apk.sh`, `desktop/android/capacitor.config.ts`
- **iOS / iPadOS (`.ipa` / Safari PWA)**: `desktop/ios/build-ios.sh`
- **Portable / ChromeOS / Docker**: `desktop/portable/docker-compose.yml`

## Quick Local Run

```bash
npm install
npm run build
npm start
```

Opens at `http://127.0.0.1:3000`. Run Python core tests anytime with `npm test`.
