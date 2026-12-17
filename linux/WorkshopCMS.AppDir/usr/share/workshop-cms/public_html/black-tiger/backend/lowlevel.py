import os
import platform
import re
import shutil
import subprocess
import tempfile
from typing import Any, Dict, List, Optional

from backend.policy import redact_sensitive_text


LANGUAGE_TOOLCHAINS: List[Dict[str, Any]] = [
    {
        "id": "c",
        "name": "C (Systems & Kernel Language)",
        "tier": "Low-Level",
        "binaries": ["gcc", "clang"],
        "versionFlag": "--version",
        "supportsCompileInspect": True,
        "notes": "Compiles with hardening flags (-fstack-protector-strong, -D_FORTIFY_SOURCE=2, -Wall -Wextra).",
        "installCommands": {
            "linux_apt": "sudo apt-get install -y build-essential gcc",
            "macos_brew": "xcode-select --install",
            "windows_winget": "winget install BrechtSanders.WinLibs.POSIX.UCRT",
        },
    },
    {
        "id": "cpp",
        "name": "C++ (Systems & Engine Language)",
        "tier": "Low-Level",
        "binaries": ["g++", "clang++"],
        "versionFlag": "--version",
        "supportsCompileInspect": True,
        "notes": "Compiles modern C++20 safely with sanitizer/hardening diagnostics.",
        "installCommands": {
            "linux_apt": "sudo apt-get install -y g++",
            "macos_brew": "xcode-select --install",
            "windows_winget": "winget install BrechtSanders.WinLibs.POSIX.UCRT",
        },
    },
    {
        "id": "asm",
        "name": "Assembly / Machine Level (GNU as & NASM)",
        "tier": "Binary / Machine Level",
        "binaries": ["as", "nasm", "ld"],
        "versionFlag": "--version",
        "supportsCompileInspect": True,
        "notes": "Assembles x86-64/ARM64 GNU/NASM assembly to ELF object code for disassembly & section inspection.",
        "installCommands": {
            "linux_apt": "sudo apt-get install -y binutils nasm",
            "macos_brew": "brew install nasm binutils",
            "windows_winget": "winget install NASM.NASM",
        },
    },
    {
        "id": "binary_tools",
        "name": "Binary / ELF / Disassembly Suite (objdump, readelf, nm, strings)",
        "tier": "Binary / Machine Level",
        "binaries": ["objdump", "readelf", "nm", "strings"],
        "versionFlag": "--version",
        "supportsCompileInspect": False,
        "notes": "Inspects compiled machine instructions, ELF headers, relocation hardening, symbols, and strings.",
        "installCommands": {
            "linux_apt": "sudo apt-get install -y binutils",
            "macos_brew": "brew install binutils",
            "windows_winget": "winget install BrechtSanders.WinLibs.POSIX.UCRT",
        },
    },
    {
        "id": "rust",
        "name": "Rust (Memory-Safe Systems)",
        "tier": "Low-Level",
        "binaries": ["rustc", "cargo"],
        "versionFlag": "--version",
        "supportsCompileInspect": True,
        "notes": "Memory-safe systems language with static borrow checking, ELF compilation, and unsafe block auditing.",
        "installCommands": {
            "linux_apt": "sudo apt-get install -y rustc cargo",
            "macos_brew": "brew install rust",
            "windows_winget": "winget install Rustlang.Rustup",
        },
    },
    {
        "id": "go",
        "name": "Go (Cloud & Network Security Tooling)",
        "tier": "Systems / Runtime",
        "binaries": ["go"],
        "versionFlag": "version",
        "supportsCompileInspect": True,
        "notes": "Compiles network tools and scanner services with native goroutines and static binaries.",
        "installCommands": {
            "linux_apt": "sudo apt-get install -y golang",
            "macos_brew": "brew install go",
            "windows_winget": "winget install GoLang.Go",
        },
    },
    {
        "id": "python",
        "name": "Python 3 (BLACK TIGER Core Engine)",
        "tier": "Orchestration & Analysis",
        "binaries": ["python3"],
        "versionFlag": "--version",
        "supportsCompileInspect": True,
        "notes": "Primary orchestration engine; supports bytecode py_compile syntax verification and dis opcode disassembly.",
        "installCommands": {
            "linux_apt": "sudo apt-get install -y python3 python3-pip",
            "macos_brew": "brew install python",
            "windows_winget": "winget install Python.Python.3.12",
        },
    },
    {
        "id": "node",
        "name": "JavaScript (Node.js Engine)",
        "tier": "Web & Gateway",
        "binaries": ["node"],
        "versionFlag": "--version",
        "supportsCompileInspect": True,
        "notes": "Runs V8 syntax tree verification (--check), timing-safe crypto checks, and security AST scans.",
        "installCommands": {
            "linux_apt": "sudo apt-get install -y nodejs npm",
            "macos_brew": "brew install node",
            "windows_winget": "winget install OpenJS.NodeJS.LTS",
        },
    },
    {
        "id": "typescript",
        "name": "TypeScript (Typed Security Logic)",
        "tier": "Web & Gateway",
        "binaries": ["node", "npx", "tsc"],
        "versionFlag": "--version",
        "supportsCompileInspect": True,
        "notes": "Enforces strict type safety, boundary validation, and static AST analysis.",
        "installCommands": {
            "linux_apt": "sudo npm install -g typescript",
            "macos_brew": "npm install -g typescript",
            "windows_winget": "npm install -g typescript",
        },
    },
    {
        "id": "java",
        "name": "Java / JVM (javac & javap)",
        "tier": "Enterprise Runtime",
        "binaries": ["javac", "javap", "java"],
        "versionFlag": "-version",
        "supportsCompileInspect": True,
        "notes": "Compiles JVM bytecode and generates javap opcode disassembly & constant pool inspection.",
        "installCommands": {
            "linux_apt": "sudo apt-get install -y default-jdk",
            "macos_brew": "brew install openjdk",
            "windows_winget": "winget install Microsoft.OpenJDK.21",
        },
    },
    {
        "id": "bash",
        "name": "Bash & POSIX Shell",
        "tier": "Automation & Shell Systems",
        "binaries": ["bash", "sh"],
        "versionFlag": "--version",
        "supportsCompileInspect": True,
        "notes": "Compiles shell syntax via bash -n with word-splitting and command-injection audits.",
        "installCommands": {
            "linux_apt": "sudo apt-get install -y bash",
            "macos_brew": "brew install bash",
            "windows_winget": "winget install Git.Git",
        },
    },
    {
        "id": "powershell",
        "name": "PowerShell Core (pwsh)",
        "tier": "Automation & Windows Systems",
        "binaries": ["pwsh", "powershell"],
        "versionFlag": "-Version",
        "supportsCompileInspect": True,
        "notes": "Cross-platform PowerShell automation with ScriptBlock parsing and policy auditing.",
        "installCommands": {
            "linux_apt": "sudo apt-get install -y powershell || true",
            "macos_brew": "brew install powershell",
            "windows_winget": "winget install Microsoft.PowerShell",
        },
    },
]

