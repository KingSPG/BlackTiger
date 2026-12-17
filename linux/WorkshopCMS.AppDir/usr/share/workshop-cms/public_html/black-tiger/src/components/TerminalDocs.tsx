import React, { useMemo, useState } from 'react';
import {
  BookOpen,
  Building2,
  Check,
  Code2,
  Copy,
  GitBranch,
  KeyRound,
  Lock,
  Play,
  Search,
  Shield,
  ShieldAlert,
  Terminal as TerminalIcon,
  Wrench,
  Zap,
} from 'lucide-react';
import type { OperationalMode } from '../types/blacktiger';

interface TerminalDocsProps {
  mode: OperationalMode;
  onRunInTerminal: (command: string) => Promise<void>;
  onOpenSection: (sectionId: string) => void;
}

interface CommandDocEntry {
  command: string;
  category:
    | 'Autonomous AI'
    | 'Enterprise & Compliance'
    | 'System & Host'
    | 'Security & Recon'
    | 'Malware & Binary'
    | 'Low-Level Languages'
    | 'GitHub & Software'
    | 'AI & Reports';
  modes: 'Both Modes' | 'Security Mode' | 'Hacking Mode';
  summary: string;
  howItWorks: string;
  example: string;
}

const COMMAND_DOCS: CommandDocEntry[] = [
  {
    command: 'bt auto defend',
    category: 'Autonomous AI',
    modes: 'Security Mode',
    summary: 'Executes a multi-stage automated defensive cascade across host, ports, SBOM, secrets, and compliance readiness.',
    howItWorks:
      'Chains system.inspect_host, system.health_audit, system.port_baseline, vuln.sbom_scanner, secret.repo_scanner, and prepares an approval-gated remediation plan without auto-modifying the host.',
    example: 'bt auto defend',
  },
  {
    command: 'bt auto recon --target <HOST> --scope <SCOPE_ID>',
    category: 'Autonomous AI',
    modes: 'Hacking Mode',
    summary: 'Runs an autonomous, scope-enforced assessment sequence across DNS, passive HTTP headers, TLS, and API posture.',
    howItWorks:
      'Validates the Scope Gate first, then sequentially invokes network.scope_discovery, dns.recon_audit, web.passive_headers, and ssl.tls_inspector with live tactical telemetry.',
    example: 'bt auto recon --target https://example.com --scope SCOPE-LAB-DEFAULT',
  },
  {
    command: 'bt auto enterprise [--dataset <cloudtrail|okta|k8s|nginx>]',
    category: 'Autonomous AI',
    modes: 'Both Modes',
    summary: 'Runs an end-to-end enterprise telemetry hunt, DLP/PII leak scan, and multi-framework compliance audit.',
    howItWorks:
      'Chains enterprise.data_analyze, enterprise.dlp_inspect, and enterprise.compliance_audit (SOC 2, ISO 27001, NIST CSF, PCI-DSS, HIPAA) across high-volume corporate logs.',
    example: 'bt auto enterprise --dataset cloudtrail',
  },
  {
    command: 'bt threat hunt [--dataset <cloudtrail|okta|k8s|nginx>]',
    category: 'Autonomous AI',
    modes: 'Both Modes',
    summary: 'Correlates corporate CloudTrail, Okta SSO, Kubernetes audit, and edge gateway streams against MITRE ATT&CK TTPs.',
    howItWorks:
      'Extracts anomalous burst lines, suspicious external IPs, privilege escalation indicators, and maps each alert directly to MITRE ATT&CK mitigation controls.',
    example: 'bt threat hunt --dataset okta',
  },
  {
    command: 'bt provenance verify',
    category: 'Enterprise & Compliance',
    modes: 'Both Modes',
    summary: 'Verifies canonical authorship provenance, SHA-256 source Merkle root, and detects unauthorized brand/copyright rewrites.',
    howItWorks:
      'Computes SHA-256 digests across core modules, checks metadata.json and origin repo anchors (biswakosh/BLACK-TIGER), and validates the HMAC authorship signature.',
    example: 'bt provenance verify',
  },
  {
    command: 'bt shield status | bt shield audit | bt shield reseal',
    category: 'Enterprise & Compliance',
    modes: 'Both Modes',
    summary: 'Audits the Python encrypted source vault & auto-lockdown shield, or reseals authorized source hashes (Admin).',
    howItWorks:
      'Evaluates sealed_code_vault SHA-256 & HMAC integrity across core modules and automatically blocks tool/BTCL/AI execution if tampering or rebrand occurs.',
    example: 'bt shield status',
  },
  {
    command: 'bt heal status | bt heal modules | bt heal develop "<REQUIREMENT>" | bt heal run <MODULE>',
    category: 'Autonomous AI',
    modes: 'Both Modes',
    summary: 'Runs Python watchdog diagnostics, inspects offline/AI self-healing status, or synthesizes AST-sandboxed Python modules.',
    howItWorks:
      'Probes SQLite, Scope Gate, Native C engine, Origin Shield, and AI API connectivity; repairs deterministic issues locally and dispatches AI-assisted repairs or module builds when online.',
    example: 'bt heal status',
  },
  {
    command: 'bt license activate --name "<NAME>" --email "<EMAIL>"',
    category: 'Enterprise & Compliance',
    modes: 'Both Modes',
    summary: 'Issues and activates a cryptographically signed Free License Key bound to the canonical BLACK TIGER origin.',
    howItWorks:
      'Generates an HMAC-SHA256 signed BT-FREE license certificate linked to this instance ID and origin attribution notice.',
    example: 'bt license activate --name "Security Lead" --email "lead@corp.example"',
  },
  {
    command: 'bt update check',
    category: 'GitHub & Software',
    modes: 'Both Modes',
    summary: 'Queries upstream GitHub (biswakosh/BLACK-TIGER) for pushed commits and releases pending your requirement consent.',
    howItWorks:
      'Fetches latest commits/releases via api.github.com, matches them against your Update Requirement Profile, and waits for explicit accept/defer approval.',
    example: 'bt update check',
  },
  {
    command: 'bt release list | bt release manual',
    category: 'GitHub & Software',
    modes: 'Both Modes',
    summary: 'Displays multi-OS installer targets (Windows .exe, macOS .dmg, Linux .AppImage/.deb, Android .apk, iOS .ipa, Docker) or prints the open-source User Manual.',
    howItWorks:
      'Inspects /desktop/ installer manifests and USER_MANUAL.md with SHA-256 digests and links directly to https://github.com/biswakosh/BlackTiger.',
    example: 'bt release list',
  },
  {
    command: 'bt enterprise analyze --dataset <cloudtrail|okta|k8s|nginx>',
    category: 'Enterprise & Compliance',
    modes: 'Both Modes',
    summary: 'Analyzes large-scale company SIEM, IAM, Kubernetes, or edge reverse-proxy streams for attacker patterns.',
    howItWorks:
      'Executes Python regex + statistical IP profiling over enterprise log streams, calculates an aggregate Risk Score (0-100), and surfaces high-risk telemetry.',
    example: 'bt enterprise analyze --dataset k8s',
  },
  {
    command: 'bt enterprise dlp [--text <TEXT>]',
    category: 'Enterprise & Compliance',
    modes: 'Both Modes',
    summary: 'Scans corporate logs, configs, and exports for leaked PII, Luhn-verified payment cards, AWS keys, GitHub PATs, and JWTs.',
    howItWorks:
      'Runs `enterprise.dlp_inspect` with automatic secret masking and Luhn validation, mapping every violation to PCI-DSS, HIPAA, GDPR, and SOC 2 controls.',
    example: 'bt enterprise dlp',
  },
  {
    command: 'bt enterprise compliance [all|soc2|iso27001|nist|pci|hipaa]',
    category: 'Enterprise & Compliance',
    modes: 'Security Mode',
    summary: 'Evaluates live platform readiness across SOC 2 Type II, ISO/IEC 27001:2022, NIST CSF 2.0, PCI-DSS v4.0, and HIPAA.',
    howItWorks:
      'Aggregates open critical/high findings, active authorization scopes, read-only posture, remediation progress, and host hardening checks into pass/warn/fail scorecards.',
    example: 'bt enterprise compliance all',
  },
  {
    command: 'bt settings show | bt policy status',
    category: 'Enterprise & Compliance',
    modes: 'Both Modes',
    summary: 'Displays persisted enterprise governance settings, SSRF/Scope policy guardrails, rate limits, and DLP enforcement.',
    howItWorks:
      'Queries SQLite `platform_settings` to verify read-only defaults, SSRF guard state, audit log retention, and active compliance frameworks.',
    example: 'bt settings show',
  },
  {
    command: 'bt scope list | bt scope check <TARGET> --scope <SCOPE_ID>',
    category: 'Enterprise & Compliance',
    modes: 'Both Modes',
    summary: 'Lists authorized target scopes or pre-validates whether a host/URL is permitted by the backend Scope Gate & SSRF Guard.',
    howItWorks:
      'Evaluates scope target rules and SSRF IP rules strictly on the Python backend prior to dispatching any network module.',
    example: 'bt scope check https://example.com --scope SCOPE-LAB-DEFAULT',
  },
  {
    command: 'blacktiger --help',
    category: 'System & Host',
    modes: 'Both Modes',
    summary: 'Lists all structured BTCL v4.0 namespaces, syntax rules, and built-in autonomous workflows.',
    howItWorks:
      'Queries the Python BTCL parser directly and prints the full command dictionary without triggering any network or host modification.',
    example: 'blacktiger --help',
  },
  {
    command: 'bt system info | bt sys info',
    category: 'System & Host',
    modes: 'Both Modes',
    summary: 'Inspects enrolled host OS, kernel, CPU architecture, RAM usage, and network interfaces.',
    howItWorks:
      'Executes the read-only Python `system.inspect_host` module against local kernel/proc telemetry and logs an audit event.',
    example: 'bt system info',
  },
  {
    command: 'bt system health scan | bt sys hardening',
    category: 'System & Host',
    modes: 'Security Mode',
    summary: 'Runs a full read-only AI System Health & environment hardening audit.',
    howItWorks:
      'Checks environment secrets, disk/memory thresholds, privilege boundaries, and generates verified findings if misconfigurations exist.',
    example: 'bt system health scan',
  },
  {
    command: 'bt system ports | bt net ports | bt net baseline',
    category: 'System & Host',
    modes: 'Both Modes',
    summary: 'Audits local listening TCP/UDP sockets from `/proc/net/tcp` to detect wildcard (0.0.0.0) exposure.',
    howItWorks:
      'Reads kernel socket tables directly in Python (zero packet flooding) and surfaces exposed local services.',
    example: 'bt system ports',
  },
  {
    command: 'bt system processes | bt sys processes',
    category: 'System & Host',
    modes: 'Both Modes',
    summary: 'Inspects active host processes from `/proc` in read-only mode.',
    howItWorks:
      'Enumerates running PIDs, process names, and truncated command lines safely in Python without spawning privileged tools.',
    example: 'bt system processes',
  },
  {
    command: 'bt system env',
    category: 'System & Host',
    modes: 'Security Mode',
    summary: 'Audits runtime capabilities, compiler readiness, and boundary isolation checks.',
    howItWorks:
      'Combines Python environment checks with host binary availability without exposing secret values.',
    example: 'bt system env',
  },
  {
    command: 'bt web assess --target <URL> --scope <SCOPE_ID> | bt web headers ...',
    category: 'Security & Recon',
    modes: 'Both Modes',
    summary: 'Checks HTTP security headers (HSTS, CSP, X-Frame-Options, Referrer-Policy) and response posture.',
    howItWorks:
      'Passes through the SSRF Guard (blocking loopback/private metadata IPs) and verifies the Scope Gate before issuing a passive HTTP HEAD check.',
    example: 'bt web headers --target https://example.com --scope SCOPE-LAB-DEFAULT',
  },
  {
    command: 'bt ssl inspect --target <URL> --scope <SCOPE_ID> | bt web tls ...',
    category: 'Security & Recon',
    modes: 'Both Modes',
    summary: 'Inspects TLS protocol version, negotiated cipher suite, and certificate expiration.',
    howItWorks:
      'Validates target ownership in the active Authorization Scope, performs a Python TLS handshake, and logs findings for weak ciphers or expiring certificates.',
    example: 'bt ssl inspect --target https://example.com --scope SCOPE-LAB-DEFAULT',
  },
  {
    command: 'bt network discover --target <HOST> --scope <SCOPE_ID> | bt net discover ...',
    category: 'Security & Recon',
    modes: 'Hacking Mode',
    summary: 'Performs scope-authorized DNS & infrastructure node discovery.',
    howItWorks:
      'Resolves authorized domain records and bridges to Nmap/Subfinder when installed on desktop PATH, respecting rate limits.',
    example: 'bt network discover --target example.com --scope SCOPE-LAB-DEFAULT',
  },
  {
    command: 'bt dns recon --target <DOMAIN> --scope <SCOPE_ID> | bt web dns ...',
    category: 'Security & Recon',
    modes: 'Hacking Mode',
    summary: 'Audits passive DNS records, SPF/DMARC posture, and authorized subdomains.',
    howItWorks:
      'Combines Python DNS queries with optional Subfinder integration under the active scope.',
    example: 'bt dns recon --target example.com --scope SCOPE-LAB-DEFAULT',
  },
  {
    command: 'bt api analyze <SPEC_OR_URI>',
    category: 'Security & Recon',
    modes: 'Both Modes',
    summary: 'Audits OpenAPI/REST contracts for missing auth, CORS wildcards, BOLA vectors, and sensitive endpoints.',
    howItWorks:
      'Parses API specifications and maps missing rate-limit or authentication controls into structured findings.',
    example: 'bt api analyze api://sandbox-auth-v2',
  },
  {
    command: 'bt sbom scan <MANIFEST> | bt app scan <MANIFEST>',
    category: 'Security & Recon',
    modes: 'Security Mode',
    summary: 'Scans requirements.txt, package.json, or CycloneDX JSON for vulnerable dependencies and SAST issues.',
    howItWorks:
      'Checks package versions against Python vulnerability definitions and connects with pip-audit/Trivy when installed.',
    example: 'bt sbom scan requirements.txt',
  },
  {
    command: 'bt secret scan <FILE>',
    category: 'Security & Recon',
    modes: 'Security Mode',
    summary: 'Scans config/source lines for leaked AWS keys, GitHub tokens, and PEM keys.',
    howItWorks:
      'Applies regex + entropy inspection and automatically redacts matched secret values before writing findings or logs.',
    example: 'bt secret scan config.env',
  },
  {
    command: 'bt container audit <FILE>',
    category: 'Security & Recon',
    modes: 'Security Mode',
    summary: 'Audits Dockerfiles & Kubernetes manifests for root UID, :latest tags, privileged flags, and host socket mounts.',
    howItWorks:
      'Inspects container build/runtime manifests statically and connects with Trivy when available on desktop PATH.',
    example: 'bt container audit Dockerfile',
  },
  {
    command: 'bt cloud audit <POLICY> | bt wireless audit <SSID> | bt mobile audit <MANIFEST>',
    category: 'Security & Recon',
    modes: 'Both Modes',
    summary: 'Runs specialized posture audits across Cloud IAM, 802.11 Wireless profiles, and Android/iOS manifests.',
    howItWorks:
      'Evaluates configuration policies locally in Python and records confirmed findings with remediation guidance.',
    example: 'bt cloud audit aws-iam-policy',
  },
  {
    command: 'bt social audit <DOMAIN> | bt password audit <CANDIDATE> | bt password hashid <HASH>',
    category: 'Security & Recon',
    modes: 'Hacking Mode',
    summary: 'Audits SPF/DMARC anti-spoofing policies, NIST 800-63B password entropy, or identifies cryptographic hash/KDF formats.',
    howItWorks:
      'Evaluates email DNS auth posture, password length/entropy rules, or classifies hashes (Argon2id, bcrypt, SHA-512, SHA-256, MD5/NTLM) locally in Python.',
    example: 'bt password hashid $2b$12$examplebcryptstring0000000000000000000000',
  },
  {
    command: 'bt binary inspect <SAMPLE> | bt binary entropy <SAMPLE> | bt binary strings <SAMPLE>',
    category: 'Malware & Binary',
    modes: 'Hacking Mode',
    summary: 'Computes SHA-256/MD5, Shannon entropy, magic bytes, and printable ASCII indicators without execution.',
    howItWorks:
      'Performs purely static Python inspection on ELF/PE/Mach-O artifacts inside the isolated lab catalog.',
    example: 'bt binary inspect sample-beacon-sim.elf',
  },
  {
    command: 'bt binary native-scan <SAMPLE>',
    category: 'Malware & Binary',
    modes: 'Both Modes',
    summary: 'Compiles and runs BLACK TIGER’s hardened Native C (-O2 -fstack-protector-strong) byte-entropy scanner.',
    howItWorks:
      'Compiles `NATIVE_C_SCANNER_SOURCE` in an ephemeral sandbox via `gcc/clang`, runs native C log2 entropy & ASCII distribution math over raw binary bytes, and detects packed payloads.',
    example: 'bt binary native-scan sample-beacon-sim.elf',
  },
  {
    command: 'bt malware analyze --sandbox <SAMPLE>',
    category: 'Malware & Binary',
    modes: 'Both Modes',
    summary: 'Runs deterministic behavioral telemetry inside an isolated zero-network sandbox.',
    howItWorks:
      'Simulates syscall, file-write, and sinkholed DNS patterns safely and maps behavior to MITRE ATT&CK techniques.',
    example: 'bt malware analyze --sandbox sample-beacon-sim.elf',
  },
  {
    command: 'bt forensics triage <LOG> | bt protocol inspect <JWT> | bt crypto audit <CFG>',
    category: 'Malware & Binary',
    modes: 'Both Modes',
    summary: 'Extracts attacker IPs/IOCs from auth logs, decodes JWT/OAuth2 headers for alg:none flaws, or audits TLS/cipher policies.',
    howItWorks:
      'Runs deterministic Python parsers over forensic logs, protocol tokens, and cryptographic configuration strings.',
    example: 'bt forensics triage auth.log',
  },
  {
    command: 'bt payload test <PROBE> | bt exploit cve <BANNER>',
    category: 'Malware & Binary',
    modes: 'Hacking Mode',
    summary: 'Verifies WAF/SIEM canary signatures or maps service version banners to CVE/CVSS/KEV advisories.',
    howItWorks:
      'Checks canary injection strings against detection signatures and correlates banners to known remediation advisories without launching exploit payloads.',
    example: 'bt exploit cve "OpenSSH 8.9p1"',
  },
  {
    command: 'bt lang list',
    category: 'Low-Level Languages',
    modes: 'Both Modes',
    summary: 'Detects C, C++, GNU/NASM Assembly, ELF binary tools, Rust, Go, Python, Node, Java, and scripting compilers.',
    howItWorks:
      'Probes host PATH for gcc, g++, clang, as, nasm, ld, objdump, readelf, nm, rustc, go, python3, and node.',
    example: 'bt lang list',
  },
  {
    command: 'bt lang compile <c|cpp|asm> | bt lang checksec <c|cpp|asm>',
    category: 'Low-Level Languages',
    modes: 'Both Modes',
    summary: 'Compiles C/C++/Assembly in a temporary confined sandbox with hardening flags and inspects ELF mitigations.',
    howItWorks:
      'Builds with stack-protector, PIE, and RELRO flags, then runs objdump/readelf/nm to report PIE, NX, RELRO, Canary, sections, and machine disassembly.',
    example: 'bt lang checksec c',
  },
  {
    command: 'bt reverse disasm <c|cpp|asm> | bt lang sections <lang> | bt lang symbols <lang>',
    category: 'Low-Level Languages',
    modes: 'Hacking Mode',
    summary: 'Extracts Intel-syntax machine disassembly (`objdump -d -M intel`), ELF section headers, and symbol tables.',
    howItWorks:
      'Compiles or inspects ELF artifacts inside an isolated temp sandbox and parses `readelf -h -S`, `nm`, and `objdump` telemetry.',
    example: 'bt reverse disasm c',
  },
  {
    command: 'bt asm inspect',
    category: 'Low-Level Languages',
    modes: 'Hacking Mode',
    summary: 'Assembles native Assembly into an ELF object and inspects machine instructions.',
    howItWorks:
      'Assembles with `as` + `ld`, extracts disassembly via `objdump`, and inspects ELF sections and mitigations.',
    example: 'bt asm inspect',
  },
  {
    command: 'bt github connect <REPO_URL> [--clone] [--entry <FILE>]',
    category: 'GitHub & Software',
    modes: 'Both Modes',
    summary: 'Attaches any GitHub open-source repository directly to BLACK TIGER.',
    howItWorks:
      'Validates strict HTTPS github.com URLs, fetches repository metadata, optionally clones shallowly inside `attached_repos/`, and auto-detects entry scripts.',
    example: 'bt github connect https://github.com/projectdiscovery/nuclei',
  },
  {
    command: 'bt toolchain install <TOOL_ID> [--os <linux|windows|macos|python>]',
    category: 'GitHub & Software',
    modes: 'Both Modes',
    summary: 'Installs verified Python security packages or wires/plans any of the 22 open-source cybersecurity tools.',
    howItWorks:
      'Probes host PATH, links detected binaries automatically, installs single Python pip packages when requested, or prepares an approval-gated desktop install plan.',
    example: 'bt toolchain install yara-python --os python',
  },
  {
    command: 'bt toolchain recommend <TASK> | bt toolchain bundle --os <linux|windows|macos>',
    category: 'GitHub & Software',
    modes: 'Both Modes',
    summary: 'Recommends open-source security/assessment tools and builds unified cross-OS setup scripts.',
    howItWorks:
      'Probes host OS and generates portable PowerShell or Bash scripts for Security Mode and Hacking Mode tool suites.',
    example: 'bt toolchain bundle --os linux',
  },
  {
    command: 'bt tool attach <NAME> --bin <BINARY> [--args <ARGS>] | bt tool run <NAME>',
    category: 'GitHub & Software',
    modes: 'Both Modes',
    summary: 'Connects and executes any desktop CLI software or script binary safely without shell injection.',
    howItWorks:
      'Validates arguments via `shlex.split` (blocking `; && || $()`), executes with `shell=False` and 12s timeout, or displays desktop install guidance if missing.',
    example: 'bt tool attach pycheck --bin python3 --args "--version"',
  },
  {
    command: 'bt findings list | bt finding show <ID> | bt audit log',
    category: 'AI & Reports',
    modes: 'Both Modes',
    summary: 'Queries live SQLite findings, inspects full evidence chains, or tails the immutable audit log.',
    howItWorks:
      'Reads verified records directly from the Python core database without altering workspace state.',
    example: 'bt findings list',
  },
  {
    command: 'bt ai providers | bt ai use <PROVIDER_ID>',
    category: 'AI & Reports',
    modes: 'Both Modes',
    summary: 'Lists all configured company AI APIs or switches the active AI engine immediately.',
    howItWorks:
      'Reads masked provider records from SQLite (secrets never exposed) and routes subsequent natural-language AI commands to the chosen company API.',
    example: 'bt ai providers',
  },
  {
    command: 'bt fix suggest --finding <ID> | bt fix apply --plan <PLAN_ID> --approve | bt fix rollback --plan <PLAN_ID>',
    category: 'AI & Reports',
    modes: 'Security Mode',
    summary: 'Generates an approval-gated remediation plan, applies an explicitly approved fix, or rolls back an applied change.',
    howItWorks:
      'Plans are created in `pending_approval` state. State changes only execute when `--approve` (or UI approval) is explicitly granted, with snapshot rollback.',
    example: 'bt fix suggest --finding FINDING-001',
  },
  {
    command: 'bt report generate --format <html|markdown|json> | bt report list',
    category: 'AI & Reports',
    modes: 'Both Modes',
    summary: 'Compiles findings, verified evidence, compliance readiness, and remediation status into an exportable report.',
    howItWorks:
      'Aggregates SQLite records into downloadable HTML, Markdown, or JSON artifacts accessible under Reports & Logs.',
    example: 'bt report generate --format markdown',
  },
];

