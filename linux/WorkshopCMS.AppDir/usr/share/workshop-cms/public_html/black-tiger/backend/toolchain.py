import json
import os
import platform
import re
import secrets
import shlex
import shutil
import sqlite3
import subprocess
import sys
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

from backend.db import list_attached_tools, log_audit_event, utc_now
from backend.policy import redact_sensitive_text


OPEN_SOURCE_CATALOG: List[Dict[str, Any]] = [
    {
        "id": "nmap",
        "name": "Nmap (Network Mapper)",
        "binary": "nmap",
        "versionFlag": "--version",
        "category": "Network Discovery & Auditing",
        "license": "NPSL / GPLv2",
        "repoUrl": "https://nmap.org",
        "tasks": ["network", "port", "discovery", "host", "recon", "infrastructure"],
        "modes": ["hacking", "security"],
        "purpose": "Authorized service banner discovery, host liveness verification, and NSE baseline checks.",
        "pythonBridgeTool": "network.scope_discovery",
        "installCommands": {
            "linux_apt": "sudo apt-get update && sudo apt-get install -y nmap",
            "linux_dnf": "sudo dnf install -y nmap",
            "macos_brew": "brew install nmap",
            "windows_winget": "winget install Insecure.Nmap",
            "python_pkg": "pip install python-nmap",
        },
    },
    {
        "id": "nuclei",
        "name": "ProjectDiscovery Nuclei",
        "binary": "nuclei",
        "versionFlag": "-version",
        "category": "Vulnerability & Template Scanner",
        "license": "MIT",
        "repoUrl": "https://github.com/projectdiscovery/nuclei",
        "tasks": ["web", "vulnerability", "cve", "http", "api", "ssl", "headers"],
        "modes": ["hacking", "security"],
        "purpose": "YAML template-driven authorized vulnerability verification for web, API, DNS, and TLS.",
        "pythonBridgeTool": "web.passive_headers",
        "installCommands": {
            "linux_apt": "go install -v github.com/projectdiscovery/nuclei/v3/cmd/nuclei@latest",
            "linux_dnf": "go install -v github.com/projectdiscovery/nuclei/v3/cmd/nuclei@latest",
            "macos_brew": "brew install nuclei",
            "windows_winget": "winget install ProjectDiscovery.Nuclei",
            "python_pkg": "N/A (Go binary)",
        },
    },
    {
        "id": "subfinder",
        "name": "Subfinder (Passive Subdomain Recon)",
        "binary": "subfinder",
        "versionFlag": "-version",
        "category": "DNS & Attack Surface Discovery",
        "license": "MIT",
        "repoUrl": "https://github.com/projectdiscovery/subfinder",
        "tasks": ["dns", "subdomain", "recon", "web", "attack surface", "network"],
        "modes": ["hacking", "security"],
        "purpose": "Passive subdomain enumeration from certificate transparency and public DNS sources.",
        "pythonBridgeTool": "dns.recon_audit",
        "installCommands": {
            "linux_apt": "go install -v github.com/projectdiscovery/subfinder/v2/cmd/subfinder@latest",
            "linux_dnf": "go install -v github.com/projectdiscovery/subfinder/v2/cmd/subfinder@latest",
            "macos_brew": "brew install subfinder",
            "windows_winget": "winget install ProjectDiscovery.Subfinder",
            "python_pkg": "N/A (Go binary)",
        },
    },
    {
        "id": "trivy",
        "name": "Aqua Trivy (SBOM & Container Scanner)",
        "binary": "trivy",
        "versionFlag": "--version",
        "category": "Container, SBOM & Cloud Posture",
        "license": "Apache-2.0",
        "repoUrl": "https://github.com/aquasecurity/trivy",
        "tasks": ["container", "docker", "kubernetes", "sbom", "cloud", "dependency", "cve", "vulnerability"],
        "modes": ["security", "hacking"],
        "purpose": "Scans container images, Dockerfiles, Kubernetes manifests, IaC, and SBOM dependencies for CVEs.",
        "pythonBridgeTool": "container.hardening_audit",
        "installCommands": {
            "linux_apt": "sudo apt-get install -y trivy",
            "linux_dnf": "sudo dnf install -y trivy",
            "macos_brew": "brew install trivy",
            "windows_winget": "winget install AquaSecurity.Trivy",
            "python_pkg": "pip install cyclonedx-bom",
        },
    },
    {
        "id": "semgrep",
        "name": "Semgrep (Multi-Language SAST)",
        "binary": "semgrep",
        "versionFlag": "--version",
        "category": "Application Security / SAST",
        "license": "LGPL-2.1",
        "repoUrl": "https://github.com/semgrep/semgrep",
        "tasks": ["app", "sast", "code", "source", "python", "secret", "dependency"],
        "modes": ["security", "hacking"],
        "purpose": "Static application security testing across Python, JS/TS, Go, Java, and Terraform rules.",
        "pythonBridgeTool": "app.dependency_audit",
        "installCommands": {
            "linux_apt": "pipx install semgrep",
            "linux_dnf": "pipx install semgrep",
            "macos_brew": "brew install semgrep",
            "windows_winget": "pipx install semgrep",
            "python_pkg": "pip install semgrep",
        },
    },
    {
        "id": "gitleaks",
        "name": "Gitleaks (Secret & Credential Scanner)",
        "binary": "gitleaks",
        "versionFlag": "version",
        "category": "Secret Detection",
        "license": "MIT",
        "repoUrl": "https://github.com/gitleaks/gitleaks",
        "tasks": ["secret", "credential", "token", "key", "git", "repo", "leak"],
        "modes": ["security", "hacking"],
        "purpose": "Detects hardcoded API keys, private keys, and tokens in git repositories and filesystems.",
        "pythonBridgeTool": "secret.repo_scanner",
        "installCommands": {
            "linux_apt": "sudo apt-get install -y gitleaks || brew install gitleaks",
            "linux_dnf": "sudo dnf install -y gitleaks",
            "macos_brew": "brew install gitleaks",
            "windows_winget": "winget install Gitleaks.Gitleaks",
            "python_pkg": "pip install detect-secrets",
        },
    },
    {
        "id": "yara",
        "name": "YARA (Malware Pattern Matching)",
        "binary": "yara",
        "versionFlag": "--version",
        "category": "Malware Analysis & Forensics",
        "license": "BSD-3-Clause",
        "repoUrl": "https://github.com/VirusTotal/yara",
        "tasks": ["malware", "binary", "yara", "forensics", "sandbox", "payload", "signature"],
        "modes": ["security", "hacking"],
        "purpose": "Pattern matching and classification of malware artifacts, binaries, and forensic memory dumps.",
        "pythonBridgeTool": "malware.sandbox_lab",
        "installCommands": {
            "linux_apt": "sudo apt-get install -y yara",
            "linux_dnf": "sudo dnf install -y yara",
            "macos_brew": "brew install yara",
            "windows_winget": "winget install VirusTotal.YARA",
            "python_pkg": "pip install yara-python",
        },
    },
    {
        "id": "radare2",
        "name": "Radare2 (Reverse Engineering & Disassembly)",
        "binary": "r2",
        "versionFlag": "-v",
        "category": "Reverse Engineering & Binary Analysis",
        "license": "LGPL-3.0",
        "repoUrl": "https://github.com/radareorg/radare2",
        "tasks": ["reverse", "binary", "disassembly", "elf", "pe", "exploit", "malware"],
        "modes": ["hacking", "security"],
        "purpose": "Static disassembly, symbol/import inspection, control-flow analysis, and binary diffing.",
        "pythonBridgeTool": "binary.static_inspect",
        "installCommands": {
            "linux_apt": "sudo apt-get install -y radare2",
            "linux_dnf": "sudo dnf install -y radare2",
            "macos_brew": "brew install radare2",
            "windows_winget": "winget install Radare2.Radare2",
            "python_pkg": "pip install r2pipe",
        },
    },
    {
        "id": "tshark",
        "name": "Wireshark / TShark (Protocol & Packet Analysis)",
        "binary": "tshark",
        "versionFlag": "--version",
        "category": "Protocol & Forensics",
        "license": "GPLv2",
        "repoUrl": "https://www.wireshark.org",
        "tasks": ["protocol", "packet", "pcap", "network", "forensics", "tls", "wireless"],
        "modes": ["hacking", "security"],
        "purpose": "Deep packet dissection of captured PCAP traces, TLS handshakes, and DNS/HTTP traffic.",
        "pythonBridgeTool": "protocol.header_audit",
        "installCommands": {
            "linux_apt": "sudo apt-get install -y tshark",
            "linux_dnf": "sudo dnf install -y wireshark-cli",
            "macos_brew": "brew install wireshark",
            "windows_winget": "winget install WiresharkFoundation.Wireshark",
            "python_pkg": "pip install pyshark scapy",
        },
    },
    {
        "id": "pip_audit",
        "name": "pip-audit (Python Dependency CVE Scanner)",
        "binary": "pip-audit",
        "versionFlag": "--version",
        "category": "SBOM & Python Supply Chain",
        "license": "Apache-2.0",
        "repoUrl": "https://github.com/pypa/pip-audit",
        "tasks": ["sbom", "python", "dependency", "cve", "app", "supply chain", "patch"],
        "modes": ["security", "hacking"],
        "purpose": "Audits Python environments and requirements files against the PyPI OSV vulnerability database.",
        "pythonBridgeTool": "vuln.sbom_scanner",
        "installCommands": {
            "linux_apt": "pipx install pip-audit",
            "linux_dnf": "pipx install pip-audit",
            "macos_brew": "pipx install pip-audit",
            "windows_winget": "pip install pip-audit",
            "python_pkg": "pip install pip-audit",
        },
    },
    {
        "id": "bandit",
        "name": "PyCQA Bandit (Python Static Security Linter)",
        "binary": "bandit",
        "versionFlag": "--version",
        "category": "Application Security / Python SAST",
        "license": "Apache-2.0",
        "repoUrl": "https://github.com/PyCQA/bandit",
        "tasks": ["python", "app", "sast", "code", "crypto", "audit"],
        "modes": ["security", "hacking"],
        "purpose": "Finds common security flaws in Python ASTs (shell injection, weak hashes, pickle, hardcoded passwords).",
        "pythonBridgeTool": "app.dependency_audit",
        "installCommands": {
            "linux_apt": "sudo apt-get install -y bandit || pipx install bandit",
            "linux_dnf": "pipx install bandit",
            "macos_brew": "brew install bandit",
            "windows_winget": "pip install bandit",
            "python_pkg": "pip install bandit",
        },
    },
    {
        "id": "osqueryi",
        "name": "osquery (Cross-OS Endpoint Telemetry)",
        "binary": "osqueryi",
        "versionFlag": "--version",
        "category": "System Health & Digital Forensics",
        "license": "Apache-2.0 / GPLv2",
        "repoUrl": "https://osquery.io",
        "tasks": ["system", "health", "endpoint", "forensics", "port", "incident", "device"],
        "modes": ["security", "hacking"],
        "purpose": "SQL-powered host inspection across Linux, macOS, and Windows for processes, sockets, and persistence.",
        "pythonBridgeTool": "system.health_audit",
        "installCommands": {
            "linux_apt": "sudo apt-get install -y osquery",
            "linux_dnf": "sudo dnf install -y osquery",
            "macos_brew": "brew install osquery",
            "windows_winget": "winget install osquery.osquery",
            "python_pkg": "pip install osquery",
        },
    },
    {
        "id": "lynis",
        "name": "CISOfy Lynis (System & Kernel Hardening Auditor)",
        "binary": "lynis",
        "versionFlag": "--version",
        "category": "System Diagnostics & Compliance",
        "license": "GPLv3",
        "repoUrl": "https://github.com/CISOfy/lynis",
        "tasks": ["system", "hardening", "linux", "compliance", "audit", "kernel"],
        "modes": ["security", "hacking"],
        "purpose": "Deep Unix/Linux host hardening audit, kernel sysctl verification, and compliance scoring.",
        "pythonBridgeTool": "system.health_audit",
        "installCommands": {
            "linux_apt": "sudo apt-get install -y lynis",
            "linux_dnf": "sudo dnf install -y lynis",
            "macos_brew": "brew install lynis",
            "windows_winget": "echo 'Lynis targets Linux/macOS hosts (use WSL2 on Windows)'",
            "python_pkg": "N/A (Shell auditor)",
        },
    },
    {
        "id": "gdb",
        "name": "GNU Debugger (GDB ELF & Register Inspector)",
        "binary": "gdb",
        "versionFlag": "--version",
        "category": "Binary & Reverse Engineering",
        "license": "GPLv3",
        "repoUrl": "https://sourceware.org/gdb/",
        "tasks": ["binary", "elf", "c", "cpp", "asm", "reverse", "debug"],
        "modes": ["hacking", "security"],
        "purpose": "Inspects ELF symbols, crash frames, registers, and memory layouts in authorized research labs.",
        "pythonBridgeTool": "lowlevel.compile_inspect",
        "installCommands": {
            "linux_apt": "sudo apt-get install -y gdb",
            "linux_dnf": "sudo dnf install -y gdb",
            "macos_brew": "brew install gdb",
            "windows_winget": "winget install BrechtSanders.WinLibs.POSIX.UCRT",
            "python_pkg": "N/A (Native debugger)",
        },
    },
    {
        "id": "ffuf",
        "name": "ffuf (Authorized Web Path & API Discovery)",
        "binary": "ffuf",
        "versionFlag": "-V",
        "category": "Web & API Assessment",
        "license": "MIT",
        "repoUrl": "https://github.com/ffuf/ffuf",
        "tasks": ["web", "api", "fuzz", "directory", "recon", "endpoint"],
        "modes": ["hacking"],
        "purpose": "High-speed scope-authorized web endpoint and API route discovery under rate limits.",
        "pythonBridgeTool": "web.passive_headers",
        "installCommands": {
            "linux_apt": "sudo apt-get install -y ffuf || go install github.com/ffuf/ffuf/v2@latest",
            "linux_dnf": "go install github.com/ffuf/ffuf/v2@latest",
            "macos_brew": "brew install ffuf",
            "windows_winget": "go install github.com/ffuf/ffuf/v2@latest",
            "python_pkg": "N/A (Go binary)",
        },
    },
    {
        "id": "clamav",
        "name": "ClamAV (Open-Source Malware Signature Engine)",
        "binary": "clamscan",
        "versionFlag": "--version",
        "category": "Malware Analysis & Endpoint Defense",
        "license": "GPLv2",
        "repoUrl": "https://github.com/Cisco-Talos/clamav",
        "tasks": ["malware", "antivirus", "signature", "binary", "security", "scan"],
        "modes": ["security", "hacking"],
        "purpose": "Scans files and artifacts against open-source signature definitions in Security and Research modes.",
        "pythonBridgeTool": "malware.sandbox_lab",
        "installCommands": {
            "linux_apt": "sudo apt-get install -y clamav clamav-daemon",
            "linux_dnf": "sudo dnf install -y clamav",
            "macos_brew": "brew install clamav",
            "windows_winget": "winget install Cisco.ClamAV",
            "python_pkg": "pip install clamd",
        },
    },
    {
        "id": "amass",
        "name": "OWASP Amass (Attack Surface & Subdomain Mapping)",
        "binary": "amass",
        "versionFlag": "-version",
        "category": "Network & DNS Recon",
        "license": "Apache-2.0",
        "repoUrl": "https://github.com/owasp-amass/amass",
        "tasks": ["dns", "subdomain", "recon", "asn", "network", "enterprise"],
        "modes": ["hacking", "security"],
        "purpose": "Maps external enterprise ASNs, DNS subdomains, and certificate-transparency assets within authorized scopes.",
        "pythonBridgeTool": "dns.recon_audit",
        "installCommands": {
            "linux_apt": "sudo apt-get install -y amass",
            "linux_dnf": "go install -v github.com/owasp-amass/amass/v4/...@master",
            "macos_brew": "brew install amass",
            "windows_winget": "go install -v github.com/owasp-amass/amass/v4/...@master",
            "python_pkg": "N/A (Go binary)",
        },
    },
    {
        "id": "suricata",
        "name": "Suricata (Enterprise IDS/IPS & PCAP Engine)",
        "binary": "suricata",
        "versionFlag": "-V",
        "category": "Network Monitoring & Protocol Analysis",
        "license": "GPLv2",
        "repoUrl": "https://suricata.io",
        "tasks": ["ids", "ips", "pcap", "protocol", "network", "enterprise", "monitoring"],
        "modes": ["security", "hacking"],
        "purpose": "High-performance network IDS/IPS and deep packet inspection engine supporting EVE JSON SIEM telemetry.",
        "pythonBridgeTool": "protocol.header_audit",
        "installCommands": {
            "linux_apt": "sudo apt-get install -y suricata",
            "linux_dnf": "sudo dnf install -y suricata",
            "macos_brew": "brew install suricata",
            "windows_winget": "winget install OISF.Suricata",
            "python_pkg": "pip install idstools",
        },
    },
    {
        "id": "mitmproxy",
        "name": "mitmproxy (Interactive HTTP/S & API Inspector)",
        "binary": "mitmdump",
        "versionFlag": "--version",
        "category": "Web, API & Protocol Analysis",
        "license": "MIT",
        "repoUrl": "https://mitmproxy.org",
        "tasks": ["api", "http", "web", "mobile", "proxy", "protocol"],
        "modes": ["hacking", "security"],
        "purpose": "Inspects authorized API, HTTP/2, WebSocket, and mobile application traffic flows in research labs.",
        "pythonBridgeTool": "api.spec_audit",
        "installCommands": {
            "linux_apt": "sudo apt-get install -y mitmproxy",
            "linux_dnf": "pipx install mitmproxy",
            "macos_brew": "brew install mitmproxy",
            "windows_winget": "winget install mitmproxy.mitmproxy",
            "python_pkg": "pip install mitmproxy",
        },
    },
    {
        "id": "volatility3",
        "name": "Volatility 3 (Enterprise Memory Forensics)",
        "binary": "vol",
        "versionFlag": "--help",
        "category": "Digital Forensics & Incident Response",
        "license": "VSL-1.0",
        "repoUrl": "https://github.com/volatilityfoundation/volatility3",
        "tasks": ["forensics", "memory", "incident", "malware", "triage"],
        "modes": ["security", "hacking"],
        "purpose": "Analyzes RAM memory captures across Linux, Windows, and macOS for hidden processes and injected modules.",
        "pythonBridgeTool": "forensics.log_triage",
        "installCommands": {
            "linux_apt": "pipx install volatility3",
            "linux_dnf": "pipx install volatility3",
            "macos_brew": "pipx install volatility3",
            "windows_winget": "pip install volatility3",
            "python_pkg": "pip install volatility3",
        },
    },
    {
        "id": "nikto",
        "name": "Nikto (Web Server Misconfiguration Scanner)",
        "binary": "nikto",
        "versionFlag": "-Version",
        "category": "Web Security & Assessment",
        "license": "GPLv2",
        "repoUrl": "https://github.com/sullo/nikto",
        "tasks": ["web", "http", "headers", "server", "audit"],
        "modes": ["hacking", "security"],
        "purpose": "Checks authorized web servers for dangerous default files, outdated software headers, and misconfigurations.",
        "pythonBridgeTool": "web.passive_headers",
        "installCommands": {
            "linux_apt": "sudo apt-get install -y nikto",
            "linux_dnf": "sudo dnf install -y nikto",
            "macos_brew": "brew install nikto",
            "windows_winget": "echo 'Run Nikto via WSL2 or Docker'",
            "python_pkg": "N/A (Perl scanner)",
        },
    },
    {
        "id": "yara-python",
        "name": "yara-python (In-Process Pattern & Malware Matcher)",
        "binary": "yara",
        "versionFlag": "--version",
        "category": "Malware & Payload Detection",
        "license": "Apache-2.0",
        "repoUrl": "https://github.com/VirusTotal/yara-python",
        "tasks": ["yara", "malware", "payload", "python", "binary"],
        "modes": ["security", "hacking"],
        "purpose": "Embeds compiled YARA signature matching directly inside Python backend analysis pipelines.",
        "pythonBridgeTool": "payload.detection_lab",
        "installCommands": {
            "linux_apt": "pip install yara-python",
            "linux_dnf": "pip install yara-python",
            "macos_brew": "pip install yara-python",
            "windows_winget": "pip install yara-python",
            "python_pkg": "pip install yara-python",
        },
    },
]