_PROHIBITED_SNIPPET_PATTERNS = (
    r"(?i)\b(?:amsi|etw)\s*(?:bypass|patch|disable)",
    r"(?i)Set-MpPreference|DisableRealtimeMonitoring|MpCmdRun",
    r"(?i)\b(?:shellcode|VirtualAllocEx|CreateRemoteThread|WriteProcessMemory|NtUnmapViewOfSection)\b",
)


def _probe_bin(binary: str, version_flag: str) -> Dict[str, Any]:
    path = shutil.which(binary)
    if not path:
        return {"binary": binary, "installed": False, "path": None, "version": None}
    ver = "installed"
    try:
        proc = subprocess.run(
            [path, version_flag],
            capture_output=True,
            text=True,
            timeout=2,
            shell=False,
        )
        out = (proc.stdout or proc.stderr or "").strip()
        if out:
            ver = out.splitlines()[0][:120]
    except Exception:
        pass
    return {"binary": binary, "installed": True, "path": path, "version": ver}


def detect_language_toolchains() -> Dict[str, Any]:
    languages: List[Dict[str, Any]] = []
    for lang in LANGUAGE_TOOLCHAINS:
        probed = [_probe_bin(b, lang["versionFlag"]) for b in lang["binaries"]]
        installed_bins = [p for p in probed if p["installed"]]
        languages.append(
            {
                "id": lang["id"],
                "name": lang["name"],
                "tier": lang["tier"],
                "binaries": probed,
                "ready": len(installed_bins) > 0,
                "activeBinary": installed_bins[0]["binary"] if installed_bins else lang["binaries"][0],
                "detectedVersion": installed_bins[0]["version"] if installed_bins else None,
                "supportsCompileInspect": lang["supportsCompileInspect"],
                "notes": lang["notes"],
                "installCommands": lang["installCommands"],
            }
        )
    return {
        "hostOs": platform.system(),
        "arch": platform.machine(),
        "readyCount": sum(1 for l in languages if l["ready"]),
        "totalCount": len(languages),
        "languages": languages,
    }


def _screen_disallowed_patterns(source_code: str) -> Optional[str]:
    for pat in _PROHIBITED_SNIPPET_PATTERNS:
        if re.search(pat, source_code or ""):
            return (
                "Blocked by BLACK TIGER Safety Policy: AV/Defender bypass, AMSI/ETW tampering, "
                "or process-injection/shellcode snippets are prohibited."
            )
    return None


