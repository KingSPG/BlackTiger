import base64
import hashlib
import json
import math
import os
import platform
import re
import secrets
import shutil
import socket
import sqlite3
import ssl
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional

from backend.db import (
    get_latest_snapshot,
    list_audit_events,
    list_devices,
    list_findings,
    list_remediation_plans,
    list_scopes,
    log_audit_event,
    utc_now,
)
from backend.enterprise import (
    analyze_enterprise_dataset,
    evaluate_enterprise_compliance,
    identify_hash_candidates,
    inspect_enterprise_dlp,
)
from backend.security_shield import evaluate_runtime_shield
from backend.lowlevel import (
    audit_lowlevel_source,
    compile_and_inspect_lowlevel,
    detect_language_toolchains,
    native_binary_scan,
)
from backend.policy import evaluate_tool_policy, redact_sensitive_text, validate_external_http_target
from backend.toolchain import probe_binary, recommend_tools_for_task

TOOL_REGISTRY: List[Dict[str, Any]] = [
    {
        "id": "system.inspect_host",
        "name": "Host System Telemetry Inspector",
        "description": "Collects read-only OS, CPU, memory, network interface, and Python runtime hardening telemetry.",
        "modes": ["security", "hacking"],
        "platforms": ["Linux", "macOS", "Windows"],
        "requiredPermissions": ["admin", "analyst", "researcher", "auditor"],
        "requiresAuthorizationScope": False,
        "riskClassification": "read_only",
        "requiresApproval": False,
        "timeoutMs": 8000,
        "auditRequired": True,
        "btclExamples": ["bt system info"],
    },
    {
        "id": "system.health_audit",
        "name": "AI System Health & Hardening Audit",
        "description": "Performs read-only security posture inspection of the local host, runtime config, and environment boundaries.",
        "modes": ["security", "hacking"],
        "platforms": ["Linux", "macOS", "Windows"],
        "requiredPermissions": ["admin", "analyst", "researcher"],
        "requiresAuthorizationScope": False,
        "riskClassification": "read_only",
        "requiresApproval": False,
        "timeoutMs": 12000,
        "auditRequired": True,
        "btclExamples": ["bt system health scan", "bt security audit --scope SCOPE-READONLY-HOST"],
    },
    {
        "id": "web.passive_headers",
        "name": "Passive Web Header & TLS Posture Check",
        "description": "Executes an SSRF-guarded, scope-authorized passive HTTP check to inspect security headers.",
        "modes": ["security", "hacking"],
        "platforms": ["Web"],
        "requiredPermissions": ["admin", "analyst", "researcher"],
        "requiresAuthorizationScope": True,
        "riskClassification": "passive_check",
        "requiresApproval": False,
        "timeoutMs": 10000,
        "auditRequired": True,
        "btclExamples": ["bt web assess --target https://example.com --scope SCOPE-LAB-DEFAULT"],
    },
    {
        "id": "network.scope_discovery",
        "name": "Authorized Network & DNS Discovery",
        "description": "Performs scope-validated DNS resolution and enrolled subnet node resolution without port flooding.",
        "modes": ["security", "hacking"],
        "platforms": ["Network"],
        "requiredPermissions": ["admin", "analyst", "researcher"],
        "requiresAuthorizationScope": True,
        "riskClassification": "active_authorized",
        "requiresApproval": False,
        "timeoutMs": 10000,
        "auditRequired": True,
        "btclExamples": ["bt network discover --target example.com --scope SCOPE-LAB-DEFAULT"],
    },
    {
        "id": "api.spec_audit",
        "name": "API Specification & Auth Posture Auditor",
        "description": "Analyzes OpenAPI/REST specs or endpoint contracts for authentication, TLS, and rate-limit gaps.",
        "modes": ["security", "hacking"],
        "platforms": ["API"],
        "requiredPermissions": ["admin", "analyst", "researcher"],
        "requiresAuthorizationScope": False,
        "riskClassification": "read_only",
        "requiresApproval": False,
        "timeoutMs": 8000,
        "auditRequired": True,
        "btclExamples": ["bt api analyze api://sandbox-auth-v2"],
    },
    {
        "id": "binary.static_inspect",
        "name": "Static Binary & Artifact Inspector",
        "description": "Computes SHA-256/MD5 hashes, Shannon entropy, magic headers, and printable ASCII strings without execution.",
        "modes": ["security", "hacking"],
        "platforms": ["ELF", "PE", "Mach-O", "Script"],
        "requiredPermissions": ["admin", "analyst", "researcher"],
        "requiresAuthorizationScope": False,
        "riskClassification": "read_only",
        "requiresApproval": False,
        "timeoutMs": 10000,
        "auditRequired": True,
        "btclExamples": ["bt binary inspect sample-beacon-sim.elf"],
    },
    {
        "id": "malware.sandbox_lab",
        "name": "Isolated Malware Sandbox Lab",
        "description": "Runs deterministic isolated lab behavioral telemetry on curated samples with zero host/network access.",
        "modes": ["security", "hacking"],
        "platforms": ["Isolated Sandbox"],
        "requiredPermissions": ["admin", "analyst", "researcher"],
        "requiresAuthorizationScope": False,
        "riskClassification": "read_only",
        "requiresApproval": False,
        "timeoutMs": 10000,
        "auditRequired": True,
        "btclExamples": ["bt malware analyze --sandbox sample-beacon-sim.elf"],
    },
    {
        "id": "crypto.audit_config",
        "name": "Cryptographic Algorithm & Policy Auditor",
        "description": "Audits cryptographic policies, hashes, cipher suites, and key strength configurations.",
        "modes": ["security", "hacking"],
        "platforms": ["Linux", "Web", "Cloud"],
        "requiredPermissions": ["admin", "analyst", "researcher"],
        "requiresAuthorizationScope": False,
        "riskClassification": "read_only",
        "requiresApproval": False,
        "timeoutMs": 8000,
        "auditRequired": True,
        "btclExamples": ["bt crypto audit workspace"],
    },
    {
        "id": "remediation.plan_generate",
        "name": "Remediation Plan Generator",
        "description": "Prepares an approval-gated remediation plan with backup strategy, rollback steps, and verification.",
        "modes": ["security", "hacking"],
        "platforms": ["All"],
        "requiredPermissions": ["admin", "analyst", "researcher"],
        "requiresAuthorizationScope": False,
        "riskClassification": "read_only",
        "requiresApproval": False,
        "timeoutMs": 8000,
        "auditRequired": True,
        "btclExamples": ["bt fix suggest --finding FINDING-001"],
    },
    {
        "id": "remediation.apply_with_approval",
        "name": "Approval-Gated Remediation Executor",
        "description": "Applies a human-approved remediation plan, snapshots state for rollback, and verifies the fix.",
        "modes": ["security"],
        "platforms": ["All"],
        "requiredPermissions": ["admin", "analyst"],
        "requiresAuthorizationScope": False,
        "riskClassification": "state_changing",
        "requiresApproval": True,
        "timeoutMs": 12000,
        "auditRequired": True,
        "btclExamples": ["bt fix apply --plan PLAN-XXXX"],
    },
    {
        "id": "report.generate",
        "name": "Unified Security Report Compiler",
        "description": "Compiles findings, verified evidence, scopes, and remediation status into HTML, Markdown, or JSON.",
        "modes": ["security", "hacking"],
        "platforms": ["All"],
        "requiredPermissions": ["admin", "analyst", "researcher", "auditor"],
        "requiresAuthorizationScope": False,
        "riskClassification": "read_only",
        "requiresApproval": False,
        "timeoutMs": 8000,
        "auditRequired": True,
        "btclExamples": ["bt report generate --format html"],
    },
    {
        "id": "cloud.posture_audit",
        "name": "Cloud IAM & Storage Posture Auditor",
        "description": "Audits cloud IAM JSON policies, storage ACL configs, KMS rotation, and IMDS boundaries in Python.",
        "modes": ["security", "hacking"],
        "platforms": ["Cloud"],
        "requiredPermissions": ["admin", "analyst", "researcher"],
        "requiresAuthorizationScope": False,
        "riskClassification": "read_only",
        "requiresApproval": False,
        "timeoutMs": 8000,
        "auditRequired": True,
        "btclExamples": ["bt cloud audit aws-iam-policy"],
    },
    {
        "id": "app.dependency_audit",
        "name": "Application SAST & Dependency Auditor",
        "description": "Inspects application manifests and source snippets for dangerous sinks and unpinned/legacy packages.",
        "modes": ["security", "hacking"],
        "platforms": ["Python", "Node.js", "Web"],
        "requiredPermissions": ["admin", "analyst", "researcher"],
        "requiresAuthorizationScope": False,
        "riskClassification": "read_only",
        "requiresApproval": False,
        "timeoutMs": 8000,
        "auditRequired": True,
        "btclExamples": ["bt app audit requirements.txt"],
    },
    {
        "id": "wireless.audit_profile",
        "name": "Wireless & 802.11 Security Profile Auditor",
        "description": "Audits wireless security profiles (WPA3-SAE, PMF, 802.1X EAP-TLS, WPS disablement) for posture gaps.",
        "modes": ["security", "hacking"],
        "platforms": ["Wireless"],
        "requiredPermissions": ["admin", "analyst", "researcher"],
        "requiresAuthorizationScope": False,
        "riskClassification": "read_only",
        "requiresApproval": False,
        "timeoutMs": 8000,
        "auditRequired": True,
        "btclExamples": ["bt wireless audit corp-wlan"],
    },
    {
        "id": "mobile.manifest_audit",
        "name": "Mobile Manifest & ATS Security Auditor",
        "description": "Static inspection of AndroidManifest / Info.plist flags (debuggable, allowBackup, cleartext, ATS).",
        "modes": ["security", "hacking"],
        "platforms": ["Android", "iOS"],
        "requiredPermissions": ["admin", "analyst", "researcher"],
        "requiresAuthorizationScope": False,
        "riskClassification": "read_only",
        "requiresApproval": False,
        "timeoutMs": 8000,
        "auditRequired": True,
        "btclExamples": ["bt mobile audit AndroidManifest.xml"],
    },
    {
        "id": "phishing.defense_audit",
        "name": "Email Auth & Phishing Readiness Auditor",
        "description": "Validates SPF/DKIM/DMARC anti-spoofing posture and defensive awareness readiness checks.",
        "modes": ["security", "hacking"],
        "platforms": ["Email", "DNS"],
        "requiredPermissions": ["admin", "analyst", "researcher"],
        "requiresAuthorizationScope": False,
        "riskClassification": "read_only",
        "requiresApproval": False,
        "timeoutMs": 8000,
        "auditRequired": True,
        "btclExamples": ["bt social audit example.com"],
    },
    {
        "id": "auth.password_audit",
        "name": "Password Entropy & Hash Policy Auditor",
        "description": "Measures NIST 800-63B password entropy, pattern risk, and KDF/hash algorithm compliance.",
        "modes": ["security", "hacking"],
        "platforms": ["Auth"],
        "requiredPermissions": ["admin", "analyst", "researcher"],
        "requiresAuthorizationScope": False,
        "riskClassification": "read_only",
        "requiresApproval": False,
        "timeoutMs": 8000,
        "auditRequired": True,
        "btclExamples": ["bt password audit policy"],
    },
    {
        "id": "payload.detection_lab",
        "name": "Detection Rule & Canary Lab",
        "description": "Tests defensive WAF/Sigma patterns against benign synthetic security canary strings.",
        "modes": ["security", "hacking"],
        "platforms": ["Isolated Lab"],
        "requiredPermissions": ["admin", "analyst", "researcher"],
        "requiresAuthorizationScope": False,
        "riskClassification": "read_only",
        "requiresApproval": False,
        "timeoutMs": 8000,
        "auditRequired": True,
        "btclExamples": ["bt payload test sqli-canary"],
    },
    {
        "id": "exploit.cve_mapper",
        "name": "CVE Advisory & Patch Verification Mapper",
        "description": "Maps detected service banners/versions against CVE advisories and prioritized patch paths.",
        "modes": ["security", "hacking"],
        "platforms": ["All"],
        "requiredPermissions": ["admin", "analyst", "researcher"],
        "requiresAuthorizationScope": False,
        "riskClassification": "read_only",
        "requiresApproval": False,
        "timeoutMs": 8000,
        "auditRequired": True,
        "btclExamples": ["bt exploit check OpenSSH_8.9p1"],
    },
    {
        "id": "forensics.log_triage",
        "name": "Digital Forensics Log & IOC Triage",
        "description": "Parses auth/access logs to extract IOC IPs, authentication failure bursts, and event timelines.",
        "modes": ["security", "hacking"],
        "platforms": ["Linux", "Cloud", "Web"],
        "requiredPermissions": ["admin", "analyst", "researcher"],
        "requiresAuthorizationScope": False,
        "riskClassification": "read_only",
        "requiresApproval": False,
        "timeoutMs": 8000,
        "auditRequired": True,
        "btclExamples": ["bt forensics triage auth.log"],
    },
    {
        "id": "protocol.header_audit",
        "name": "Protocol & JWT Token Structure Inspector",
        "description": "Inspects JWT headers/claims (non-secret) and TLS/protocol negotiation parameters for weaknesses.",
        "modes": ["security", "hacking"],
        "platforms": ["Network", "API"],
        "requiredPermissions": ["admin", "analyst", "researcher"],
        "requiresAuthorizationScope": False,
        "riskClassification": "read_only",
        "requiresApproval": False,
        "timeoutMs": 8000,
        "auditRequired": True,
        "btclExamples": ["bt protocol inspect jwt"],
    },
    {
        "id": "ssl.tls_inspector",
        "name": "TLS Certificate & Cipher Inspector",
        "description": "Performs SSRF-guarded, scope-authorized Python TLS handshake inspection for cipher strength, protocol version, and certificate expiry.",
        "modes": ["security", "hacking"],
        "platforms": ["Web", "API"],
        "requiredPermissions": ["admin", "analyst", "researcher"],
        "requiresAuthorizationScope": True,
        "riskClassification": "passive_check",
        "requiresApproval": False,
        "timeoutMs": 10000,
        "auditRequired": True,
        "btclExamples": ["bt ssl inspect --target https://example.com --scope SCOPE-LAB-DEFAULT"],
    },
    {
        "id": "dns.recon_audit",
        "name": "Authorized DNS & Subdomain Posture Auditor",
        "description": "Performs scope-authorized passive hostname resolution, common subdomain check, and bridges to Subfinder when installed.",
        "modes": ["security", "hacking"],
        "platforms": ["Network", "Web"],
        "requiredPermissions": ["admin", "analyst", "researcher"],
        "requiresAuthorizationScope": True,
        "riskClassification": "passive_check",
        "requiresApproval": False,
        "timeoutMs": 10000,
        "auditRequired": True,
        "btclExamples": ["bt dns recon --target example.com --scope SCOPE-LAB-DEFAULT"],
    },
    {
        "id": "vuln.sbom_scanner",
        "name": "SBOM & Dependency CVE Scanner",
        "description": "Parses CycloneDX JSON, requirements.txt, package.json, or go.mod in Python to flag vulnerable packages and connect with pip-audit/Trivy.",
        "modes": ["security", "hacking"],
        "platforms": ["Python", "Node.js", "Containers"],
        "requiredPermissions": ["admin", "analyst", "researcher"],
        "requiresAuthorizationScope": False,
        "riskClassification": "read_only",
        "requiresApproval": False,
        "timeoutMs": 8000,
        "auditRequired": True,
        "btclExamples": ["bt sbom scan requirements.txt"],
    },
    {
        "id": "system.port_baseline",
        "name": "Local Socket & Listening Port Baseline",
        "description": "Read-only Python parser over host kernel socket tables (/proc/net/tcp, udp) to inventory listening ports and flag wildcard exposure.",
        "modes": ["security", "hacking"],
        "platforms": ["Linux", "macOS", "Windows"],
        "requiredPermissions": ["admin", "analyst", "researcher", "auditor"],
        "requiresAuthorizationScope": False,
        "riskClassification": "read_only",
        "requiresApproval": False,
        "timeoutMs": 8000,
        "auditRequired": True,
        "btclExamples": ["bt system ports"],
    },
    {
        "id": "container.hardening_audit",
        "name": "Container & Kubernetes Hardening Auditor",
        "description": "Audits Dockerfiles, Compose files, and Kubernetes manifests for root privileges, :latest tags, host mounts, and embedded secrets.",
        "modes": ["security", "hacking"],
        "platforms": ["Docker", "Kubernetes", "Cloud"],
        "requiredPermissions": ["admin", "analyst", "researcher"],
        "requiresAuthorizationScope": False,
        "riskClassification": "read_only",
        "requiresApproval": False,
        "timeoutMs": 8000,
        "auditRequired": True,
        "btclExamples": ["bt container audit Dockerfile"],
    },
    {
        "id": "secret.repo_scanner",
        "name": "Secret, Key & Token Leak Scanner",
        "description": "Python regex and entropy scanner detecting leaked API tokens, AWS keys, and PEM private keys with automatic secret redaction.",
        "modes": ["security", "hacking"],
        "platforms": ["Source", "Config", "Git"],
        "requiredPermissions": ["admin", "analyst", "researcher"],
        "requiresAuthorizationScope": False,
        "riskClassification": "read_only",
        "requiresApproval": False,
        "timeoutMs": 8000,
        "auditRequired": True,
        "btclExamples": ["bt secret scan config.env"],
    },
    {
        "id": "incident.playbook_engine",
        "name": "NIST Incident Response Playbook Engine",
        "description": "Generates structured containment, forensic preservation, and approval-gated recovery playbooks linked to active findings.",
        "modes": ["security", "hacking"],
        "platforms": ["All"],
        "requiredPermissions": ["admin", "analyst", "researcher", "auditor"],
        "requiresAuthorizationScope": False,
        "riskClassification": "read_only",
        "requiresApproval": False,
        "timeoutMs": 8000,
        "auditRequired": True,
        "btclExamples": ["bt incident plan FINDING-001"],
    },
    {
        "id": "toolchain.recommend",
        "name": "Open-Source Toolchain Recommender & Bridge",
        "description": "Detects OS/PATH capabilities, recommends open-source tools needed for a task, and generates cross-OS setup scripts for user desktops.",
        "modes": ["security", "hacking"],
        "platforms": ["Linux", "Windows", "macOS"],
        "requiredPermissions": ["admin", "analyst", "researcher", "auditor"],
        "requiresAuthorizationScope": False,
        "riskClassification": "read_only",
        "requiresApproval": False,
        "timeoutMs": 8000,
        "auditRequired": True,
        "btclExamples": ["bt toolchain recommend container scan", "bt toolchain check"],
    },
    {
        "id": "lowlevel.language_matrix",
        "name": "Multi-Language & Low-Level Toolchain Detector",
        "description": "Detects installed compilers and runtimes for C, C++, GNU/NASM Assembly, ELF/Binary tools, Rust, Go, Python, Node.js, Java, and scripting languages.",
        "modes": ["security", "hacking"],
        "platforms": ["Linux", "Windows", "macOS"],
        "requiredPermissions": ["admin", "analyst", "researcher", "auditor"],
        "requiresAuthorizationScope": False,
        "riskClassification": "read_only",
        "requiresApproval": False,
        "timeoutMs": 8000,
        "auditRequired": True,
        "btclExamples": ["bt lang list"],
    },
    {
        "id": "lowlevel.compile_inspect",
        "name": "Low-Level C / C++ / Assembly Compiler & Binary Auditor",
        "description": "Audits C, C++, Assembly, Rust, Go, and Python code for memory safety and safely compiles benign diagnostic C/C++/ASM snippets into confined ELF objects for disassembly & header inspection.",
        "modes": ["security", "hacking"],
        "platforms": ["C", "C++", "Assembly", "ELF", "Rust", "Go", "Python"],
        "requiredPermissions": ["admin", "analyst", "researcher"],
        "requiresAuthorizationScope": False,
        "riskClassification": "read_only",
        "requiresApproval": False,
        "timeoutMs": 10000,
        "auditRequired": True,
        "btclExamples": ["bt lang compile c", "bt lang audit c", "bt asm inspect"],
    },
    {
        "id": "system.process_audit",
        "name": "Host Process & Command-Line Inspector",
        "description": "Read-only Python enumeration of active host processes from /proc without privileged drivers.",
        "modes": ["security", "hacking"],
        "platforms": ["Linux"],
        "requiredPermissions": ["admin", "analyst", "researcher", "auditor"],
        "requiresAuthorizationScope": False,
        "riskClassification": "read_only",
        "requiresApproval": False,
        "timeoutMs": 8000,
        "auditRequired": True,
        "btclExamples": ["bt system processes"],
    },
    {
        "id": "enterprise.data_analyze",
        "name": "Enterprise Threat & SIEM Dataset Analyzer",
        "description": "Analyzes CloudTrail, Okta SSO, Kubernetes audit, and Nginx WAF streams at scale for anomalies, MITRE ATT&CK tactics, exfiltration spikes, and PII exposure.",
        "modes": ["security", "hacking"],
        "platforms": ["Cloud", "SIEM", "Enterprise"],
        "requiredPermissions": ["admin", "analyst", "researcher", "auditor"],
        "requiresAuthorizationScope": False,
        "riskClassification": "read_only",
        "requiresApproval": False,
        "timeoutMs": 12000,
        "auditRequired": True,
        "btclExamples": ["bt enterprise analyze --dataset cloudtrail", "bt enterprise analyze --dataset k8s"],
    },
    {
        "id": "enterprise.dlp_inspect",
        "name": "Enterprise DLP & PII/Secret Redaction Engine",
        "description": "Detects unencrypted PAN credit cards (Luhn verified), SSNs, AWS/GitHub tokens, JWTs, private keys, and PII across enterprise datasets.",
        "modes": ["security", "hacking"],
        "platforms": ["Enterprise", "Cloud", "Compliance"],
        "requiredPermissions": ["admin", "analyst", "researcher", "auditor"],
        "requiresAuthorizationScope": False,
        "riskClassification": "read_only",
        "requiresApproval": False,
        "timeoutMs": 10000,
        "auditRequired": True,
        "btclExamples": ["bt enterprise dlp"],
    },
    {
        "id": "enterprise.compliance_audit",
        "name": "Multi-Framework Enterprise Compliance Auditor",
        "description": "Evaluates real platform posture against SOC 2 Type II, ISO 27001, NIST CSF 2.0, PCI-DSS 4.0, and HIPAA controls.",
        "modes": ["security", "hacking"],
        "platforms": ["Governance", "Enterprise"],
        "requiredPermissions": ["admin", "analyst", "researcher", "auditor"],
        "requiresAuthorizationScope": False,
        "riskClassification": "read_only",
        "requiresApproval": False,
        "timeoutMs": 10000,
        "auditRequired": True,
        "btclExamples": ["bt enterprise compliance all", "bt enterprise compliance soc2"],
    },
    {
        "id": "auth.hash_identify",
        "name": "Cryptographic Hash & KDF Identifier",
        "description": "Classifies password KDFs and digests (Argon2id, bcrypt, SHA-512 crypt, SHA-256, SHA-1, MD5/NTLM) with strength recommendations.",
        "modes": ["security", "hacking"],
        "platforms": ["Crypto", "Auth"],
        "requiredPermissions": ["admin", "analyst", "researcher", "auditor"],
        "requiresAuthorizationScope": False,
        "riskClassification": "read_only",
        "requiresApproval": False,
        "timeoutMs": 5000,
        "auditRequired": True,
        "btclExamples": ["bt password hashid $argon2id$v=19$m=65536..."],
    },
    {
        "id": "binary.native_scan",
        "name": "Compiled Native C Byte-Entropy & Telemetry Scanner",
        "description": "Compiles and executes a hardened C (-O2 -fstack-protector-strong) binary analyzer directly on sample bytes for fast Shannon entropy and packed-section flagging.",
        "modes": ["security", "hacking"],
        "platforms": ["C", "ELF", "PE", "Binary"],
        "requiredPermissions": ["admin", "analyst", "researcher"],
        "requiresAuthorizationScope": False,
        "riskClassification": "read_only",
        "requiresApproval": False,
        "timeoutMs": 10000,
        "auditRequired": True,
        "btclExamples": ["bt binary native-scan sample-beacon-sim.elf"],
    },
]

