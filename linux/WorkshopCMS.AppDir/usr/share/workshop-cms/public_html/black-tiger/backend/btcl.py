import shlex
import sqlite3
from typing import Any, Dict, List

from backend.ai_providers import activate_ai_provider
from backend.db import (
    get_platform_settings,
    list_ai_providers,
    list_assets,
    list_attached_tools,
    list_audit_events,
    list_findings,
    list_jobs,
    list_remediation_plans,
    list_reports,
    list_scopes,
)
from backend.policy import evaluate_tool_policy, validate_external_http_target
from backend.tools import TOOL_REGISTRY, execute_tool, get_tool_by_id, rollback_remediation_plan
from backend.toolchain import (
    attach_github_repo,
    attach_software_tool,
    build_portable_bootstrap_script,
    build_unified_installer_bundle,
    detach_attached_tool,
    install_toolchain_package,
    run_attached_tool,
)
from backend.provenance import (
    activate_free_license,
    check_github_updates,
    get_license_status,
    get_update_status,
    respond_to_github_update,
    verify_license_key,
    verify_origin_provenance,
)
from backend.releases import (
    PUBLIC_GITHUB_URL,
    get_distribution_catalog,
    get_user_manual_payload,
)
from backend.security_shield import evaluate_runtime_shield, seal_core_vault
from backend.self_heal import (
    list_dynamic_modules,
    report_and_self_heal_incident,
    run_backend_watchdog,
    run_dynamic_module,
)

BTCL_AUTOCOMPLETE_COMMANDS: List[str] = [
    "blacktiger --help",
    "bt auto defend",
    "bt auto recon --target https://example.com --scope SCOPE-LAB-DEFAULT",
    "bt auto enterprise --dataset cloudtrail",
    "bt enterprise analyze --dataset cloudtrail",
    "bt enterprise analyze --dataset okta",
    "bt enterprise analyze --dataset k8s",
    "bt enterprise analyze --dataset nginx",
    "bt enterprise dlp",
    "bt enterprise compliance all",
    "bt enterprise compliance soc2",
    "bt enterprise compliance iso27001",
    "bt enterprise compliance nist",
    "bt enterprise compliance pci",
    "bt threat hunt --ioc 198.51.100.42",
    "bt system info",
    "bt system health scan",
    "bt system ports",
    "bt system processes",
    "bt system env",
    "bt sys hardening",
    "bt sys ports",
    "bt sys processes",
    'bt ai "Audit enterprise CloudTrail dataset, evaluate SOC2 compliance, and prepare a fix plan"',
    "bt security assets list",
    "bt security audit --scope SCOPE-READONLY-HOST",
    "bt web assess --target https://example.com --scope SCOPE-LAB-DEFAULT",
    "bt web headers --target https://example.com --scope SCOPE-LAB-DEFAULT",
    "bt web tls --target https://example.com --scope SCOPE-LAB-DEFAULT",
    "bt web dns --target example.com --scope SCOPE-LAB-DEFAULT",
    "bt network discover --target example.com --scope SCOPE-LAB-DEFAULT",
    "bt net ports",
    "bt net baseline",
    "bt net discover --target example.com --scope SCOPE-LAB-DEFAULT",
    "bt api analyze api://sandbox-auth-v2",
    "bt reverse analyze sample-beacon-sim.elf",
    "bt reverse disasm c",
    "bt reverse disasm asm",
    "bt binary inspect sample-beacon-sim.elf",
    "bt binary entropy sample-beacon-sim.elf",
    "bt binary strings sample-beacon-sim.elf",
    "bt binary native-scan sample-beacon-sim.elf",
    "bt malware analyze --sandbox sample-beacon-sim.elf",
    "bt crypto audit workspace",
    "bt findings list",
    "bt finding show FINDING-001",
    "bt fix list",
    "bt fix suggest --finding FINDING-001",
    "bt fix apply --plan PLAN-XXXX --approve",
    "bt fix rollback --plan PLAN-XXXX --approve",
    "bt report generate --format html",
    "bt report generate --format markdown",
    "bt report list",
    "bt audit log",
    "bt cloud audit aws-iam-policy",
    "bt app audit requirements.txt",
    "bt wireless audit corp-wlan",
    "bt mobile audit AndroidManifest.xml",
    "bt social audit example.com",
    "bt password audit policy",
    "bt password hashid $argon2id$v=19$m=65536$test$hash",
    "bt payload test sqli-canary",
    "bt exploit check OpenSSH_8.9p1",
    "bt forensics triage auth.log",
    "bt protocol inspect jwt",
    "bt ssl inspect --target https://example.com --scope SCOPE-LAB-DEFAULT",
    "bt dns recon --target example.com --scope SCOPE-LAB-DEFAULT",
    "bt sbom scan requirements.txt",
    "bt container audit Dockerfile",
    "bt secret scan config.env",
    "bt incident plan FINDING-001",
    "bt toolchain check",
    "bt toolchain recommend container",
    "bt toolchain install trivy --os linux",
    "bt toolchain script --os windows",
    "bt toolchain bundle --os linux --profile all",
    "bt github connect https://github.com/projectdiscovery/nuclei",
    'bt tool attach python3 --bin python3 --args "--version"',
    'bt tool run python3 --args "--version"',
    "bt tool attached",
    "bt settings show",
    "bt policy status",
    "bt ai providers",
    "bt ai use PRV-BUILTIN-GEMINI",
    "bt lang list",
    "bt lang compile c",
    "bt lang compile cpp",
    "bt lang checksec c",
    "bt lang sections c",
    "bt lang symbols c",
    "bt asm inspect",
    "bt scope list",
    "bt scope check https://example.com SCOPE-LAB-DEFAULT",
    "bt provenance verify",
    "bt shield status",
    "bt shield audit",
    "bt heal status",
    "bt heal modules",
    'bt heal develop "Build an IPv4/CIDR anomaly and private range classifier"',
    "bt heal run MOD-XXXX",
    "bt license status",
    'bt license activate --name "Security Operator" --email "operator@example.com"',
    "bt update check",
    "bt update list",
    "bt release list",
    "bt release manual",
    "bt jobs list",
    "bt tools list",
]


def parse_btcl_command(raw_input: str) -> Dict[str, Any]:
    trimmed = raw_input.strip()
    if not trimmed:
        return {"isNaturalLanguage": False, "raw": trimmed, "namespace": "help", "subcommand": "", "positional": [], "flags": {}}

    try:
        tokens = shlex.split(trimmed)
    except ValueError:
        tokens = trimmed.split()

    if not tokens:
        return {"isNaturalLanguage": False, "raw": trimmed, "namespace": "help", "subcommand": "", "positional": [], "flags": {}}

    head = tokens[0].lower()
    if head == "blacktiger" and (len(tokens) == 1 or tokens[1] in ("--help", "-h")):
        return {"isNaturalLanguage": False, "raw": trimmed, "namespace": "help", "subcommand": "", "positional": [], "flags": {}}
    if head in ("help", "clear"):
        return {"isNaturalLanguage": False, "raw": trimmed, "namespace": head, "subcommand": "", "positional": [], "flags": {}}
    if head not in ("bt", "blacktiger"):
        return {"isNaturalLanguage": True, "raw": trimmed, "namespace": "ai", "subcommand": "ask", "positional": [], "flags": {}, "naturalPrompt": trimmed}

    rest = tokens[1:]
    if not rest or rest[0] in ("--help", "-h"):
        return {"isNaturalLanguage": False, "raw": trimmed, "namespace": "help", "subcommand": "", "positional": [], "flags": {}}

    namespace = rest[0].lower()
    if namespace == "ai":
        ai_sub = rest[1].lower() if len(rest) > 1 else ""
        if ai_sub in ("providers", "list"):
            return {"isNaturalLanguage": False, "raw": trimmed, "namespace": "ai_mgr", "subcommand": "providers", "positional": [], "flags": {}}
        if ai_sub == "use" and len(rest) > 2:
            return {"isNaturalLanguage": False, "raw": trimmed, "namespace": "ai_mgr", "subcommand": "use", "positional": [rest[2]], "flags": {}}
        prompt_text = " ".join(rest[1:]) or "Summarize current security posture and findings."
        return {"isNaturalLanguage": True, "raw": trimmed, "namespace": "ai", "subcommand": "ask", "positional": [], "flags": {}, "naturalPrompt": prompt_text}

    flags: Dict[str, Any] = {}
    positional: List[str] = []
    subcommand = ""
    boolean_flags = {"clone", "help", "approve"}
    i = 1
    while i < len(rest):
        tok = rest[i]
        if tok.startswith("--"):
            if "=" in tok:
                key, val = tok[2:].split("=", 1)
                flags[key.lower()] = val
                i += 1
                continue
            key = tok[2:].lower()
            if key not in boolean_flags and i + 1 < len(rest):
                flags[key] = rest[i + 1]
                i += 2
                continue
            flags[key] = True
        elif not subcommand:
            subcommand = tok.lower()
        else:
            positional.append(tok)
        i += 1

    return {"isNaturalLanguage": False, "raw": trimmed, "namespace": namespace, "subcommand": subcommand, "positional": positional, "flags": flags}