def detect_host_environment() -> Dict[str, Any]:
    sys_name = platform.system().lower()
    if "windows" in sys_name:
        os_family = "windows"
        preferred_pkg_mgr = "windows_winget" if shutil.which("winget") else "python_pkg"
    elif "darwin" in sys_name:
        os_family = "macos"
        preferred_pkg_mgr = "macos_brew" if shutil.which("brew") else "python_pkg"
    else:
        os_family = "linux"
        if shutil.which("apt-get"):
            preferred_pkg_mgr = "linux_apt"
        elif shutil.which("dnf"):
            preferred_pkg_mgr = "linux_dnf"
        else:
            preferred_pkg_mgr = "python_pkg"

    return {
        "os": platform.system(),
        "osFamily": os_family,
        "arch": platform.machine(),
        "pythonVersion": platform.python_version(),
        "preferredInstaller": preferred_pkg_mgr,
        "packageManagersFound": [
            mgr
            for mgr in ("apt-get", "dnf", "brew", "winget", "pip", "pip3", "pipx", "go", "git")
            if shutil.which(mgr)
        ],
    }


def probe_binary(binary: str, version_flag: str) -> Dict[str, Any]:
    resolved = shutil.which(binary)
    if not resolved:
        return {"installed": False, "path": None, "version": None}
    version_out = None
    try:
        proc = subprocess.run(
            [resolved, version_flag],
            capture_output=True,
            text=True,
            timeout=2,
            shell=False,
        )
        raw = (proc.stdout or proc.stderr or "").strip()
        version_out = raw.splitlines()[0][:120] if raw else "installed"
    except Exception:
        version_out = "installed (version probe unavailable)"
    return {"installed": True, "path": resolved, "version": version_out}