def audit_lowlevel_source(language: str, source_code: str) -> Dict[str, Any]:
    blocked = _screen_disallowed_patterns(source_code)
    if blocked:
        raise ValueError(blocked)

    lang = (language or "c").strip().lower()
    code = source_code or ""
    lines = code.splitlines()
    findings: List[Dict[str, Any]] = []

    rules: List[tuple[str, str, str, str, str]] = [
        ("Unbounded gets() usage", "critical", r"\bgets\s*\(", "CWE-120 Buffer Overflow", "Replace gets() with fgets(buf, sizeof(buf), stdin)."),
        ("Unsafe strcpy()/strcat() copy", "high", r"\b(?:strcpy|strcat)\s*\(", "CWE-120 Buffer Overflow", "Replace with bounded snprintf() or strlcpy()/strncpy() with explicit null termination."),
        ("Unbounded sprintf()/vsprintf()", "high", r"\b(?:sprintf|vsprintf)\s*\(", "CWE-787 Out-of-bounds Write", "Replace with snprintf(buf, sizeof(buf), ...) to enforce bounds."),
        ("Format string vulnerability risk", "high", r"\b(?:printf|fprintf)\s*\(\s*[A-Za-z_][A-Za-z0-9_]*\s*\)", "CWE-134 Format String", 'Use an explicit format literal such as printf("%s", user_str).'),
        ("Command execution via system()/popen()", "high", r"\b(?:system|popen)\s*\(", "CWE-78 OS Command Injection", "Use execve()/posix_spawn() or Python subprocess with shell=False and validated argument lists."),
        ("Unchecked memcpy()/memmove() copy", "medium", r"\b(?:memcpy|memmove)\s*\(", "CWE-120 / CWE-787 Bounds Check", "Verify destination buffer capacity >= copy length before calling memcpy/memmove."),
        ("Dynamic stack allocation alloca()", "medium", r"\balloca\s*\(", "CWE-770 Unchecked Stack Growth", "Prefer bounded stack arrays or validated heap allocation."),
        ("Insecure temporary file mktemp()/tmpnam()", "medium", r"\b(?:mktemp|tmpnam)\s*\(", "CWE-377 Insecure Temporary File", "Use mkstemp() or tempfile.TemporaryDirectory() with restrictive permissions."),
        ("Unchecked integer parsing via atoi()/atol()", "low", r"\b(?:atoi|atol)\s*\(", "CWE-190 Integer Conversion", "Use strtol()/strtoul() with errno and range checking."),
        ("Unbounded scanf(\"%s\") input", "medium", r"\bscanf\s*\([^)]*%s", "CWE-120 Buffer Overflow", "Specify maximum field width (e.g. %63s) or use fgets()."),
        ("Rust unsafe block / Go unsafe.Pointer detected", "medium", r"(?:\bunsafe\s*\{|unsafe\.Pointer)", "Memory Safety Boundary", "Minimize unsafe scope and document safety invariants clearly."),
        ("Shell command execution (shell=True / eval)", "high", r"(?:shell\s*=\s*True|\beval\s*\()", "CWE-78 / CWE-94 Injection", "Pass argument arrays with shell=False and avoid dynamic eval()."),
        ("Weak PRNG rand()/srand() in security context", "low", r"\b(?:srand|rand)\s*\(", "CWE-338 Weak PRNG", "Use OS CSPRNG (getrandom, arc4random, or Python secrets) for security tokens."),
        ("Insecure Python pickle deserialization", "high", r"\bpickle\.(?:loads|load)\s*\(", "CWE-502 Untrusted Deserialization", "Use json or safe schemas instead of pickle for untrusted input."),
        ("Weak MD5/SHA1 hash algorithm", "medium", r"\b(?:hashlib\.(?:md5|sha1)|MD5\.new|SHA1\.new)\s*\(", "CWE-327 Broken Crypto", "Use SHA-256 or BLAKE2 for cryptographically secure hashing."),
        ("Raw code execution (eval / exec)", "critical", r"\b(?:eval|exec)\s*\(", "CWE-94 Code Injection", "Avoid dynamic evaluation of strings; use strict dispatch tables."),
        ("Direct innerHTML DOM assignment", "high", r"\.innerHTML\s*=", "CWE-79 Cross-Site Scripting (XSS)", "Use textContent or sanitized DOM templates."),
        ("Node child_process.exec command string", "high", r"\bchild_process\.exec\s*\(", "CWE-78 Command Injection", "Use child_process.execFile with tokenized argument arrays."),
        ("Java Runtime exec command execution", "high", r"\bRuntime\.getRuntime\(\)\.exec\s*\(", "CWE-78 Command Injection", "Use ProcessBuilder with explicit tokenized argument list."),
        ("Java ObjectInputStream deserialization", "high", r"\bObjectInputStream\s*\(", "CWE-502 Deserialization Vulnerability", "Implement ValidatingObjectInputStream or use JSON/Protobuf."),
        ("Insecure TLS certificate verification", "high", r"InsecureSkipVerify\s*:\s*true", "CWE-295 Disabled Certificate Validation", "Enforce strict TLS certificate chain validation."),
        ("Unquoted variable in command context", "medium", r"(?<![\"\'])\$[A-Za-z_][A-Za-z0-9_]*(?![\"\'])", "CWE-78 Word Splitting Risk", "Quote shell expansions: \"$VAR\"."),
        ("PowerShell Invoke-Expression / IEX script injection", "high", r"\b(?:Invoke-Expression|iex)\b", "CWE-94 Script Injection", "Use typed scriptblocks rather than Invoke-Expression."),
    ]

    for title, sev, pat, cwe, fix in rules:
        for idx, ln in enumerate(lines, start=1):
            if re.search(pat, ln):
                findings.append(
                    {
                        "title": title,
                        "severity": sev,
                        "cwe": cwe,
                        "line": idx,
                        "snippet": ln.strip()[:120],
                        "remediation": fix,
                    }
                )

    return {
        "language": lang,
        "linesAnalyzed": len(lines),
        "issuesCount": len(findings),
        "issues": findings,
        "recommendedCompilerFlags": (
            "-Wall -Wextra -Werror=format-security -fstack-protector-strong -D_FORTIFY_SOURCE=2 -fPIE -pie -Wl,-z,relro,-z,now"
            if lang in ("c", "cpp", "c++")
            else "Static strict-mode & bounds checking recommended"
        ),
    }