def _run_auto_defend(conn: sqlite3.Connection, *, actor: str, role: str, mode: str) -> Dict[str, Any]:
    lines: List[str] = [
        "[MISSION // SOC-DEFENSE] Initiating autonomous defensive security cascade...",
        "------------------------------------------------------------------------",
    ]
    steps = [
        ("PHASE 1/6 · HOST TELEMETRY", "system.inspect_host", "localhost", None, {}),
        ("PHASE 2/6 · HARDENING AUDIT", "system.health_audit", "localhost", None, {}),
        ("PHASE 3/6 · PORT BASELINE", "system.port_baseline", "localhost", None, {}),
        ("PHASE 4/6 · SBOM CVE SCAN", "vuln.sbom_scanner", "requirements.txt", None, {}),
        ("PHASE 5/6 · SECRET LEAK SCAN", "secret.repo_scanner", "config.env", None, {}),
    ]
    last_job = ""
    for phase_lbl, tid, tgt, sc, prm in steps:
        res = execute_tool(conn, actor=actor, role=role, mode=mode, command=f"bt auto defend -> {tid}", tool_id=tid, target=tgt, scope_id=sc, params=prm)
        last_job = res["job"]["id"]
        tag = "[OK]" if res["ok"] else "[WARN]"
        lines.append(f"{tag} {phase_lbl}: {res['summary']}")
        for f in res.get("createdFindings") or []:
            lines.append(f"    + Finding {f['id']} [{f['severity'].upper()}] {f['title']}")

    open_findings = [f for f in list_findings(conn) if f["status"] != "resolved"]
    created_plan_id = None
    if open_findings:
        top = open_findings[0]
        plan_res = execute_tool(
            conn,
            actor=actor,
            role=role,
            mode=mode,
            command=f"bt auto defend -> remediation.plan_generate ({top['id']})",
            tool_id="remediation.plan_generate",
            target=top["id"],
            params={"findingId": top["id"]},
        )
        if plan_res.get("createdPlan"):
            created_plan_id = plan_res["createdPlan"]["id"]
            lines.append(f"[GATE] PHASE 6/6 · PERMISSION GATE: Prepared plan {created_plan_id} for {top['id']} ({top['title']}).")
            lines.append(f"    -> Awaiting explicit operator consent: run 'bt fix apply --plan {created_plan_id} --approve' or approve in Patch Management.")
    else:
        lines.append("[OK] PHASE 6/6 · POSTURE VERIFIED: Zero open findings require remediation.")

    return {"kind": "output", "ok": True, "lines": lines, "jobId": last_job, "planId": created_plan_id, "requiresApproval": bool(created_plan_id)}


def _run_auto_recon(
    conn: sqlite3.Connection,
    *,
    actor: str,
    role: str,
    mode: str,
    target: str = "https://example.com",
    scope_id: str | None = None,
) -> Dict[str, Any]:
    resolved_scope = scope_id or "SCOPE-LAB-DEFAULT"
    host = target.replace("https://", "").replace("http://", "").split("/")[0].split(":")[0] or "example.com"
    lines: List[str] = [
        f"[MISSION // HACKING-RECON] Initiating scope-gated offensive reconnaissance sequence (target={target}, scope={resolved_scope})...",
        "------------------------------------------------------------------------",
    ]
    steps = [
        ("PHASE 1/5 · HTTP PASSIVE HEADERS", "web.passive_headers", target, resolved_scope, {}),
        ("PHASE 2/5 · TLS/SSL INSPECTION", "ssl.tls_inspector", target, resolved_scope, {}),
        ("PHASE 3/5 · DNS & MAIL RECON", "dns.recon_audit", host, resolved_scope, {}),
        ("PHASE 4/5 · NETWORK DISCOVERY", "network.scope_discovery", host, resolved_scope, {}),
        ("PHASE 5/5 · NATIVE C ENTROPY CHECK", "binary.native_scan", "sample-beacon-sim.elf", None, {"sampleName": "sample-beacon-sim.elf"}),
    ]
    last_job = ""
    for lbl, tid, tgt, sc, prm in steps:
        res = execute_tool(
            conn,
            actor=actor,
            role=role,
            mode=mode,
            command=f"bt auto recon -> {tid}",
            tool_id=tid,
            target=tgt,
            scope_id=sc,
            params=prm,
        )
        last_job = res["job"]["id"]
        tag = "[OK]" if res["ok"] else "[WARN]"
        lines.append(f"{tag} {lbl}: {res['summary']}")
        for f in res.get("createdFindings") or []:
            lines.append(f"    + Finding {f['id']} [{f['severity'].upper()}] {f['title']}")

    lines.append("[GATE] Read-only scope verification complete. Any active exploitation or patching requires explicit human approval.")
    return {"kind": "output", "ok": True, "lines": lines, "jobId": last_job, "requiresApproval": False}


def _run_auto_enterprise(
    conn: sqlite3.Connection, *, actor: str, role: str, mode: str, dataset: str = "cloudtrail"
) -> Dict[str, Any]:
    lines: List[str] = [
        f"[MISSION // ENTERPRISE-SOC] Autonomous Global Company Data & Compliance Audit (dataset={dataset})",
        "------------------------------------------------------------------------",
    ]
    steps = [
        ("PHASE 1/5 · ENTERPRISE TELEMETRY ANALYTICS", "enterprise.data_analyze", dataset, None, {"datasetName": dataset}),
        ("PHASE 2/5 · DLP & PII / SECRET INSPECTION", "enterprise.dlp_inspect", "enterprise-dlp", None, {}),
        ("PHASE 3/5 · MULTI-FRAMEWORK COMPLIANCE", "enterprise.compliance_audit", "all", None, {"framework": "all"}),
        ("PHASE 4/5 · NATIVE C BINARY ENTROPY ENGINE", "binary.native_scan", "sample-beacon-sim.elf", None, {"sampleName": "sample-beacon-sim.elf"}),
    ]
    last_job = ""
    for lbl, tid, tgt, sc, prm in steps:
        res = execute_tool(conn, actor=actor, role=role, mode=mode, command=f"bt auto enterprise -> {tid}", tool_id=tid, target=tgt, scope_id=sc, params=prm)
        last_job = res["job"]["id"]
        lines.append(f"[OK] {lbl}: {res['summary']}")

    open_findings = [f for f in list_findings(conn) if f["status"] != "resolved"]
    created_plan_id = None
    if open_findings:
        top = open_findings[0]
        plan_res = execute_tool(conn, actor=actor, role=role, mode=mode, command=f"bt auto enterprise -> plan ({top['id']})", tool_id="remediation.plan_generate", target=top["id"], params={"findingId": top["id"]})
        if plan_res.get("createdPlan"):
            created_plan_id = plan_res["createdPlan"]["id"]
            lines.append(f"[GATE] PHASE 5/5 · PERMISSION GATE: Prepared plan {created_plan_id} for {top['id']}.")
    return {"kind": "output", "ok": True, "lines": lines, "jobId": last_job, "planId": created_plan_id, "requiresApproval": bool(created_plan_id)}