def get_toolchain_inventory(probe_host: bool = True) -> Dict[str, Any]:
    env = detect_host_environment()
    pref = env["preferredInstaller"]
    items: List[Dict[str, Any]] = []
    for entry in OPEN_SOURCE_CATALOG:
        probe = (
            probe_binary(entry["binary"], entry["versionFlag"])
            if probe_host
            else {"installed": False, "path": None, "version": None}
        )
        items.append(
            {
                **entry,
                "installed": probe["installed"],
                "binaryPath": probe["path"],
                "detectedVersion": probe["version"],
                "recommendedInstallCommand": entry["installCommands"].get(
                    pref, entry["installCommands"].get("python_pkg", "")
                ),
                "adapterStatus": "connected" if probe["installed"] else "install_ready",
            }
        )
    return {
        "environment": env,
        "installedCount": sum(1 for i in items if i["installed"]),
        "totalCatalogCount": len(items),
        "tools": items,
    }


def recommend_tools_for_task(task_query: str, target_os: Optional[str] = None) -> Dict[str, Any]:
    q = (task_query or "").strip().lower()
    env = detect_host_environment()
    os_key = env["preferredInstaller"]
    if target_os:
        t = target_os.lower()
        if "win" in t:
            os_key = "windows_winget"
        elif "mac" in t or "darwin" in t:
            os_key = "macos_brew"
        elif "dnf" in t or "fedora" in t or "rhel" in t:
            os_key = "linux_dnf"
        elif "linux" in t or "ubuntu" in t or "kali" in t or "debian" in t:
            os_key = "linux_apt"
        elif "pip" in t or "python" in t:
            os_key = "python_pkg"

    tokens = [tok for tok in q.replace("-", " ").replace("_", " ").split() if len(tok) > 1]
    scored: List[tuple[int, Dict[str, Any]]] = []
    for entry in OPEN_SOURCE_CATALOG:
        score = 0
        hay = " ".join(
            [entry["id"], entry["name"], entry["category"], entry["purpose"], " ".join(entry["tasks"])]
        ).lower()
        for tok in tokens:
            if tok in entry["tasks"]:
                score += 3
            elif tok in hay:
                score += 1
        if score > 0 or not tokens:
            scored.append((score, entry))

    scored.sort(key=lambda pair: (-pair[0], pair[1]["name"]))
    selected = [item[1] for item in scored[:6]]
    if not selected:
        selected = OPEN_SOURCE_CATALOG[:4]

    recs: List[Dict[str, Any]] = []
    for entry in selected:
        probe = probe_binary(entry["binary"], entry["versionFlag"])
        recs.append(
            {
                "id": entry["id"],
                "name": entry["name"],
                "binary": entry["binary"],
                "category": entry["category"],
                "license": entry["license"],
                "repoUrl": entry["repoUrl"],
                "purpose": entry["purpose"],
                "pythonBridgeTool": entry["pythonBridgeTool"],
                "installed": probe["installed"],
                "detectedVersion": probe["version"],
                "installCommand": entry["installCommands"].get(
                    os_key, entry["installCommands"].get("python_pkg", "")
                ),
                "allInstallCommands": entry["installCommands"],
            }
        )

    return {
        "taskQuery": task_query or "general security operations",
        "targetOsKey": os_key,
        "environment": env,
        "recommendations": recs,
    }