const CATEGORIES = [
  'All',
  'Autonomous AI',
  'Enterprise & Compliance',
  'System & Host',
  'Security & Recon',
  'Malware & Binary',
  'Low-Level Languages',
  'GitHub & Software',
  'AI & Reports',
] as const;

export const TerminalDocs: React.FC<TerminalDocsProps> = ({
  mode,
  onRunInTerminal,
  onOpenSection,
}) => {
  const isSecurity = mode === 'security';
  const accentBorder = isSecurity ? 'border-orange-500/25' : 'border-red-500/30';
  const accentText = isSecurity ? 'text-orange-400' : 'text-red-400';
  const accentBtn = isSecurity
    ? 'bg-orange-500 text-zinc-950 hover:bg-orange-400'
    : 'bg-red-600 text-white hover:bg-red-500';

  const [query, setQuery] = useState('');
  const [selectedCategory, setSelectedCategory] = useState<string>('All');
  const [copiedCmd, setCopiedCmd] = useState<string | null>(null);

  const filteredCommands = useMemo(() => {
    const q = query.trim().toLowerCase();
    return COMMAND_DOCS.filter((item) => {
      const catMatch = selectedCategory === 'All' || item.category === selectedCategory;
      const textMatch =
        !q ||
        item.command.toLowerCase().includes(q) ||
        item.summary.toLowerCase().includes(q) ||
        item.howItWorks.toLowerCase().includes(q) ||
        item.example.toLowerCase().includes(q);
      return catMatch && textMatch;
    });
  }, [query, selectedCategory]);

  const copyCommand = async (cmd: string) => {
    try {
      await navigator.clipboard.writeText(cmd);
      setCopiedCmd(cmd);
      setTimeout(() => setCopiedCmd(null), 1500);
    } catch {
      // Clipboard blocked in sandboxed iframe; ignore cleanly
    }
  };

  return (
    <div className="space-y-5">
      {/* Header Banner */}
      <div className={`rounded-xl border ${accentBorder} bg-[#0d1017] p-5 flex flex-col lg:flex-row lg:items-center justify-between gap-4`}>
        <div className="flex items-start gap-3">
          <BookOpen className={`w-7 h-7 shrink-0 mt-0.5 ${accentText}`} />
          <div>
            <h2 className="font-display text-xl font-bold text-white">
              BLACK TIGER Terminal Docs & Enterprise Playbook (BTCL v4.0)
            </h2>
            <p className="text-xs text-zinc-300 mt-1 max-w-3xl leading-relaxed">
              Complete operational command guide for Security Mode and Hacking Mode. Run autonomous AI pipelines, analyze large-company CloudTrail/Okta/K8s/Nginx telemetry with MITRE ATT&CK & DLP Luhn inspection, invoke compiled Native C binary scanners & C/C++/Assembly ELF checks, install open-source software, and execute approval-gated remediation with rollback.
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => onOpenSection('terminal')}
          className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-xs font-semibold cursor-pointer shrink-0 ${accentBtn}`}
        >
          <TerminalIcon className="w-4 h-4" />
          <span>Open Live Terminal</span>
        </button>
      </div>

      {/* How the Terminal Works Architecture */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-2">
          <div className="flex items-center gap-2 text-sm font-display font-bold text-white">
            <Zap className={`w-4 h-4 ${accentText}`} />
            <span>1. Dual-Engine & Autonomous AI Routing</span>
          </div>
          <p className="text-xs text-zinc-400 leading-relaxed">
            Commands starting with <span className="font-mono text-zinc-200">bt ...</span> or <span className="font-mono text-zinc-200">blacktiger ...</span> execute directly on the Python Core & Native C Engine. Natural-language instructions automatically route to the active AI Engine, chaining multi-step tools until finished.
          </p>
        </div>

        <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-2">
          <div className="flex items-center gap-2 text-sm font-display font-bold text-white">
            <Lock className="w-4 h-4 text-emerald-400" />
            <span>2. Read-Only Default & Scope Gate</span>
          </div>
          <p className="text-xs text-zinc-400 leading-relaxed">
            Every session starts under the <span className="font-mono text-emerald-300">Read-Only Default</span> policy. Active web, TLS, DNS, or network assessments require a verified scope (<span className="font-mono text-zinc-200">--scope SCOPE-LAB-DEFAULT</span>). Outbound requests to loopback, private networks, or cloud metadata IPs are blocked by the SSRF Guard.
          </p>
        </div>

        <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-2">
          <div className="flex items-center gap-2 text-sm font-display font-bold text-white">
            <Wrench className="w-4 h-4 text-amber-400" />
            <span>3. Context Persistence & Permission Gate</span>
          </div>
          <p className="text-xs text-zinc-400 leading-relaxed">
            Terminal tabs, command history, findings, enterprise settings, and attached tools persist seamlessly across <span className="text-orange-300">Security Mode</span> and <span className="text-red-300">Hacking Mode</span> (<span className="font-mono text-zinc-300">Alt+M</span>). State-changing actions always pause for explicit human operator approval with snapshot rollback.
          </p>
        </div>
      </div>

      {/* Both Operational Modes Explained Side-by-Side */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="rounded-xl border border-orange-500/25 bg-[#0d1017] p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="font-display text-base font-bold text-orange-400 flex items-center gap-2">
              <Shield className="w-4 h-4" />
              <span>Workspace 1: Security Mode (Enterprise & Defense)</span>
            </h3>
            <span className="text-[11px] font-mono text-zinc-400">Obsidian / Amber</span>
          </div>
          <p className="text-xs text-zinc-300 leading-relaxed">
            Engineered for enterprise SOC, endpoint, container, cloud, and application defense. Audit SOC 2 / ISO 27001 / NIST / PCI-DSS / HIPAA posture, analyze corporate CloudTrail/Okta/K8s streams, inspect secrets and SBOMs, and apply rollback-safe patches.
          </p>
          <div className="rounded-lg border border-zinc-800 bg-[#090b10] p-3 space-y-1.5 text-xs">
            <div className="font-semibold text-white">Standard Enterprise & Defensive Workflow:</div>
            <ol className="list-decimal list-inside space-y-1 text-zinc-300 font-mono text-[11px]">
              <li>bt auto defend &nbsp;→ Run full automated defensive audit pipeline</li>
              <li>bt auto enterprise --dataset cloudtrail &nbsp;→ Enterprise SIEM + DLP + Compliance</li>
              <li>bt enterprise compliance all &nbsp;→ Score SOC2 / ISO27001 / NIST / PCI / HIPAA</li>
              <li>bt system ports &nbsp;→ Audit listening TCP/UDP socket exposure</li>
              <li>bt fix suggest --finding FINDING-001 &nbsp;→ Draft rollback-safe fix</li>
              <li>bt report generate --format html &nbsp;→ Export executive audit report</li>
            </ol>
          </div>
        </div>

        <div className="rounded-xl border border-red-500/30 bg-[#0d1017] p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="font-display text-base font-bold text-red-400 flex items-center gap-2">
              <ShieldAlert className="w-4 h-4" />
              <span>Workspace 2: Hacking Mode (Authorized Assessment & Labs)</span>
            </h3>
            <span className="text-[11px] font-mono text-zinc-400">Obsidian / Crimson</span>
          </div>
          <p className="text-xs text-zinc-300 leading-relaxed">
            Built for scope-authorized penetration testing, DNS/TLS reconnaissance, API/BOLA contract inspection, isolated malware sandbox telemetry, compiled Native C binary scanning, and low-level C/C++/Assembly ELF reverse engineering.
          </p>
          <div className="rounded-lg border border-zinc-800 bg-[#090b10] p-3 space-y-1.5 text-xs">
            <div className="font-semibold text-white">Standard Assessment Workflow:</div>
            <ol className="list-decimal list-inside space-y-1 text-zinc-300 font-mono text-[11px]">
              <li>bt scope list &nbsp;→ Verify active authorized scope rules</li>
              <li>bt auto recon --target https://example.com --scope SCOPE-LAB-DEFAULT</li>
              <li>bt binary native-scan sample-beacon-sim.elf &nbsp;→ Compiled C entropy scan</li>
              <li>bt reverse disasm c &nbsp;→ Intel disassembly, ELF headers & checksec</li>
              <li>bt password hashid $2b$12$... &nbsp;→ Identify hash / KDF format</li>
              <li>bt malware analyze --sandbox sample-beacon-sim.elf &nbsp;→ Isolated sandbox</li>
            </ol>
          </div>
        </div>
      </div>

      {/* Special Workflows */}
      <div className="grid grid-cols-1 lg:grid-cols-4 gap-4">
        <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-2 text-xs">
          <div className="font-display font-bold text-white flex items-center gap-2">
            <Building2 className={`w-4 h-4 ${accentText}`} />
            <span>Enterprise Telemetry & DLP</span>
          </div>
          <p className="text-zinc-400">
            Analyze corporate CloudTrail, Okta, K8s & Nginx logs, scan PII/Luhn cards, and audit 5 compliance frameworks:
          </p>
          <pre className="rounded bg-[#090b10] border border-zinc-800 p-2 font-mono text-[11px] text-zinc-200 overflow-x-auto">
{`bt auto enterprise --dataset okta
bt threat hunt --dataset k8s
bt enterprise dlp
bt enterprise compliance soc2`}
          </pre>
        </div>

        <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-2 text-xs">
          <div className="font-display font-bold text-white flex items-center gap-2">
            <GitBranch className={`w-4 h-4 ${accentText}`} />
            <span>GitHub & Software Installer</span>
          </div>
          <p className="text-zinc-400">
            Install catalog software, attach open-source GitHub repos, or download cross-OS setup bundles:
          </p>
          <pre className="rounded bg-[#090b10] border border-zinc-800 p-2 font-mono text-[11px] text-zinc-200 overflow-x-auto">
{`bt toolchain install yara-python
bt github connect https://github.com/projectdiscovery/nuclei
bt tool attach py3 --bin python3 --args "--version"
bt toolchain bundle --os linux`}
          </pre>
        </div>

        <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-2 text-xs">
          <div className="font-display font-bold text-white flex items-center gap-2">
            <KeyRound className={`w-4 h-4 ${accentText}`} />
            <span>Multi-Company AI Hub</span>
          </div>
          <p className="text-zinc-400">
            Configure API keys in Settings → AI Provider Hub, then query or switch active engines from BTCL:
          </p>
          <pre className="rounded bg-[#090b10] border border-zinc-800 p-2 font-mono text-[11px] text-zinc-200 overflow-x-auto">
{`bt ai providers
bt ai use PRV-BUILTIN-GEMINI
bt settings show
"Audit host health and score SOC2 compliance"`}
          </pre>
        </div>

        <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-2 text-xs">
          <div className="font-display font-bold text-white flex items-center gap-2">
            <Code2 className={`w-4 h-4 ${accentText}`} />
            <span>Native C, C++ & Assembly</span>
          </div>
          <p className="text-zinc-400">
            Compile native C entropy scanners, check ELF mitigations, and inspect machine disassembly:
          </p>
          <pre className="rounded bg-[#090b10] border border-zinc-800 p-2 font-mono text-[11px] text-zinc-200 overflow-x-auto">
{`bt binary native-scan sample-beacon-sim.elf
bt lang checksec c
bt reverse disasm cpp
bt asm inspect`}
          </pre>
        </div>
      </div>

      {/* Searchable & Interactive Command Reference */}
      <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-5 space-y-4">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
          <div>
            <h3 className="font-display text-base font-bold text-white">
              Complete BTCL v4.0 Command Reference ({filteredCommands.length})
            </h3>
            <p className="text-xs text-zinc-400">
              Copy any command syntax or launch it directly inside the live BTCL terminal in one click.
            </p>
          </div>
          <div className="relative w-full md:w-80">
            <Search className="w-3.5 h-3.5 text-zinc-400 absolute left-3 top-2.5" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search commands (e.g. enterprise, dlp, native-scan, checksec)..."
              className="w-full rounded-lg border border-zinc-800 bg-[#090b10] pl-8 pr-3 py-2 text-xs text-white focus:outline-none"
            />
          </div>
        </div>

        <div className="flex flex-wrap gap-1.5">
          {CATEGORIES.map((cat) => (
            <button
              key={cat}
              type="button"
              onClick={() => setSelectedCategory(cat)}
              className={`rounded-lg px-3 py-1.5 text-xs font-medium cursor-pointer transition-colors ${
                selectedCategory === cat
                  ? accentBtn
                  : 'border border-zinc-800 bg-[#090b10] text-zinc-300 hover:text-white'
              }`}
            >
              {cat}
            </button>
          ))}
        </div>

        <div className="space-y-3">
          {filteredCommands.map((item) => (
            <div
              key={item.command}
              className="rounded-xl border border-zinc-800 bg-[#090b10] p-4 flex flex-col lg:flex-row lg:items-center justify-between gap-4"
            >
              <div className="space-y-1.5 min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2 text-[11px] text-zinc-400">
                  <span>{item.category}</span>
                  <span aria-hidden="true">·</span>
                  <span className={item.modes === 'Security Mode' ? 'text-orange-300' : item.modes === 'Hacking Mode' ? 'text-red-300' : 'text-emerald-300'}>
                    {item.modes}
                  </span>
                </div>
                <div className="font-mono text-sm font-semibold text-white break-all">
                  {item.command}
                </div>
                <p className="text-xs text-zinc-200">{item.summary}</p>
                <p className="text-xs text-zinc-400 leading-relaxed">{item.howItWorks}</p>
                <div className="pt-1 font-mono text-[11px] text-emerald-300">
                  Example: {item.example}
                </div>
              </div>

              <div className="flex items-center gap-2 shrink-0">
                <button
                  type="button"
                  onClick={() => void copyCommand(item.example)}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-1.5 text-xs text-zinc-200 hover:text-white cursor-pointer whitespace-nowrap"
                >
                  {copiedCmd === item.example ? (
                    <Check className="w-3.5 h-3.5 text-emerald-400" />
                  ) : (
                    <Copy className="w-3.5 h-3.5" />
                  )}
                  <span>{copiedCmd === item.example ? 'Copied' : 'Copy'}</span>
                </button>
                <button
                  type="button"
                  onClick={() => void onRunInTerminal(item.example)}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold cursor-pointer whitespace-nowrap ${accentBtn}`}
                >
                  <Play className="w-3.5 h-3.5" />
                  <span>Run in Terminal</span>
                </button>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