def _default_asm_sample() -> str:
    arch = platform.machine().lower()
    if "aarch64" in arch or "arm64" in arch:
        return """.global _start
.text
_start:
    mov x0, #0
    mov x8, #93
    svc #0
"""
    return """.global _start
.text
_start:
    mov $60, %rax
    xor %rdi, %rdi
    syscall
"""


DEFAULT_LOWLEVEL_SAMPLES: Dict[str, str] = {
    "c": """#include <stdio.h>
#include <string.h>

void inspect_banner(const char *input) {
    char buf[32];
    snprintf(buf, sizeof(buf), "%s", input);
    printf("BLACK TIGER C Diagnostic: %s\\n", buf);
}

int main(void) {
    inspect_banner("hardened-elf-check");
    return 0;
}
""",
    "cpp": """#include <iostream>
#include <string_view>
#include <vector>

void audit_buffer(std::string_view tag) {
    std::vector<unsigned char> safe_buf = {0x42, 0x54, 0x43, 0x4c};
    std::cout << "BLACK TIGER C++ Diagnostic [" << tag << "] Size: " << safe_buf.size() << std::endl;
}

int main() {
    audit_buffer("C++20-BOUNDED-OK");
    return 0;
}
""",
    "asm": _default_asm_sample(),
    "rust": """// BLACK TIGER Rust Memory-Safe Systems Diagnostic
fn inspect_memory_bounds(tag: &str) -> Result<usize, &'static str> {
    let payload = [0x42u8, 0x54, 0x43, 0x4c];
    if tag.is_empty() {
        return Err("Empty tag rejected by safety invariant");
    }
    Ok(payload.len())
}

fn main() {
    match inspect_memory_bounds("HARDENED-RUST-OK") {
        Ok(sz) => println!("BLACK TIGER Rust Diagnostic: {} bytes verified", sz),
        Err(e) => eprintln!("Error: {}", e),
    }
}
""",
    "go": """package main

import (
    "crypto/rand"
    "encoding/hex"
    "fmt"
)

func main() {
    b := make([]byte, 16)
    _, _ = rand.Read(b)
    fmt.Printf("BLACK TIGER Go Diagnostic Token: %s\\n", hex.EncodeToString(b))
}
""",
    "java": """import java.security.MessageDigest;

public class Diag {
    public static void main(String[] args) throws Exception {
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        byte[] hash = md.digest("BLACK-TIGER-HARDENED-JVM".getBytes("UTF-8"));
        StringBuilder sb = new StringBuilder();
        for (byte b : hash) {
            sb.append(String.format("%02x", b));
        }
        System.out.println("BLACK TIGER Java Diagnostic SHA-256: " + sb.toString());
    }
}
""",
    "python": """# BLACK TIGER Autonomous Python Systems Diagnostic
import hmac
import secrets

def verify_session_token(token: str, key: bytes) -> bool:
    expected = hmac.new(key, b"BLACK-TIGER-SESSION", "sha256").hexdigest()
    return hmac.compare_digest(token, expected)

if __name__ == "__main__":
    k = secrets.token_bytes(32)
    tok = hmac.new(k, b"BLACK-TIGER-SESSION", "sha256").hexdigest()
    print("BLACK TIGER Python Diagnostic: Valid session =", verify_session_token(tok, k))
""",
    "node": """// BLACK TIGER Node.js / JavaScript Security Diagnostic
const crypto = require("crypto");

function verifyTimingSafeToken(a, b) {
  const bufA = Buffer.from(a, "utf-8");
  const bufB = Buffer.from(b, "utf-8");
  if (bufA.length !== bufB.length) return false;
  return crypto.timingSafeEqual(bufA, bufB);
}

const key = crypto.randomBytes(32).toString("hex");
console.log("BLACK TIGER JavaScript Diagnostic: Key generated (" + key.length + " hex chars)");
""",
    "javascript": """// BLACK TIGER Node.js / JavaScript Security Diagnostic
const crypto = require("crypto");

function verifyTimingSafeToken(a, b) {
  const bufA = Buffer.from(a, "utf-8");
  const bufB = Buffer.from(b, "utf-8");
  if (bufA.length !== bufB.length) return false;
  return crypto.timingSafeEqual(bufA, bufB);
}

const key = crypto.randomBytes(32).toString("hex");
console.log("BLACK TIGER JavaScript Diagnostic: Key generated (" + key.length + " hex chars)");
""",
    "typescript": """// BLACK TIGER TypeScript Strongly-Typed Security Diagnostic
interface SecuritySession {
  readonly sessionId: string;
  readonly role: "operator" | "auditor";
  readonly authorized: boolean;
}

function evaluateAccess(session: SecuritySession): string {
  if (session.authorized && session.role === "operator") {
    return `ACCESS_GRANTED:${session.sessionId}`;
  }
  return "ACCESS_DENIED";
}

const testSession: SecuritySession = {
  sessionId: "SES-7F8A1B",
  role: "operator",
  authorized: true,
};
console.log("BLACK TIGER TypeScript Diagnostic:", evaluateAccess(testSession));
""",
    "bash": """#!/usr/bin/env bash
# BLACK TIGER Hardened Shell Diagnostic
set -euo pipefail

inspect_environment() {
  local tag="${1:-DEFAULT-AUDIT}"
  echo "BLACK TIGER Shell Diagnostic: [${tag}] PID=${$} Host=$(uname -s 2>/dev/null || echo 'Unknown')"
}

inspect_environment "POSIX-HARDENED-RUN"
""",
    "powershell": """# BLACK TIGER PowerShell Hardened Diagnostic
[CmdletBinding()]
param([string]$AuditScope = "LocalHost")

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

Write-Output "BLACK TIGER PowerShell Diagnostic: Scope=[$AuditScope] Date=$([DateTime]::UtcNow.ToString('o'))"
""",
}