def execute_btcl_command(conn: sqlite3.Connection, *, raw_input: str, actor: str, role: str, mode: str) -> Dict[str, Any]:
    parsed = parse_btcl_command(raw_input)

    if parsed["namespace"] == "clear":
        return {"kind": "clear", "lines": [], "ok": True}

    shield = evaluate_runtime_shield(conn)
    if shield.get("lockedDown") and parsed["namespace"] not in ("help", "shield", "provenance"):
        return {
            "kind": "output",
            "ok": False,
            "shieldLockdown": True,
            "lines": [
                "[AUTO-LOCKDOWN] BLACK TIGER Cryptographic Anti-Clone & Tamper Shield triggered!",
                *[f"  - {r}" for r in (shield.get("lockReasons") or [])],
                "Execution is automatically blocked until canonical integrity and Founder copyright seal are restored.",
            ],
        }

    if parsed["isNaturalLanguage"]:
        return {
            "kind": "ai_route",
            "lines": [f"[BTCL -> AI Engine] Autonomous pipeline routing: \"{parsed['naturalPrompt']}\""],
            "ok": True,
            "naturalPrompt": parsed["naturalPrompt"],
        }

    if parsed["namespace"] == "help":
        return {
            "kind": "output",
            "ok": True,
            "lines": [
                "BLACK TIGER COMMAND LANGUAGE (BTCL v4.0 · Enterprise Python + Native C Core)",
                "----------------------------------------------------------------------------",
                "AUTONOMOUS WORKFLOWS:",
                "  bt auto defend                                 Run 6-stage automated Security defense cascade",
                "  bt auto recon --target <URL> --scope <ID>      Run 5-stage scope-gated assessment sequence",
                "  bt auto enterprise [--dataset <cloudtrail|k8s|okta|nginx>]  Enterprise telemetry, DLP & compliance cascade",
                "",
                "ENTERPRISE DATA ANALYTICS, DLP & COMPLIANCE:",
                "  bt enterprise analyze --dataset <cloudtrail|okta|k8s|nginx>  Analyze company logs & MITRE ATT&CK",
                "  bt enterprise dlp [--text <SAMPLE>]            Scan PII, Luhn PANs, SSNs & secrets",
                "  bt enterprise compliance [all|soc2|iso27001|nist|pci|hipaa]  Evaluate regulatory compliance",
                "  bt threat hunt [--ioc <IP>]                    Hunt IOCs across enterprise & auth logs",
                "",
                "SYSTEM, FINDINGS, SETTINGS & AUDIT:",
                "  bt system info | bt sys health | bt sys ports | bt sys processes | bt sys env",
                "  bt findings list [--severity <LVL>] | bt finding show <ID>",
                "  bt settings show | bt policy status | bt audit log [--limit <N>]",
                "",
                "HACKING MODE OPERATIONS & LOW-LEVEL C/C++/ASM:",
                "  bt web assess|headers|tls|dns --target <URL> --scope <ID>",
                "  bt net discover|ports|baseline [--target <H> --scope <ID>]",
                "  bt api analyze <SPEC> | bt cloud audit | bt container audit | bt sbom scan | bt secret scan",
                "  bt wireless audit | bt mobile audit | bt social audit | bt password audit | bt password hashid <HASH>",
                "  bt payload test <PROBE> | bt exploit check <BANNER> | bt forensics triage | bt protocol inspect",
                "  bt reverse analyze|disasm <c|cpp|asm> | bt binary inspect|entropy|strings|native-scan <SAMPLE>",
                "  bt malware analyze --sandbox <SAMPLE> | bt crypto audit workspace",
                "  bt lang list | bt lang compile|checksec|sections|symbols <c|cpp|asm> | bt asm inspect",
                "",
                "TOOLCHAIN, GITHUB, FIXES & AI ENGINE:",
                "  bt fix list | bt fix suggest --finding <ID> | bt fix apply --plan <ID> --approve",
                "  bt fix rollback --plan <ID> --approve | bt report generate --format <html|md|json> | bt report list",
                "  bt toolchain check | bt toolchain recommend <TASK> | bt toolchain install <ID> [--os <OS>]",
                "  bt toolchain script --os <OS> | bt toolchain bundle --os <OS> --profile <all|security|hacking>",
                "  bt github connect <URL> | bt tool attach|run|attached|detach | bt scope check <URL> <SCOPE>",
                "  bt provenance verify | bt license status | bt license activate --name <N> --email <E>",
                "  bt update check | bt update list | bt update accept <ID> | bt update defer <ID>",
                "  bt heal status | bt heal modules | bt heal run <MODULE> | bt heal develop \"<REQUIREMENT>\"",
                "  bt release list | bt release manual            Multi-OS desktop/mobile installers & User Manual",
                "  bt ai providers | bt ai use <PROVIDER_ID>",
            ],
        }

    ns, sub = parsed["namespace"], parsed["subcommand"]
    flags, pos = parsed["flags"], parsed["positional"]

    if ns in ("auto", "mission"):
        if sub in ("defend", "harden", "security"):
            return _run_auto_defend(conn, actor=actor, role=role, mode=mode)
        if sub in ("recon", "assess", "hack"):
            tgt = str(flags.get("target") or (pos[0] if pos else "https://example.com"))
            sc = str(flags["scope"]) if isinstance(flags.get("scope"), str) else None
            return _run_auto_recon(conn, actor=actor, role=role, mode=mode, target=tgt, scope_id=sc)
        if sub in ("enterprise", "company", "soc"):
            ds = str(flags.get("dataset") or (pos[0] if pos else "cloudtrail"))
            return _run_auto_enterprise(conn, actor=actor, role=role, mode=mode, dataset=ds)
        return {
            "kind": "output",
            "ok": False,
            "lines": ["Usage: bt auto defend | bt auto recon --target <URL> --scope <ID> | bt auto enterprise --dataset cloudtrail"],
        }

    if ns == "ai_mgr" and sub == "providers":
        providers = list_ai_providers(conn, include_secret=False)
        return {
            "kind": "output",
            "ok": True,
            "lines": [f"Configured AI Company Providers ({len(providers)}):"] + [
                f"  {'[ACTIVE]' if p['isActive'] else '        '} {p['id']} | {p['name']} | {p['providerType']} | model={p['modelName']} | key={p['maskedKey'] or 'none'}"
                for p in providers
            ],
        }

    if ns == "ai_mgr" and sub == "use":
        pid = pos[0] if pos else ""
        try:
            active = activate_ai_provider(conn, pid, actor=actor, role=role, mode=mode)
            return {
                "kind": "output",
                "ok": True,
                "lines": [f"Active AI Engine switched to {active['name']} ({active['providerType']} · {active['modelName']})."],
            }
        except ValueError as err:
            return {"kind": "output", "ok": False, "lines": [f"[AI Provider Error] {err}"]}

    if ns in ("findings", "finding"):
        if sub in ("list", ""):
            sev = str(flags.get("severity") or "").lower()
            items = list_findings(conn)
            if sev in ("critical", "high", "medium", "low"):
                items = [f for f in items if f["severity"] == sev]
            return {
                "kind": "output",
                "ok": True,
                "lines": [f"Active & Recorded Findings ({len(items)}):"] + [
                    f"  {f['id']} | [{f['severity'].upper()}] | {f['status'].upper()} | {f['title']} ({f['assetTarget']})"
                    for f in items
                ],
            }
        if sub == "show":
            fid = (pos[0] if pos else str(flags.get("id") or "")).strip().upper()
            match = next((f for f in list_findings(conn) if f["id"].upper() == fid), None)
            if not match:
                return {"kind": "output", "ok": False, "lines": [f"Finding '{fid}' not found."]}
            ev_lines = [f"  Evidence [{e.get('source')}]: {e.get('summary')}" for e in match.get("evidence", [])]
            return {
                "kind": "output",
                "ok": True,
                "lines": [
                    f"{match['id']} — {match['title']}",
                    f"  Severity: {match['severity'].upper()} | Confidence: {match['confidence']} | Status: {match['status']}",
                    f"  Target: {match['assetTarget']} | Category: {match['category']}",
                    f"  Description: {match['description']}",
                    f"  Recommended Fix: {match['recommendedFix']}",
                    *ev_lines,
                ],
            }

    if ns == "audit" and sub in ("log", "list", ""):
        lim = int(flags.get("limit") or 15) if str(flags.get("limit") or "").isdigit() else 15
        events = list_audit_events(conn)[: max(1, min(lim, 50))]
        return {
            "kind": "output",
            "ok": True,
            "lines": [f"Immutable Audit Trail (latest {len(events)}):"] + [
                f"  {e['timestamp'][11:19]} | {e['outcome'].upper().ljust(7)} | {e['actor']}({e['role']}) | {e['action']} — {e['details'][:90]}"
                for e in events
            ],
        }

    if ns == "report" and sub == "list":
        rpts = list_reports(conn)
        return {
            "kind": "output",
            "ok": True,
            "lines": [f"Generated Security Reports ({len(rpts)}):"] + (
                [f"  {r['id']} | {r['format'].upper()} | {r['mode'].upper()} | findings={r['findingsCount']} | {r['title']}" for r in rpts]
                if rpts
                else ["  No reports generated yet. Run: bt report generate --format markdown"]
            ),
        }

    if ns == "fix" and sub == "list":
        plans = list_remediation_plans(conn)
        return {
            "kind": "output",
            "ok": True,
            "lines": [f"Remediation Plans ({len(plans)}):"] + (
                [f"  {p['id']} | {p['status'].upper()} | {p['findingId']} | {p['title']}" for p in plans]
                if plans
                else ["  No remediation plans yet. Run: bt fix suggest --finding FINDING-001"]
            ),
        }

    if ns == "fix" and sub == "rollback":
        pid = str(flags.get("plan") or (pos[0] if pos else "")).strip()
        if not flags.get("approve"):
            return {
                "kind": "output",
                "ok": False,
                "requiresApproval": True,
                "lines": [f"[GATE] Rollback of '{pid}' requires explicit human approval flag: bt fix rollback --plan {pid} --approve"],
            }
        rb = rollback_remediation_plan(conn, pid, actor, role, mode)
        return {"kind": "output", "ok": bool(rb.get("ok")), "lines": [rb.get("message", "Rollback processed.")]}

    if ns == "github" and sub == "connect":
        repo_url = str(flags.get("url") or (pos[0] if pos else ""))
        clone_now = bool(flags.get("clone"))
        entrypoint = str(flags.get("entry") or "") or None
        alias = str(flags.get("name") or "") or None
        try:
            res = attach_github_repo(
                conn,
                repo_url,
                actor=actor,
                role=role,
                mode=mode,
                clone_now=clone_now,
                entrypoint=entrypoint,
                custom_name=alias,
            )
            t = res["tool"]
            return {
                "kind": "output",
                "ok": True,
                "lines": [
                    f"[{t['id']}] GitHub Repo Attached: {t['name']} ({t['installStatus'].upper()})",
                    f"  Repo: {t['sourceUrl']} | Entry: {t['binaryOrEntry']}",
                    f"  Notes: {res['cloneNotes']}",
                    f"  Desktop Clone: {res['desktopSetup']['gitClone']}",
                ],
            }
        except ValueError as err:
            return {"kind": "output", "ok": False, "lines": [f"[GitHub Connect Error] {err}"]}

    if ns in ("tool", "tools") and sub == "attached":
        items = list_attached_tools(conn)
        return {
            "kind": "output",
            "ok": True,
            "lines": [f"Attached External & GitHub Tools ({len(items)}):"] + (
                [
                    f"  {t['id']} | {t['name']} | {t['sourceType']} | {t['installStatus']} | bin={t['binaryOrEntry']}"
                    for t in items
                ]
                if items
                else ["  No external tools attached yet. Try: bt github connect https://github.com/projectdiscovery/nuclei"]
            ),
        }

    if ns == "tool" and sub == "attach":
        tname = str(flags.get("name") or (pos[0] if pos else "")).strip()
        bin_name = str(flags.get("bin") or tname).strip()
        src_url = str(flags.get("url") or flags.get("source") or "").strip()
        def_args = str(flags.get("args") or "--version").strip()
        try:
            res = attach_software_tool(
                conn,
                name=tname,
                binary_or_entry=bin_name,
                source_url=src_url,
                default_args=def_args,
                actor=actor,
                role=role,
                mode=mode,
            )
            t = res["tool"]
            return {
                "kind": "output",
                "ok": True,
                "lines": [
                    f"[{t['id']}] Attached Software: {t['name']} -> '{t['binaryOrEntry']}' ({t['installStatus'].upper()})",
                    f"  Run anytime with: bt tool run {t['name']}",
                ],
            }
        except ValueError as err:
            return {"kind": "output", "ok": False, "lines": [f"[Tool Attach Error] {err}"]}

    if ns == "tool" and sub == "run":
        ident = str(flags.get("name") or (pos[0] if pos else "")).strip()
        extra_args = str(flags.get("args") or " ".join(pos[1:]) or "").strip()
        try:
            res = run_attached_tool(conn, ident, raw_args=extra_args, actor=actor, role=role, mode=mode)
            lines = [res["summary"]]
            if res.get("installHint"):
                lines.append(f"  Desktop Install Hint: {res['installHint']}")
            for ln in res.get("outputLines", [])[:30]:
                lines.append(f"  {ln}")
            return {"kind": "output", "ok": bool(res.get("ok")), "lines": lines}
        except ValueError as err:
            return {"kind": "output", "ok": False, "lines": [f"[Tool Run Error] {err}"]}

    if ns == "tool" and sub in ("detach", "remove"):
        ident = pos[0] if pos else ""
        ok = detach_attached_tool(conn, ident, actor=actor, role=role, mode=mode)
        return {
            "kind": "output",
            "ok": ok,
            "lines": [f"Detached tool '{ident}'." if ok else f"Attached tool '{ident}' not found."],
        }

    if ns == "toolchain" and sub in ("script", "bundle"):
        os_target = str(flags.get("os") or "linux")
        if sub == "bundle":
            prof = str(flags.get("profile") or "all")
            scr = build_unified_installer_bundle(os_target, prof)
        else:
            raw_tools = str(flags.get("tools") or "")
            tool_ids = [x.strip() for x in raw_tools.split(",") if x.strip()] if raw_tools else []
            scr = build_portable_bootstrap_script(tool_ids, os_target)
        return {
            "kind": "output",
            "ok": True,
            "lines": [f"Generated {scr['filename']} ({scr['toolCount']} tools):"] + scr["script"].splitlines()[:48],
        }

    if ns == "toolchain" and sub == "install":
        tid_pkg = str(flags.get("tool") or (pos[0] if pos else "")).strip()
        os_target = str(flags.get("os") or "") or None
        try:
            res = install_toolchain_package(
                conn,
                tool_id=tid_pkg,
                target_os=os_target,
                execute_pip=True,
                actor=actor,
                role=role,
                mode=mode,
            )
            plan = res.get("plan") or {}
            return {
                "kind": "output",
                "ok": bool(res.get("ok")),
                "lines": [
                    f"[{res.get('status', 'ready').upper()}] {res.get('message')}",
                    f"  Install Command: {plan.get('recommendedCommand', 'N/A')}",
                    f"  Python Bridge: {plan.get('pythonBridgeTool', 'N/A')}",
                ],
            }
        except ValueError as err:
            return {"kind": "output", "ok": False, "lines": [f"[Toolchain Install Error] {err}"]}

    if (ns == "settings" and sub in ("show", "list", "")) or (ns == "policy" and sub in ("status", "show", "")):
        cfg = get_platform_settings(conn)
        return {
            "kind": "output",
            "ok": True,
            "lines": [
                "BLACK TIGER Governance & Security Policy Settings:",
                f"  Organization: {cfg.get('enterpriseOrgName')}",
                f"  Read-Only Default: {cfg.get('readOnlyDefault')} | Strict Scope: {cfg.get('strictScopeEnforcement')} | SSRF Guard: {cfg.get('ssrfGuardEnabled')}",
                f"  DLP Auto-Redact: {cfg.get('dlpAutoRedact')} | Auto Plan Critical: {cfg.get('autoPlanOnCritical')}",
                f"  Max Autonomous AI Steps: {cfg.get('autonomousMaxSteps')} | Rate Limit RPM: {cfg.get('defaultRateLimitRpm')}",
                f"  Compliance Frameworks: {', '.join(cfg.get('complianceFrameworks') or [])}",
            ],
        }

    if ns == "provenance" and sub in ("verify", "status", ""):
        prov = verify_origin_provenance(conn)
        return {
            "kind": "output",
            "ok": prov["brandIntact"],
            "data": prov,
            "lines": [
                f"BLACK TIGER Origin Provenance Verification ({prov['status']}):",
                f"  Canonical Brand: {prov['canonicalBrand']} v{prov['canonicalVersion']} | Origin Repo: {prov['canonicalRepo']}",
                f"  Founder & Architect: {prov['founder']['name']} <{prov['founder']['email']}>",
                f"  Instance ID: {prov['instanceId']} | Verified Core Files: {prov['verifiedFileCount']}",
                f"  Source Merkle Root (SHA-256): {prov['sourceMerkleRoot']}",
                f"  HMAC Attestation Signature: {prov['attestationSignature'][:32]}...",
                *(
                    ["  [TAMPER ALERTS] " + "; ".join(prov["tamperFlags"])]
                    if prov["tamperFlags"]
                    else ["  [INTEGRITY] Zero unauthorized brand or copyright tampering detected."]
                ),
            ],
        }

    if ns == "shield":
        if sub == "reseal" and role == "admin":
            res = seal_core_vault(conn, reason="btcl_admin_reseal")
            return {
                "kind": "output",
                "ok": bool(res.get("ok")),
                "data": res,
                "lines": [
                    f"[SHIELD] Reseal status={'OK' if res.get('ok') else 'BLOCKED'} | Files={res.get('sealedFiles', 0)}",
                    *(res.get("alerts") or []),
                ],
            }
        sh = evaluate_runtime_shield(conn)
        return {
            "kind": "output",
            "ok": not sh["lockedDown"],
            "data": sh,
            "lines": [
                f"BLACK TIGER Anti-Clone & Vault Shield ({sh['shieldStatus']}):",
                f"  Cipher: {sh['encryptionCipher']}",
                f"  Sealed Vault Modules: {sh['verifiedModulesCount']}/{sh['encryptedModulesCount']} verified",
                f"  Canonical Identity Hash: {sh['canonicalIdentityHash']}",
                f"  Founder Lock: Immutable ({sh['founderLocked']}) | UI Copy Lock: {sh['founderCopyProtected']}",
                *(
                    [f"  [ALERT] {r}" for r in sh["lockReasons"]]
                    if sh["lockReasons"]
                    else ["  [STATUS] Zero tampering detected. Execution & AI API channels authenticated."]
                ),
            ],
        }

    if ns == "heal":
        if sub in ("status", "watchdog", ""):
            wd = run_backend_watchdog(conn)
            lines = [
                f"BLACK TIGER Autonomous Self-Healing Watchdog ({wd['watchdogStatus']} | Health={wd['overallHealthScore']}/100):",
                f"  Offline Capable: YES (Local Python + SQLite Engine) | Auto-Heal w/ AI API: {'ON' if wd['autoHealWithAi'] else 'OFF'}",
                f"  Active AI Connection: {'CONNECTED (' + wd['activeAiProviderName'] + ')' if wd['aiConnectionAvailable'] else 'OFFLINE STANDBY'}",
                f"  Incidents: open={wd['openIncidentsCount']} | auto_healed={wd['healedIncidentsCount']} | dynamic_modules={len(wd['dynamicModules'])}",
            ]
            for s in wd["subsystems"]:
                lines.append(f"  [{s['status'].upper()}] {s['name']}: {s['detail']}")
            return {"kind": "output", "ok": True, "data": wd, "lines": lines}

        if sub in ("modules", "list"):
            mods = list_dynamic_modules(conn)
            return {
                "kind": "output",
                "ok": True,
                "data": {"modules": mods},
                "lines": [f"AST-Verified Dynamic Python Capabilities ({len(mods)}):"] + (
                    [f"  {m['id']} | {m['name']} | {m['category']} | runs={m['runCount']} | {m['title']}" for m in mods]
                    if mods
                    else ['  No dynamic modules installed yet. Try: bt heal develop "Build an IP CIDR analyzer"']
                ),
            }

        if sub == "run":
            ident = str(flags.get("module") or (pos[0] if pos else "")).strip()
            tgt = str(flags.get("target") or (pos[1] if len(pos) > 1 else "example.com")).strip()
            try:
                res = run_dynamic_module(conn, ident, {"target": tgt, "sample": tgt}, actor=actor, role=role, mode=mode)
                return {
                    "kind": "output",
                    "ok": True,
                    "data": res,
                    "lines": [
                        f"[SANDBOX OK] {res['moduleId']} ({res['moduleName']}):",
                        f"  Result: {res['result']}",
                    ],
                }
            except (ValueError, RuntimeError) as err:
                return {"kind": "output", "ok": False, "lines": [f"[Dynamic Module Error] {err}"]}

        if sub == "develop":
            req_text = " ".join(pos).strip() or str(flags.get("prompt") or flags.get("req") or "").strip()
            if not req_text:
                return {"kind": "output", "ok": False, "lines": ['Usage: bt heal develop "Describe the Python capability to build"']}
            return {
                "kind": "ai_develop_route",
                "ok": True,
                "naturalPrompt": req_text,
                "lines": [f"[BTCL -> AI Auto-Developer] Synthesizing AST-sandboxed Python capability: \"{req_text}\""],
            }

        if sub in ("report", "test", "simulate"):
            fault_msg = " ".join(pos).strip() or str(flags.get("error") or "Simulated scope configuration fault")
            subsys = str(flags.get("subsystem") or "scope_baseline")
            cap = report_and_self_heal_incident(
                conn,
                subsystem=subsys,
                error_type="ReportedFault",
                error_message=fault_msg,
                actor=actor,
                role=role,
                mode=mode,
            )
            inc = cap.get("incident") or {}
            return {
                "kind": "output",
                "ok": True,
                "data": cap,
                "lines": [
                    f"[SELF-HEAL {inc.get('status', '').upper()}] {inc.get('id')}: {inc.get('resolutionSummary')}",
                ],
            }

    if ns == "license":
        if sub in ("status", "show", ""):
            st = get_license_status(conn)
            act = st.get("activeLicense")
            lines = [
                f"BLACK TIGER License Status (Origin: {st['canonicalRepo']} | Instance: {st['instanceId']}):",
                f"  Provenance: {st['provenanceStatus']} | Active Free License: {'YES' if st['activated'] else 'NOT YET ACTIVATED'}",
            ]
            if act:
                lines.append(
                    f"  Key: {act['licenseKey']} | Holder: {act['holderName']} <{act['holderEmail']}> | Tier: {act['tier']} | Expires: {act['expiresAt']}"
                )
            else:
                lines.append('  Run: bt license activate --name "<Your Name>" --email "<your@email.com>"')
            return {"kind": "output", "ok": True, "data": st, "lines": lines}
        if sub == "activate":
            hname = str(flags.get("name") or (pos[0] if pos else "Authorized Operator")).strip()
            hemail = str(flags.get("email") or (pos[1] if len(pos) > 1 else "")).strip()
            horg = str(flags.get("org") or "Independent Security Team").strip()
            htier = str(flags.get("tier") or "community_free").strip()
            try:
                lic = activate_free_license(
                    conn,
                    holder_name=hname,
                    holder_email=hemail,
                    organization=horg,
                    tier=htier,
                    attribution_accepted=True,
                    actor=actor,
                    role=role,
                    mode=mode,
                )
                return {
                    "kind": "output",
                    "ok": True,
                    "data": lic,
                    "lines": [
                        f"[LICENSE ACTIVATED] Key: {lic['licenseKey']} ({lic['tier']})",
                        f"  Holder: {lic['holderName']} <{lic['holderEmail']}> | Org: {lic['organization']}",
                        f"  Origin Repo Binding: {lic['originRepo']} | Signature: {lic['signature'][:24]}...",
                    ],
                }
            except ValueError as err:
                return {"kind": "output", "ok": False, "lines": [f"[License Error] {err}"]}
        if sub == "verify":
            lkey = str(flags.get("key") or (pos[0] if pos else "")).strip()
            ver = verify_license_key(conn, lkey)
            return {
                "kind": "output",
                "ok": bool(ver.get("valid")),
                "data": ver,
                "lines": [f"[{'VALID' if ver.get('valid') else 'INVALID'}] {ver.get('reason')}"],
            }

    if ns in ("update", "updates"):
        if sub == "check":
            res = check_github_updates(conn, actor=actor, role=role, mode=mode)
            lines = [
                f"GitHub Upstream Update Check ({res['upstreamRepo']}@{res['branch']} | Mode={res['preferences']['requirementMode']}):",
                f"  {res.get('checkNotes', '')}",
                f"  Pending Consent Updates: {res['pendingCount']} | Total Tracked: {len(res['updates'])}",
            ]
            for u in res["updates"][:6]:
                lines.append(f"  [{u['consentStatus'].upper()}] {u['id']} | {u['tagOrSha']} — {u['title']}")
            return {"kind": "output", "ok": True, "data": res, "lines": lines}
        if sub in ("list", "status", ""):
            st = get_update_status(conn)
            lines = [
                f"BLACK TIGER Update Queue (v{st['currentVersion']} | Repo={st['upstreamRepo']} | Mode={st['preferences']['requirementMode']}):",
                f"  Pending User Consent: {st['pendingCount']}",
            ] + [
                f"  {u['id']} | [{u['consentStatus'].upper()}] | {u['category']} | {u['tagOrSha']} — {u['title']}"
                for u in st["updates"][:10]
            ]
            return {"kind": "output", "ok": True, "data": st, "lines": lines}
        if sub in ("accept", "defer"):
            uid = str(flags.get("id") or (pos[0] if pos else "")).strip()
            try:
                upd = respond_to_github_update(
                    conn,
                    update_id=uid,
                    decision=sub,
                    user_note=str(flags.get("note") or "CLI operator consent decision"),
                    actor=actor,
                    role=role,
                    mode=mode,
                )
                return {
                    "kind": "output",
                    "ok": True,
                    "data": upd,
                    "lines": [f"[UPDATE {upd['consentStatus'].upper()}] {upd['id']} ({upd['tagOrSha']}) — {upd['title']}"],
                }
            except ValueError as err:
                return {"kind": "output", "ok": False, "lines": [f"[Update Error] {err}"]}

    if ns in ("release", "releases", "desktop"):
        if sub in ("manual", "docs", "guide"):
            man = get_user_manual_payload()
            preview = man["content"].splitlines()[:28]
            return {
                "kind": "output",
                "ok": True,
                "data": man,
                "lines": [
                    f"BLACK TIGER Open-Source User Manual ({man['path']} | {man['bytes']} bytes | sha256={man['sha256'][:16]}...):",
                    f"  Public GitHub Repository: {PUBLIC_GITHUB_URL}",
                    "------------------------------------------------------------------------",
                    *preview,
                ],
            }
        cat = get_distribution_catalog()
        lines = [
            f"BLACK TIGER Multi-OS Public Release Catalog (v{cat['version']} | Repo: {cat['publicRepoUrl']}):",
            f"  Git Clone: {cat['cloneCommand']}",
            f"  Releases:  {cat['releasesUrl']}",
            f"  Manual:    {cat['userManual']['path']} ({cat['userManual']['bytes']} bytes)",
        ]
        for p in cat["platforms"]:
            lines.append(f"  [{p['id'].upper().ljust(8)}] {p['name']} -> {p['releaseArtifactName']}")
            lines.append(f"             Installer: {p['installerScriptPath']} | Run: {p['quickCommand']}")
        return {"kind": "output", "ok": True, "data": cat, "lines": lines}

    if ns == "scope" and sub == "list":
        scopes = list_scopes(conn)
        return {
            "kind": "output",
            "ok": True,
            "lines": [f"Authorization Scopes ({len(scopes)}):"] + [
                f"  {s['id']} | {s['status'].upper()} | {s['name']} | Targets: {', '.join(s['targets'])}"
                for s in scopes
            ],
        }

    if ns == "scope" and sub == "check":
        chk_target = str(flags.get("target") or (pos[0] if pos else "https://example.com"))
        chk_scope = str(flags.get("scope") or (pos[1] if len(pos) > 1 else "SCOPE-LAB-DEFAULT"))
        ssrf = validate_external_http_target(chk_target) if chk_target.startswith("http") else {"valid": True, "reason": "Non-HTTP target"}
        tool_obj = get_tool_by_id("web.passive_headers")
        pol = evaluate_tool_policy(conn, tool=tool_obj, role=role, target=chk_target, scope_id=chk_scope) if tool_obj else {"allowed": False, "reason": "No tool"}
        return {
            "kind": "output",
            "ok": bool(ssrf.get("valid") and pol.get("allowed")),
            "lines": [
                f"Scope & SSRF Check: Target={chk_target} | Scope={chk_scope}",
                f"  SSRF Guard: {'PASS' if ssrf.get('valid') else 'BLOCKED'} ({ssrf.get('reason', 'OK')})",
                f"  Scope Policy: {'ALLOWED' if pol.get('allowed') else 'BLOCKED'} ({pol.get('reason', 'OK')})",
            ],
        }

    if ns == "tools" and sub == "list":
        return {
            "kind": "output",
            "ok": True,
            "lines": [f"Registered Python Backend Tools ({len(TOOL_REGISTRY)}):"] + [
                f"  {t['id'].ljust(32)} [{t['riskClassification']}] scope={t['requiresAuthorizationScope']} approval={t['requiresApproval']}"
                for t in TOOL_REGISTRY
            ],
        }

    if ns == "jobs" and sub == "list":
        jobs = list_jobs(conn)[:12]
        return {"kind": "output", "ok": True, "lines": [f"Recent Jobs ({len(jobs)}):"] + [f"  {j['id']} | {j['status'].upper()} | {j['toolId']} | {j['summary']}" for j in jobs]}

    if ns == "security" and sub == "assets":
        assets = list_assets(conn)
        return {"kind": "output", "ok": True, "lines": [f"Monitored Assets ({len(assets)}):"] + [f"  {a['id']} | {a['type'].upper()} | {a['target']} | Risk: {a['riskScore']}/100" for a in assets]}

    target = str(flags.get("target") or (pos[0] if pos else ""))
    scope_id = str(flags["scope"]) if isinstance(flags.get("scope"), str) else None
    explicit_approval_id = f"CLI-{actor}" if flags.get("approve") else None
    tool_id = ""
    tool_params: Dict[str, Any] = {}
    binary_view = "all"
    lang_view = "disasm"

    if ns in ("system", "sys") and sub == "info":
        tool_id = "system.inspect_host"
    elif (ns in ("system", "sys") and sub in ("health", "env", "hardening")) or (ns == "security" and sub == "audit"):
        tool_id = "system.health_audit"
    elif ns in ("system", "sys") and sub in ("processes", "ps"):
        tool_id = "system.process_audit"
    elif ns in ("system", "sys", "net", "network") and sub in ("ports", "sockets", "baseline"):
        tool_id = "system.port_baseline"
        target = target or "localhost"
    elif ns == "web" and sub in ("assess", "headers"):
        tool_id = "web.passive_headers"
        target = target or "https://example.com"
    elif ns == "web" and sub == "tls":
        tool_id = "ssl.tls_inspector"
        target = target or "https://example.com"
    elif ns == "web" and sub == "dns":
        tool_id = "dns.recon_audit"
        target = target or "example.com"
    elif ns in ("network", "net") and sub in ("discover", "trace"):
        tool_id = "network.scope_discovery"
        target = target or "example.com"
    elif ns == "api" and sub in ("analyze", "audit"):
        tool_id = "api.spec_audit"
        target = target or "api://sandbox-auth-v2"
    elif ns == "binary" and sub in ("native-scan", "c-scan"):
        tool_id = "binary.native_scan"
        target = target or "sample-beacon-sim.elf"
        tool_params["sampleName"] = target
    elif (ns == "binary" and sub in ("inspect", "entropy", "strings")) or (ns == "reverse" and sub == "analyze"):
        tool_id = "binary.static_inspect"
        target = target or "sample-beacon-sim.elf"
        tool_params["sampleName"] = target
        binary_view = sub
    elif ns == "reverse" and sub in ("disasm", "rop"):
        tool_id = "lowlevel.compile_inspect"
        lang_val = (pos[0] if pos else target or "c").lower()
        target = lang_val
        tool_params["language"] = lang_val
        tool_params["action"] = "compile"
        lang_view = "disasm"
    elif ns == "malware" and sub == "analyze":
        tool_id = "malware.sandbox_lab"
        sb = str(flags.get("sandbox") or target or "sample-beacon-sim.elf")
        target = sb
        tool_params["sampleName"] = sb
    elif ns == "crypto" and sub == "audit":
        tool_id = "crypto.audit_config"
        target = target or "workspace"
    elif ns == "fix" and sub == "suggest":
        tool_id = "remediation.plan_generate"
        fid = str(flags.get("finding") or target or (list_findings(conn)[0]["id"] if list_findings(conn) else "FINDING-001"))
        target = fid
        tool_params["findingId"] = fid
    elif ns == "fix" and sub == "apply":
        tool_id = "remediation.apply_with_approval"
        pid = str(flags.get("plan") or target)
        target = pid
        tool_params["planId"] = pid
    elif ns == "report" and sub == "generate":
        tool_id = "report.generate"
        tool_params["format"] = str(flags.get("format") or "markdown")
    elif ns == "cloud" and sub == "audit":
        tool_id = "cloud.posture_audit"
        target = target or "aws-iam-policy"
    elif ns == "app" and sub == "audit":
        tool_id = "app.dependency_audit"
        target = target or "requirements.txt"
    elif ns == "wireless" and sub == "audit":
        tool_id = "wireless.audit_profile"
        target = target or "corp-wlan"
    elif ns == "mobile" and sub == "audit":
        tool_id = "mobile.manifest_audit"
        target = target or "AndroidManifest.xml"
    elif ns in ("social", "phishing") and sub == "audit":
        tool_id = "phishing.defense_audit"
        target = target or "example.com"
    elif ns == "password" and sub == "audit":
        tool_id = "auth.password_audit"
        target = target or "policy"
    elif ns == "password" and sub == "hashid":
        tool_id = "auth.hash_identify"
        hval = str(flags.get("hash") or (pos[0] if pos else target or "$argon2id$v=19$m=65536$test$hash"))
        target = hval
        tool_params["hashValue"] = hval
    elif ns == "payload" and sub in ("test", "lab", "yara"):
        tool_id = "payload.detection_lab"
        target = target or "canary"
    elif ns == "exploit" and sub in ("check", "map", "kev"):
        tool_id = "exploit.cve_mapper"
        target = target or "OpenSSH_8.9p1"
    elif ns == "forensics" and sub in ("triage", "analyze"):
        tool_id = "forensics.log_triage"
        target = target or "auth.log"
    elif ns == "threat" and sub == "hunt":
        tool_id = "forensics.log_triage"
        ioc = str(flags.get("ioc") or target or "198.51.100.42")
        target = ioc
        tool_params["logText"] = f"2026-12-09T12:00:00Z threat-hunt IOC probe src={ioc} status=ALERT"
    elif ns == "enterprise" and sub in ("analyze", "siem"):
        tool_id = "enterprise.data_analyze"
        ds = str(flags.get("dataset") or target or "cloudtrail")
        target = ds
        tool_params["datasetName"] = ds
    elif ns == "enterprise" and sub == "dlp":
        tool_id = "enterprise.dlp_inspect"
        txt = str(flags.get("text") or target or "")
        target = "dlp-dataset"
        if txt:
            tool_params["text"] = txt
    elif ns == "enterprise" and sub in ("compliance", "audit"):
        tool_id = "enterprise.compliance_audit"
        fw = str(flags.get("framework") or target or "all")
        target = fw
        tool_params["framework"] = fw
    elif ns == "protocol" and sub in ("inspect", "audit"):
        tool_id = "protocol.header_audit"
        target = target or "jwt"
    elif ns == "ssl" and sub in ("inspect", "audit", "check"):
        tool_id = "ssl.tls_inspector"
        target = target or "https://example.com"
    elif ns == "dns" and sub in ("recon", "audit", "discover"):
        tool_id = "dns.recon_audit"
        target = target or "example.com"
    elif ns == "sbom" and sub in ("scan", "audit"):
        tool_id = "vuln.sbom_scanner"
        target = target or "requirements.txt"
    elif ns == "container" and sub in ("audit", "scan"):
        tool_id = "container.hardening_audit"
        target = target or "Dockerfile"
    elif ns == "secret" and sub in ("scan", "audit"):
        tool_id = "secret.repo_scanner"
        target = target or "config.env"
    elif ns == "incident" and sub in ("plan", "playbook"):
        tool_id = "incident.playbook_engine"
        target = target or "FINDING-001"
    elif ns == "toolchain" and sub in ("recommend", "check", "list"):
        tool_id = "toolchain.recommend"
        query_words = [w for w in [target, *pos[1:]] if w]
        task_q = " ".join(query_words) if query_words else "general cybersecurity"
        target = task_q
        tool_params["task"] = task_q
        if isinstance(flags.get("os"), str):
            tool_params["targetOs"] = flags["os"]
    elif ns == "lang" and sub in ("list", "matrix", "check"):
        tool_id = "lowlevel.language_matrix"
        target = "host"
    elif ns == "lang" and sub in ("compile", "audit", "checksec", "sections", "symbols"):
        tool_id = "lowlevel.compile_inspect"
        lang_val = (pos[0] if pos else target or "c").lower()
        target = lang_val
        tool_params["language"] = lang_val
        tool_params["action"] = "audit" if sub == "audit" else "compile"
        if isinstance(flags.get("code"), str):
            tool_params["sourceCode"] = flags["code"]
        lang_view = sub
    elif ns == "asm" and sub in ("inspect", "compile", "audit", "checksec"):
        tool_id = "lowlevel.compile_inspect"
        target = "asm"
        tool_params["language"] = "asm"
        tool_params["action"] = "compile" if sub != "audit" else "audit"
        lang_view = sub
    else:
        return {
            "kind": "output",
            "ok": False,
            "lines": [
                f"[BTCL Error] Unrecognized command: '{raw_input}'",
                "Type 'blacktiger --help' for supported BTCL syntax or enter natural language.",
            ],
        }

    outcome = execute_tool(
        conn,
        actor=actor,
        role=role,
        mode=mode,
        command=raw_input,
        tool_id=tool_id,
        target=target,
        scope_id=scope_id,
        explicit_approval_id=explicit_approval_id,
        params=tool_params,
    )
    lines = [f"[{outcome['job']['id']}] Tool: {tool_id} · Status: {outcome['job']['status'].upper()}", outcome["summary"]]
    for f in outcome.get("createdFindings") or []:
        lines.append(f"  • {f['id']} [{f['severity'].upper()} / {f['confidence']}] {f['title']}")
    data = outcome.get("data") or {}
    if outcome["ok"] and tool_id == "system.inspect_host" and "snapshot" in data:
        s = data["snapshot"]
        lines.append(f"  Host: {s['hostname']} | OS: {s['platform']} | Arch: {s['arch']} | RAM: {s['memoryUsagePct']}%")
    elif outcome["ok"] and tool_id == "system.health_audit" and "snapshot" in data:
        s = data["snapshot"]
        for chk in (s.get("envHardeningChecks") or []) + (s.get("workspaceChecks") or []):
            lines.append(f"  [{chk['status'].upper()}] {chk['check']}: {chk['detail']}")
    elif outcome["ok"] and tool_id == "system.process_audit":
        for p in (data.get("processes") or [])[:15]:
            lines.append(f"  PID {str(p['pid']).rjust(6)} | {p['name'].ljust(16)} | {p['cmdline']}")
    elif outcome["ok"] and tool_id == "system.port_baseline":
        for lnr in (data.get("listeners") or [])[:15]:
            lines.append(f"  {lnr['protocol']} {lnr['localAddress']}:{lnr['localPort']} ({lnr['state']})")
    elif outcome["ok"] and tool_id == "binary.static_inspect":
        lines.append(f"  Format: {data.get('detectedFormat')} | Size: {data.get('sizeBytes')}B | Entropy: {data.get('entropy')} | SHA-256: {data.get('sha256')}")
        if binary_view == "strings":
            for st in (data.get("extractedStrings") or [])[:20]:
                lines.append(f"  [STR] {st}")
        elif binary_view == "entropy":
            lines.append(f"  [ENTROPY] Shannon={data.get('entropy')}/8.0 | Magic={data.get('magicHex')} | Indicators={len(data.get('indicators') or [])}")
    elif outcome["ok"] and tool_id == "malware.sandbox_lab":
        lines.append(f"  MITRE ATT&CK: {', '.join(data.get('mitreTechniques', []))}")
    elif outcome["ok"] and tool_id == "lowlevel.language_matrix":
        for lg in data.get("languages", []):
            status_lbl = f"READY ({lg.get('activeBinary')})" if lg.get("ready") else "INSTALL_READY"
            lines.append(f"  [{status_lbl}] {lg['name']} — {lg.get('detectedVersion') or lg['installCommands'].get('linux_apt', '')}")
    elif outcome["ok"] and tool_id == "lowlevel.compile_inspect":
        mit = data.get("mitigations") or {}
        if mit:
            lines.append(f"  [ELF CHECKSEC] PIE={mit.get('pie')} | NX={mit.get('nx')} | RELRO={mit.get('relro')} | Canary={mit.get('stackCanary')}")
        if lang_view == "sections":
            for hline in (data.get("elfHeadersPreview") or [])[:25]:
                lines.append(f"  [ELF] {hline}")
        elif lang_view == "symbols":
            for sline in (data.get("symbolsPreview") or [])[:25]:
                lines.append(f"  [SYM] {sline}")
        else:
            for dline in (data.get("disassemblyPreview") or [])[:16]:
                lines.append(f"  [DISASM] {dline}")
    elif outcome["ok"] and tool_id == "enterprise.data_analyze":
        lines.append(
            f"  [SIEM] Dataset={data.get('datasetName')} | Records={data.get('recordsAnalyzed')} | HighRisk={data.get('highRiskEvents')} | RiskScore={data.get('enterpriseRiskScore')}/100"
        )
        for m in (data.get("mitreAttackMappings") or [])[:8]:
            lines.append(f"  [MITRE {m['id']}] {m['tactic']} — {m['name']} (line {m['sampleLine']})")
        for ip in (data.get("topSourceIps") or [])[:5]:
            lines.append(f"  [IP] {ip['ip']} ({ip['events']} events)")
    elif outcome["ok"] and tool_id == "enterprise.dlp_inspect":
        lines.append(f"  [DLP] Total Sensitive Matches={data.get('totalFindings')}")
        for f in (data.get("findings") or [])[:10]:
            lines.append(
                f"  [{f['severity'].upper()}] {f['type']} ({f['occurrences']}x) · Control={f['complianceControl']} · Sample={f['maskedSample']}"
            )
    elif outcome["ok"] and tool_id == "enterprise.compliance_audit":
        lines.append(
            f"  [COMPLIANCE] Overall Readiness={data.get('overallReadinessPct')}% | OpenCritical={data.get('openCriticalFindings')} | OpenHigh={data.get('openHighFindings')}"
        )
        for fw in data.get("frameworks") or []:
            lines.append(
                f"  [{fw['id'].upper()}] {fw['name']}: {fw['readinessScore']}% ({fw['passedControls']}/{fw['totalControls']} controls pass)"
            )
    elif outcome["ok"] and tool_id == "auth.hash_identify":
        lines.append(f"  [HASHID] Input Length={data.get('hashLength')} chars")
        for c in data.get("candidates") or []:
            lines.append(f"  [CANDIDATE] {c['algorithm']} | Strength={c['strength']} | {c['note']}")
    elif outcome["ok"] and tool_id == "binary.native_scan":
        metrics = data.get("metrics") or {}
        lines.append(
            f"  [C-ENGINE] {data.get('nativeEngine')} | Label={data.get('label')} | Bytes={metrics.get('bytes', 0)} | Entropy={metrics.get('entropy', 0)}/8.0 | ASCII={metrics.get('asciiCount', 0)} | PackedSuspect={data.get('packedOrEncryptedSuspect')}"
        )
    return {
        "kind": "output",
        "ok": outcome["ok"],
        "lines": lines,
        "data": data,
        "jobId": outcome["job"]["id"],
        "reportId": (outcome.get("createdReport") or {}).get("id"),
        "planId": (outcome.get("createdPlan") or {}).get("id"),
        "requiresApproval": outcome.get("requiresApproval", False),
    }