def build_portable_bootstrap_script(tool_ids: List[str], target_os: str = "linux") -> Dict[str, Any]:
    chosen = [e for e in OPEN_SOURCE_CATALOG if not tool_ids or e["id"] in tool_ids]
    t = target_os.lower()
    if "win" in t:
        filename = "blacktiger-toolchain-setup.ps1"
        lines = [
            "# BLACK TIGER Cross-OS Open-Source Toolchain Setup (Windows PowerShell)",
            "# Generated by BLACK TIGER Python Toolchain Manager — review before running.",
            "$ErrorActionPreference = 'Stop'",
            "",
        ]
        for item in chosen:
            cmd = item["installCommands"].get("windows_winget") or item["installCommands"].get("python_pkg", "")
            lines.append(f"# {item['name']} ({item['license']}) — {item['repoUrl']}")
            lines.append(cmd)
            lines.append("")
        return {"filename": filename, "os": "windows", "script": "\n".join(lines), "toolCount": len(chosen)}

    if "mac" in t or "darwin" in t:
        filename = "blacktiger-toolchain-macos.sh"
        os_key = "macos_brew"
        header = "#!/usr/bin/env bash\n# BLACK TIGER Cross-OS Open-Source Toolchain Setup (macOS Homebrew)"
    else:
        filename = "blacktiger-toolchain-linux.sh"
        os_key = "linux_apt"
        header = "#!/usr/bin/env bash\n# BLACK TIGER Cross-OS Open-Source Toolchain Setup (Linux Debian/Ubuntu/Kali)"

    lines = [header, "set -euo pipefail", ""]
    for item in chosen:
        cmd = item["installCommands"].get(os_key) or item["installCommands"].get("python_pkg", "")
        lines.append(f"# {item['name']} ({item['license']}) — {item['repoUrl']}")
        lines.append(f"if ! command -v {item['binary']} >/dev/null 2>&1; then")
        lines.append(f"  {cmd}")
        lines.append("fi")
        lines.append("")
    return {"filename": filename, "os": t, "script": "\n".join(lines), "toolCount": len(chosen)}