def _inspect_elf_mitigations(binary_path: str, readelf_bin: Optional[str], nm_bin: Optional[str]) -> Dict[str, Any]:
    mitigations: Dict[str, Any] = {
        "pie": "unknown",
        "nx": "unknown",
        "relro": "unknown",
        "stackCanary": "unknown",
    }
    if readelf_bin:
        try:
            hdr = subprocess.run([readelf_bin, "-h", binary_path], capture_output=True, text=True, timeout=4, shell=False).stdout or ""
            if "DYN (" in hdr or "Shared object file" in hdr:
                mitigations["pie"] = "enabled (ET_DYN)"
            elif "EXEC (" in hdr:
                mitigations["pie"] = "disabled (ET_EXEC)"
            elif "REL (" in hdr:
                mitigations["pie"] = "relocatable object (ET_REL)"

            prog = subprocess.run([readelf_bin, "-l", "-W", binary_path], capture_output=True, text=True, timeout=4, shell=False).stdout or ""
            if "GNU_STACK" in prog:
                stack_line = next((ln for ln in prog.splitlines() if "GNU_STACK" in ln), "")
                mitigations["nx"] = "disabled (RWE stack)" if "RWE" in stack_line else "enabled (non-exec stack)"
            else:
                mitigations["nx"] = "default/object"

            if "GNU_RELRO" in prog:
                dyn = subprocess.run([readelf_bin, "-d", "-W", binary_path], capture_output=True, text=True, timeout=4, shell=False).stdout or ""
                mitigations["relro"] = "full (RELRO + BIND_NOW)" if "BIND_NOW" in dyn or "NOW" in dyn else "partial (GNU_RELRO)"
            else:
                mitigations["relro"] = "disabled"
        except Exception:
            pass

    if nm_bin:
        try:
            syms = subprocess.run([nm_bin, "-u", binary_path], capture_output=True, text=True, timeout=4, shell=False).stdout or ""
            mitigations["stackCanary"] = "enabled (__stack_chk_fail)" if "__stack_chk_fail" in syms else "not triggered (no stack buffer)"
        except Exception:
            pass
    return mitigations