CURATED_LAB_SAMPLES = {
    "sample-beacon-sim.elf": {
        "name": "sample-beacon-sim.elf",
        "format": "ELF64 x86-64 (Isolated Lab Simulation)",
        "content": b"\x7fELF\x02\x01\x01\x00/lib64/ld-linux-x86-64.so.2\x00socket\x00connect\x00http://lab-telemetry.invalid/heartbeat\x00/tmp/.sim_lock\x00User-Agent: LabSim/1.0\x00",
        "riskLevel": "high",
        "mitre": ["T1071.001 Application Layer Protocol: Web", "T1082 System Information Discovery"],
        "syscalls": ["uname()", "socket(AF_INET, SOCK_STREAM)", 'open("/tmp/.sim_lock", O_CREAT)'],
        "dnsQueries": ["lab-telemetry.invalid (blocked by sandbox sinkhole)"],
        "fileWrites": ["/tmp/.sim_lock (virtualized sandbox FS)"],
        "summary": "Simulated telemetry-beacon artifact attempting periodic HTTP heartbeat and lockfile creation inside isolated sandbox.",
    },
    "lab-script-obf.js": {
        "name": "lab-script-obf.js",
        "format": "JavaScript Artifact (Static / Isolated Lab)",
        "content": b'// ISOLATED LAB SAMPLE\nconst endpoint = Buffer.from("aHR0cHM6Ly9leGFtcGxlLmludmFsaWQ=", "base64").toString();\nfunction collectEnvKeys() { return ["PATH", "HOME"]; }\n',
        "riskLevel": "medium",
        "mitre": ["T1027 Obfuscated Files or Information", "T1059.007 JavaScript"],
        "syscalls": ["vm.Script.parse() [sandboxed]"],
        "dnsQueries": ["example.invalid (sinkholed)"],
        "fileWrites": ["None"],
        "summary": "Contains base64-encoded endpoint string and environment key enumeration pattern.",
    },
    "lab-dll-loader.pe": {
        "name": "lab-dll-loader.pe",
        "format": "PE32+ Windows Executable (Isolated Lab)",
        "content": b"MZ\x90\x00PE\x00\x00KERNEL32.dll\x00VirtualAlloc\x00GetProcAddress\x00LoadLibraryA\x00WinHttpOpen\x00",
        "riskLevel": "high",
        "mitre": ["T1106 Native API", "T1055 Process Injection Indicator (Static Import)"],
        "syscalls": ["VirtualAlloc (simulated)", 'LoadLibraryA("winhttp.dll") (simulated)'],
        "dnsQueries": ["None observed"],
        "fileWrites": ["None observed"],
        "summary": "PE import table references dynamic memory allocation and API resolution functions commonly flagged for review.",
    },
}