def build_unified_installer_bundle(target_os: str = "linux", profile: str = "all") -> Dict[str, Any]:
    prof = (profile or "all").strip().lower()
    if prof in ("security", "hacking"):
        ids = [e["id"] for e in OPEN_SOURCE_CATALOG if prof in e.get("modes", [])]
    else:
        ids = [e["id"] for e in OPEN_SOURCE_CATALOG]
    bundle = build_portable_bootstrap_script(ids, target_os)
    bundle["profile"] = prof
    bundle["toolIds"] = ids
    return bundle


def create_toolchain_install_plan(tool_id: str, target_os: Optional[str] = None) -> Dict[str, Any]:
    entry = next((e for e in OPEN_SOURCE_CATALOG if e["id"] == tool_id), None)
    if not entry:
        raise ValueError(f"Open-source tool '{tool_id}' is not in the verified catalog.")
    env = detect_host_environment()
    os_key = env["preferredInstaller"]
    if target_os:
        t = target_os.lower()
        if "win" in t:
            os_key = "windows_winget"
        elif "mac" in t or "darwin" in t:
            os_key = "macos_brew"
        elif "linux" in t:
            os_key = "linux_apt"
        elif "pip" in t or "python" in t:
            os_key = "python_pkg"
    probe = probe_binary(entry["binary"], entry["versionFlag"])
    install_cmd = entry["installCommands"].get(os_key, entry["installCommands"].get("python_pkg", ""))
    return {
        "planId": f"TPLAN-{secrets.token_hex(3).upper()}",
        "toolId": entry["id"],
        "name": entry["name"],
        "binary": entry["binary"],
        "installedLocally": probe["installed"],
        "detectedVersion": probe["version"],
        "targetOsKey": os_key,
        "recommendedCommand": install_cmd,
        "allInstallCommands": entry["installCommands"],
        "pythonBridgeTool": entry["pythonBridgeTool"],
        "requiresHumanApproval": True,
        "repoUrl": entry["repoUrl"],
        "license": entry["license"],
        "integrationNote": (
            f"Once '{entry['binary']}' is installed on the target desktop/OS, BLACK TIGER's Python bridge ({entry['pythonBridgeTool']}) binds directly to '{entry['binary']}' on PATH."
        ),
    }


