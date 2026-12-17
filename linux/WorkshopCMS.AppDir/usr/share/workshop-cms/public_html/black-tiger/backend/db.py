import hashlib
import json
import os
import platform
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def get_connection(db_path: Optional[str] = None) -> sqlite3.Connection:
    resolved = db_path or os.environ.get(
        "BLACKTIGER_DB_PATH", os.path.join(os.getcwd(), "blacktiger.db")
    )
    try:
        conn = sqlite3.connect(resolved, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA foreign_keys = ON;")
        init_schema(conn)
        seed_initial_workspace(conn)
        return conn
    except sqlite3.DatabaseError as err:
        # Self-heal malformed or corrupted database file (e.g. broken WAL from container hard termination)
        print(f"[BLACK TIGER DB] Database error detected ({err}), resetting corrupted database...", flush=True)
        try:
            conn.close()
        except Exception:
            pass
        for suffix in ("", "-wal", "-shm"):
            target_f = f"{resolved}{suffix}"
            if os.path.exists(target_f):
                try:
                    os.remove(target_f)
                except Exception:
                    pass
        conn = sqlite3.connect(resolved, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA foreign_keys = ON;")
        init_schema(conn)
        seed_initial_workspace(conn)
        return conn


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS devices (
            id TEXT PRIMARY KEY,
            hostname TEXT NOT NULL,
            os_name TEXT NOT NULL,
            os_release TEXT NOT NULL,
            arch TEXT NOT NULL,
            cpu_model TEXT NOT NULL,
            cpu_cores INTEGER NOT NULL,
            memory_total_gb REAL NOT NULL,
            memory_used_gb REAL NOT NULL,
            agent_version TEXT NOT NULL,
            enrollment_status TEXT NOT NULL,
            last_heartbeat TEXT NOT NULL,
            is_local_host INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS assets (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            type TEXT NOT NULL,
            target TEXT NOT NULL,
            environment TEXT NOT NULL,
            owner TEXT NOT NULL,
            risk_score INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL,
            last_scanned_at TEXT,
            tags_json TEXT NOT NULL DEFAULT '[]'
        );

        CREATE TABLE IF NOT EXISTS scopes (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            targets_json TEXT NOT NULL,
            permitted_methods_json TEXT NOT NULL,
            intensity_limit TEXT NOT NULL,
            rate_limit_rpm INTEGER NOT NULL,
            valid_from TEXT NOT NULL,
            valid_until TEXT NOT NULL,
            owner_approval TEXT NOT NULL,
            status TEXT NOT NULL,
            read_only_default INTEGER NOT NULL DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS findings (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            severity TEXT NOT NULL,
            confidence TEXT NOT NULL,
            category TEXT NOT NULL,
            asset_id TEXT NOT NULL,
            asset_target TEXT NOT NULL,
            source_mode TEXT NOT NULL,
            status TEXT NOT NULL,
            description TEXT NOT NULL,
            why_it_matters TEXT NOT NULL,
            evidence_json TEXT NOT NULL,
            recommended_fix TEXT NOT NULL,
            detected_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS remediation_plans (
            id TEXT PRIMARY KEY,
            finding_id TEXT NOT NULL,
            title TEXT NOT NULL,
            impact_summary TEXT NOT NULL,
            reboot_required INTEGER NOT NULL DEFAULT 0,
            backup_strategy TEXT NOT NULL,
            rollback_steps_json TEXT NOT NULL,
            steps_json TEXT NOT NULL,
            verification_check TEXT NOT NULL,
            status TEXT NOT NULL,
            requested_by TEXT NOT NULL,
            approved_by TEXT,
            created_at TEXT NOT NULL,
            applied_at TEXT,
            verification_result TEXT
        );

        CREATE TABLE IF NOT EXISTS jobs (
            id TEXT PRIMARY KEY,
            command TEXT NOT NULL,
            tool_id TEXT NOT NULL,
            mode TEXT NOT NULL,
            target TEXT NOT NULL,
            scope_id TEXT,
            status TEXT NOT NULL,
            progress INTEGER NOT NULL DEFAULT 0,
            summary TEXT NOT NULL,
            result_json TEXT,
            created_at TEXT NOT NULL,
            completed_at TEXT
        );

        CREATE TABLE IF NOT EXISTS audit_events (
            id TEXT PRIMARY KEY,
            timestamp TEXT NOT NULL,
            actor TEXT NOT NULL,
            role TEXT NOT NULL,
            mode TEXT NOT NULL,
            action TEXT NOT NULL,
            resource_type TEXT NOT NULL,
            resource_id TEXT NOT NULL,
            outcome TEXT NOT NULL,
            details TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS plugins (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            version TEXT NOT NULL,
            description TEXT NOT NULL,
            platforms_json TEXT NOT NULL,
            enabled INTEGER NOT NULL DEFAULT 1,
            btcl_commands_json TEXT NOT NULL,
            verification_status TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS reports (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            mode TEXT NOT NULL,
            format TEXT NOT NULL,
            created_by TEXT NOT NULL,
            created_at TEXT NOT NULL,
            findings_count INTEGER NOT NULL,
            critical_count INTEGER NOT NULL,
            content TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS ai_messages (
            id TEXT PRIMARY KEY,
            mode TEXT NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            model TEXT NOT NULL,
            tool_calls_json TEXT,
            structured_card_json TEXT,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS system_snapshots (
            id TEXT PRIMARY KEY,
            captured_at TEXT NOT NULL,
            payload_json TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS attached_tools (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL UNIQUE,
            source_type TEXT NOT NULL,
            source_url TEXT NOT NULL DEFAULT '',
            binary_or_entry TEXT NOT NULL,
            local_path TEXT NOT NULL DEFAULT '',
            category TEXT NOT NULL DEFAULT 'External Tool',
            install_status TEXT NOT NULL DEFAULT 'attached',
            default_args TEXT NOT NULL DEFAULT '',
            description TEXT NOT NULL DEFAULT '',
            metadata_json TEXT NOT NULL DEFAULT '{}',
            created_at TEXT NOT NULL,
            last_run_at TEXT
        );

        CREATE TABLE IF NOT EXISTS ai_providers (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            provider_type TEXT NOT NULL,
            base_url TEXT NOT NULL,
            model_name TEXT NOT NULL,
            api_key_secret TEXT NOT NULL DEFAULT '',
            is_active INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            last_verified_at TEXT
        );

        CREATE TABLE IF NOT EXISTS platform_settings (
            key TEXT PRIMARY KEY,
            value_json TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS server_secrets (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS licenses (
            id TEXT PRIMARY KEY,
            license_key TEXT UNIQUE NOT NULL,
            holder_name TEXT NOT NULL,
            holder_email TEXT NOT NULL,
            organization TEXT NOT NULL,
            tier TEXT NOT NULL,
            instance_id TEXT NOT NULL,
            origin_repo TEXT NOT NULL,
            attribution_accepted INTEGER NOT NULL DEFAULT 1,
            signature TEXT NOT NULL,
            status TEXT NOT NULL,
            activated_at TEXT NOT NULL,
            expires_at TEXT
        );

        CREATE TABLE IF NOT EXISTS update_preferences (
            id TEXT PRIMARY KEY,
            upstream_repo TEXT NOT NULL,
            branch TEXT NOT NULL,
            requirement_mode TEXT NOT NULL,
            require_changelog_review INTEGER NOT NULL DEFAULT 1,
            preserve_local_config INTEGER NOT NULL DEFAULT 1,
            auto_check_on_boot INTEGER NOT NULL DEFAULT 1,
            authority_api_url TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS github_updates (
            id TEXT PRIMARY KEY,
            tag_or_sha TEXT NOT NULL,
            title TEXT NOT NULL,
            summary TEXT NOT NULL,
            author TEXT NOT NULL,
            category TEXT NOT NULL,
            source_type TEXT NOT NULL,
            html_url TEXT NOT NULL,
            published_at TEXT NOT NULL,
            consent_status TEXT NOT NULL DEFAULT 'pending_consent',
            requirement_match TEXT NOT NULL DEFAULT 'matches_profile',
            user_note TEXT NOT NULL DEFAULT '',
            responded_at TEXT
        );

        CREATE TABLE IF NOT EXISTS sealed_code_vault (
            file_path TEXT PRIMARY KEY,
            sha256_hash TEXT NOT NULL,
            salt_hex TEXT NOT NULL,
            nonce_hex TEXT NOT NULL,
            ciphertext_b64 TEXT NOT NULL,
            mac_hex TEXT NOT NULL,
            byte_length INTEGER NOT NULL,
            sealed_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS self_healing_incidents (
            id TEXT PRIMARY KEY,
            subsystem TEXT NOT NULL,
            error_type TEXT NOT NULL,
            error_message TEXT NOT NULL,
            traceback_text TEXT NOT NULL DEFAULT '',
            severity TEXT NOT NULL DEFAULT 'high',
            status TEXT NOT NULL DEFAULT 'pending',
            healing_strategy TEXT NOT NULL DEFAULT '',
            resolution_summary TEXT NOT NULL DEFAULT '',
            ai_diagnosis_json TEXT NOT NULL DEFAULT '{}',
            ai_requested INTEGER NOT NULL DEFAULT 0,
            auto_healed INTEGER NOT NULL DEFAULT 0,
            detected_at TEXT NOT NULL,
            resolved_at TEXT
        );

        CREATE TABLE IF NOT EXISTS dynamic_modules (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL UNIQUE,
            title TEXT NOT NULL,
            category TEXT NOT NULL,
            description TEXT NOT NULL,
            source_code TEXT NOT NULL,
            sha256_hash TEXT NOT NULL,
            created_by TEXT NOT NULL,
            origin_incident_id TEXT NOT NULL DEFAULT '',
            verification_status TEXT NOT NULL DEFAULT 'ast_verified',
            enabled INTEGER NOT NULL DEFAULT 1,
            run_count INTEGER NOT NULL DEFAULT 0,
            last_result_json TEXT NOT NULL DEFAULT '{}',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        """
    )
    conn.commit()


def _read_linux_mem_gb() -> tuple[float, float]:
    total_kb = 0
    avail_kb = 0
    try:
        with open("/proc/meminfo", "r", encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("MemTotal:"):
                    total_kb = int(line.split()[1])
                elif line.startswith("MemAvailable:"):
                    avail_kb = int(line.split()[1])
    except OSError:
        return 8.0, 2.4
    if total_kb <= 0:
        return 8.0, 2.4
    total_gb = round(total_kb / (1024 * 1024), 2)
    used_gb = round(max(0, total_kb - avail_kb) / (1024 * 1024), 2)
    return total_gb, used_gb


def _sync_default_scope_methods(conn: sqlite3.Connection) -> None:
    row = conn.execute("SELECT permitted_methods_json FROM scopes WHERE id = ?", ("SCOPE-LAB-DEFAULT",)).fetchone()
    if not row:
        return
    try:
        methods = json.loads(row["permitted_methods_json"])
    except Exception:
        return
    required = [
        "system.inspect_host",
        "system.health_audit",
        "web.passive_headers",
        "network.scope_discovery",
        "ssl.tls_inspector",
        "dns.recon_audit",
        "api.spec_audit",
        "binary.static_inspect",
        "malware.sandbox_lab",
        "crypto.audit_config",
    ]
    changed = False
    for m in required:
        if m not in methods:
            methods.append(m)
            changed = True
    if changed:
        conn.execute(
            "UPDATE scopes SET permitted_methods_json = ? WHERE id = ?",
            (json.dumps(methods), "SCOPE-LAB-DEFAULT"),
        )
        conn.commit()


def _sync_default_ai_provider(conn: sqlite3.Connection) -> None:
    row = conn.execute("SELECT COUNT(*) as c FROM ai_providers").fetchone()
    if row and row["c"] == 0:
        conn.execute(
            """
            INSERT INTO ai_providers (
                id, name, provider_type, base_url, model_name, api_key_secret, is_active, created_at, last_verified_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "PRV-BUILTIN-GEMINI",
                "BLACK TIGER Built-in AI (Google Gemini)",
                "builtin_gemini",
                "https://generativelanguage.googleapis.com",
                "gemini-4-hydrogen",
                "",
                1,
                utc_now(),
                utc_now(),
            ),
        )
        conn.commit()


def seed_initial_workspace(conn: sqlite3.Connection) -> None:
    _sync_default_ai_provider(conn)
    row = conn.execute("SELECT COUNT(*) as c FROM devices").fetchone()
    if row and row["c"] > 0:
        _sync_default_scope_methods(conn)
        return

    now = utc_now()
    future = (datetime.now(timezone.utc) + timedelta(days=90)).isoformat().replace("+00:00", "Z")
    hostname = platform.node() or "blacktiger-host"
    total_mem_gb, used_mem_gb = _read_linux_mem_gb()
    cpu_cores = os.cpu_count() or 2

    conn.execute(
        """
        INSERT INTO devices (
            id, hostname, os_name, os_release, arch, cpu_model, cpu_cores,
            memory_total_gb, memory_used_gb, agent_version, enrollment_status,
            last_heartbeat, is_local_host
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "DEV-LOCAL-01",
            hostname,
            platform.system(),
            platform.release(),
            platform.machine(),
            platform.processor() or "x86_64 Virtual CPU",
            cpu_cores,
            total_mem_gb,
            used_mem_gb,
            "3.0.4-pyagent",
            "enrolled",
            now,
            1,
        ),
    )

    conn.execute(
        """
        INSERT INTO devices (
            id, hostname, os_name, os_release, arch, cpu_model, cpu_cores,
            memory_total_gb, memory_used_gb, agent_version, enrollment_status,
            last_heartbeat, is_local_host
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "DEV-LAB-02",
            "sec-gateway-lab.internal",
            "Linux",
            "6.8.0-hardened",
            "x86_64",
            "AMD EPYC 7763",
            8,
            32.0,
            11.4,
            "3.0.4-pyagent",
            "enrolled",
            now,
            0,
        ),
    )

    assets = [
        ("AST-001", "Local Python Runtime Host", "host", hostname, "lab", "root", 18, "monitored", now, ["local-agent", "python-core", "read-only"]),
        ("AST-002", "Example Web Portal (Authorized Lab)", "web", "https://example.com", "lab", "sec-ops", 34, "monitored", None, ["tls", "headers", "web"]),
        ("AST-003", "Sandbox Auth API Spec", "api", "api://sandbox-auth-v2", "staging", "platform-sec", 42, "at_risk", None, ["openapi", "oauth2", "staging"]),
        ("AST-004", "Isolated Malware Lab Sample Bin", "binary", "lab://sample-beacon-sim.elf", "lab", "threat-research", 65, "isolated", None, ["sandbox", "static-analysis", "elf"]),
    ]
    for a in assets:
        conn.execute(
            "INSERT INTO assets (id, name, type, target, environment, owner, risk_score, status, last_scanned_at, tags_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (*a[:-1], json.dumps(a[-1])),
        )

    conn.execute(
        """
        INSERT INTO scopes (
            id, name, targets_json, permitted_methods_json, intensity_limit,
            rate_limit_rpm, valid_from, valid_until, owner_approval, status, read_only_default
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "SCOPE-LAB-DEFAULT",
            "Authorized Lab & Enrolled Host Scope",
            json.dumps([hostname, "localhost", "https://example.com", "example.com", "api://sandbox-auth-v2", "lab://sample-beacon-sim.elf", "192.168.100.0/24"]),
            json.dumps([
                "system.inspect_host",
                "system.health_audit",
                "web.passive_headers",
                "network.scope_discovery",
                "ssl.tls_inspector",
                "dns.recon_audit",
                "api.spec_audit",
                "binary.static_inspect",
                "malware.sandbox_lab",
                "crypto.audit_config",
            ]),
            "authorized_active",
            30,
            now,
            future,
            "Signed by Security Lead",
            "active",
            1,
        ),
    )

    conn.execute(
        """
        INSERT INTO scopes (
            id, name, targets_json, permitted_methods_json, intensity_limit,
            rate_limit_rpm, valid_from, valid_until, owner_approval, status, read_only_default
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "SCOPE-READONLY-HOST",
            "Local Host Read-Only Diagnostics",
            json.dumps([hostname, "127.0.0.1"]),
            json.dumps(["system.inspect_host", "system.health_audit", "crypto.audit_config"]),
            "passive",
            60,
            now,
            future,
            "System Enrollment Policy",
            "active",
            1,
        ),
    )

    findings = [
        (
            "FINDING-001",
            "Exposed Admin Endpoint",
            "critical",
            "confirmed",
            "Web Security",
            "AST-002",
            "https://example.com/admin",
            "security",
            "open",
            "Administrative management interface path is reachable without IP allowlist or MFA gate verification.",
            "Publicly reachable administrative paths expand brute-force and privilege escalation risk.",
            json.dumps([{"source": "asset.baseline", "observedAt": now, "summary": "Admin route detected without edge IP restriction policy."}]),
            "Restrict /admin path behind VPN/allowlist and require hardware MFA.",
            now,
            now,
        ),
        (
            "FINDING-002",
            "Missing Security Headers",
            "high",
            "suspected",
            "Web Security",
            "AST-002",
            "https://example.com",
            "hacking",
            "investigating",
            "Initial asset registration flags web target for passive HTTP security header verification.",
            "Missing CSP and HSTS headers weaken transport and framing protections.",
            json.dumps([{"source": "asset.baseline", "observedAt": now, "summary": "Pending live passive check via web.passive_headers."}]),
            "Configure Strict-Transport-Security, Content-Security-Policy, and X-Frame-Options.",
            now,
            now,
        ),
        (
            "FINDING-003",
            "Outdated Auth Token Policy",
            "high",
            "confirmed",
            "API Security",
            "AST-003",
            "api://sandbox-auth-v2",
            "security",
            "fix_pending",
            "Bearer token TTL is unset and rate-limiting response headers are missing in auth specification.",
            "Unbounded tokens and missing rate limits increase credential stuffing risk.",
            json.dumps([{"source": "api.spec_audit", "observedAt": now, "summary": "securitySchemes.bearerAuth missing explicit exp & rate-limit policy."}]),
            "Enforce 15-minute JWT TTL and sliding-window per-IP rate limiting.",
            now,
            now,
        ),
    ]
    for f in findings:
        conn.execute(
            """
            INSERT INTO findings (
                id, title, severity, confidence, category, asset_id, asset_target,
                source_mode, status, description, why_it_matters, evidence_json,
                recommended_fix, detected_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            f,
        )

    plugins = [
        ("plg-sys-health", "Python Local Host Health Inspector", "System Diagnostics", "3.0.1", "Read-only Python OS, CPU, memory, and network telemetry collector.", ["Linux", "macOS", "Windows"], 1, ["bt system info", "bt system health scan"], "verified"),
        ("plg-web-passive", "Passive Web Header & TLS Auditor", "Web Security", "2.4.0", "SSRF-guarded HTTP header, CSP, and HSTS verifier.", ["Web", "API"], 1, ["bt web assess"], "verified"),
        ("plg-api-spec", "OpenAPI & Endpoint Schema Auditor", "API Security", "2.1.0", "Detects missing auth schemes, weak CORS, and sensitive query parameters.", ["API", "Cloud"], 1, ["bt api analyze"], "verified"),
        ("plg-binary-lab", "Isolated Static Binary & Malware Lab", "Research Lab", "1.9.2", "Sandboxed SHA-256, entropy, magic-byte, and behavioral simulation analyzer.", ["ELF", "PE", "Mach-O", "Scripts"], 1, ["bt binary inspect", "bt malware analyze"], "sandboxed"),
        ("plg-crypto-audit", "Cryptographic Policy Verifier", "Cryptography", "1.5.0", "Audits hash algorithms, cipher suites, and key strength compliance.", ["Linux", "Web", "Cloud"], 1, ["bt crypto audit"], "verified"),
    ]
    for p in plugins:
        conn.execute(
            "INSERT INTO plugins (id, name, category, version, description, platforms_json, enabled, btcl_commands_json, verification_status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (p[0], p[1], p[2], p[3], p[4], json.dumps(p[5]), p[6], json.dumps(p[7]), p[8]),
        )

    audits = [
        ("AUD-INIT-01", now, "system", "admin", "security", "AGENT_ENROLLMENT", "device", "DEV-LOCAL-01", "success", f"Local host {hostname} enrolled with Python core agent (read-only default)."),
        ("AUD-INIT-02", now, "root", "admin", "hacking", "SCOPE_AUTHORIZED", "scope", "SCOPE-LAB-DEFAULT", "success", "Authorized lab scope initialized with target whitelist and rate limits."),
    ]
    for au in audits:
        conn.execute(
            "INSERT INTO audit_events (id, timestamp, actor, role, mode, action, resource_type, resource_id, outcome, details) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            au,
        )

    conn.execute(
        "INSERT INTO ai_messages (id, mode, role, content, model, tool_calls_json, structured_card_json, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            "MSG-INIT-01",
            "security",
            "assistant",
            "BLACK TIGER Python AI Core online. Default policy is Read-Only Mode. Ask me to run a host health scan, audit an authorized target, or prepare an approval-gated remediation plan.",
            "gemini-4-hydrogen",
            None,
            None,
            now,
        ),
    )
    conn.commit()


def log_audit_event(
    conn: sqlite3.Connection,
    *,
    actor: str,
    role: str,
    mode: str,
    action: str,
    resource_type: str,
    resource_id: str,
    outcome: str,
    details: str,
) -> Dict[str, Any]:
    rec = {
        "id": f"AUD-{secrets.token_hex(4).upper()}",
        "timestamp": utc_now(),
        "actor": actor,
        "role": role,
        "mode": mode,
        "action": action,
        "resourceType": resource_type,
        "resourceId": resource_id,
        "outcome": outcome,
        "details": details,
    }
    conn.execute(
        "INSERT INTO audit_events (id, timestamp, actor, role, mode, action, resource_type, resource_id, outcome, details) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            rec["id"],
            rec["timestamp"],
            rec["actor"],
            rec["role"],
            rec["mode"],
            rec["action"],
            rec["resourceType"],
            rec["resourceId"],
            rec["outcome"],
            rec["details"],
        ),
    )
    conn.commit()
    return rec


def list_devices(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    rows = conn.execute("SELECT * FROM devices ORDER BY is_local_host DESC, hostname ASC").fetchall()
    return [
        {
            "id": r["id"],
            "hostname": r["hostname"],
            "osName": r["os_name"],
            "osRelease": r["os_release"],
            "arch": r["arch"],
            "cpuModel": r["cpu_model"],
            "cpuCores": r["cpu_cores"],
            "memoryTotalGb": r["memory_total_gb"],
            "memoryUsedGb": r["memory_used_gb"],
            "agentVersion": r["agent_version"],
            "enrollmentStatus": r["enrollment_status"],
            "lastHeartbeat": r["last_heartbeat"],
            "isLocalHost": bool(r["is_local_host"]),
        }
        for r in rows
    ]


def list_assets(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    rows = conn.execute("SELECT * FROM assets ORDER BY risk_score DESC, name ASC").fetchall()
    return [
        {
            "id": r["id"],
            "name": r["name"],
            "type": r["type"],
            "target": r["target"],
            "environment": r["environment"],
            "owner": r["owner"],
            "riskScore": r["risk_score"],
            "status": r["status"],
            "lastScannedAt": r["last_scanned_at"],
            "tags": json.loads(r["tags_json"] or "[]"),
        }
        for r in rows
    ]


def list_scopes(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    rows = conn.execute("SELECT * FROM scopes ORDER BY status ASC, name ASC").fetchall()
    return [
        {
            "id": r["id"],
            "name": r["name"],
            "targets": json.loads(r["targets_json"]),
            "permittedMethods": json.loads(r["permitted_methods_json"]),
            "intensityLimit": r["intensity_limit"],
            "rateLimitRpm": r["rate_limit_rpm"],
            "validFrom": r["valid_from"],
            "validUntil": r["valid_until"],
            "ownerApproval": r["owner_approval"],
            "status": r["status"],
            "readOnlyDefault": bool(r["read_only_default"]),
        }
        for r in rows
    ]


def list_findings(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT * FROM findings
        ORDER BY CASE severity WHEN 'critical' THEN 1 WHEN 'high' THEN 2 WHEN 'medium' THEN 3 ELSE 4 END,
                 detected_at DESC
        """
    ).fetchall()
    return [
        {
            "id": r["id"],
            "title": r["title"],
            "severity": r["severity"],
            "confidence": r["confidence"],
            "category": r["category"],
            "assetId": r["asset_id"],
            "assetTarget": r["asset_target"],
            "sourceMode": r["source_mode"],
            "status": r["status"],
            "description": r["description"],
            "whyItMatters": r["why_it_matters"],
            "evidence": json.loads(r["evidence_json"]),
            "recommendedFix": r["recommended_fix"],
            "detectedAt": r["detected_at"],
            "updatedAt": r["updated_at"],
        }
        for r in rows
    ]


def list_remediation_plans(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    rows = conn.execute("SELECT * FROM remediation_plans ORDER BY created_at DESC").fetchall()
    return [
        {
            "id": r["id"],
            "findingId": r["finding_id"],
            "title": r["title"],
            "impactSummary": r["impact_summary"],
            "rebootRequired": bool(r["reboot_required"]),
            "backupStrategy": r["backup_strategy"],
            "rollbackSteps": json.loads(r["rollback_steps_json"]),
            "steps": json.loads(r["steps_json"]),
            "verificationCheck": r["verification_check"],
            "status": r["status"],
            "requestedBy": r["requested_by"],
            "approvedBy": r["approved_by"],
            "createdAt": r["created_at"],
            "appliedAt": r["applied_at"],
            "verificationResult": r["verification_result"],
        }
        for r in rows
    ]


def list_jobs(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    rows = conn.execute("SELECT * FROM jobs ORDER BY created_at DESC LIMIT 50").fetchall()
    return [
        {
            "id": r["id"],
            "command": r["command"],
            "toolId": r["tool_id"],
            "mode": r["mode"],
            "target": r["target"],
            "scopeId": r["scope_id"],
            "status": r["status"],
            "progress": r["progress"],
            "summary": r["summary"],
            "resultData": json.loads(r["result_json"]) if r["result_json"] else None,
            "createdAt": r["created_at"],
            "completedAt": r["completed_at"],
        }
        for r in rows
    ]


def list_audit_events(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    rows = conn.execute("SELECT * FROM audit_events ORDER BY timestamp DESC LIMIT 100").fetchall()
    return [
        {
            "id": r["id"],
            "timestamp": r["timestamp"],
            "actor": r["actor"],
            "role": r["role"],
            "mode": r["mode"],
            "action": r["action"],
            "resourceType": r["resource_type"],
            "resourceId": r["resource_id"],
            "outcome": r["outcome"],
            "details": r["details"],
        }
        for r in rows
    ]


def list_plugins(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    rows = conn.execute("SELECT * FROM plugins ORDER BY name ASC").fetchall()
    return [
        {
            "id": r["id"],
            "name": r["name"],
            "category": r["category"],
            "version": r["version"],
            "description": r["description"],
            "platforms": json.loads(r["platforms_json"]),
            "enabled": bool(r["enabled"]),
            "btclCommands": json.loads(r["btcl_commands_json"]),
            "verificationStatus": r["verification_status"],
        }
        for r in rows
    ]


def list_reports(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    rows = conn.execute("SELECT * FROM reports ORDER BY created_at DESC LIMIT 30").fetchall()
    return [
        {
            "id": r["id"],
            "title": r["title"],
            "mode": r["mode"],
            "format": r["format"],
            "createdBy": r["created_by"],
            "createdAt": r["created_at"],
            "findingsCount": r["findings_count"],
            "criticalCount": r["critical_count"],
            "content": r["content"],
        }
        for r in rows
    ]


def list_ai_messages(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    rows = conn.execute("SELECT * FROM ai_messages ORDER BY created_at ASC LIMIT 80").fetchall()
    return [
        {
            "id": r["id"],
            "mode": r["mode"],
            "role": r["role"],
            "content": r["content"],
            "model": r["model"],
            "toolCalls": json.loads(r["tool_calls_json"]) if r["tool_calls_json"] else None,
            "structuredCard": json.loads(r["structured_card_json"]) if r["structured_card_json"] else None,
            "createdAt": r["created_at"],
        }
        for r in rows
    ]


def get_latest_snapshot(conn: sqlite3.Connection) -> Optional[Dict[str, Any]]:
    row = conn.execute("SELECT payload_json FROM system_snapshots ORDER BY captured_at DESC LIMIT 1").fetchone()
    return json.loads(row["payload_json"]) if row else None


def _mask_secret(secret_val: str) -> str:
    clean = (secret_val or "").strip()
    if not clean:
        return ""
    if len(clean) <= 8:
        return "••••"
    return f"{clean[:4]}••••{clean[-4:]}"


def list_attached_tools(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    rows = conn.execute("SELECT * FROM attached_tools ORDER BY created_at DESC").fetchall()
    return [
        {
            "id": r["id"],
            "name": r["name"],
            "sourceType": r["source_type"],
            "sourceUrl": r["source_url"],
            "binaryOrEntry": r["binary_or_entry"],
            "localPath": r["local_path"],
            "category": r["category"],
            "installStatus": r["install_status"],
            "defaultArgs": r["default_args"],
            "description": r["description"],
            "metadata": json.loads(r["metadata_json"] or "{}"),
            "createdAt": r["created_at"],
            "lastRunAt": r["last_run_at"],
        }
        for r in rows
    ]


def list_ai_providers(conn: sqlite3.Connection, include_secret: bool = False) -> List[Dict[str, Any]]:
    rows = conn.execute("SELECT * FROM ai_providers ORDER BY is_active DESC, created_at ASC").fetchall()
    out: List[Dict[str, Any]] = []
    for r in rows:
        item: Dict[str, Any] = {
            "id": r["id"],
            "name": r["name"],
            "providerType": r["provider_type"],
            "baseUrl": r["base_url"],
            "modelName": r["model_name"],
            "hasCredential": bool(r["api_key_secret"]) or r["provider_type"] == "builtin_gemini",
            "maskedKey": _mask_secret(r["api_key_secret"]) if r["api_key_secret"] else ("Server Secret (GEMINI_API_KEY)" if r["provider_type"] == "builtin_gemini" else ""),
            "isActive": bool(r["is_active"]),
            "createdAt": r["created_at"],
            "lastVerifiedAt": r["last_verified_at"],
        }
        if include_secret:
            item["apiKeySecret"] = r["api_key_secret"]
        out.append(item)
    return out


def get_active_ai_provider(conn: sqlite3.Connection, include_secret: bool = False) -> Dict[str, Any]:
    providers = list_ai_providers(conn, include_secret=include_secret)
    for p in providers:
        if p["isActive"]:
            return p
    return providers[0]


IMMUTABLE_FOUNDER_FIELDS = {
    "founderName": "Delowar Hossen Pathan",
    "founderTitle": "Founder, Principal Security Architect & Lead Software Engineer",
    "founderEmail": "delowarhossenpathan@gmail.com",
    "founderGithub": "biswakosh/BLACK-TIGER",
    "founderBio": "Cybersecurity architect and software engineer designing unified defensive security operations, low-level systems diagnostics, and ethical hacking toolchains.",
}

DEFAULT_PLATFORM_SETTINGS: Dict[str, Any] = {
    "readOnlyDefault": True,
    "strictScopeEnforcement": True,
    "ssrfGuardEnabled": True,
    "autoPlanOnCritical": True,
    "dlpAutoRedact": True,
    "defaultRateLimitRpm": 30,
    "autonomousMaxSteps": 8,
    "auditRetentionDays": 365,
    "enterpriseOrgName": "Global Security Operations",
    "complianceFrameworks": ["SOC2", "ISO27001", "NIST_CSF", "PCI_DSS", "HIPAA"],
    "cinematicTelemetry": True,
    "autoHealWithAi": True,
    "offlineSyncEnabled": True,
    **IMMUTABLE_FOUNDER_FIELDS,
}


def get_platform_settings(conn: sqlite3.Connection) -> Dict[str, Any]:
    merged = dict(DEFAULT_PLATFORM_SETTINGS)
    rows = conn.execute("SELECT key, value_json FROM platform_settings").fetchall()
    for r in rows:
        key = r["key"]
        if key in IMMUTABLE_FOUNDER_FIELDS:
            continue
        try:
            merged[key] = json.loads(r["value_json"])
        except Exception:
            pass
    # Always enforce canonical immutable Founder authorship
    merged.update(IMMUTABLE_FOUNDER_FIELDS)
    return merged


def update_platform_settings(conn: sqlite3.Connection, patch: Dict[str, Any]) -> Dict[str, Any]:
    now = utc_now()
    for fk in IMMUTABLE_FOUNDER_FIELDS:
        if fk in patch:
            raise PermissionError("Founder & copyright identity is cryptographically sealed and immutable.")

    allowed_keys = set(DEFAULT_PLATFORM_SETTINGS.keys()) - set(IMMUTABLE_FOUNDER_FIELDS.keys())
    for k, v in patch.items():
        if k not in allowed_keys:
            continue
        if k == "defaultRateLimitRpm":
            v = max(5, min(120, int(v)))
        elif k == "autonomousMaxSteps":
            v = max(1, min(12, int(v)))
        elif k == "auditRetentionDays":
            v = max(30, min(3650, int(v)))
        elif k in (
            "readOnlyDefault",
            "strictScopeEnforcement",
            "ssrfGuardEnabled",
            "autoPlanOnCritical",
            "dlpAutoRedact",
            "cinematicTelemetry",
            "autoHealWithAi",
            "offlineSyncEnabled",
        ):
            v = bool(v)
        elif k == "complianceFrameworks" and isinstance(v, list):
            v = [str(item).upper()[:24] for item in v[:10]]
        elif k == "enterpriseOrgName":
            v = str(v).strip()[:80] or "Global Security Operations"

        conn.execute(
            "INSERT INTO platform_settings (key, value_json, updated_at) VALUES (?, ?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json, updated_at = excluded.updated_at",
            (k, json.dumps(v), now),
        )
    conn.commit()
    return get_platform_settings(conn)