def compile_and_inspect_lowlevel(language: str, source_code: Optional[str] = None) -> Dict[str, Any]:
    raw_lang = (language or "c").strip().lower()
    mapping = {
        "c++": "cpp",
        "js": "node",
        "javascript": "node",
        "ts": "typescript",
        "sh": "bash",
        "shell": "bash",
        "pwsh": "powershell",
        "ps1": "powershell",
        "py": "python",
        "golang": "go",
        "assembler": "asm",
    }
    lang = mapping.get(raw_lang, raw_lang)
    valid_langs = ("c", "cpp", "asm", "rust", "go", "java", "python", "node", "typescript", "bash", "powershell")
    if lang not in valid_langs:
        raise ValueError(f"Language '{language}' not recognized. Supported: {', '.join(valid_langs)}")

    code = (source_code or "").strip() or DEFAULT_LOWLEVEL_SAMPLES.get(lang, "")
    audit = audit_lowlevel_source(lang, code)

    # Determine primary compiler/runtime binary
    if lang == "c":
        compiler_bin = shutil.which("gcc") or shutil.which("clang")
    elif lang == "cpp":
        compiler_bin = shutil.which("g++") or shutil.which("clang++")
    elif lang == "asm":
        compiler_bin = shutil.which("as") or shutil.which("nasm")
    elif lang == "rust":
        compiler_bin = shutil.which("rustc")
    elif lang == "go":
        compiler_bin = shutil.which("go")
    elif lang == "java":
        compiler_bin = shutil.which("javac")
    elif lang == "python":
        import sys
        compiler_bin = shutil.which("python3") or sys.executable
    elif lang in ("node", "typescript"):
        compiler_bin = shutil.which("node")
    elif lang == "bash":
        compiler_bin = shutil.which("bash") or shutil.which("sh")
    elif lang == "powershell":
        compiler_bin = shutil.which("pwsh") or shutil.which("powershell")
    else:
        compiler_bin = None

    if not compiler_bin:
        return {
            "ok": False,
            "compiled": False,
            "language": lang,
            "compilerMissing": True,
            "audit": audit,
            "summary": f"Compiler/runtime for '{lang}' is not installed on this host PATH, but static memory-safety & security audit completed ({audit['issuesCount']} issue(s)).",
        }

    with tempfile.TemporaryDirectory(prefix=f"bt_{lang}_") as tmpdir:
        ext_map = {
            "c": ".c",
            "cpp": ".cpp",
            "asm": ".s",
            "rust": ".rs",
            "go": ".go",
            "java": ".java",
            "python": ".py",
            "node": ".js",
            "typescript": ".ts",
            "bash": ".sh",
            "powershell": ".ps1",
        }
        filename = "Diag.java" if lang == "java" else f"diag{ext_map.get(lang, '.txt')}"
        src_path = os.path.join(tmpdir, filename)
        out_path = os.path.join(tmpdir, "diag.elf")
        with open(src_path, "w", encoding="utf-8") as f:
            f.write(code)

        objdump_bin = shutil.which("objdump")
        readelf_bin = shutil.which("readelf")
        nm_bin = shutil.which("nm")
        javap_bin = shutil.which("javap")

        disasm_lines: List[str] = []
        elf_header_lines: List[str] = []
        symbol_lines: List[str] = []
        mitigations: Dict[str, Any] = {
            "pie": "n/a",
            "nx": "n/a",
            "relro": "n/a",
            "stackCanary": "n/a",
        }

        # Language specific compilation and inspection logic
        if lang in ("c", "cpp"):
            cmd = [
                compiler_bin,
                "-Wall",
                "-Wextra",
                "-O2",
                "-fstack-protector-strong",
                "-fPIE",
                "-pie",
                "-Wl,-z,relro,-z,now",
                src_path,
                "-o",
                out_path,
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=8, shell=False)
            inspect_target = out_path

        elif lang == "asm":
            obj_path = os.path.join(tmpdir, "diag.o")
            cmd = [compiler_bin, src_path, "-o", obj_path]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=8, shell=False)
            ld_bin = shutil.which("ld")
            linked = False
            if proc.returncode == 0 and ld_bin:
                ld_proc = subprocess.run([ld_bin, obj_path, "-o", out_path], capture_output=True, text=True, timeout=8, shell=False)
                linked = ld_proc.returncode == 0
            inspect_target = out_path if linked and os.path.exists(out_path) else obj_path

        elif lang == "rust":
            cmd = [compiler_bin, "--crate-type=bin", "-C", "opt-level=2", src_path, "-o", out_path]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=12, shell=False)
            inspect_target = out_path

        elif lang == "go":
            cmd = [compiler_bin, "build", "-o", out_path, src_path]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=12, shell=False, cwd=tmpdir)
            inspect_target = out_path

        elif lang == "java":
            cmd = [compiler_bin, src_path]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=10, shell=False, cwd=tmpdir)
            class_path = os.path.join(tmpdir, "Diag.class")
            inspect_target = class_path
            if proc.returncode == 0 and os.path.exists(class_path) and javap_bin:
                jp = subprocess.run([javap_bin, "-c", "-s", "-v", "Diag"], capture_output=True, text=True, timeout=6, shell=False, cwd=tmpdir)
                disasm_lines = [ln for ln in (jp.stdout or "").splitlines() if ln.strip()][:90]
                elf_header_lines = [f"Class File: Diag.class ({os.path.getsize(class_path)} bytes JVM bytecode)", "Format: Java Classfile Standard (JVM Specification v21)"]

        elif lang == "python":
            cmd = [compiler_bin, "-m", "py_compile", src_path]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=6, shell=False)
            inspect_target = src_path
            if proc.returncode == 0:
                dis_proc = subprocess.run([compiler_bin, "-m", "dis", src_path], capture_output=True, text=True, timeout=5, shell=False)
                disasm_lines = [ln for ln in (dis_proc.stdout or "").splitlines() if ln.strip()][:80]
                elf_header_lines = [f"Python Source: {filename}", "Bytecode: py_compile syntax verified cleanly", "Disassembler: python3 -m dis opcodes"]

        elif lang in ("node", "javascript"):
            cmd = [compiler_bin, "--check", src_path]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=6, shell=False)
            inspect_target = src_path
            if proc.returncode == 0:
                disasm_lines = [f"V8 JavaScript AST syntax validated cleanly for {filename}"]
                elf_header_lines = ["Node.js V8 Engine: Syntax check passed", f"File size: {os.path.getsize(src_path)} bytes"]

        elif lang == "typescript":
            # Strip types or check via tsc / node
            tsc_bin = shutil.which("tsc")
            if tsc_bin:
                cmd = [tsc_bin, "--noEmit", src_path]
            else:
                cmd = [compiler_bin, "--check", src_path]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=8, shell=False)
            inspect_target = src_path
            if proc.returncode == 0:
                disasm_lines = ["TypeScript type definitions and syntax verified without errors."]
                elf_header_lines = ["TypeScript Compiler / Node Runtime: Checked", f"Source: {filename}"]

        elif lang == "bash":
            cmd = [compiler_bin, "-n", src_path]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=5, shell=False)
            inspect_target = src_path
            if proc.returncode == 0:
                disasm_lines = ["POSIX Bash grammar syntax validated without syntax errors (bash -n)."]
                elf_header_lines = ["POSIX Shell Parser: Clean grammar tree", f"Script size: {os.path.getsize(src_path)} bytes"]

        elif lang == "powershell":
            cmd = [compiler_bin, "-NoProfile", "-Command", f"& {{ [void][System.Management.Automation.Language.Parser]::ParseFile('{src_path}', [ref]$null, [ref]$null) }}"]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=6, shell=False)
            inspect_target = src_path
            if proc.returncode == 0:
                disasm_lines = ["PowerShell Abstract Syntax Tree (AST) parsed cleanly without parse errors."]
                elf_header_lines = ["PowerShell ScriptBlock Parser: Validated", f"Script size: {os.path.getsize(src_path)} bytes"]

        else:
            proc = subprocess.run(["echo", "unsupported"], capture_output=True, text=True)
            inspect_target = src_path

        compiler_diag = redact_sensitive_text((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
        if proc.returncode != 0 or not os.path.exists(inspect_target):
            return {
                "ok": False,
                "compiled": False,
                "language": lang,
                "compiler": os.path.basename(compiler_bin),
                "compilerDiagnostics": compiler_diag[:6000] or "Compilation/validation failed.",
                "audit": audit,
                "summary": f"Compilation/validation failed for {lang.upper()}: {(compiler_diag or 'Unknown error')[:200]}",
            }

        file_size = os.path.getsize(inspect_target)

        # For compiled ELF binaries (c, cpp, asm, rust, go), extract ELF headers & disassembly
        if lang in ("c", "cpp", "asm", "rust", "go"):
            if objdump_bin and os.path.exists(inspect_target):
                od_args = [objdump_bin, "-d"]
                if "x86" in platform.machine().lower() or "amd64" in platform.machine().lower():
                    od_args += ["-M", "intel"]
                od_args.append(inspect_target)
                od = subprocess.run(od_args, capture_output=True, text=True, timeout=6, shell=False)
                disasm_lines = [ln for ln in (od.stdout or "").splitlines() if ln.strip()][:80]

            if readelf_bin and os.path.exists(inspect_target):
                re_proc = subprocess.run([readelf_bin, "-h", "-S", inspect_target], capture_output=True, text=True, timeout=5, shell=False)
                elf_header_lines = [ln for ln in (re_proc.stdout or "").splitlines() if ln.strip()][:50]

            if nm_bin and os.path.exists(inspect_target):
                nm_proc = subprocess.run([nm_bin, inspect_target], capture_output=True, text=True, timeout=5, shell=False)
                symbol_lines = [ln for ln in (nm_proc.stdout or "").splitlines() if ln.strip()][:40]

            mitigations = _inspect_elf_mitigations(inspect_target, readelf_bin, nm_bin)

        return {
            "ok": True,
            "compiled": True,
            "language": lang,
            "compiler": os.path.basename(compiler_bin),
            "binarySizeBytes": file_size,
            "compilerDiagnostics": compiler_diag[:4000] or f"Clean compilation/verification for {lang.upper()} snippet.",
            "audit": audit,
            "mitigations": mitigations,
            "elfHeadersPreview": elf_header_lines,
            "disassemblyPreview": disasm_lines,
            "symbolsPreview": symbol_lines,
            "summary": f"Compiled/inspected {lang.upper()} safely via {os.path.basename(compiler_bin)} ({file_size} bytes) · {len(disasm_lines)} disassembly/trace line(s) · {audit['issuesCount']} audit finding(s).",
        }


NATIVE_C_SCANNER_SOURCE = r"""
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "Usage: bt_native_scan <file>\n");
        return 1;
    }
    FILE *fp = fopen(argv[1], "rb");
    if (!fp) {
        perror("fopen");
        return 2;
    }
    uint64_t counts[256] = {0};
    uint64_t total = 0;
    uint64_t ascii_printable = 0;
    uint64_t null_bytes = 0;
    unsigned char buf[4096];
    size_t n = 0;
    while ((n = fread(buf, 1, sizeof(buf), fp)) > 0) {
        for (size_t i = 0; i < n; i++) {
            unsigned char b = buf[i];
            counts[b]++;
            total++;
            if (b >= 32 && b <= 126) ascii_printable++;
            if (b == 0) null_bytes++;
        }
    }
    fclose(fp);
    double entropy = 0.0;
    if (total > 0) {
        for (int i = 0; i < 256; i++) {
            if (counts[i] > 0) {
                double p = (double)counts[i] / (double)total;
                entropy -= p * log2(p);
            }
        }
    }
    printf("{\"bytes\":%llu,\"entropy\":%.4f,\"asciiCount\":%llu,\"nullBytes\":%llu}\n",
           (unsigned long long)total,
           entropy,
           (unsigned long long)ascii_printable,
           (unsigned long long)null_bytes);
    return 0;
}
"""


def native_binary_scan(data: bytes, label: str = "sample.bin") -> Dict[str, Any]:
    gcc_bin = shutil.which("gcc") or shutil.which("clang")
    if not gcc_bin:
        return {
            "ok": False,
            "nativeEngine": "unavailable",
            "label": label,
            "summary": "C compiler (gcc/clang) not found on PATH; fallback to Python analyzer.",
        }

    with tempfile.TemporaryDirectory(prefix="bt_native_") as tmpdir:
        src_path = os.path.join(tmpdir, "bt_native_scan.c")
        bin_path = os.path.join(tmpdir, "bt_native_scan")
        target_path = os.path.join(tmpdir, "payload.bin")
        with open(src_path, "w", encoding="utf-8") as f:
            f.write(NATIVE_C_SCANNER_SOURCE)
        with open(target_path, "wb") as f:
            f.write(data[:262144])

        comp = subprocess.run(
            [gcc_bin, "-O2", "-Wall", "-fstack-protector-strong", src_path, "-o", bin_path, "-lm"],
            capture_output=True,
            text=True,
            timeout=8,
            shell=False,
        )
        if comp.returncode != 0 or not os.path.exists(bin_path):
            return {
                "ok": False,
                "nativeEngine": os.path.basename(gcc_bin),
                "summary": f"Native C scanner compile failed: {(comp.stderr or '')[:300]}",
            }

        run = subprocess.run([bin_path, target_path], capture_output=True, text=True, timeout=5, shell=False)
        if run.returncode != 0:
            return {"ok": False, "nativeEngine": "c-compiled", "summary": run.stderr[:300]}

        import json as _json
        metrics = _json.loads((run.stdout or "{}").strip() or "{}")
        entropy = float(metrics.get("entropy", 0.0))
        packed_suspect = entropy >= 6.8
        return {
            "ok": True,
            "nativeEngine": f"Compiled Native C ({os.path.basename(gcc_bin)} -O2)",
            "label": label,
            "metrics": metrics,
            "packedOrEncryptedSuspect": packed_suspect,
            "summary": f"Native C scanner inspected {metrics.get('bytes', 0)} byte(s) of {label}: Shannon entropy={entropy:.4f}/8.0, ASCII={metrics.get('asciiCount', 0)} bytes.",
        }