def install_toolchain_package(
    conn: Any,
    tool_id: str,
    target_os: Optional[str] = None,
    execute_pip: bool = False,
    actor: str = "root",
    role: str = "admin",
    mode: str = "security",
) -> Dict[str, Any]:
    plan = create_toolchain_install_plan(tool_id, target_os)
    entry = next((e for e in OPEN_SOURCE_CATALOG if e["id"] == tool_id), None)
    assert entry is not None

    if plan["installedLocally"]:
        attached = attach_software_tool(
            conn,
            name=entry["id"],
            binary_or_entry=entry["binary"],
            source_type="catalog_binary",
            source_url=entry["repoUrl"],
            category=entry["category"],
            description=entry["purpose"],
            default_args=entry["versionFlag"],
            actor=actor,
            role=role,
            mode=mode,
        )
        return {
            "ok": True,
            "status": "installed_on_path",
            "plan": plan,
            "attachedTool": attached,
            "message": f"'{entry['name']}' is already installed on PATH ({plan['detectedVersion'] or entry['binary']}) and wired into Attached Tools.",
        }

    pip_cmd = entry["installCommands"].get("python_pkg", "")
    pip_attempted = False
    pip_output = ""
    if execute_pip and pip_cmd.startswith("pip install "):
        pkg = pip_cmd.replace("pip install ", "", 1).strip().split()[0]
        if re.fullmatch(r"[A-Za-z0-9._-]+", pkg):
            pip_attempted = True
            import sys
            try:
                proc = subprocess.run(
                    [sys.executable, "-m", "pip", "install", "--quiet", pkg],
                    capture_output=True,
                    text=True,
                    timeout=20,
                    shell=False,
                )
                pip_output = (proc.stdout or proc.stderr or "").strip()[:400]
                if proc.returncode == 0:
                    probe_after = probe_binary(entry["binary"], entry["versionFlag"])
                    attached = attach_software_tool(
                        conn,
                        name=entry["id"],
                        binary_or_entry=entry["binary"],
                        source_type="pip_package",
                        source_url=entry["repoUrl"],
                        category=entry["category"],
                        description=entry["purpose"],
                        default_args=entry["versionFlag"],
                        actor=actor,
                        role=role,
                        mode=mode,
                    )
                    return {
                        "ok": True,
                        "status": "installed_via_pip",
                        "plan": plan,
                        "pipAttempted": True,
                        "installedLocally": probe_after["installed"],
                        "attachedTool": attached,
                        "message": f"Installed Python security package '{pkg}' via pip and linked into BLACK TIGER.",
                    }
            except Exception as exc:
                pip_output = str(exc)[:300]

    log_audit_event(
        conn,
        actor=actor,
        role=role,
        mode=mode,
        action="TOOLCHAIN_INSTALL_READY",
        resource_type="toolchain",
        resource_id=tool_id,
        outcome="success",
        details=f"Install plan {plan['planId']} generated for {entry['name']} ({plan['targetOsKey']}).",
    )
    return {
        "ok": True,
        "status": "desktop_install_ready",
        "plan": plan,
        "pipAttempted": pip_attempted,
        "pipOutput": pip_output,
        "message": (
            f"Prepared cross-OS install plan {plan['planId']} for {entry['name']}. Run `{plan['recommendedCommand']}` on your host or download the unified installer bundle."
        ),
    }


GITHUB_REPO_RE = re.compile(
    r"^https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?/?$"
)
SAFE_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.\- ]{0,60}$")
SAFE_BIN_RE = re.compile(r"^[A-Za-z0-9_./\-]{1,120}$")


def validate_github_repo_url(repo_url: str) -> Dict[str, Any]:
    cleaned = (repo_url or "").strip()
    m = GITHUB_REPO_RE.match(cleaned)
    if not m:
        return {
            "valid": False,
            "reason": "GitHub URL must strictly match https://github.com/<owner>/<repo>.",
        }
    owner, repo = m.group(1), m.group(2)
    return {
        "valid": True,
        "owner": owner,
        "repo": repo,
        "canonicalUrl": f"https://github.com/{owner}/{repo}",
        "cloneUrl": f"https://github.com/{owner}/{repo}.git",
    }


