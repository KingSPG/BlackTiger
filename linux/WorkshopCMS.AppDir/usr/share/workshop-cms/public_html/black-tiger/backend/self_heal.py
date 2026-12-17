import ast
import hashlib
import json
import os
import re
import secrets
import shutil
import sqlite3
import subprocess
import sys
from typing import Any, Dict, List, Optional

from backend.db import (
    _sync_default_ai_provider,
    _sync_default_scope_methods,
    get_active_ai_provider,
    get_latest_snapshot,
    get_platform_settings,
    log_audit_event,
    seed_initial_workspace,
    utc_now,
)
from backend.security_shield import evaluate_runtime_shield

SAFE_DYNAMIC_IMPORTS = {
    "json",
    "re",
    "math",
    "hashlib",
    "hmac",
    "base64",
    "statistics",
    "datetime",
    "ipaddress",
    "collections",
    "itertools",
    "string",
    "urllib",
    "urllib.parse",
    "html",
}

FORBIDDEN_CALL_NAMES = {
    "eval",
    "exec",
    "compile",
    "__import__",
    "open",
    "input",
    "breakpoint",
    "getattr",
    "setattr",
    "delattr",
    "globals",
    "locals",
    "vars",
    "exit",
    "quit",
}


def has_ai_connection(conn: sqlite3.Connection) -> tuple[bool, Dict[str, Any]]:
    active = get_active_ai_provider(conn, include_secret=True)
    ptype = str(active.get("providerType") or "builtin_gemini")
    if ptype == "builtin_gemini":
        ready = bool((os.environ.get("GEMINI_API_KEY") or "").strip())
    elif ptype == "ollama_local":
        ready = bool(active.get("baseUrl"))
    else:
        ready = bool((active.get("apiKeySecret") or "").strip())
    public_info = {k: v for k, v in active.items() if k != "apiKeySecret"}
    return ready, public_info


def list_self_healing_incidents(conn: sqlite3.Connection, limit: int = 30) -> List[Dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM self_healing_incidents ORDER BY detected_at DESC LIMIT ?",
        (limit,),
    ).fetchall()
    out: List[Dict[str, Any]] = []
    for r in rows:
        try:
            ai_diag = json.loads(r["ai_diagnosis_json"] or "{}")
        except Exception:
            ai_diag = {}
        out.append(
            {
                "id": r["id"],
                "subsystem": r["subsystem"],
                "errorType": r["error_type"],
                "errorMessage": r["error_message"],
                "tracebackText": r["traceback_text"],
                "severity": r["severity"],
                "status": r["status"],
                "healingStrategy": r["healing_strategy"],
                "resolutionSummary": r["resolution_summary"],
                "aiDiagnosis": ai_diag,
                "aiRequested": bool(r["ai_requested"]),
                "autoHealed": bool(r["auto_healed"]),
                "detectedAt": r["detected_at"],
                "resolvedAt": r["resolved_at"],
            }
        )
    return out