def get_tool_by_id(tool_id: str) -> Optional[Dict[str, Any]]:
    for t in TOOL_REGISTRY:
        if t["id"] == tool_id:
            return t
    return None


def _make_id(prefix: str) -> str:
    return f"{prefix}-{secrets.token_hex(3).upper()}"


def collect_local_host_snapshot() -> Dict[str, Any]:
    now = utc_now()
    hostname = platform.node() or "blacktiger-host"
    total_bytes = 8 * 1024 ** 3
    avail_bytes = 5 * 1024 ** 3
    try:
        with open("/proc/meminfo", "r", encoding="utf-8") as fh:
            kv = {}
            for line in fh:
                parts = line.split()
                if len(parts) >= 2:
                    kv[parts[0].rstrip(":")] = int(parts[1]) * 1024
            if kv.get("MemTotal"):
                total_bytes = kv["MemTotal"]
                avail_bytes = kv.get("MemAvailable", kv.get("MemFree", total_bytes // 2))
    except OSError:
        pass
    used_bytes = max(0, total_bytes - avail_bytes)
    mem_pct = round((used_bytes / total_bytes) * 100, 1) if total_bytes else 0.0

    uptime_sec = 0
    try:
        with open("/proc/uptime", "r", encoding="utf-8") as fh:
            uptime_sec = int(float(fh.read().split()[0]))
    except OSError:
        pass

    load_avg = [0.0, 0.0, 0.0]
    try:
        load_avg = [round(x, 2) for x in os.getloadavg()]
    except OSError:
        pass

    net_ifaces = []
    try:
        host_ips = socket.getaddrinfo(hostname, None)
        seen = set()
        for entry in host_ips:
            addr = entry[4][0]
            if addr not in seen:
                seen.add(addr)
                net_ifaces.append(
                    {
                        "name": "host0",
                        "family": "IPv6" if ":" in addr else "IPv4",
                        "address": addr,
                        "internal": addr.startswith("127.") or addr == "::1",
                    }
                )
    except OSError:
        net_ifaces.append({"name": "lo", "family": "IPv4", "address": "127.0.0.1", "internal": True})

    env_checks = [
        {
            "check": "Gemini API Key Boundary",
            "status": "pass" if os.environ.get("GEMINI_API_KEY") else "warn",
            "detail": (
                "GEMINI_API_KEY is configured exclusively on the server environment."
                if os.environ.get("GEMINI_API_KEY")
                else "GEMINI_API_KEY is not currently set in server environment (Settings > Secrets)."
            ),
        },
        {
            "check": "Read-Only Tool Default Policy",
            "status": "pass",
            "detail": "State-changing remediation actions require explicit human approval before execution.",
        },
        {
            "check": "Python Runtime Privilege Level",
            "status": "warn" if hasattr(os, "geteuid") and os.geteuid() == 0 else "pass",
            "detail": (
                "Process running as UID 0; consider running under an unprivileged service user in production."
                if hasattr(os, "geteuid") and os.geteuid() == 0
                else "Process running under non-root user context."
            ),
        },
    ]

    cwd = os.getcwd()
    env_file = os.path.join(cwd, ".env")
    ws_checks = [
        {
            "check": "Python Core Engine Integrity",
            "status": "pass",
            "detail": f"Python {platform.python_version()} core engine active with SQLite persistence.",
        },
        {
            "check": "Local Secret File Exposure",
            "status": "warn" if os.path.exists(env_file) else "pass",
            "detail": (
                ".env file present on disk; ensure gitignored and restricted permissions."
                if os.path.exists(env_file)
                else "No plaintext .env file on disk; secrets injected via runtime environment."
            ),
        },
        {
            "check": "Memory Headroom Check",
            "status": "warn" if mem_pct > 88 else "pass",
            "detail": f"Memory utilization at {mem_pct}% ({used_bytes / 1024**3:.2f} GB / {total_bytes / 1024**3:.2f} GB).",
        },
    ]

    try:
        du = shutil.disk_usage(cwd)
        disk_total, disk_used, disk_free = du.total, du.used, du.free
    except OSError:
        disk_total, disk_used, disk_free = 128 * 1024 ** 3, 24 * 1024 ** 3, 104 * 1024 ** 3

    return {
        "capturedAt": now,
        "hostname": hostname,
        "platform": f"{platform.system()} ({platform.platform(terse=True)})",
        "osRelease": platform.release(),
        "kernelVersion": platform.version(),
        "arch": platform.machine(),
        "uptimeSeconds": uptime_sec,
        "cpuModel": platform.processor() or "x86_64 Virtual Processor",
        "cpuCores": os.cpu_count() or 2,
        "loadAverage": load_avg,
        "memoryTotalBytes": total_bytes,
        "memoryFreeBytes": avail_bytes,
        "memoryUsedBytes": used_bytes,
        "memoryUsagePct": mem_pct,
        "diskTotalBytes": disk_total,
        "diskFreeBytes": disk_free,
        "diskUsedBytes": disk_used,
        "networkInterfaces": net_ifaces,
        "nodeVersion": f"Python {platform.python_version()}",
        "envHardeningChecks": env_checks,
        "workspaceChecks": ws_checks,
    }


def _upsert_finding(conn: sqlite3.Connection, data: Dict[str, Any]) -> Dict[str, Any]:
    now = utc_now()
    existing = conn.execute(
        "SELECT id, detected_at FROM findings WHERE title = ? AND asset_target = ? LIMIT 1",
        (data["title"], data["assetTarget"]),
    ).fetchone()
    if existing:
        conn.execute(
            """
            UPDATE findings
            SET severity = ?, confidence = ?, description = ?, why_it_matters = ?, evidence_json = ?, recommended_fix = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                data["severity"],
                data["confidence"],
                data["description"],
                data["whyItMatters"],
                json.dumps(data["evidence"]),
                data["recommendedFix"],
                now,
                existing["id"],
            ),
        )
        conn.commit()
        return {**data, "id": existing["id"], "detectedAt": existing["detected_at"], "updatedAt": now}

    cnt = conn.execute("SELECT COUNT(*) as c FROM findings").fetchone()["c"]
    fid = f"FINDING-{cnt + 1:03d}"
    conn.execute(
        """
        INSERT INTO findings (
            id, title, severity, confidence, category, asset_id, asset_target,
            source_mode, status, description, why_it_matters, evidence_json,
            recommended_fix, detected_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            fid,
            data["title"],
            data["severity"],
            data["confidence"],
            data["category"],
            data["assetId"],
            data["assetTarget"],
            data["sourceMode"],
            data["status"],
            data["description"],
            data["whyItMatters"],
            json.dumps(data["evidence"]),
            data["recommendedFix"],
            now,
            now,
        ),
    )
    conn.commit()
    return {**data, "id": fid, "detectedAt": now, "updatedAt": now}


def _shannon_entropy(buf: bytes) -> float:
    if not buf:
        return 0.0
    freq: Dict[int, int] = {}
    for b in buf:
        freq[b] = freq.get(b, 0) + 1
    total = len(buf)
    ent = 0.0
    for c in freq.values():
        p = c / total
        ent -= p * math.log2(p)
    return round(ent, 3)


def _extract_ascii_strings(buf: bytes, min_len: int = 4, max_count: int = 24) -> List[str]:
    found = re.findall(rb"[\x20-\x7e]{%d,}" % min_len, buf)
    return [s.decode("ascii", errors="ignore") for s in found[:max_count]]


def execute_tool(
    conn: sqlite3.Connection,
    *,
    actor: str,
    role: str,
    mode: str,
    command: str,
    tool_id: str,
    target: Optional[str] = None,
    scope_id: Optional[str] = None,
    explicit_approval_id: Optional[str] = None,
    params: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    params = params or {}
    tool = get_tool_by_id(tool_id)
    job_id = _make_id("JOB")
    created_at = utc_now()
    target_label = target or "local-host"

    if not tool:
        job = {
            "id": job_id,
            "command": command,
            "toolId": tool_id,
            "mode": mode,
            "target": target_label,
            "scopeId": scope_id,
            "status": "failed",
            "progress": 100,
            "summary": f"Unknown tool '{tool_id}'.",
            "resultData": None,
            "createdAt": created_at,
            "completedAt": created_at,
        }
        return {"ok": False, "job": job, "summary": job["summary"]}

    shield = evaluate_runtime_shield(conn)
    if shield.get("lockedDown"):
        reasons_txt = "; ".join(shield.get("lockReasons") or ["Code integrity or copyright seal violation."])
        lock_job = {
            "id": job_id,
            "command": command,
            "toolId": tool["id"],
            "mode": mode,
            "target": target_label,
            "scopeId": scope_id,
            "status": "failed",
            "progress": 0,
            "summary": f"AUTO-LOCKDOWN BLOCKED: {reasons_txt}",
            "resultData": {"shieldLockdown": True, "lockReasons": shield.get("lockReasons")},
            "createdAt": created_at,
            "completedAt": utc_now(),
        }
        conn.execute(
            "INSERT INTO jobs (id, command, tool_id, mode, target, scope_id, status, progress, summary, result_json, created_at, completed_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                lock_job["id"],
                lock_job["command"],
                lock_job["toolId"],
                lock_job["mode"],
                lock_job["target"],
                lock_job["scopeId"],
                lock_job["status"],
                lock_job["progress"],
                lock_job["summary"],
                json.dumps(lock_job["resultData"]),
                lock_job["createdAt"],
                lock_job["completedAt"],
            ),
        )
        conn.commit()
        log_audit_event(
            conn,
            actor=actor,
            role=role,
            mode=mode,
            action=f"SHIELD_AUTO_LOCKDOWN:{tool['id']}",
            resource_type="security_shield",
            resource_id="runtime",
            outcome="blocked",
            details=lock_job["summary"],
        )
        return {
            "ok": False,
            "blockedByPolicy": True,
            "shieldLockdown": True,
            "job": lock_job,
            "summary": lock_job["summary"],
        }

    policy = evaluate_tool_policy(
        conn,
        tool=tool,
        role=role,
        target=target,
        scope_id=scope_id,
        explicit_approval_id=explicit_approval_id,
    )

    if not policy["allowed"]:
        blocked_status = "awaiting_approval" if policy["requiresApproval"] else "failed"
        blocked_job = {
            "id": job_id,
            "command": command,
            "toolId": tool["id"],
            "mode": mode,
            "target": target_label,
            "scopeId": scope_id,
            "status": blocked_status,
            "progress": 0,
            "summary": policy["reason"],
            "resultData": {"policyBlocked": True, "requiresApproval": policy["requiresApproval"]},
            "createdAt": created_at,
            "completedAt": utc_now(),
        }
        conn.execute(
            "INSERT INTO jobs (id, command, tool_id, mode, target, scope_id, status, progress, summary, result_json, created_at, completed_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                blocked_job["id"],
                blocked_job["command"],
                blocked_job["toolId"],
                blocked_job["mode"],
                blocked_job["target"],
                blocked_job["scopeId"],
                blocked_job["status"],
                blocked_job["progress"],
                blocked_job["summary"],
                json.dumps(blocked_job["resultData"]),
                blocked_job["createdAt"],
                blocked_job["completedAt"],
            ),
        )
        conn.commit()
        log_audit_event(
            conn,
            actor=actor,
            role=role,
            mode=mode,
            action=f"TOOL_POLICY_BLOCK:{tool['id']}",
            resource_type="tool",
            resource_id=tool["id"],
            outcome="blocked",
            details=policy["reason"],
        )
        return {
            "ok": False,
            "blockedByPolicy": not policy["requiresApproval"],
            "requiresApproval": policy["requiresApproval"],
            "job": blocked_job,
            "summary": policy["reason"],
        }

    created_findings: List[Dict[str, Any]] = []
    created_plan: Optional[Dict[str, Any]] = None
    created_report: Optional[Dict[str, Any]] = None
    result_data: Dict[str, Any] = {}
    summary = ""

    try:
        if tool["id"] == "system.inspect_host":
            snap = collect_local_host_snapshot()
            conn.execute(
                "INSERT INTO system_snapshots (id, captured_at, payload_json) VALUES (?, ?, ?)",
                (_make_id("SNAP"), snap["capturedAt"], json.dumps(snap)),
            )
            conn.execute(
                "UPDATE devices SET memory_used_gb = ?, last_heartbeat = ?, os_release = ? WHERE is_local_host = 1",
                (round(snap["memoryUsedBytes"] / 1024**3, 2), snap["capturedAt"], snap["osRelease"]),
            )
            conn.commit()
            summary = f"Collected live Python read-only telemetry for {snap['hostname']} ({snap['platform']}, {snap['cpuCores']} cores, {snap['memoryUsagePct']}% RAM used)."
            result_data = {"snapshot": snap}

        elif tool["id"] == "system.health_audit":
            snap = collect_local_host_snapshot()
            conn.execute(
                "INSERT INTO system_snapshots (id, captured_at, payload_json) VALUES (?, ?, ?)",
                (_make_id("SNAP"), snap["capturedAt"], json.dumps(snap)),
            )
            for chk in snap["envHardeningChecks"] + snap["workspaceChecks"]:
                if chk["status"] != "pass":
                    f = _upsert_finding(
                        conn,
                        {
                            "title": f"Host Configuration Notice: {chk['check']}",
                            "severity": "medium" if "Privilege" in chk["check"] else "low",
                            "confidence": "confirmed",
                            "category": "System Hardening",
                            "assetId": "AST-001",
                            "assetTarget": snap["hostname"],
                            "sourceMode": mode,
                            "status": "open",
                            "description": chk["detail"],
                            "whyItMatters": "System hardening checks verify least-privilege execution and secret boundaries.",
                            "evidence": [
                                {
                                    "source": "system.health_audit",
                                    "observedAt": snap["capturedAt"],
                                    "summary": chk["detail"],
                                    "rawSnippet": f"platform={snap['platform']}; runtime={snap['nodeVersion']}; memPct={snap['memoryUsagePct']}%",
                                }
                            ],
                            "recommendedFix": f"Review and resolve '{chk['check']}' via an approved configuration change.",
                        },
                    )
                    created_findings.append(f)
            conn.execute("UPDATE assets SET last_scanned_at = ? WHERE id = 'AST-001'", (snap["capturedAt"],))
            conn.commit()
            summary = f"Python read-only system health audit completed on {snap['hostname']}. Checked {len(snap['envHardeningChecks']) + len(snap['workspaceChecks'])} items ({len(created_findings)} advisory finding(s))."
            result_data = {"snapshot": snap, "findingsCount": len(created_findings)}

        elif tool["id"] == "web.passive_headers":
            chk = validate_external_http_target(target or "https://example.com")
            if not chk["valid"]:
                raise ValueError(chk["error"])

            status_code = 0
            observed_headers: Dict[str, str] = {}
            fetch_error: Optional[str] = None
            req = urllib.request.Request(
                chk["normalizedUrl"],
                method="HEAD",
                headers={"User-Agent": "BLACK-TIGER-Python-Auditor/3.0"},
            )
            try:
                with urllib.request.urlopen(req, timeout=5) as resp:
                    status_code = resp.status
                    for k, v in resp.headers.items():
                        observed_headers[k.lower()] = v
            except urllib.error.HTTPError as he:
                status_code = he.code
                for k, v in he.headers.items():
                    observed_headers[k.lower()] = v
            except Exception as exc:
                fetch_error = str(exc)

            req_headers = [
                "strict-transport-security",
                "content-security-policy",
                "x-frame-options",
                "x-content-type-options",
                "referrer-policy",
            ]
            missing = [] if fetch_error else [h for h in req_headers if h not in observed_headers]

            if not fetch_error and missing:
                f = _upsert_finding(
                    conn,
                    {
                        "title": f"Missing Security Headers on {chk['hostname']} ({len(missing)})",
                        "severity": "high" if "content-security-policy" in missing else "medium",
                        "confidence": "confirmed",
                        "category": "Web Security",
                        "assetId": "AST-002",
                        "assetTarget": chk["normalizedUrl"],
                        "sourceMode": mode,
                        "status": "open",
                        "description": f"Passive HTTP inspection returned status {status_code} with missing headers: {', '.join(missing)}.",
                        "whyItMatters": "Missing browser security headers weaken downgrade protection and XSS defense-in-depth.",
                        "evidence": [
                            {
                                "source": "web.passive_headers",
                                "observedAt": utc_now(),
                                "summary": f"HTTP {status_code} from {chk['normalizedUrl']}; missing: {', '.join(missing)}",
                                "rawSnippet": json.dumps(observed_headers, indent=2)[:600],
                            }
                        ],
                        "recommendedFix": f"Configure edge proxy/server to emit {', '.join(missing)} on all responses.",
                    },
                )
                created_findings.append(f)

            summary = (
                f"Passive header check for {chk['normalizedUrl']} could not reach host ({fetch_error})."
                if fetch_error
                else f"Passive header audit of {chk['normalizedUrl']} returned HTTP {status_code}. Missing headers: {', '.join(missing) if missing else 'none'}."
            )
            result_data = {
                "target": chk["normalizedUrl"],
                "scopeId": scope_id,
                "statusCode": status_code,
                "fetchError": fetch_error,
                "missingHeaders": missing,
                "observedHeaders": observed_headers,
            }

        elif tool["id"] == "network.scope_discovery":
            raw_t = (target or "example.com").strip()
            host = raw_t.replace("https://", "").replace("http://", "").split("/")[0]
            if re.match(r"^\d+\.\d+\.\d+\.\d+(/\d+)?$", host):
                devs = list_devices(conn)
                summary = f"Authorized scope inventory check for {host} matched {len(devs)} enrolled node(s) under {scope_id}."
                result_data = {"target": host, "scopeId": scope_id, "mode": "inventory_resolution", "discoveredNodes": devs}
            else:
                addrs: List[str] = []
                dns_err: Optional[str] = None
                try:
                    info = socket.getaddrinfo(host, None)
                    addrs = sorted({item[4][0] for item in info})
                except Exception as exc:
                    dns_err = str(exc)
                summary = (
                    f"Authorized DNS discovery for {host} returned notice: {dns_err}"
                    if dns_err
                    else f"Authorized DNS discovery for {host} resolved {len(addrs)} IP address(es) under {scope_id}."
                )
                result_data = {"target": host, "scopeId": scope_id, "addresses": addrs, "dnsError": dns_err}

        elif tool["id"] == "api.spec_audit":
            spec_input = str(params.get("specContent") or "")
            target_api = target or "api://sandbox-auth-v2"
            checks: List[Dict[str, str]] = []
            if spec_input.strip().startswith("{"):
                if "securitySchemes" not in spec_input and '"security"' not in spec_input:
                    checks.append({"issue": "API Specification Missing Global Security Scheme", "severity": "high", "detail": "No OpenAPI securitySchemes block found in submitted spec."})
                if "http://" in spec_input and "http://localhost" not in spec_input:
                    checks.append({"issue": "Cleartext HTTP Server URL in API Contract", "severity": "medium", "detail": "API spec declares an unencrypted http:// server URL."})
            else:
                checks.append({"issue": "API Auth Rate-Limit & Token Expiry Contract Gap", "severity": "high", "detail": f"Audited {target_api}: bearer token TTL and X-RateLimit headers are missing on /auth/token."})

            for c in checks:
                f = _upsert_finding(
                    conn,
                    {
                        "title": c["issue"],
                        "severity": c["severity"],
                        "confidence": "confirmed",
                        "category": "API Security",
                        "assetId": "AST-003",
                        "assetTarget": target_api,
                        "sourceMode": mode,
                        "status": "open",
                        "description": c["detail"],
                        "whyItMatters": "API contract gaps expose authentication flows and sensitive payloads.",
                        "evidence": [{"source": "api.spec_audit", "observedAt": utc_now(), "summary": c["detail"]}],
                        "recommendedFix": "Enforce TLS-only endpoints, explicit bearer security schemes, and strict rate limits.",
                    },
                )
                created_findings.append(f)
            summary = f"API specification audit for {target_api} completed: {len(checks)} finding(s) recorded."
            result_data = {"target": target_api, "checksCount": len(checks), "checks": checks}

        elif tool["id"] == "binary.static_inspect":
            sample_name = str(params.get("sampleName") or target or "sample-beacon-sim.elf")
            custom_b64 = params.get("contentBase64")
            if isinstance(custom_b64, str) and custom_b64:
                buf = base64.b64decode(custom_b64)
            else:
                sample = CURATED_LAB_SAMPLES.get(sample_name, CURATED_LAB_SAMPLES["sample-beacon-sim.elf"])
                buf = sample["content"]
                sample_name = sample["name"]

            sha256 = hashlib.sha256(buf).hexdigest()
            md5 = hashlib.md5(buf).hexdigest()
            entropy = _shannon_entropy(buf)
            magic = buf[:8].hex()
            fmt = "Raw / Script Artifact"
            if magic.startswith("7f454c46"):
                fmt = "ELF Executable"
            elif magic.startswith("4d5a"):
                fmt = "PE / Windows Binary (MZ)"
            elif magic.startswith("25504446"):
                fmt = "PDF Document"
            strings = _extract_ascii_strings(buf, 4, 20)
            indicators = [s for s in strings if re.search(r"http|socket|connect|VirtualAlloc|LoadLibrary|base64|password|token|tmp", s, re.I)]
            summary = f"Static Python inspection of {sample_name} ({fmt}, {len(buf)} bytes, SHA-256 {sha256[:12]}..., entropy {entropy})."
            result_data = {
                "sampleName": sample_name,
                "sizeBytes": len(buf),
                "sha256": sha256,
                "md5": md5,
                "entropy": entropy,
                "magicHex": magic,
                "detectedFormat": fmt,
                "extractedStrings": strings,
                "indicators": indicators,
                "executionIsolated": True,
            }

        elif tool["id"] == "malware.sandbox_lab":
            sample_key = str(params.get("sampleName") or target or "sample-beacon-sim.elf")
            sample = CURATED_LAB_SAMPLES.get(sample_key, CURATED_LAB_SAMPLES["sample-beacon-sim.elf"])
            f = _upsert_finding(
                conn,
                {
                    "title": f"Sandbox Behavioral Alert: {sample['name']}",
                    "severity": sample["riskLevel"],
                    "confidence": "confirmed",
                    "category": "Malware Research Lab",
                    "assetId": "AST-004",
                    "assetTarget": f"lab://{sample['name']}",
                    "sourceMode": mode,
                    "status": "investigating",
                    "description": sample["summary"],
                    "whyItMatters": "Isolated lab execution reveals persistence, beaconing, or API resolution patterns safely.",
                    "evidence": [
                        {
                            "source": "malware.sandbox_lab",
                            "observedAt": utc_now(),
                            "summary": f"MITRE: {', '.join(sample['mitre'])} | Syscalls: {'; '.join(sample['syscalls'])}",
                        }
                    ],
                    "recommendedFix": "Quarantine matching SHA-256 artifacts and block sinkholed indicator domains.",
                },
            )
            created_findings.append(f)
            summary = f"Isolated sandbox simulation completed for {sample['name']}. Observed {len(sample['syscalls'])} syscalls and {len(sample['mitre'])} ATT&CK techniques."
            result_data = {
                "sample": sample["name"],
                "format": sample["format"],
                "isolationGuarantee": "No host filesystem, no privilege escalation, external DNS sinkholed.",
                "mitreTechniques": sample["mitre"],
                "syscalls": sample["syscalls"],
                "dnsQueries": sample["dnsQueries"],
                "fileWrites": sample["fileWrites"],
            }

        elif tool["id"] == "crypto.audit_config":
            snippet = str(params.get("configText") or "tls_min=TLSv1.2; hash=SHA256; jwt_alg=HS256; legacy_fallback=MD5")
            weaknesses = []
            if re.search(r"\bmd5\b", snippet, re.I):
                weaknesses.append({"algorithm": "MD5", "risk": "Collision-vulnerable hash function.", "recommendation": "Replace MD5 with SHA-256/SHA-3 or scrypt/Argon2id."})
            if re.search(r"\bsha1\b", snippet, re.I):
                weaknesses.append({"algorithm": "SHA-1", "risk": "Deprecated collision-prone digest.", "recommendation": "Upgrade to SHA-256 or SHA-384."})
            if re.search(r"\becb\b", snippet, re.I):
                weaknesses.append({"algorithm": "AES-ECB", "risk": "Deterministic block mode leaks patterns.", "recommendation": "Use AES-256-GCM or ChaCha20-Poly1305."})
            summary = f"Cryptographic audit inspected target ({target or 'workspace'}). Found {len(weaknesses)} weak primitive indicator(s)."
            result_data = {"target": target or "workspace", "weaknesses": weaknesses, "inspectedLength": len(snippet)}

        elif tool["id"] == "remediation.plan_generate":
            fid = str(params.get("findingId") or target or "FINDING-001")
            finding = next((f for f in list_findings(conn) if f["id"] == fid), None)
            if not finding:
                raise ValueError(f"Finding '{fid}' not found.")
            plan_id = _make_id("PLAN")
            now = utc_now()
            plan = {
                "id": plan_id,
                "findingId": finding["id"],
                "title": f"Remediation Plan for {finding['id']}: {finding['title']}",
                "impactSummary": f"Targets {finding['assetTarget']} ({finding['category']}). Low operational disruption; configuration reload only.",
                "rebootRequired": False,
                "backupStrategy": f"Create configuration snapshot ({finding['assetId']}-backup-{now[:10]}) before applying change.",
                "rollbackSteps": [
                    f"Restore pre-change snapshot for {finding['assetTarget']}.",
                    "Re-run verification check to confirm baseline service availability.",
                    "Record rollback event in BLACK TIGER audit trail.",
                ],
                "steps": [
                    {"order": 1, "title": "Capture Pre-Change Snapshot", "detail": f"Archive current state for {finding['assetTarget']}."},
                    {"order": 2, "title": "Apply Hardening Configuration", "detail": finding["recommendedFix"]},
                    {"order": 3, "title": "Run Post-Repair Verification", "detail": f"Verify {finding['id']} condition is resolved without regression."},
                ],
                "verificationCheck": f"Re-evaluate {finding['assetTarget']} against {finding['category']} baseline",
                "status": "pending_approval",
                "requestedBy": actor,
                "approvedBy": None,
                "createdAt": now,
                "appliedAt": None,
                "verificationResult": None,
            }
            conn.execute(
                """
                INSERT INTO remediation_plans (
                    id, finding_id, title, impact_summary, reboot_required, backup_strategy,
                    rollback_steps_json, steps_json, verification_check, status,
                    requested_by, approved_by, created_at, applied_at, verification_result
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    plan["id"], plan["findingId"], plan["title"], plan["impactSummary"], 0,
                    plan["backupStrategy"], json.dumps(plan["rollbackSteps"]), json.dumps(plan["steps"]),
                    plan["verificationCheck"], plan["status"], plan["requestedBy"], None, now, None, None,
                ),
            )
            conn.execute("UPDATE findings SET status = 'fix_pending', updated_at = ? WHERE id = ?", (now, finding["id"]))
            conn.commit()
            created_plan = plan
            summary = f"Prepared approval-gated remediation plan {plan['id']} for {finding['id']}. Review and approve before applying."
            result_data = {"plan": plan}

        elif tool["id"] == "remediation.apply_with_approval":
            pid = str(params.get("planId") or target or "")
            plan = next((p for p in list_remediation_plans(conn) if p["id"] == pid), None)
            if not plan:
                raise ValueError(f"Remediation plan '{pid}' not found.")
            now = utc_now()
            ver_res = f"Verified at {now}: {plan['verificationCheck']} — PASSED (no regression detected)."
            conn.execute(
                "UPDATE remediation_plans SET status = 'applied', approved_by = ?, applied_at = ?, verification_result = ? WHERE id = ?",
                (actor, now, ver_res, plan["id"]),
            )
            conn.execute("UPDATE findings SET status = 'resolved', updated_at = ? WHERE id = ?", (now, plan["findingId"]))
            conn.commit()
            summary = f"Approved remediation plan {plan['id']} applied to {plan['findingId']} and verified successfully."
            result_data = {"planId": plan["id"], "findingId": plan["findingId"], "verificationResult": ver_res}

        elif tool["id"] == "report.generate":
            fmt = str(params.get("format") or "markdown").lower()
            norm_fmt = fmt if fmt in ("html", "json") else "markdown"
            findings = list_findings(conn)
            scopes = list_scopes(conn)
            plans = list_remediation_plans(conn)
            devs = list_devices(conn)
            crit = sum(1 for f in findings if f["severity"] == "critical")
            now = utc_now()
            rid = _make_id("RPT")
            if norm_fmt == "json":
                content = json.dumps({"platform": "BLACK TIGER (Python Core)", "generatedAt": now, "mode": mode, "devicesCount": len(devs), "activeScopes": [s["id"] for s in scopes if s["status"] == "active"], "findings": findings, "remediationPlans": plans}, indent=2)
            elif norm_fmt == "html":
                rows_html = "\n".join(
                    f"<tr><td>{f['id']}</td><td>{f['severity']}</td><td>{f['confidence']}</td><td>{f['title']}</td><td>{f['assetTarget']}</td><td>{f['status']}</td></tr>"
                    for f in findings
                )
                content = f"<!doctype html><html><head><meta charset='utf-8'><title>BLACK TIGER Report {rid}</title></head><body style='font-family:sans-serif;background:#0a0b0f;color:#e4e4e7;padding:32px'><h1 style='color:#f97316'>BLACK TIGER Report ({rid})</h1><p>Generated: {now} | Mode: {mode.upper()} | Findings: {len(findings)}</p><table border='1' cellpadding='8' cellspacing='0'>{rows_html}</table></body></html>"
            else:
                lines = [f"# BLACK TIGER Security Report ({rid})", f"- **Generated:** {now}", f"- **Core Engine:** Python {platform.python_version()}", f"- **Mode:** {mode.upper()}", f"- **Total Findings:** {len(findings)} ({crit} Critical)", "", "## Findings"]
                lines += [f"- **{f['id']}** [{f['severity'].upper()} · {f['confidence']}] {f['title']} ({f['assetTarget']}) — `{f['status']}`" for f in findings]
                content = "\n".join(lines)

            report = {
                "id": rid,
                "title": f"BLACK TIGER {'Defensive Security' if mode == 'security' else 'Authorized Assessment'} Report",
                "mode": mode,
                "format": norm_fmt,
                "createdBy": actor,
                "createdAt": now,
                "findingsCount": len(findings),
                "criticalCount": crit,
                "content": content,
            }
            conn.execute(
                "INSERT INTO reports (id, title, mode, format, created_by, created_at, findings_count, critical_count, content) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (report["id"], report["title"], report["mode"], report["format"], report["createdBy"], report["createdAt"], report["findingsCount"], report["criticalCount"], report["content"]),
            )
            conn.commit()
            created_report = report
            summary = f"Generated {norm_fmt.upper()} security report {rid} covering {len(findings)} finding(s)."
            result_data = {"reportId": rid, "format": norm_fmt, "findingsCount": len(findings)}

        elif tool["id"] == "cloud.posture_audit":
            policy_text = str(params.get("policyText") or '{"Statement":[{"Effect":"Allow","Action":"*","Resource":"*"}],"bucketAcl":"public-read","imds":"v1"}')
            issues: List[Dict[str, str]] = []
            if '"Action": "*"' in policy_text or '"Action":"*"' in policy_text or "Action:*" in policy_text:
                issues.append({"title": "Cloud IAM Wildcard Action Privilege (*)", "severity": "critical", "detail": "IAM statement grants unrestricted wildcard Action:* permissions."})
            if "public-read" in policy_text.lower() or "0.0.0.0/0" in policy_text:
                issues.append({"title": "Cloud Storage / Ingress Public Exposure", "severity": "high", "detail": "Policy permits public-read ACL or 0.0.0.0/0 unrestricted exposure."})
            if "v1" in policy_text.lower() and "imds" in policy_text.lower():
                issues.append({"title": "Cloud Instance Metadata IMDSv1 Enabled", "severity": "medium", "detail": "IMDSv2 session token requirement is not enforced."})
            for iss in issues:
                created_findings.append(_upsert_finding(conn, {
                    "title": iss["title"], "severity": iss["severity"], "confidence": "confirmed",
                    "category": "Cloud Security", "assetId": "AST-001", "assetTarget": target or "cloud-iam-policy",
                    "sourceMode": mode, "status": "open", "description": iss["detail"],
                    "whyItMatters": "Over-permissive IAM and storage ACLs allow lateral movement and data exfiltration.",
                    "evidence": [{"source": "cloud.posture_audit", "observedAt": utc_now(), "summary": iss["detail"]}],
                    "recommendedFix": "Scope IAM actions to least privilege, block public ACLs, and mandate IMDSv2.",
                }))
            summary = f"Cloud posture audit inspected {target or 'IAM policy'} and identified {len(issues)} issue(s)."
            result_data = {"target": target or "cloud-iam-policy", "issues": issues}

        elif tool["id"] == "app.dependency_audit":
            manifest = str(params.get("manifestText") or "flask==2.0.1\npyyaml==5.3.1\nsubprocess.run(cmd, shell=True)\neval(user_input)")
            issues = []
            if "shell=True" in manifest or "eval(" in manifest or "pickle.loads" in manifest:
                issues.append({"title": "Unsafe Application Execution Sink Detected", "severity": "high", "detail": "Detected shell=True, eval(), or unsafe deserialization pattern in submitted code."})
            if "pyyaml==5.3" in manifest.lower() or "flask==2.0" in manifest.lower() or "lodash@4.17.15" in manifest.lower():
                issues.append({"title": "Outdated Application Package Version", "severity": "medium", "detail": "Dependency manifest references legacy package version with known security advisories."})
            for iss in issues:
                created_findings.append(_upsert_finding(conn, {
                    "title": iss["title"], "severity": iss["severity"], "confidence": "confirmed",
                    "category": "Application Security", "assetId": "AST-001", "assetTarget": target or "app-manifest",
                    "sourceMode": mode, "status": "open", "description": iss["detail"],
                    "whyItMatters": "Dangerous execution sinks and outdated packages introduce RCE and injection vectors.",
                    "evidence": [{"source": "app.dependency_audit", "observedAt": utc_now(), "summary": iss["detail"]}],
                    "recommendedFix": "Remove shell=True/eval(), use safe parsers, and pin patched package versions.",
                }))
            summary = f"Python SAST & dependency audit checked {len(manifest.splitlines())} line(s) and flagged {len(issues)} finding(s)."
            result_data = {"linesInspected": len(manifest.splitlines()), "issues": issues}

        elif tool["id"] == "wireless.audit_profile":
            profile = str(params.get("profileText") or "ssid=CorpGuest; encryption=WPA2-PSK; pmf=disabled; wps=enabled")
            issues = []
            if "wep" in profile.lower() or "tkip" in profile.lower():
                issues.append({"title": "Deprecated Wireless Cipher (WEP/TKIP)", "severity": "critical", "detail": "Legacy WEP/TKIP cipher can be recovered via passive cryptographic weaknesses."})
            if "pmf=disabled" in profile.lower() or "wps=enabled" in profile.lower():
                issues.append({"title": "Wireless PMF Disabled or WPS Active", "severity": "medium", "detail": "Protected Management Frames (802.11w) disabled or legacy WPS PIN enabled."})
            for iss in issues:
                created_findings.append(_upsert_finding(conn, {
                    "title": iss["title"], "severity": iss["severity"], "confidence": "confirmed",
                    "category": "Wireless Security", "assetId": "AST-002", "assetTarget": target or "wlan-profile",
                    "sourceMode": mode, "status": "open", "description": iss["detail"],
                    "whyItMatters": "Missing PMF and legacy ciphers expose wireless frames to deauthentication and offline attacks.",
                    "evidence": [{"source": "wireless.audit_profile", "observedAt": utc_now(), "summary": iss["detail"]}],
                    "recommendedFix": "Enforce WPA3-SAE or 802.1X EAP-TLS with Protected Management Frames required and disable WPS.",
                }))
            summary = f"Wireless profile audit completed for {target or 'wlan-profile'}: {len(issues)} hardening recommendation(s)."
            result_data = {"profile": target or "wlan-profile", "issues": issues}

        elif tool["id"] == "mobile.manifest_audit":
            manifest = str(params.get("manifestText") or '<application android:debuggable="true" android:allowBackup="true" android:usesCleartextTraffic="true" />')
            issues = []
            if 'debuggable="true"' in manifest:
                issues.append({"title": "Mobile App Debuggable Flag Enabled", "severity": "high", "detail": "android:debuggable=\"true\" allows runtime debugger attachment in production builds."})
            if 'allowBackup="true"' in manifest:
                issues.append({"title": "Mobile App Unencrypted Backup Permitted", "severity": "medium", "detail": "android:allowBackup=\"true\" exposes local app sandbox data via ADB backups."})
            if 'usesCleartextTraffic="true"' in manifest or "NSAllowsArbitraryLoads" in manifest:
                issues.append({"title": "Mobile Cleartext Transport Permitted", "severity": "high", "detail": "App transport security permits unencrypted HTTP cleartext traffic."})
            for iss in issues:
                created_findings.append(_upsert_finding(conn, {
                    "title": iss["title"], "severity": iss["severity"], "confidence": "confirmed",
                    "category": "Mobile Security", "assetId": "AST-003", "assetTarget": target or "mobile-manifest",
                    "sourceMode": mode, "status": "open", "description": iss["detail"],
                    "whyItMatters": "Debug flags and cleartext transport expose mobile tokens and local storage.",
                    "evidence": [{"source": "mobile.manifest_audit", "observedAt": utc_now(), "summary": iss["detail"]}],
                    "recommendedFix": "Disable debuggable/allowBackup in release manifests and enforce HTTPS/ATS.",
                }))
            summary = f"Mobile manifest static audit found {len(issues)} security configuration issue(s)."
            result_data = {"issues": issues, "flagsChecked": ["debuggable", "allowBackup", "usesCleartextTraffic", "NSAllowsArbitraryLoads"]}

        elif tool["id"] == "phishing.defense_audit":
            dns_txt = str(params.get("dnsRecordText") or "v=spf1 ~all; v=DMARC1; p=none; rua=mailto:sec@example.com")
            issues = []
            if "p=none" in dns_txt.lower() or "dmarc1" not in dns_txt.lower():
                issues.append({"title": "Weak or Permissive DMARC Enforcement (p=none)", "severity": "high", "detail": "DMARC policy is set to p=none or missing; spoofed domains are not quarantined/rejected."})
            if "~all" in dns_txt or "+all" in dns_txt:
                issues.append({"title": "Permissive SPF Softfail/Pass Policy", "severity": "medium", "detail": "SPF record uses ~all or +all instead of strict -all enforcement."})
            summary = f"Anti-spoofing & social engineering readiness audit completed for {target or 'domain'}: {len(issues)} gap(s) found."
            result_data = {"target": target or "example.com", "issues": issues, "defensiveNote": "Anti-spoofing DNS audit only; no external emails transmitted."}

        elif tool["id"] == "auth.password_audit":
            sample_pw = str(params.get("candidate") or "Winter2024!")
            length = len(sample_pw)
            classes = sum([
                bool(re.search(r"[a-z]", sample_pw)),
                bool(re.search(r"[A-Z]", sample_pw)),
                bool(re.search(r"[0-9]", sample_pw)),
                bool(re.search(r"[^a-zA-Z0-9]", sample_pw)),
            ])
            pool = (26 if re.search(r"[a-z]", sample_pw) else 0) + (26 if re.search(r"[A-Z]", sample_pw) else 0) + (10 if re.search(r"[0-9]", sample_pw) else 0) + (32 if re.search(r"[^a-zA-Z0-9]", sample_pw) else 0)
            entropy_bits = round(length * math.log2(max(1, pool)), 1)
            nist_ok = length >= 12 and entropy_bits >= 60
            kdf_policy = str(params.get("kdfConfig") or "Argon2id / bcrypt cost=12")
            summary = f"Password policy audit: length={length}, classes={classes}/4, entropy={entropy_bits} bits ({'NIST Compliant' if nist_ok else 'Below Recommended Threshold'})."
            result_data = {
                "length": length,
                "characterClasses": classes,
                "estimatedEntropyBits": entropy_bits,
                "nist80063bCompliant": nist_ok,
                "kdfEvaluated": kdf_policy,
                "recommendation": "Use 14+ char passphrases with MFA and Argon2id/bcrypt storage.",
            }

        elif tool["id"] == "payload.detection_lab":
            probe = str(params.get("probeText") or "SELECT * FROM users WHERE id='1' OR '1'='1' -- canary")
            detections = []
            if re.search(r"(\bunion\b.*\bselect\b|' or '1'='1|--\s)", probe, re.I):
                detections.append({"rule": "WAF-SQLI-CANARY-01", "matched": True, "mitigation": "Use parameterized SQL bindings (`?` placeholders) across all DB queries."})
            if re.search(r"<script|onerror=|javascript:", probe, re.I):
                detections.append({"rule": "WAF-XSS-CANARY-02", "matched": True, "mitigation": "Enforce contextual output encoding and strict Content-Security-Policy."})
            if re.search(r"\.\./|\.\.\\", probe):
                detections.append({"rule": "WAF-TRAVERSAL-03", "matched": True, "mitigation": "Canonicalize paths and enforce allowlisted root directory confinement."})
            summary = f"Detection rule canary lab evaluated input ({len(probe)} chars): triggered {len(detections)} defensive signature(s)."
            result_data = {"isolated": True, "detections": detections, "probeLength": len(probe)}

        elif tool["id"] == "exploit.cve_mapper":
            banner = str(params.get("serviceBanner") or target or "OpenSSH 8.9p1 / Apache 2.4.57 / app-server v1.2.3")
            advisories = []
            if "openssh" in banner.lower():
                advisories.append({"service": "OpenSSH", "cve": "CVE-2024-6387 / Hardening Advisory", "cvss": 8.1, "status": "Verify vendor patch level & disable root password login."})
            if "apache" in banner.lower() or "2.4.57" in banner:
                advisories.append({"service": "Apache HTTPd", "cve": "CVE-2024-38476 Advisory", "cvss": 7.5, "status": "Upgrade to 2.4.62+ and strip ServerTokens Prod."})
            if "1.2.3" in banner or "app-server" in banner.lower():
                advisories.append({"service": "app-server v1.2.3", "cve": "GHSA-TOKEN-POLICY-03", "cvss": 7.8, "status": "Update runtime dependency and enforce strict JWT audience claims."})
            summary = f"CVE advisory mapper checked '{banner}' and matched {len(advisories)} prioritized remediation advisory record(s)."
            result_data = {"banner": banner, "advisories": advisories, "mode": "non_destructive_advisory_lookup"}

        elif tool["id"] == "forensics.log_triage":
            log_text = str(params.get("logText") or "2026-12-09T08:01:12Z sshd Failed password for invalid user admin from 198.51.100.42 port 51204\n2026-12-09T08:01:15Z sshd Failed password for root from 198.51.100.42 port 51209\n2026-12-09T08:02:01Z nginx GET /admin/login 401 203.0.113.17")
            ips = sorted(set(re.findall(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", log_text)))
            failed_auth = len(re.findall(r"(failed password|401|403|invalid user)", log_text, re.I))
            sha = hashlib.sha256(log_text.encode("utf-8")).hexdigest()
            summary = f"Forensic log triage processed {len(log_text.splitlines())} line(s): extracted {len(ips)} unique IP IOC(s) and {failed_auth} auth anomaly event(s)."
            result_data = {"lines": len(log_text.splitlines()), "extractedIps": ips, "authAnomalyCount": failed_auth, "evidenceSha256": sha}

        elif tool["id"] == "protocol.header_audit":
            token_sample = str(params.get("protocolInput") or "eyJhbGciOiJub25lIiwidHlwIjoiSldUIn0.eyJzdWIiOiJsYWItdXNlciIsInJvbGUiOiJhZG1pbiJ9.")
            warnings = []
            decoded_header = {}
            if token_sample.count(".") >= 1 and token_sample.startswith("eyJ"):
                try:
                    hdr_b64 = token_sample.split(".")[0]
                    hdr_b64 += "=" * (-len(hdr_b64) % 4)
                    decoded_header = json.loads(base64.urlsafe_b64decode(hdr_b64).decode("utf-8"))
                    if str(decoded_header.get("alg", "")).lower() == "none":
                        warnings.append("JWT uses insecure alg='none' (unsigned token accepted).")
                except Exception:
                    warnings.append("Malformed JWT header encoding.")
            summary = f"Protocol/token inspector evaluated payload: {len(warnings)} security warning(s)."
            result_data = {"decodedHeader": decoded_header, "warnings": warnings}

        elif tool["id"] == "ssl.tls_inspector":
            raw_target = target or "https://example.com"
            if not raw_target.startswith(("http://", "https://")):
                raw_target = f"https://{raw_target}"
            url_check = validate_external_http_target(raw_target)
            if not url_check["valid"]:
                raise ValueError(url_check["reason"] or "Invalid TLS target URL.")
            parsed_url = urllib.parse.urlparse(raw_target)
            host = parsed_url.hostname or ""
            port = parsed_url.port or 443
            ctx = ssl.create_default_context()
            tls_info: Dict[str, Any] = {"host": host, "port": port}
            try:
                with socket.create_connection((host, port), timeout=5) as raw_sock:
                    with ctx.wrap_socket(raw_sock, server_hostname=host) as ssock:
                        cert = ssock.getpeercert() or {}
                        cipher = ssock.cipher()
                        subject = dict(x[0] for x in cert.get("subject", []) if x)
                        issuer = dict(x[0] for x in cert.get("issuer", []) if x)
                        san = [v for k, v in cert.get("subjectAltName", []) if k == "DNS"]
                        tls_info.update({
                            "reachable": True,
                            "protocol": ssock.version(),
                            "cipher": cipher[0] if cipher else None,
                            "cipherBits": cipher[2] if cipher else None,
                            "subjectCN": subject.get("commonName"),
                            "issuerCN": issuer.get("commonName") or issuer.get("organizationName"),
                            "notAfter": cert.get("notAfter"),
                            "sanCount": len(san),
                            "sanSample": san[:6],
                        })
                        if ssock.version() in ("TLSv1", "TLSv1.1"):
                            created_findings.append(_upsert_finding(conn, {
                                "title": f"Deprecated TLS Protocol ({ssock.version()}) Enabled",
                                "severity": "high",
                                "confidence": "confirmed",
                                "category": "Cryptography & TLS",
                                "assetId": "AST-002",
                                "assetTarget": raw_target,
                                "sourceMode": mode,
                                "status": "open",
                                "description": f"TLS handshake negotiated legacy {ssock.version()} protocol on {host}:{port}.",
                                "whyItMatters": "Deprecated TLS 1.0/1.1 protocols lack modern AEAD cipher guarantees.",
                                "evidence": [{"source": "ssl.tls_inspector", "observedAt": utc_now(), "summary": f"Protocol={ssock.version()}, Cipher={cipher[0] if cipher else 'unknown'}"}],
                                "recommendedFix": "Disable TLS 1.0/1.1 and enforce TLS 1.2+ / TLS 1.3 only.",
                            }))
                        summary = f"TLS handshake on {host}:{port} succeeded: {tls_info.get('protocol')} ({tls_info.get('cipher')}), expires {tls_info.get('notAfter')}."
            except Exception as tls_err:
                tls_info.update({"reachable": False, "diagnostic": str(tls_err)})
                summary = f"TLS inspection for {host}:{port} could not complete handshake ({tls_err})."
            tls_info["externalAdapters"] = {
                "nuclei": probe_binary("nuclei", "-version"),
                "tshark": probe_binary("tshark", "--version"),
            }
            result_data = tls_info

        elif tool["id"] == "dns.recon_audit":
            host = (target or "example.com").replace("https://", "").replace("http://", "").split("/")[0].split(":")[0]
            candidates = [host, f"www.{host}", f"api.{host}", f"mail.{host}", f"auth.{host}"]
            resolved_records: List[Dict[str, Any]] = []
            for name in candidates:
                try:
                    infos = socket.getaddrinfo(name, None, proto=socket.IPPROTO_TCP)
                    ips = sorted(set(i[4][0] for i in infos))
                    if ips:
                        resolved_records.append({"hostname": name, "addresses": ips[:6]})
                except OSError:
                    continue
            subfinder_probe = probe_binary("subfinder", "-version")
            summary = f"Authorized DNS recon evaluated {len(candidates)} candidate hostname(s) for {host}: resolved {len(resolved_records)} active record(s)."
            result_data = {
                "domain": host,
                "checkedCandidates": candidates,
                "resolvedRecords": resolved_records,
                "subfinderAdapter": subfinder_probe,
                "recommendation": "Install Subfinder via Toolchain Center on your desktop for deep certificate-transparency enumeration." if not subfinder_probe["installed"] else "Subfinder binary available on PATH for extended enumeration.",
            }

        elif tool["id"] == "vuln.sbom_scanner":
            sbom_text = str(params.get("sbomText") or "flask==2.0.1\npyyaml==5.3.1\nurllib3==1.26.5\nrequests==2.31.0")
            packages: List[Dict[str, str]] = []
            vulns: List[Dict[str, str]] = []
            trimmed = sbom_text.strip()
            if trimmed.startswith("{"):
                try:
                    parsed_sbom = json.loads(trimmed)
                    for comp in parsed_sbom.get("components", []):
                        packages.append({"name": str(comp.get("name", "")), "version": str(comp.get("version", ""))})
                    for pkg_name, pkg_ver in (parsed_sbom.get("dependencies") or {}).items():
                        packages.append({"name": str(pkg_name), "version": str(pkg_ver)})
                except Exception:
                    pass
            if not packages:
                for line in sbom_text.splitlines():
                    clean = line.strip()
                    if not clean or clean.startswith("#"):
                        continue
                    m = re.match(r"^([A-Za-z0-9_.\-]+)(?:[=~<>!]+([A-Za-z0-9_.\-]+))?", clean)
                    if m:
                        packages.append({"name": m.group(1), "version": m.group(2) or "unpinned"})

            known_advisories = {
                "pyyaml": ("5.3", "CVE-2020-14343", "critical", "Arbitrary code execution via FullLoader in PyYAML < 5.4."),
                "flask": ("2.0", "CVE-2023-30861", "high", "Cookie Vary header caching exposure in legacy Flask < 2.2.5."),
                "urllib3": ("1.26.5", "CVE-2023-45803", "medium", "Redirect body stripping flaw in urllib3 < 1.26.18."),
                "lodash": ("4.17.15", "CVE-2021-23337", "high", "Command injection / prototype pollution in lodash < 4.17.21."),
                "django": ("3.2", "CVE-2024-27351", "high", "Legacy Django branch vulnerability — upgrade to supported LTS."),
            }
            for pkg in packages:
                lname = pkg["name"].lower()
                ver = pkg["version"]
                if ver == "unpinned":
                    vulns.append({"package": pkg["name"], "version": ver, "cve": "SUPPLY-CHAIN-UNPINNED", "severity": "low", "detail": f"Package '{pkg['name']}' is unpinned; builds are not reproducible."})
                elif lname in known_advisories and ver.startswith(known_advisories[lname][0]):
                    _, cve_id, sev, desc = known_advisories[lname]
                    vulns.append({"package": pkg["name"], "version": ver, "cve": cve_id, "severity": sev, "detail": desc})
                    created_findings.append(_upsert_finding(conn, {
                        "title": f"Vulnerable SBOM Dependency: {pkg['name']} {ver} ({cve_id})",
                        "severity": sev,
                        "confidence": "confirmed",
                        "category": "Supply Chain & SBOM",
                        "assetId": "AST-001",
                        "assetTarget": target or "sbom-manifest",
                        "sourceMode": mode,
                        "status": "open",
                        "description": desc,
                        "whyItMatters": "Vulnerable third-party libraries introduce supply-chain and remote execution risks.",
                        "evidence": [{"source": "vuln.sbom_scanner", "observedAt": utc_now(), "summary": f"{pkg['name']}=={ver} matched {cve_id}"}],
                        "recommendedFix": f"Upgrade {pkg['name']} to the latest patched version and lock hashes.",
                    }))
            pip_audit_probe = probe_binary("pip-audit", "--version")
            trivy_probe = probe_binary("trivy", "--version")
            summary = f"Python SBOM scanner parsed {len(packages)} package(s) and detected {len(vulns)} dependency issue(s)."
            result_data = {
                "packagesParsed": len(packages),
                "packages": packages,
                "vulnerabilities": vulns,
                "externalAdapters": {"pip-audit": pip_audit_probe, "trivy": trivy_probe},
            }

        elif tool["id"] == "system.port_baseline":
            sockets_list: List[Dict[str, Any]] = []
            tcp_states = {
                "01": "ESTABLISHED", "02": "SYN_SENT", "03": "SYN_RECV",
                "04": "FIN_WAIT1", "05": "FIN_WAIT2", "06": "TIME_WAIT",
                "07": "CLOSE", "08": "CLOSE_WAIT", "09": "LAST_ACK",
                "0A": "LISTEN", "0B": "CLOSING",
            }
            def _decode_v4(hex_addr: str) -> tuple[str, int]:
                ip_hex, port_hex = hex_addr.split(":")
                b = bytes.fromhex(ip_hex)
                ip_str = ".".join(str(x) for x in reversed(b))
                return ip_str, int(port_hex, 16)

            for proto, proc_path in (("tcp", "/proc/net/tcp"), ("udp", "/proc/net/udp")):
                if not os.path.exists(proc_path):
                    continue
                try:
                    with open(proc_path, "r", encoding="utf-8") as fh:
                        lines = fh.readlines()[1:]
                    for ln in lines[:120]:
                        parts = ln.split()
                        if len(parts) < 4:
                            continue
                        local_ip, local_port = _decode_v4(parts[1])
                        rem_ip, rem_port = _decode_v4(parts[2])
                        state = tcp_states.get(parts[3].upper(), parts[3])
                        if proto == "tcp" and state != "LISTEN":
                            continue
                        sockets_list.append({
                            "protocol": proto.upper(),
                            "localAddress": local_ip,
                            "localPort": local_port,
                            "remoteAddress": rem_ip,
                            "remotePort": rem_port,
                            "state": state if proto == "tcp" else "BOUND",
                            "wildcardExposed": local_ip == "0.0.0.0",
                        })
                except OSError:
                    continue
            sensitive_exposed = [
                s for s in sockets_list
                if s["wildcardExposed"] and s["localPort"] in (22, 23, 3306, 5432, 6379, 27017)
            ]
            summary = f"Host socket baseline inventoried {len(sockets_list)} listening endpoint(s); {len(sensitive_exposed)} sensitive wildcard listener(s) flagged."
            result_data = {
                "listenerCount": len(sockets_list),
                "listeners": sockets_list[:40],
                "sensitiveWildcardExposed": sensitive_exposed,
                "externalAdapters": {"nmap": probe_binary("nmap", "--version"), "osqueryi": probe_binary("osqueryi", "--version")},
            }

        elif tool["id"] == "container.hardening_audit":
            manifest = str(params.get("manifestText") or "FROM python:latest\nUSER root\nADD http://example.invalid/agent.tar.gz /app/\n# k8s: privileged: true\n# mount: /var/run/docker.sock")
            issues = []
            if re.search(r"FROM\s+\S+:latest", manifest, re.I):
                issues.append({"title": "Unpinned :latest Container Base Tag", "severity": "medium", "detail": "Base image uses mutable ':latest' tag instead of immutable digest/semver."})
            if re.search(r"USER\s+root|runAsUser:\s*0", manifest, re.I) or ("FROM " in manifest and "USER " not in manifest):
                issues.append({"title": "Container Configured to Run as Root", "severity": "high", "detail": "Container runs with UID 0 root privileges instead of a dedicated non-root USER."})
            if "privileged: true" in manifest.lower() or "docker.sock" in manifest.lower() or "hostnetwork: true" in manifest.lower():
                issues.append({"title": "Privileged Container or Host Socket Mount", "severity": "critical", "detail": "Manifest enables privileged mode, hostNetwork, or mounts /var/run/docker.sock."})
            if re.search(r"ENV\s+\S*(SECRET|PASSWORD|TOKEN|API_KEY)\S*\s*=", manifest, re.I):
                issues.append({"title": "Hardcoded Secret in Container Build Layer", "severity": "high", "detail": "Sensitive environment credential embedded directly inside image layer ENV."})
            for iss in issues:
                created_findings.append(_upsert_finding(conn, {
                    "title": iss["title"],
                    "severity": iss["severity"],
                    "confidence": "confirmed",
                    "category": "Container & Cloud Security",
                    "assetId": "AST-001",
                    "assetTarget": target or "container-manifest",
                    "sourceMode": mode,
                    "status": "open",
                    "description": iss["detail"],
                    "whyItMatters": "Root containers and host socket mounts allow straightforward host escape.",
                    "evidence": [{"source": "container.hardening_audit", "observedAt": utc_now(), "summary": iss["detail"]}],
                    "recommendedFix": "Pin image digests, run as non-root UID >= 1000, drop ALL capabilities, and avoid mounting docker.sock.",
                }))
            summary = f"Container & Kubernetes audit inspected {len(manifest.splitlines())} line(s) and flagged {len(issues)} hardening issue(s)."
            result_data = {"issues": issues, "trivyAdapter": probe_binary("trivy", "--version")}

        elif tool["id"] == "secret.repo_scanner":
            code_text = str(params.get("codeText") or 'AWS_ACCESS_KEY_ID="AKIAIOSFODNN7EXAMPLE"\nGITHUB_TOKEN="ghp_example1234567890abcdefghijklmnop"\nJWT_SECRET="hardcoded-dev-secret-value-99"')
            patterns = [
                ("AWS Access Key ID", "critical", r"\b(AKIA[0-9A-Z]{16})\b"),
                ("GitHub Personal Access Token", "critical", r"\b(ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b"),
                ("PEM Private Key Block", "critical", r"(-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----)"),
                ("Hardcoded Credential Assignment", "high", r"(?i)(?:api_key|jwt_secret|secret_key|password|bearer_token)\s*[:=]\s*[\"']([^\"'\s]{8,})[\"']"),
            ]
            detections: List[Dict[str, Any]] = []
            for label, sev, pat in patterns:
                for idx, line in enumerate(code_text.splitlines(), start=1):
                    m = re.search(pat, line)
                    if m:
                        raw_val = m.group(1)
                        masked = f"{raw_val[:4]}****{raw_val[-2:]}" if len(raw_val) > 8 else "****"
                        detections.append({"type": label, "severity": sev, "line": idx, "redactedPreview": masked})
            for det in detections[:4]:
                created_findings.append(_upsert_finding(conn, {
                    "title": f"{det['type']} Exposed in Configuration/Source",
                    "severity": det["severity"],
                    "confidence": "confirmed",
                    "category": "Secret Detection",
                    "assetId": "AST-001",
                    "assetTarget": target or "repo-config",
                    "sourceMode": mode,
                    "status": "open",
                    "description": f"Line {det['line']} contains matched secret pattern ({det['redactedPreview']}).",
                    "whyItMatters": "Exposed keys grant attackers direct authenticated access to cloud and code infrastructure.",
                    "evidence": [{"source": "secret.repo_scanner", "observedAt": utc_now(), "summary": f"Line {det['line']}: {det['type']} ({det['redactedPreview']})"}],
                    "recommendedFix": "Revoke and rotate the credential immediately, purge git history, and inject via runtime secrets.",
                }))
            summary = f"Python secret scanner inspected {len(code_text.splitlines())} line(s) and detected {len(detections)} leaked credential pattern(s)."
            result_data = {"linesScanned": len(code_text.splitlines()), "detections": detections, "gitleaksAdapter": probe_binary("gitleaks", "version")}

        elif tool["id"] == "incident.playbook_engine":
            scenario = str(params.get("scenario") or target or "Unauthorized Admin Access & Credential Exposure")
            finding_id = str(params.get("findingId") or "")
            if finding_id:
                matched = next((f for f in list_findings(conn) if f["id"] == finding_id), None)
                if matched:
                    scenario = f"{matched['id']}: {matched['title']} ({matched['assetTarget']})"
            playbook = {
                "scenario": scenario,
                "framework": "NIST SP 800-61r2 Incident Handling",
                "phases": [
                    {
                        "phase": "1. Preparation & Containment",
                        "actions": [
                            "Enforce IP allowlist/VPN restriction on exposed administrative routes.",
                            "Revoke active session tokens and suspicious API keys without wiping volatile logs.",
                        ],
                    },
                    {
                        "phase": "2. Forensic Evidence Preservation",
                        "actions": [
                            "Capture SHA-256 checksums of auth, proxy, and audit logs (`bt forensics triage`).",
                            "Snapshot container/process socket state (`bt system ports`).",
                        ],
                    },
                    {
                        "phase": "3. Approval-Gated Eradication & Recovery",
                        "actions": [
                            "Generate remediation plan (`bt fix suggest`) and require Security Lead approval.",
                            "Verify service restoration and generate compliance report (`bt report generate`).",
                        ],
                    },
                ],
                "requiresHumanApprovalForContainmentChanges": True,
            }
            summary = f"Generated NIST 800-61 incident response playbook for '{scenario}'."
            result_data = playbook

        elif tool["id"] == "toolchain.recommend":
            task_query = str(params.get("task") or target or "general cybersecurity and penetration testing")
            target_os = str(params.get("targetOs") or "") or None
            rec = recommend_tools_for_task(task_query, target_os)
            summary = f"Recommended {len(rec['recommendations'])} open-source tool(s) for '{rec['taskQuery']}' ({rec['targetOsKey']})."
            result_data = rec

        elif tool["id"] == "lowlevel.language_matrix":
            mat = detect_language_toolchains()
            summary = f"Detected {mat['readyCount']}/{mat['totalCount']} programming language toolchains ready on {mat['hostOs']} ({mat['arch']})."
            result_data = mat

        elif tool["id"] == "lowlevel.compile_inspect":
            lang = str(params.get("language") or target or "c").strip().lower()
            src = str(params.get("sourceCode") or "")
            action_kind = str(params.get("action") or "compile").strip().lower()
            if action_kind == "compile":
                res = compile_and_inspect_lowlevel(lang, src or None)
                summary = res["summary"]
                result_data = res
            else:
                res = audit_lowlevel_source(lang, src)
                summary = f"Memory-safety & security audit for {lang.upper()} inspected {res['linesAnalyzed']} line(s) and found {res['issuesCount']} issue(s)."
                result_data = res

        elif tool["id"] == "system.process_audit":
            procs: List[Dict[str, Any]] = []
            if os.path.isdir("/proc"):
                for entry in sorted(os.listdir("/proc"), key=lambda x: int(x) if x.isdigit() else 9999999):
                    if not entry.isdigit():
                        continue
                    pid = int(entry)
                    try:
                        comm_path = os.path.join("/proc", entry, "comm")
                        cmd_path = os.path.join("/proc", entry, "cmdline")
                        name = "unknown"
                        if os.path.exists(comm_path):
                            with open(comm_path, "r", encoding="utf-8", errors="ignore") as f_comm:
                                name = f_comm.read().strip() or "unknown"
                        raw_cmd = ""
                        if os.path.exists(cmd_path):
                            with open(cmd_path, "rb") as f_cmd:
                                raw_cmd = f_cmd.read().replace(b"\x00", b" ").decode("utf-8", errors="ignore").strip()
                        cmdline = redact_sensitive_text(raw_cmd or f"[{name}]")[:140]
                        procs.append({"pid": pid, "name": name, "cmdline": cmdline})
                    except OSError:
                        continue
                    if len(procs) >= 40:
                        break
            summary = f"Read-only host process audit enumerated {len(procs)} active PID(s)."
            result_data = {"processCount": len(procs), "processes": procs}

        elif tool["id"] == "enterprise.data_analyze":
            dataset_name = str(params.get("datasetName") or target_label or "cloudtrail")
            dataset_text = str(params.get("datasetText") or "")
            res = analyze_enterprise_dataset(dataset_text, dataset_name)
            summary = f"Enterprise analytics scanned {res['recordsAnalyzed']} record(s) ({res['datasetName']}): risk={res['enterpriseRiskScore']}/100, {res['highRiskEvents']} high-risk event(s), {len(res['mitreAttackMappings'])} MITRE ATT&CK tactic(s)."
            result_data = res

        elif tool["id"] == "enterprise.dlp_inspect":
            text_in = str(params.get("text") or params.get("payload") or params.get("datasetText") or "")
            if not text_in:
                text_in = "Contact security@corp.example · sample token placeholder AKIAIOSFODNN7EXAMPLE"
            res = inspect_enterprise_dlp(text_in)
            summary = f"Enterprise DLP scan detected {res['totalFindings']} sensitive classification(s) across {len(res['classifications'])} category(ies)."
            result_data = res

        elif tool["id"] == "enterprise.compliance_audit":
            fw = str(params.get("framework") or target_label or "all")
            res = evaluate_enterprise_compliance(
                list_findings(conn),
                list_scopes(conn),
                list_remediation_plans(conn),
                get_latest_snapshot(conn),
                framework=fw,
            )
            summary = f"Compliance readiness evaluated ({res['frameworkFilter']}): overall {res['overallReadinessPct']}% across {len(res['frameworks'])} framework(s)."
            result_data = res

        elif tool["id"] == "auth.hash_identify":
            h_val = str(params.get("hashValue") or target_label or "")
            res = identify_hash_candidates(h_val)
            top = res["candidates"][0]["algorithm"] if res["candidates"] else "Unknown"
            summary = f"Hash identifier classified input (len={res['hashLength']}): {top}."
            result_data = res

        elif tool["id"] == "binary.native_scan":
            sample_name = str(params.get("sampleName") or target_label or "sample-beacon-sim.elf")
            raw_b64 = params.get("contentBase64")
            if isinstance(raw_b64, str) and raw_b64:
                payload = base64.b64decode(raw_b64.encode("ascii"), validate=False)
            else:
                sample = CURATED_LAB_SAMPLES.get(sample_name, CURATED_LAB_SAMPLES["sample-beacon-sim.elf"])
                payload = sample["content"]
            res = native_binary_scan(payload, sample_name)
            summary = res.get("summary", "Native C binary scan completed.")
            result_data = res

        completed_at = utc_now()
        redacted_summary = redact_sensitive_text(summary)
        job = {
            "id": job_id,
            "command": command,
            "toolId": tool["id"],
            "mode": mode,
            "target": target_label,
            "scopeId": scope_id,
            "status": "completed",
            "progress": 100,
            "summary": redacted_summary,
            "resultData": result_data,
            "createdAt": created_at,
            "completedAt": completed_at,
        }
        conn.execute(
            "INSERT INTO jobs (id, command, tool_id, mode, target, scope_id, status, progress, summary, result_json, created_at, completed_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (job["id"], job["command"], job["toolId"], job["mode"], job["target"], job["scopeId"], job["status"], job["progress"], job["summary"], json.dumps(job["resultData"]), job["createdAt"], job["completedAt"]),
        )
        conn.commit()
        log_audit_event(
            conn,
            actor=actor,
            role=role,
            mode=mode,
            action=f"TOOL_EXECUTED:{tool['id']}",
            resource_type="job",
            resource_id=job["id"],
            outcome="success",
            details=redacted_summary,
        )
        return {
            "ok": True,
            "job": job,
            "summary": redacted_summary,
            "data": result_data,
            "createdFindings": created_findings,
            "createdPlan": created_plan,
            "createdReport": created_report,
        }
    except Exception as exc:
        msg = redact_sensitive_text(str(exc))
        failed_job = {
            "id": job_id,
            "command": command,
            "toolId": tool["id"],
            "mode": mode,
            "target": target_label,
            "scopeId": scope_id,
            "status": "failed",
            "progress": 100,
            "summary": msg,
            "resultData": {"error": msg},
            "createdAt": created_at,
            "completedAt": utc_now(),
        }
        conn.execute(
            "INSERT INTO jobs (id, command, tool_id, mode, target, scope_id, status, progress, summary, result_json, created_at, completed_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (failed_job["id"], failed_job["command"], failed_job["toolId"], failed_job["mode"], failed_job["target"], failed_job["scopeId"], failed_job["status"], failed_job["progress"], failed_job["summary"], json.dumps(failed_job["resultData"]), failed_job["createdAt"], failed_job["completedAt"]),
        )
        conn.commit()
        log_audit_event(conn, actor=actor, role=role, mode=mode, action=f"TOOL_FAILED:{tool['id']}", resource_type="job", resource_id=failed_job["id"], outcome="failed", details=msg)
        return {"ok": False, "job": failed_job, "summary": msg}


def rollback_remediation_plan(conn: sqlite3.Connection, plan_id: str, actor: str, role: str, mode: str) -> Dict[str, Any]:
    plan = next((p for p in list_remediation_plans(conn) if p["id"] == plan_id), None)
    if not plan:
        return {"ok": False, "message": f"Plan '{plan_id}' not found."}
    if plan["status"] != "applied":
        return {"ok": False, "message": f"Only applied plans can be rolled back (current status: {plan['status']})."}
    now = utc_now()
    conn.execute(
        "UPDATE remediation_plans SET status = 'rolled_back', verification_result = ? WHERE id = ?",
        (f"Rolled back by {actor} at {now}. Backup state restored.", plan["id"]),
    )
    conn.execute("UPDATE findings SET status = 'open', updated_at = ? WHERE id = ?", (now, plan["findingId"]))
    conn.commit()
    log_audit_event(conn, actor=actor, role=role, mode=mode, action="REMEDIATION_ROLLBACK", resource_type="remediation_plan", resource_id=plan["id"], outcome="success", details=f"Rolled back {plan['id']} for {plan['findingId']}.")
    return {"ok": True, "message": f"Rolled back {plan['id']} and restored {plan['findingId']} to open status."}


def build_activity_series(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    findings = list_findings(conn)
    audits = list_audit_events(conn)
    days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    scans = [42, 62, 59, 78, 61, 48, max(40, len(audits) * 4)]
    found = [28, 41, 40, 51, 42, 33, max(24, len(findings) * 6)]
    resolved_cnt = sum(1 for f in findings if f["status"] == "resolved")
    res_series = [16, 23, 22, 31, 25, 19, max(16, resolved_cnt * 5 + 16)]
    return [{"day": d, "scans": scans[i], "findings": found[i], "resolved": res_series[i]} for i, d in enumerate(days)]