def _fetch_github_metadata(owner: str, repo: str) -> Dict[str, Any]:
    api_url = f"https://api.github.com/repos/{owner}/{repo}"
    req = urllib.request.Request(
        api_url,
        headers={"User-Agent": "BLACK-TIGER-Python-Core/3.0", "Accept": "application/vnd.github+json"},
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return {
                "reachable": True,
                "description": str(data.get("description") or ""),
                "language": str(data.get("language") or "Unknown"),
                "stars": int(data.get("stargazers_count") or 0),
                "defaultBranch": str(data.get("default_branch") or "main"),
                "license": str(((data.get("license") or {}).get("spdx_id")) or "Open-Source"),
            }
    except Exception as exc:
        return {
            "reachable": False,
            "description": f"GitHub repository {owner}/{repo} (metadata offline: {exc})",
            "language": "Unknown",
            "stars": 0,
            "defaultBranch": "main",
            "license": "Open-Source",
        }


def attach_github_repo(
    conn: sqlite3.Connection,
    repo_url: str,
    *,
    actor: str,
    role: str,
    mode: str,
    clone_now: bool = False,
    entrypoint: Optional[str] = None,
    custom_name: Optional[str] = None,
) -> Dict[str, Any]:
    check = validate_github_repo_url(repo_url)
    if not check["valid"]:
        raise ValueError(check["reason"])

    owner, repo = check["owner"], check["repo"]
    tool_name = (custom_name or repo).strip()
    if not SAFE_NAME_RE.match(tool_name):
        raise ValueError("Invalid tool name format.")

    meta = _fetch_github_metadata(owner, repo)
    entry = (entrypoint or "").strip() or repo
    if not SAFE_BIN_RE.match(entry):
        raise ValueError("Invalid entrypoint or binary identifier.")

    local_path = ""
    install_status = "attached_ready"
    clone_notes = "Registered via GitHub connector. Use 'git clone' on your desktop or pass '--clone' when git is available."
    detected_files: List[str] = []

    if clone_now:
        git_bin = shutil.which("git")
        if not git_bin:
            install_status = "install_pending"
            clone_notes = "Git binary is not installed on this host PATH; prepared desktop clone/install commands."
        else:
            repos_base = os.path.realpath(os.path.join(os.getcwd(), "attached_repos"))
            os.makedirs(repos_base, exist_ok=True)
            folder_name = re.sub(r"[^A-Za-z0-9_.-]", "_", f"{owner}__{repo}")
            dest_path = os.path.realpath(os.path.join(repos_base, folder_name))
            if not dest_path.startswith(repos_base + os.sep):
                raise ValueError("Refusing repository clone outside confined attached_repos directory.")
            if not os.path.exists(dest_path):
                proc = subprocess.run(
                    [git_bin, "clone", "--depth", "1", check["cloneUrl"], dest_path],
                    capture_output=True,
                    text=True,
                    timeout=25,
                    shell=False,
                )
                if proc.returncode == 0:
                    local_path = dest_path
                    install_status = "cloned"
                    clone_notes = f"Cloned cleanly into {folder_name}/."
                else:
                    install_status = "install_pending"
                    clone_notes = f"Clone deferred: {(proc.stderr or proc.stdout or 'network unavailable').strip()[:160]}"
            else:
                local_path = dest_path
                install_status = "cloned"
                clone_notes = f"Linked existing local clone at {folder_name}/."

            if local_path and os.path.isdir(local_path):
                detected_files = sorted(os.listdir(local_path))[:25]
                if not entrypoint:
                    for cand in (f"{repo}.py", "main.py", "app.py", "cli.py", "run.py"):
                        if cand in detected_files:
                            entry = cand
                            break

    desktop_setup = {
        "gitClone": f"git clone {check['cloneUrl']} && cd {repo}",
        "pythonSetup": "pip install -r requirements.txt" if ("requirements.txt" in detected_files or meta["language"] == "Python") else "See repository README for build steps",
    }
    metadata_blob = {
        "owner": owner,
        "repo": repo,
        "githubMeta": meta,
        "detectedFiles": detected_files,
        "desktopSetup": desktop_setup,
        "cloneNotes": clone_notes,
    }

    now = utc_now()
    existing = conn.execute("SELECT id FROM attached_tools WHERE LOWER(name) = LOWER(?)", (tool_name,)).fetchone()
    if existing:
        tid = existing["id"]
        conn.execute(
            """
            UPDATE attached_tools
            SET source_type = ?, source_url = ?, binary_or_entry = ?, local_path = ?,
                category = ?, install_status = ?, description = ?, metadata_json = ?
            WHERE id = ?
            """,
            ("github", check["canonicalUrl"], entry, local_path, f"GitHub · {meta['language']}", install_status, meta["description"], json.dumps(metadata_blob), tid),
        )
    else:
        tid = f"TOOL-{secrets.token_hex(3).upper()}"
        conn.execute(
            """
            INSERT INTO attached_tools (
                id, name, source_type, source_url, binary_or_entry, local_path,
                category, install_status, default_args, description, metadata_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (tid, tool_name, "github", check["canonicalUrl"], entry, local_path, f"GitHub · {meta['language']}", install_status, "--help", meta["description"], json.dumps(metadata_blob), now),
        )
    conn.commit()

    log_audit_event(
        conn,
        actor=actor,
        role=role,
        mode=mode,
        action="GITHUB_TOOL_ATTACHED",
        resource_type="attached_tool",
        resource_id=tid,
        outcome="success",
        details=f"Attached GitHub repository {check['canonicalUrl']} as '{tool_name}' ({install_status}).",
    )
    record = next(t for t in list_attached_tools(conn) if t["id"] == tid)
    return {"tool": record, "cloneNotes": clone_notes, "desktopSetup": desktop_setup}


def attach_software_tool(
    conn: sqlite3.Connection,
    *,
    name: str,
    binary_or_entry: str,
    source_type: str = "local_binary",
    source_url: str = "",
    category: str = "External Software",
    description: str = "",
    default_args: str = "--version",
    actor: str = "root",
    role: str = "admin",
    mode: str = "hacking",
) -> Dict[str, Any]:
    clean_name = name.strip()
    clean_bin = binary_or_entry.strip()
    if not SAFE_NAME_RE.match(clean_name):
        raise ValueError("Invalid tool name.")
    if not SAFE_BIN_RE.match(clean_bin) or ".." in clean_bin:
        raise ValueError("Invalid binary or entry filename.")

    probe = probe_binary(clean_bin, "--version")
    catalog_match = next((c for c in OPEN_SOURCE_CATALOG if c["id"] == clean_name.lower() or c["binary"] == clean_bin), None)
    install_status = "binary_found" if probe["installed"] else "install_pending"
    desc = description.strip() or (catalog_match["purpose"] if catalog_match else f"User-attached software adapter for '{clean_bin}'.")
    meta = {
        "binaryProbe": probe,
        "catalogInstallCommands": catalog_match["installCommands"] if catalog_match else None,
    }
    now = utc_now()
    existing = conn.execute("SELECT id FROM attached_tools WHERE LOWER(name) = LOWER(?)", (clean_name,)).fetchone()
    if existing:
        tid = existing["id"]
        conn.execute(
            """
            UPDATE attached_tools
            SET source_type = ?, source_url = ?, binary_or_entry = ?, local_path = ?,
                category = ?, install_status = ?, default_args = ?, description = ?, metadata_json = ?
            WHERE id = ?
            """,
            (source_type, source_url.strip(), clean_bin, probe["path"] or "", category, install_status, default_args.strip(), desc, json.dumps(meta), tid),
        )
    else:
        tid = f"TOOL-{secrets.token_hex(3).upper()}"
        conn.execute(
            """
            INSERT INTO attached_tools (
                id, name, source_type, source_url, binary_or_entry, local_path,
                category, install_status, default_args, description, metadata_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (tid, clean_name, source_type, source_url.strip(), clean_bin, probe["path"] or "", category, install_status, default_args.strip(), desc, json.dumps(meta), now),
        )
    conn.commit()
    log_audit_event(
        conn,
        actor=actor,
        role=role,
        mode=mode,
        action="SOFTWARE_TOOL_ATTACHED",
        resource_type="attached_tool",
        resource_id=tid,
        outcome="success",
        details=f"Attached software '{clean_name}' -> binary '{clean_bin}' ({install_status}).",
    )
    record = next(t for t in list_attached_tools(conn) if t["id"] == tid)
    return {"tool": record, "probe": probe}


def run_attached_tool(
    conn: sqlite3.Connection,
    identifier: str,
    *,
    raw_args: str = "",
    actor: str = "root",
    role: str = "admin",
    mode: str = "hacking",
) -> Dict[str, Any]:
    tools = list_attached_tools(conn)
    ident_low = identifier.strip().lower()
    target_tool = next(
        (t for t in tools if t["id"].lower() == ident_low or t["name"].lower() == ident_low),
        None,
    )
    if not target_tool:
        raise ValueError(f"Attached tool '{identifier}' not found. Run 'bt tool attach' or 'bt github connect' first.")

    args_str = (raw_args or target_tool["defaultArgs"] or "").strip()
    if len(args_str) > 400:
        raise ValueError("Arguments exceed 400 character safety bound.")
    if any(bad in args_str for bad in (";", "&&", "||", "`", "$(", ">", "<", "|")):
        raise ValueError("Shell chaining/redirection operators are blocked for safe execution.")
    argv = shlex.split(args_str) if args_str else []

    cmd: List[str] = []
    cwd_dir: Optional[str] = None
    entry = target_tool["binaryOrEntry"]
    local_path = target_tool["localPath"]

    if local_path and os.path.isdir(local_path) and entry.endswith(".py"):
        repos_base = os.path.realpath(os.path.join(os.getcwd(), "attached_repos"))
        resolved_script = os.path.realpath(os.path.join(local_path, entry))
        if not resolved_script.startswith(repos_base + os.sep) or not os.path.isfile(resolved_script):
            raise ValueError(f"Cloned Python script '{entry}' was not found inside confined repo directory.")
        cmd = [sys.executable, resolved_script, *argv]
        cwd_dir = os.path.realpath(local_path)
    else:
        resolved_bin = shutil.which(entry)
        if not resolved_bin:
            env = detect_host_environment()
            install_hint = (
                (target_tool["metadata"].get("catalogInstallCommands") or {}).get(env["preferredInstaller"])
                or (target_tool["metadata"].get("desktopSetup") or {}).get("gitClone")
                or f"Install '{entry}' on your desktop OS PATH and retry."
            )
            return {
                "ok": False,
                "notInstalledLocally": True,
                "tool": target_tool,
                "summary": f"'{target_tool['name']}' is attached in BLACK TIGER, but binary '{entry}' is not installed on this host PATH yet.",
                "installHint": install_hint,
            }
        cmd = [resolved_bin, *argv]

    try:
        proc = subprocess.run(
            cmd,
            cwd=cwd_dir,
            capture_output=True,
            text=True,
            timeout=12,
            shell=False,
        )
        combined = redact_sensitive_text(((proc.stdout or "") + "\n" + (proc.stderr or "")).strip())
        lines = combined.splitlines()[:80]
        now = utc_now()
        conn.execute("UPDATE attached_tools SET last_run_at = ? WHERE id = ?", (now, target_tool["id"]))
        conn.commit()
        log_audit_event(
            conn,
            actor=actor,
            role=role,
            mode=mode,
            action="ATTACHED_TOOL_EXECUTED",
            resource_type="attached_tool",
            resource_id=target_tool["id"],
            outcome="success" if proc.returncode == 0 else "failed",
            details=f"Executed {target_tool['name']} ({entry}) exit={proc.returncode}.",
        )
        return {
            "ok": proc.returncode == 0,
            "exitCode": proc.returncode,
            "tool": target_tool,
            "commandExecuted": " ".join(cmd[:2]) + (" ..." if len(cmd) > 2 else ""),
            "outputLines": lines,
            "summary": f"Executed '{target_tool['name']}' (exit={proc.returncode}, {len(lines)} output line(s)).",
        }
    except subprocess.TimeoutExpired:
        return {
            "ok": False,
            "tool": target_tool,
            "summary": f"Execution of '{target_tool['name']}' timed out after 12s.",
            "outputLines": [],
        }


def detach_attached_tool(
    conn: sqlite3.Connection,
    identifier: str,
    *,
    actor: str = "root",
    role: str = "admin",
    mode: str = "hacking",
) -> bool:
    tools = list_attached_tools(conn)
    ident_low = identifier.strip().lower()
    target_tool = next(
        (t for t in tools if t["id"].lower() == ident_low or t["name"].lower() == ident_low),
        None,
    )
    if not target_tool:
        return False
    conn.execute("DELETE FROM attached_tools WHERE id = ?", (target_tool["id"],))
    conn.commit()
    log_audit_event(
        conn,
        actor=actor,
        role=role,
        mode=mode,
        action="ATTACHED_TOOL_DETACHED",
        resource_type="attached_tool",
        resource_id=target_tool["id"],
        outcome="success",
        details=f"Detached tool '{target_tool['name']}'.",
    )
    return True