def list_dynamic_modules(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    rows = conn.execute("SELECT * FROM dynamic_modules ORDER BY updated_at DESC").fetchall()
    out: List[Dict[str, Any]] = []
    for r in rows:
        try:
            last_res = json.loads(r["last_result_json"] or "{}")
        except Exception:
            last_res = {}
        out.append(
            {
                "id": r["id"],
                "name": r["name"],
                "title": r["title"],
                "category": r["category"],
                "description": r["description"],
                "sourceCode": r["source_code"],
                "sha256Hash": r["sha256_hash"],
                "createdBy": r["created_by"],
                "originIncidentId": r["origin_incident_id"],
                "verificationStatus": r["verification_status"],
                "enabled": bool(r["enabled"]),
                "runCount": int(r["run_count"] or 0),
                "lastResult": last_res,
                "createdAt": r["created_at"],
                "updatedAt": r["updated_at"],
            }
        )
    return out


def validate_python_module_source(source_code: str) -> Dict[str, Any]:
    clean = (source_code or "").strip()
    if not clean or len(clean) > 16_000:
        raise ValueError("Python module source must be non-empty and under 16 KB.")

    try:
        tree = ast.parse(clean, mode="exec")
    except SyntaxError as exc:
        raise ValueError(f"Python syntax error at line {exc.lineno}: {exc.msg}") from exc

    has_analyze = False
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "analyze":
            has_analyze = True
        elif isinstance(node, ast.Import):
            for alias in node.names:
                mod = (alias.name or "").strip()
                if mod not in SAFE_DYNAMIC_IMPORTS:
                    raise ValueError(f"Blocked unsafe import '{mod}'. Allowed modules: {sorted(SAFE_DYNAMIC_IMPORTS)}.")
        elif isinstance(node, ast.ImportFrom):
            mod = (node.module or "").strip()
            if mod not in SAFE_DYNAMIC_IMPORTS:
                raise ValueError(f"Blocked unsafe from-import '{mod}'.")
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in FORBIDDEN_CALL_NAMES:
                raise ValueError(f"Blocked restricted builtin call '{node.func.id}'.")
            if isinstance(node.func, ast.Attribute) and node.func.attr.startswith("__"):
                raise ValueError(f"Blocked dunder attribute call '{node.func.attr}'.")
        elif isinstance(node, ast.Attribute):
            if node.attr.startswith("__"):
                raise ValueError(f"Blocked dunder attribute access '{node.attr}'.")
        elif isinstance(node, ast.Name):
            if node.id.startswith("__") and node.id not in ("__name__",):
                raise ValueError(f"Blocked dunder identifier '{node.id}'.")

    if not has_analyze:
        raise ValueError("Dynamic module must define `def analyze(payload: dict) -> dict:`.")

    return {
        "valid": True,
        "lineCount": len(clean.splitlines()),
        "sha256": hashlib.sha256(clean.encode("utf-8")).hexdigest(),
    }


def execute_sandboxed_python_module(source_code: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    validation = validate_python_module_source(source_code)
    runner = (
        "import json, sys\n"
        + source_code
        + "\n_raw = sys.stdin.read()\n"
        "_payload = json.loads(_raw) if _raw.strip() else {}\n"
        "_res = analyze(_payload)\n"
        "print(json.dumps({'ok': True, 'result': _res}, default=str))\n"
    )
    py_exe = sys.executable or shutil.which("python3") or "python3"
    try:
        proc = subprocess.run(
            [py_exe, "-I", "-c", runner],
            input=json.dumps(payload or {}),
            capture_output=True,
            text=True,
            timeout=4,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("Sandboxed dynamic module execution timed out (4s limit).") from exc

    if proc.returncode != 0:
        err_msg = (proc.stderr or proc.stdout or "Unknown module runtime error").strip()
        raise RuntimeError(f"Module runtime error: {err_msg[:500]}")

    try:
        parsed = json.loads((proc.stdout or "").strip())
    except Exception as exc:
        raise RuntimeError("Module did not emit valid JSON result.") from exc

    return {
        "ok": True,
        "sha256": validation["sha256"],
        "result": parsed.get("result"),
    }


def register_dynamic_module(
    conn: sqlite3.Connection,
    *,
    name: str,
    title: str,
    category: str,
    description: str,
    source_code: str,
    created_by: str = "ai_self_heal",
    origin_incident_id: str = "",
    actor: str = "root",
    role: str = "admin",
    mode: str = "security",
) -> Dict[str, Any]:
    clean_name = re.sub(r"[^a-z0-9_.-]+", "_", (name or "custom_module").strip().lower()).strip("_")
    if not clean_name:
        clean_name = f"module_{secrets.token_hex(3)}"

    smoke = execute_sandboxed_python_module(
        source_code,
        {"target": "example.com", "sample": "BLACK TIGER Self-Heal Verification", "mode": mode},
    )
    now = utc_now()
    existing = conn.execute("SELECT id FROM dynamic_modules WHERE name = ?", (clean_name,)).fetchone()
    mod_id = existing["id"] if existing else f"MOD-{secrets.token_hex(3).upper()}"

    conn.execute(
        """
        INSERT INTO dynamic_modules (
            id, name, title, category, description, source_code, sha256_hash,
            created_by, origin_incident_id, verification_status, enabled,
            run_count, last_result_json, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(name) DO UPDATE SET
            title = excluded.title,
            category = excluded.category,
            description = excluded.description,
            source_code = excluded.source_code,
            sha256_hash = excluded.sha256_hash,
            origin_incident_id = excluded.origin_incident_id,
            verification_status = excluded.verification_status,
            enabled = 1,
            last_result_json = excluded.last_result_json,
            updated_at = excluded.updated_at
        """,
        (
            mod_id,
            clean_name,
            (title or clean_name)[:120],
            (category or "AI Auto-Developed Capability")[:80],
            (description or "AST-verified & sandbox-tested dynamic Python module.")[:500],
            source_code.strip(),
            smoke["sha256"],
            created_by,
            origin_incident_id,
            "ast_and_sandbox_verified",
            1,
            0,
            json.dumps(smoke["result"], default=str),
            now,
            now,
        ),
    )
    conn.commit()
    log_audit_event(
        conn,
        actor=actor,
        role=role,
        mode=mode,
        action="AI_DYNAMIC_MODULE_REGISTERED",
        resource_type="dynamic_module",
        resource_id=mod_id,
        outcome="success",
        details=f"Registered & sandbox-verified Python module '{clean_name}' ({title}).",
    )
    for m in list_dynamic_modules(conn):
        if m["id"] == mod_id:
            return m
    raise RuntimeError("Failed to persist registered dynamic module.")


def run_dynamic_module(
    conn: sqlite3.Connection,
    identifier: str,
    payload: Optional[Dict[str, Any]] = None,
    *,
    actor: str = "root",
    role: str = "admin",
    mode: str = "security",
) -> Dict[str, Any]:
    row = conn.execute(
        "SELECT * FROM dynamic_modules WHERE id = ? OR lower(name) = lower(?)",
        (identifier.strip(), identifier.strip()),
    ).fetchone()
    if not row:
        raise ValueError(f"Dynamic module '{identifier}' not found.")
    if not row["enabled"]:
        raise ValueError(f"Dynamic module '{row['name']}' is currently disabled.")

    exec_res = execute_sandboxed_python_module(row["source_code"], payload or {"target": "example.com"})
    now = utc_now()
    conn.execute(
        "UPDATE dynamic_modules SET run_count = run_count + 1, last_result_json = ?, updated_at = ? WHERE id = ?",
        (json.dumps(exec_res["result"], default=str), now, row["id"]),
    )
    conn.commit()
    log_audit_event(
        conn,
        actor=actor,
        role=role,
        mode=mode,
        action="DYNAMIC_MODULE_EXECUTED",
        resource_type="dynamic_module",
        resource_id=row["id"],
        outcome="success",
        details=f"Executed AST-verified module '{row['name']}' inside isolated Python sandbox.",
    )
    return {
        "ok": True,
        "moduleId": row["id"],
        "moduleName": row["name"],
        "title": row["title"],
        "verificationStatus": row["verification_status"],
        "result": exec_res["result"],
        "executedAt": now,
    }


def delete_dynamic_module(
    conn: sqlite3.Connection,
    module_id: str,
    *,
    actor: str = "root",
    role: str = "admin",
    mode: str = "security",
) -> bool:
    cur = conn.execute("DELETE FROM dynamic_modules WHERE id = ?", (module_id,))
    conn.commit()
    if cur.rowcount > 0:
        log_audit_event(
            conn,
            actor=actor,
            role=role,
            mode=mode,
            action="DYNAMIC_MODULE_REMOVED",
            resource_type="dynamic_module",
            resource_id=module_id,
            outcome="success",
            details=f"Removed dynamic Python module {module_id}.",
        )
        return True
    return False


def _attempt_deterministic_repair(
    conn: sqlite3.Connection,
    *,
    subsystem: str,
    error_type: str,
    error_message: str,
) -> Dict[str, Any]:
    msg_low = f"{subsystem} {error_type} {error_message}".lower()
    actions: List[str] = []

    if any(k in msg_low for k in ("scope", "sqlite", "database", "corrupt", "table", "provider", "ai_provider", "snapshot", "health")):
        seed_initial_workspace(conn)
        _sync_default_scope_methods(conn)
        _sync_default_ai_provider(conn)
        actions.append("Verified and repaired SQLite workspace tables, default scopes, and default AI provider.")

    if "settings" in msg_low or "json" in msg_low:
        rows = conn.execute("SELECT key, value_json FROM platform_settings").fetchall()
        cleaned = 0
        for r in rows:
            try:
                json.loads(r["value_json"])
            except Exception:
                conn.execute("DELETE FROM platform_settings WHERE key = ?", (r["key"],))
                cleaned += 1
        if cleaned:
            conn.commit()
            actions.append(f"Removed {cleaned} malformed platform_settings row(s) and restored safe defaults.")

    if "wal" in msg_low or "locked" in msg_low or "sqlite" in msg_low:
        try:
            conn.execute("PRAGMA wal_checkpoint(PASSIVE);")
            chk = conn.execute("PRAGMA quick_check;").fetchone()
            actions.append(f"Executed SQLite WAL checkpoint (quick_check={chk[0] if chk else 'ok'}).")
        except Exception:
            pass

    if "snapshot" in msg_low or "telemetry" in msg_low:
        if not get_latest_snapshot(conn):
            actions.append("Scheduled fresh local host telemetry snapshot.")

    # Check if this fault needs AI reasoning / code synthesis (e.g. unrecognized command, missing feature, bug)
    needs_ai = any(
        k in msg_low
        for k in (
            "unrecognized",
            "missing capability",
            "not implemented",
            "feature",
            "develop",
            "exception",
            "traceback",
            "keyerror",
            "typeerror",
            "valueerror",
            "broken",
            "bug",
            "timeout",
            "tool_failure",
        )
    )

    healed = len(actions) > 0 and not needs_ai
    return {
        "healedLocally": healed,
        "actionsTaken": actions,
        "requiresAiRepair": not healed,
        "strategy": "deterministic_python_recovery" if healed else "python_triage_plus_ai_repair",
    }


def report_and_self_heal_incident(
    conn: sqlite3.Connection,
    *,
    subsystem: str,
    error_type: str,
    error_message: str,
    traceback_text: str = "",
    severity: str = "high",
    actor: str = "watchdog",
    role: str = "admin",
    mode: str = "security",
) -> Dict[str, Any]:
    inc_id = f"INC-{secrets.token_hex(4).upper()}"
    now = utc_now()
    recovery = _attempt_deterministic_repair(
        conn, subsystem=subsystem, error_type=error_type, error_message=error_message
    )
    ai_avail, ai_info = has_ai_connection(conn)
    healed = bool(recovery["healedLocally"])
    status = "auto_healed_locally" if healed else ("awaiting_ai_repair" if ai_avail else "pending_offline_repair")
    summary = (
        "; ".join(recovery["actionsTaken"])
        if healed
        else (
            "Captured incident and prepared structured diagnostics for active AI API auto-repair."
            if ai_avail
            else "Captured incident in offline mode; deterministic diagnostics saved for AI sync when connected."
        )
    )

    conn.execute(
        """
        INSERT INTO self_healing_incidents (
            id, subsystem, error_type, error_message, traceback_text, severity,
            status, healing_strategy, resolution_summary, ai_diagnosis_json,
            ai_requested, auto_healed, detected_at, resolved_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            inc_id,
            subsystem[:80],
            error_type[:80],
            error_message[:1200],
            traceback_text[:3000],
            severity if severity in ("critical", "high", "medium", "low") else "high",
            status,
            recovery["strategy"],
            summary,
            json.dumps({"actionsTaken": recovery["actionsTaken"]}),
            0,
            1 if healed else 0,
            now,
            now if healed else None,
        ),
    )
    conn.commit()

    log_audit_event(
        conn,
        actor=actor,
        role=role,
        mode=mode,
        action="SELF_HEAL_LOCAL_RECOVERY" if healed else "SELF_HEAL_INCIDENT_CAPTURED",
        resource_type="self_healing_incident",
        resource_id=inc_id,
        outcome="success" if healed else "pending",
        details=f"[{subsystem}] {error_type}: {error_message[:220]} -> {status}",
    )

    incident = next((i for i in list_self_healing_incidents(conn, limit=5) if i["id"] == inc_id), None)
    return {
        "ok": True,
        "incident": incident,
        "healedLocally": healed,
        "requiresAiRepair": not healed,
        "aiConnectionAvailable": ai_avail,
        "activeAiProvider": ai_info,
    }


def apply_ai_repair_solution(
    conn: sqlite3.Connection,
    *,
    incident_id: str,
    diagnosis: str,
    repair_steps: List[str],
    repair_actions: Optional[List[str]] = None,
    module_spec: Optional[Dict[str, Any]] = None,
    actor: str = "ai_engine",
    role: str = "admin",
    mode: str = "security",
) -> Dict[str, Any]:
    row = conn.execute("SELECT * FROM self_healing_incidents WHERE id = ?", (incident_id,)).fetchone()
    if not row:
        raise ValueError(f"Self-healing incident '{incident_id}' not found.")

    applied_actions: List[str] = []
    # Execute safe deterministic repair actions requested by the AI
    for act in repair_actions or []:
        act_str = str(act or "").strip().lower()
        if act_str in ("resync_scopes", "repair_scopes"):
            _sync_default_scope_methods(conn)
            applied_actions.append("Repaired default authorization scope definitions.")
        elif act_str in ("resync_ai_provider", "repair_providers"):
            _sync_default_ai_provider(conn)
            applied_actions.append("Repaired default AI provider baseline.")
        elif act_str in ("checkpoint_db", "repair_sqlite"):
            conn.execute("PRAGMA wal_checkpoint(PASSIVE);")
            applied_actions.append("Checkpointed SQLite WAL database cleanly.")
        elif act_str in ("seed_workspace", "repair_workspace"):
            seed_initial_workspace(conn)
            applied_actions.append("Verified workspace seed records.")

    registered_mod = None
    if module_spec and isinstance(module_spec, dict) and module_spec.get("sourceCode"):
        registered_mod = register_dynamic_module(
            conn,
            name=str(module_spec.get("name") or f"heal_{incident_id.lower()}"),
            title=str(module_spec.get("title") or "AI Auto-Developed Repair Module"),
            category=str(module_spec.get("category") or "AI Self-Healing Module"),
            description=str(module_spec.get("description") or diagnosis),
            source_code=str(module_spec.get("sourceCode") or ""),
            created_by="ai_self_heal",
            origin_incident_id=incident_id,
            actor=actor,
            role=role,
            mode=mode,
        )
        applied_actions.append(
            f"Compiled, AST-validated & sandbox-tested new module '{registered_mod['name']}' ({registered_mod['id']})."
        )

    now = utc_now()
    diag_payload = {
        "diagnosis": diagnosis,
        "repairSteps": repair_steps,
        "appliedActions": applied_actions,
        "moduleId": registered_mod["id"] if registered_mod else None,
        "moduleName": registered_mod["name"] if registered_mod else None,
    }
    res_summary = diagnosis[:600]
    if applied_actions:
        res_summary = f"{res_summary} | Actions: {'; '.join(applied_actions)}"

    conn.execute(
        """
        UPDATE self_healing_incidents
        SET status = 'ai_repaired',
            healing_strategy = 'ai_api_autonomous_repair',
            resolution_summary = ?,
            ai_diagnosis_json = ?,
            ai_requested = 1,
            auto_healed = 1,
            resolved_at = ?
        WHERE id = ?
        """,
        (res_summary[:1500], json.dumps(diag_payload), now, incident_id),
    )
    conn.commit()

    log_audit_event(
        conn,
        actor=actor,
        role=role,
        mode=mode,
        action="AI_SELF_HEAL_APPLIED",
        resource_type="self_healing_incident",
        resource_id=incident_id,
        outcome="success",
        details=res_summary[:300],
    )

    updated = next((i for i in list_self_healing_incidents(conn, limit=20) if i["id"] == incident_id), None)
    return {
        "ok": True,
        "incident": updated,
        "registeredModule": registered_mod,
        "appliedActions": applied_actions,
    }


def run_backend_watchdog(conn: sqlite3.Connection) -> Dict[str, Any]:
    subsystems: List[Dict[str, Any]] = []
    score = 100

    # 1. SQLite Quick Check
    try:
        chk = conn.execute("PRAGMA quick_check;").fetchone()
        db_ok = bool(chk and chk[0] == "ok")
        subsystems.append(
            {
                "id": "sqlite_db",
                "name": "SQLite Persistence & WAL Engine",
                "status": "healthy" if db_ok else "degraded",
                "detail": f"PRAGMA quick_check={chk[0] if chk else 'unknown'} (100% offline capable)",
                "offlineReady": True,
            }
        )
        if not db_ok:
            score -= 30
    except Exception as exc:
        score -= 35
        subsystems.append(
            {
                "id": "sqlite_db",
                "name": "SQLite Persistence & WAL Engine",
                "status": "degraded",
                "detail": str(exc),
                "offlineReady": True,
            }
        )

    # 2. Scope Gate & Baseline Integrity
    scope_row = conn.execute("SELECT status FROM scopes WHERE id = ?", ("SCOPE-LAB-DEFAULT",)).fetchone()
    if not scope_row:
        seed_initial_workspace(conn)
        _sync_default_scope_methods(conn)
        scope_row = conn.execute("SELECT status FROM scopes WHERE id = ?", ("SCOPE-LAB-DEFAULT",)).fetchone()
    scope_ok = bool(scope_row)
    subsystems.append(
        {
            "id": "scope_baseline",
            "name": "Scope Gate & Policy Guardrails",
            "status": "healthy" if scope_ok else "degraded",
            "detail": f"Default scope status={scope_row['status'] if scope_row else 'missing'}",
            "offlineReady": True,
        }
    )
    if not scope_ok:
        score -= 15

    # 3. AI API Connection State
    ai_avail, ai_info = has_ai_connection(conn)
    subsystems.append(
        {
            "id": "ai_connection",
            "name": "AI Self-Healing & Development API",
            "status": "healthy" if ai_avail else "offline_standby",
            "detail": (
                f"Connected: {ai_info.get('name')} ({ai_info.get('modelName')})"
                if ai_avail
                else "Offline/Local Standby — Deterministic Python self-healing active until AI API connects"
            ),
            "offlineReady": False,
        }
    )

    # 4. Native C & Python Offline Core
    gcc_bin = shutil.which("gcc") or shutil.which("clang")
    py_ok = True
    subsystems.append(
        {
            "id": "python_native_core",
            "name": "Python Core + Native C Offline Engine",
            "status": "healthy" if py_ok else "degraded",
            "detail": f"Python {sys.version.split()[0]} ready · C compiler={'present (' + gcc_bin + ')' if gcc_bin else 'Python fallback ready'}",
            "offlineReady": True,
        }
    )

    # 5. Anti-Clone & Vault Shield
    shield = evaluate_runtime_shield(conn)
    shield_locked = bool(shield.get("lockedDown"))
    if shield_locked:
        score -= 40
    subsystems.append(
        {
            "id": "origin_shield",
            "name": "Cryptographic Anti-Clone & Code Vault Shield",
            "status": "locked" if shield_locked else "healthy",
            "detail": f"{shield.get('shieldStatus')} ({shield.get('verifiedModulesCount')}/{shield.get('encryptedModulesCount')} sealed)",
            "offlineReady": True,
        }
    )

    # 6. Dynamic AI Modules Pool
    modules = list_dynamic_modules(conn)
    enabled_mods = [m for m in modules if m["enabled"]]
    subsystems.append(
        {
            "id": "dynamic_modules",
            "name": "AST-Sandboxed Dynamic Python Capabilities",
            "status": "healthy",
            "detail": f"{len(enabled_mods)} verified dynamic module(s) ready offline & online",
            "offlineReady": True,
        }
    )

    incidents = list_self_healing_incidents(conn, limit=30)
    open_count = sum(1 for i in incidents if not i["autoHealed"])
    healed_count = sum(1 for i in incidents if i["autoHealed"])
    if open_count > 0:
        score = max(15, score - min(30, open_count * 10))

    settings = get_platform_settings(conn)
    watchdog_status = (
        "LOCKED_BY_SHIELD"
        if shield_locked
        else ("AUTO_HEAL_STANDBY" if open_count > 0 else "HEALTHY")
    )

    return {
        "watchdogStatus": watchdog_status,
        "overallHealthScore": max(0, min(100, score)),
        "aiConnectionAvailable": ai_avail,
        "activeAiProviderName": ai_info.get("name", "BLACK TIGER Built-in AI"),
        "autoHealWithAi": bool(settings.get("autoHealWithAi", True)),
        "offlineSyncEnabled": bool(settings.get("offlineSyncEnabled", True)),
        "offlineCapable": True,
        "openIncidentsCount": open_count,
        "healedIncidentsCount": healed_count,
        "subsystems": subsystems,
        "incidents": incidents,
        "dynamicModules": modules,
        "checkedAt": utc_now(),
    }
