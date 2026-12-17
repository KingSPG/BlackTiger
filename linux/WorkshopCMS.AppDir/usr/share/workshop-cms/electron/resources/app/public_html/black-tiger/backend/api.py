import json
import os
import secrets
import shutil
import threading
import traceback
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, Optional
from urllib.parse import parse_qs, urlparse

from backend.ai_providers import (
    AI_PROVIDER_PRESETS,
    activate_ai_provider,
    delete_ai_provider,
    save_ai_provider,
    test_ai_provider_connection,
)
from backend.btcl import BTCL_AUTOCOMPLETE_COMMANDS, execute_btcl_command
from backend.db import (
    get_active_ai_provider,
    get_connection,
    get_latest_snapshot,
    get_platform_settings,
    list_ai_messages,
    list_ai_providers,
    list_assets,
    list_attached_tools,
    list_audit_events,
    list_devices,
    list_findings,
    list_jobs,
    list_plugins,
    list_remediation_plans,
    list_reports,
    list_scopes,
    log_audit_event,
    update_platform_settings,
    utc_now,
)
from backend.lowlevel import (
    DEFAULT_LOWLEVEL_SAMPLES,
    audit_lowlevel_source,
    compile_and_inspect_lowlevel,
    detect_language_toolchains,
)
from backend.provenance import (
    activate_free_license,
    build_ownership_claim_certificate,
    check_github_updates,
    get_license_status,
    get_update_status,
    respond_to_github_update,
    update_update_preferences,
    verify_license_key,
    verify_origin_provenance,
)
from backend.releases import (
    get_binary_release_meta,
    get_distribution_catalog,
    get_user_manual_payload,
    read_release_file,
    rebuild_all_releases,
)
from backend.security_shield import (
    evaluate_runtime_shield,
    export_encrypted_vault_bundle,
    seal_core_vault,
)
from backend.self_heal import (
    apply_ai_repair_solution,
    delete_dynamic_module,
    register_dynamic_module,
    report_and_self_heal_incident,
    run_backend_watchdog,
    run_dynamic_module,
)
from backend.tools import (
    TOOL_REGISTRY,
    build_activity_series,
    execute_tool,
    rollback_remediation_plan,
)
from backend.toolchain import (
    attach_github_repo,
    attach_software_tool,
    build_portable_bootstrap_script,
    create_toolchain_install_plan,
    detach_attached_tool,
    get_toolchain_inventory,
    install_toolchain_package,
    recommend_tools_for_task,
    run_attached_tool,
)

PORT = int(os.environ.get("BLACKTIGER_PY_PORT", "8765"))
DB_LOCK = threading.Lock()
CONN = get_connection()
SESSIONS: Dict[str, Dict[str, Any]] = {}


def _ensure_initial_snapshot() -> None:
    with DB_LOCK:
        snap = get_latest_snapshot(CONN)
        if not snap or "diskTotalBytes" not in snap:
            execute_tool(
                CONN,
                actor="system",
                role="admin",
                mode="security",
                command="bt system info",
                tool_id="system.inspect_host",
            )


def _get_operator(headers: Any) -> Optional[Dict[str, Any]]:
    auth = headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        return None
    token = auth[7:].strip()
    sess = SESSIONS.get(token)
    if not sess:
        return None
    exp = datetime.fromisoformat(sess["expiresAt"].replace("Z", "+00:00"))
    if exp < datetime.now(timezone.utc):
        SESSIONS.pop(token, None)
        return None
    return sess


def _mode(val: Any) -> str:
    return "hacking" if val == "hacking" else "security"


class BlackTigerHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        return

    def _send_json(self, code: int, payload: Any) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode("utf-8"))
        except Exception:
            return {}

    def _handle_unexpected_error(self, path: str, exc: Exception, *, mode: str = "security", actor: str = "watchdog", role: str = "admin") -> None:
        tb = traceback.format_exc()
        try:
            with DB_LOCK:
                capture = report_and_self_heal_incident(
                    CONN,
                    subsystem=path or "backend_api",
                    error_type=type(exc).__name__,
                    error_message=str(exc) or "Unhandled Python backend exception",
                    traceback_text=tb,
                    severity="high",
                    actor=actor,
                    role=role,
                    mode=mode,
                )
                wd = run_backend_watchdog(CONN)
            self._send_json(
                500,
                {
                    "error": str(exc) or "Unhandled Python backend exception",
                    "incident": capture.get("incident"),
                    "healedLocally": capture.get("healedLocally"),
                    "requiresAiRepair": capture.get("requiresAiRepair"),
                    "aiConnectionAvailable": capture.get("aiConnectionAvailable"),
                    "selfHealing": wd,
                },
            )
        except Exception:
            self._send_json(500, {"error": str(exc) or "Unhandled backend failure"})

    def do_GET(self) -> None:
        try:
            self._dispatch_get()
        except Exception as exc:
            self._handle_unexpected_error(self.path.split("?")[0], exc)

    def _dispatch_get(self) -> None:
        path = self.path.split("?")[0]
        if path == "/health":
            self._send_json(200, {"ok": True, "engine": "python", "timestamp": utc_now()})
            return

        if path == "/api/releases/download":
            qs = parse_qs(urlparse(self.path).query)
            rel_path = (qs.get("path") or [""])[0]
            try:
                meta = get_binary_release_meta(rel_path)
                self.send_response(200)
                self.send_header("Content-Type", meta["mime_type"])
                self.send_header("Content-Disposition", f'attachment; filename="{meta["filename"]}"')
                self.send_header("Content-Length", str(meta["size"]))
                self.send_header("X-Content-SHA256", meta["sha256"])
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Access-Control-Expose-Headers", "Content-Disposition, X-Content-SHA256, Content-Length")
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                with open(meta["disk_path"], "rb") as fh:
                    shutil.copyfileobj(fh, self.wfile, length=262144)
            except (BrokenPipeError, ConnectionResetError):
                pass
            except ValueError as err:
                self._send_json(400, {"error": str(err)})
            except FileNotFoundError as err:
                self._send_json(404, {"error": str(err)})
            except Exception as err:
                self._send_json(500, {"error": f"Streaming binary failed: {err}"})
            return

        if path == "/api/releases/catalog":
            self._send_json(200, get_distribution_catalog())
            return

        if path == "/api/releases/manual":
            try:
                self._send_json(200, get_user_manual_payload())
            except FileNotFoundError as err:
                self._send_json(404, {"error": str(err)})
            return

        if path == "/api/releases/file":
            qs = parse_qs(urlparse(self.path).query)
            rel_path = (qs.get("path") or [""])[0]
            try:
                self._send_json(200, read_release_file(rel_path))
            except ValueError as err:
                self._send_json(400, {"error": str(err)})
            except FileNotFoundError as err:
                self._send_json(404, {"error": str(err)})
            return

        op = _get_operator(self.headers)
        if not op:
            self._send_json(401, {"error": "Operator session required."})
            return

        if path == "/api/workspace":
            with DB_LOCK:
                payload = {
                    "devices": list_devices(CONN),
                    "assets": list_assets(CONN),
                    "scopes": list_scopes(CONN),
                    "findings": list_findings(CONN),
                    "remediationPlans": list_remediation_plans(CONN),
                    "jobs": list_jobs(CONN),
                    "auditEvents": list_audit_events(CONN),
                    "plugins": list_plugins(CONN),
                    "reports": list_reports(CONN),
                    "tools": TOOL_REGISTRY,
                    "aiMessages": list_ai_messages(CONN),
                    "latestHealth": get_latest_snapshot(CONN),
                    "activitySeries": build_activity_series(CONN),
                    "btclAutocomplete": BTCL_AUTOCOMPLETE_COMMANDS,
                    "toolchain": get_toolchain_inventory(True),
                    "attachedTools": list_attached_tools(CONN),
                    "aiProviders": list_ai_providers(CONN, include_secret=False),
                    "activeAiProvider": get_active_ai_provider(CONN, include_secret=False),
                    "aiProviderPresets": AI_PROVIDER_PRESETS,
                    "languageMatrix": detect_language_toolchains(),
                    "languageSamples": DEFAULT_LOWLEVEL_SAMPLES,
                    "settings": get_platform_settings(CONN),
                    "provenance": verify_origin_provenance(CONN),
                    "licenseStatus": get_license_status(CONN),
                    "updateStatus": get_update_status(CONN),
                    "shield": evaluate_runtime_shield(CONN),
                    "selfHealing": run_backend_watchdog(CONN),
                    "distributionCatalog": get_distribution_catalog(),
                }
            self._send_json(200, payload)
            return

        if path == "/api/settings":
            with DB_LOCK:
                settings_payload = get_platform_settings(CONN)
            self._send_json(200, {"settings": settings_payload})
            return

        if path == "/api/shield/status":
            with DB_LOCK:
                sh = evaluate_runtime_shield(CONN)
            self._send_json(200, sh)
            return

        if path == "/api/provenance/verify":
            with DB_LOCK:
                prov = verify_origin_provenance(CONN)
            self._send_json(200, prov)
            return

        if path == "/api/provenance/claim-proof":
            with DB_LOCK:
                cert = build_ownership_claim_certificate(CONN)
            self._send_json(200, cert)
            return

        if path == "/api/license/status":
            with DB_LOCK:
                lic_stat = get_license_status(CONN)
            self._send_json(200, lic_stat)
            return

        if path == "/api/updates/status":
            with DB_LOCK:
                upd_stat = get_update_status(CONN)
            self._send_json(200, upd_stat)
            return

        if path == "/api/toolchain":
            self._send_json(200, get_toolchain_inventory(True))
            return

        if path == "/api/languages/matrix":
            self._send_json(200, detect_language_toolchains())
            return

        if path == "/api/attached-tools":
            with DB_LOCK:
                items = list_attached_tools(CONN)
            self._send_json(200, {"attachedTools": items})
            return

        if path == "/api/ai/providers":
            with DB_LOCK:
                providers = list_ai_providers(CONN, include_secret=False)
                active = get_active_ai_provider(CONN, include_secret=False)
            self._send_json(200, {"providers": providers, "activeProvider": active, "presets": AI_PROVIDER_PRESETS})
            return

        if path == "/api/self-heal/status":
            with DB_LOCK:
                wd = run_backend_watchdog(CONN)
            self._send_json(200, wd)
            return

        if path == "/internal/ai/context":
            with DB_LOCK:
                payload = {
                    "operator": op,
                    "assets": list_assets(CONN),
                    "scopes": list_scopes(CONN),
                    "findings": list_findings(CONN),
                    "remediationPlans": list_remediation_plans(CONN),
                    "attachedTools": list_attached_tools(CONN),
                    "activeAiProvider": get_active_ai_provider(CONN, include_secret=True),
                    "provenanceShield": evaluate_runtime_shield(CONN),
                    "settings": get_platform_settings(CONN),
                    "selfHealing": run_backend_watchdog(CONN),
                }
            self._send_json(200, payload)
            return

        self._send_json(404, {"error": "Not found"})

    def do_POST(self) -> None:
        path = self.path.split("?")[0]
        body = self._read_json()
        try:
            self._dispatch_post(path, body)
        except Exception as exc:
            self._handle_unexpected_error(path, exc, mode=_mode(body.get("mode")))

    def _dispatch_post(self, path: str, body: Dict[str, Any]) -> None:

        if path == "/api/auth/bootstrap":
            req_role = str(body.get("role") or "admin")
            role = req_role if req_role in ("admin", "analyst", "researcher", "auditor") else "admin"
            token = secrets.token_hex(24)
            expires = (datetime.now(timezone.utc) + timedelta(hours=12)).isoformat().replace("+00:00", "Z")
            sess = {
                "token": token,
                "username": "root",
                "displayName": "Security Lead" if role == "admin" else f"Operator ({role})",
                "role": role,
                "mfaVerified": True,
                "expiresAt": expires,
            }
            SESSIONS[token] = sess
            self._send_json(200, {"session": sess})
            return

        op = _get_operator(self.headers)
        if not op:
            self._send_json(401, {"error": "Operator session required."})
            return

        if path == "/api/auth/role":
            req_role = str(body.get("role") or "admin")
            if req_role not in ("admin", "analyst", "researcher", "auditor"):
                self._send_json(400, {"error": "Invalid role."})
                return
            op["role"] = req_role
            op["displayName"] = "Security Lead" if req_role == "admin" else f"Operator ({req_role})"
            with DB_LOCK:
                log_audit_event(
                    CONN,
                    actor=op["username"],
                    role=op["role"],
                    mode=_mode(body.get("mode")),
                    action="RBAC_ROLE_SWITCH",
                    resource_type="session",
                    resource_id=op["username"],
                    outcome="success",
                    details=f"Operator active role switched to '{req_role}'.",
                )
            self._send_json(200, {"session": op})
            return

        if path == "/api/releases/rebuild":
            try:
                res = rebuild_all_releases()
                catalog = get_distribution_catalog()
                with DB_LOCK:
                    log_audit_event(
                        CONN,
                        actor=op["username"],
                        role=op["role"],
                        mode=_mode(body.get("mode")),
                        action="DESKTOP_BINARIES_REBUILT",
                        resource_type="release",
                        resource_id=catalog["version"],
                        outcome="success",
                        details=f"Rebuilt {res.get('artifactsCount', 0)} desktop/mobile binary packages.",
                    )
                self._send_json(200, {"ok": True, "build": res, "catalog": catalog})
            except Exception as err:
                self._send_json(500, {"ok": False, "error": f"Build failed: {err}"})
            return

        if path == "/api/tools/execute":
            tool_id = str(body.get("toolId") or "")
            mode = _mode(body.get("mode"))
            target = str(body["target"]) if body.get("target") else None
            scope_id = str(body["scopeId"]) if body.get("scopeId") else None
            params = body.get("params") if isinstance(body.get("params"), dict) else {}
            with DB_LOCK:
                outcome = execute_tool(
                    CONN,
                    actor=op["username"],
                    role=op["role"],
                    mode=mode,
                    command=f"ui -> {tool_id}{f' ({target})' if target else ''}",
                    tool_id=tool_id,
                    target=target,
                    scope_id=scope_id,
                    params=params,
                )
            code = 200 if outcome["ok"] else (403 if outcome.get("blockedByPolicy") or outcome.get("requiresApproval") else 400)
            self._send_json(code, outcome)
            return

        if path == "/api/btcl/execute":
            cmd = str(body.get("command") or "").strip()
            mode = _mode(body.get("mode"))
            if not cmd:
                self._send_json(400, {"error": "Command input is required."})
                return
            with DB_LOCK:
                res = execute_btcl_command(CONN, raw_input=cmd, actor=op["username"], role=op["role"], mode=mode)
            self._send_json(200, res)
            return

        if path == "/internal/ai/record":
            msg = body.get("message") or {}
            with DB_LOCK:
                CONN.execute(
                    "INSERT INTO ai_messages (id, mode, role, content, model, tool_calls_json, structured_card_json, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        msg.get("id", f"MSG-{secrets.token_hex(4).upper()}"),
                        _mode(msg.get("mode")),
                        str(msg.get("role", "assistant")),
                        str(msg.get("content", "")),
                        str(msg.get("model", "gemini-4-hydrogen")),
                        json.dumps(msg["toolCalls"]) if msg.get("toolCalls") else None,
                        json.dumps(msg["structuredCard"]) if msg.get("structuredCard") else None,
                        str(msg.get("createdAt", utc_now())),
                    ),
                )
                CONN.commit()
            self._send_json(201, {"ok": True})
            return

        if path == "/api/assets":
            if op["role"] == "auditor":
                self._send_json(403, {"error": "Auditor role is read-only."})
                return
            name = str(body.get("name") or "").strip()
            target = str(body.get("target") or "").strip()
            atype = str(body.get("type") or "web").strip()
            env = str(body.get("environment") or "lab").strip()
            mode = _mode(body.get("mode"))
            if not name or not target:
                self._send_json(400, {"error": "Asset name and target are required."})
                return
            aid = f"AST-{secrets.token_hex(2).upper()}"
            with DB_LOCK:
                CONN.execute(
                    "INSERT INTO assets (id, name, type, target, environment, owner, risk_score, status, last_scanned_at, tags_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (aid, name, atype, target, env, op["username"], 25, "monitored", None, json.dumps([atype, env])),
                )
                CONN.commit()
                log_audit_event(CONN, actor=op["username"], role=op["role"], mode=mode, action="ASSET_REGISTERED", resource_type="asset", resource_id=aid, outcome="success", details=f"Registered asset {name} ({target}).")
                assets = list_assets(CONN)
            self._send_json(201, {"id": aid, "assets": assets})
            return

        if path == "/api/scopes":
            if op["role"] not in ("admin", "analyst"):
                self._send_json(403, {"error": "Only admin or analyst operators can create scopes."})
                return
            name = str(body.get("name") or "").strip()
            raw_targets = body.get("targets") or ""
            targets = [str(t).strip() for t in raw_targets if str(t).strip()] if isinstance(raw_targets, list) else [t.strip() for t in str(raw_targets).split(",") if t.strip()]
            owner_app = str(body.get("ownerApproval") or "").strip()
            mode = _mode(body.get("mode"))
            if not name or not targets or not owner_app:
                self._send_json(400, {"error": "Scope name, targets, and owner attestation are required."})
                return
            sid = f"SCOPE-{secrets.token_hex(2).upper()}"
            now = utc_now()
            until = (datetime.now(timezone.utc) + timedelta(days=30)).isoformat().replace("+00:00", "Z")
            methods = ["web.passive_headers", "network.scope_discovery", "ssl.tls_inspector", "dns.recon_audit", "system.health_audit"]
            with DB_LOCK:
                CONN.execute(
                    "INSERT INTO scopes (id, name, targets_json, permitted_methods_json, intensity_limit, rate_limit_rpm, valid_from, valid_until, owner_approval, status, read_only_default) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (sid, name, json.dumps(targets), json.dumps(methods), "authorized_active", 30, now, until, owner_app, "active", 1),
                )
                CONN.commit()
                log_audit_event(CONN, actor=op["username"], role=op["role"], mode=mode, action="SCOPE_CREATED", resource_type="scope", resource_id=sid, outcome="success", details=f"Created scope {name} for {', '.join(targets)}")
                scopes = list_scopes(CONN)
            self._send_json(201, {"id": sid, "scopes": scopes})
            return

        if path == "/api/remediations/plan":
            fid = str(body.get("findingId") or "").strip()
            if not fid:
                self._send_json(400, {"error": "findingId is required."})
                return
            with DB_LOCK:
                outcome = execute_tool(CONN, actor=op["username"], role=op["role"], mode=_mode(body.get("mode")), command=f"bt fix suggest --finding {fid}", tool_id="remediation.plan_generate", target=fid, params={"findingId": fid})
            self._send_json(201 if outcome["ok"] else 400, outcome)
            return

        if path.startswith("/api/remediations/") and path.endswith("/approve"):
            if op["role"] not in ("admin", "analyst"):
                self._send_json(403, {"error": "Only admin or analyst roles may approve remediation."})
                return
            pid = path.split("/")[3]
            with DB_LOCK:
                outcome = execute_tool(CONN, actor=op["username"], role=op["role"], mode=_mode(body.get("mode")), command=f"bt fix apply --plan {pid} [HUMAN_APPROVED]", tool_id="remediation.apply_with_approval", target=pid, explicit_approval_id=f"APR-{op['username']}", params={"planId": pid})
            self._send_json(200 if outcome["ok"] else 400, outcome)
            return

        if path.startswith("/api/remediations/") and path.endswith("/reject"):
            pid = path.split("/")[3]
            with DB_LOCK:
                CONN.execute("UPDATE remediation_plans SET status = 'rejected' WHERE id = ?", (pid,))
                CONN.commit()
                log_audit_event(CONN, actor=op["username"], role=op["role"], mode=_mode(body.get("mode")), action="REMEDIATION_REJECTED", resource_type="remediation_plan", resource_id=pid, outcome="success", details=f"Plan {pid} rejected by {op['username']}.")
                plans = list_remediation_plans(CONN)
            self._send_json(200, {"ok": True, "remediationPlans": plans})
            return

        if path.startswith("/api/remediations/") and path.endswith("/rollback"):
            if op["role"] not in ("admin", "analyst"):
                self._send_json(403, {"error": "Insufficient role permissions for rollback."})
                return
            pid = path.split("/")[3]
            with DB_LOCK:
                res = rollback_remediation_plan(CONN, pid, op["username"], op["role"], _mode(body.get("mode")))
                plans = list_remediation_plans(CONN)
                findings = list_findings(CONN)
            self._send_json(200 if res["ok"] else 400, {**res, "remediationPlans": plans, "findings": findings})
            return

        if path == "/api/devices/enroll":
            hostname = str(body.get("hostname") or "").strip()
            if not hostname:
                self._send_json(400, {"error": "Hostname is required."})
                return
            did = f"DEV-{secrets.token_hex(2).upper()}"
            now = utc_now()
            with DB_LOCK:
                CONN.execute(
                    "INSERT INTO devices (id, hostname, os_name, os_release, arch, cpu_model, cpu_cores, memory_total_gb, memory_used_gb, agent_version, enrollment_status, last_heartbeat, is_local_host) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (did, hostname, str(body.get("osName") or "Linux"), str(body.get("osRelease") or "6.8"), str(body.get("arch") or "x86_64"), "Enrolled Agent CPU", 4, 16.0, 4.2, "3.0.4-pyagent", "enrolled", now, 0),
                )
                CONN.commit()
                log_audit_event(CONN, actor=op["username"], role=op["role"], mode=_mode(body.get("mode")), action="DEVICE_ENROLLED", resource_type="device", resource_id=did, outcome="success", details=f"Enrolled device {hostname}.")
                devs = list_devices(CONN)
            self._send_json(201, {"id": did, "devices": devs})
            return

        if path == "/api/reports/generate":
            fmt = str(body.get("format") or "markdown")
            with DB_LOCK:
                outcome = execute_tool(CONN, actor=op["username"], role=op["role"], mode=_mode(body.get("mode")), command=f"bt report generate --format {fmt}", tool_id="report.generate", params={"format": fmt})
            self._send_json(201 if outcome["ok"] else 400, outcome)
            return

        if path == "/api/toolchain/recommend":
            task_query = str(body.get("task") or "general cybersecurity")
            target_os = str(body.get("targetOs") or "") or None
            rec = recommend_tools_for_task(task_query, target_os)
            self._send_json(200, rec)
            return

        if path == "/api/toolchain/plan":
            tool_id = str(body.get("toolId") or "").strip()
            target_os = str(body.get("targetOs") or "") or None
            try:
                plan = create_toolchain_install_plan(tool_id, target_os)
            except ValueError as err:
                self._send_json(400, {"error": str(err)})
                return
            with DB_LOCK:
                log_audit_event(
                    CONN,
                    actor=op["username"],
                    role=op["role"],
                    mode=_mode(body.get("mode")),
                    action="TOOLCHAIN_PLAN_PREPARED",
                    resource_type="toolchain",
                    resource_id=tool_id,
                    outcome="success",
                    details=f"Prepared cross-OS install plan {plan['planId']} for {plan['name']} ({plan['targetOsKey']}).",
                )
            self._send_json(200, plan)
            return

        if path == "/api/toolchain/script":
            raw_ids = body.get("toolIds")
            tool_ids = [str(x) for x in raw_ids] if isinstance(raw_ids, list) else []
            target_os = str(body.get("targetOs") or "linux")
            script_payload = build_portable_bootstrap_script(tool_ids, target_os)
            self._send_json(200, script_payload)
            return

        if path == "/api/toolchain/install":
            if op["role"] not in ("admin", "analyst"):
                self._send_json(403, {"error": "Only admin or analyst operators can install or attach toolchain software."})
                return
            tool_id = str(body.get("toolId") or "").strip()
            target_os = str(body.get("targetOs") or "") or None
            execute_pip = bool(body.get("executePip", True))
            try:
                with DB_LOCK:
                    res = install_toolchain_package(
                        CONN,
                        tool_id=tool_id,
                        target_os=target_os,
                        execute_pip=execute_pip,
                        actor=op["username"],
                        role=op["role"],
                        mode=_mode(body.get("mode")),
                    )
                self._send_json(200, res)
            except ValueError as err:
                self._send_json(400, {"error": str(err)})
            return

        if path == "/api/attached-tools/github":
            repo_url = str(body.get("repoUrl") or "").strip()
            clone_now = bool(body.get("clone"))
            entrypoint = str(body.get("entrypoint") or "").strip() or None
            custom_name = str(body.get("name") or "").strip() or None
            try:
                with DB_LOCK:
                    res = attach_github_repo(
                        CONN,
                        repo_url,
                        actor=op["username"],
                        role=op["role"],
                        mode=_mode(body.get("mode")),
                        clone_now=clone_now,
                        entrypoint=entrypoint,
                        custom_name=custom_name,
                    )
                self._send_json(201, res)
            except ValueError as err:
                self._send_json(400, {"error": str(err)})
            return

        if path == "/api/attached-tools/attach":
            name = str(body.get("name") or "").strip()
            bin_entry = str(body.get("binaryOrEntry") or name).strip()
            try:
                with DB_LOCK:
                    res = attach_software_tool(
                        CONN,
                        name=name,
                        binary_or_entry=bin_entry,
                        source_type=str(body.get("sourceType") or "local_binary"),
                        source_url=str(body.get("sourceUrl") or ""),
                        category=str(body.get("category") or "External Software"),
                        description=str(body.get("description") or ""),
                        default_args=str(body.get("defaultArgs") or "--version"),
                        actor=op["username"],
                        role=op["role"],
                        mode=_mode(body.get("mode")),
                    )
                self._send_json(201, res)
            except ValueError as err:
                self._send_json(400, {"error": str(err)})
            return

        if path == "/api/attached-tools/run":
            identifier = str(body.get("identifier") or "").strip()
            raw_args = str(body.get("args") or "").strip()
            try:
                with DB_LOCK:
                    res = run_attached_tool(
                        CONN,
                        identifier,
                        raw_args=raw_args,
                        actor=op["username"],
                        role=op["role"],
                        mode=_mode(body.get("mode")),
                    )
                self._send_json(200 if res.get("ok") or res.get("notInstalledLocally") else 400, res)
            except ValueError as err:
                self._send_json(400, {"error": str(err)})
            return

        if path.startswith("/api/attached-tools/") and path.endswith("/detach"):
            tid = path.split("/")[3]
            with DB_LOCK:
                ok = detach_attached_tool(CONN, tid, actor=op["username"], role=op["role"], mode=_mode(body.get("mode")))
            self._send_json(200 if ok else 404, {"ok": ok})
            return

        if path == "/api/ai/providers":
            if op["role"] == "auditor":
                self._send_json(403, {"error": "Auditor role cannot configure AI providers."})
                return
            try:
                with DB_LOCK:
                    prv = save_ai_provider(
                        CONN,
                        name=str(body.get("name") or ""),
                        provider_type=str(body.get("providerType") or "openai"),
                        base_url=str(body.get("baseUrl") or ""),
                        model_name=str(body.get("modelName") or ""),
                        api_key_secret=str(body.get("apiKey") or ""),
                        activate=body.get("activate", True) is not False,
                        actor=op["username"],
                        role=op["role"],
                        mode=_mode(body.get("mode")),
                    )
                self._send_json(201, {"provider": prv})
            except ValueError as err:
                self._send_json(400, {"error": str(err)})
            return

        if path.startswith("/api/ai/providers/") and path.endswith("/test"):
            pid = path.split("/")[4]
            try:
                with DB_LOCK:
                    res = test_ai_provider_connection(CONN, pid)
                self._send_json(200, res)
            except ValueError as err:
                self._send_json(404, {"error": str(err)})
            return

        if path.startswith("/api/ai/providers/") and path.endswith("/delete"):
            pid = path.split("/")[4]
            try:
                with DB_LOCK:
                    delete_ai_provider(CONN, pid, actor=op["username"], role=op["role"], mode=_mode(body.get("mode")))
                self._send_json(200, {"ok": True})
            except ValueError as err:
                self._send_json(400, {"error": str(err)})
            return

        if path == "/api/languages/compile":
            lang = str(body.get("language") or "c")
            src = str(body.get("sourceCode") or "")
            try:
                res = compile_and_inspect_lowlevel(lang, src or None)
                with DB_LOCK:
                    log_audit_event(
                        CONN,
                        actor=op["username"],
                        role=op["role"],
                        mode=_mode(body.get("mode")),
                        action="LOWLEVEL_COMPILE_INSPECT",
                        resource_type="language",
                        resource_id=lang,
                        outcome="success" if res.get("ok") else "failed",
                        details=res.get("summary", ""),
                    )
                self._send_json(200, res)
            except ValueError as err:
                self._send_json(400, {"error": str(err)})
            return

        if path == "/api/languages/audit":
            lang = str(body.get("language") or "c")
            src = str(body.get("sourceCode") or "")
            try:
                res = audit_lowlevel_source(lang, src)
                with DB_LOCK:
                    log_audit_event(
                        CONN,
                        actor=op["username"],
                        role=op["role"],
                        mode=_mode(body.get("mode")),
                        action="LOWLEVEL_SOURCE_AUDIT",
                        resource_type="language",
                        resource_id=lang,
                        outcome="success",
                        details=f"Audited {res['linesAnalyzed']} line(s) of {lang}: {res['issuesCount']} issue(s).",
                    )
                self._send_json(200, res)
            except ValueError as err:
                self._send_json(400, {"error": str(err)})
            return

        if path == "/api/license/activate":
            try:
                with DB_LOCK:
                    lic = activate_free_license(
                        CONN,
                        holder_name=str(body.get("holderName") or ""),
                        holder_email=str(body.get("holderEmail") or ""),
                        organization=str(body.get("organization") or "Independent Researcher"),
                        tier=str(body.get("tier") or "community_free"),
                        attribution_accepted=bool(body.get("attributionAccepted")),
                        actor=op["username"],
                        role=op["role"],
                        mode=_mode(body.get("mode")),
                    )
                    lic_stat = get_license_status(CONN)
                self._send_json(200, {"license": lic, "licenseStatus": lic_stat})
            except ValueError as err:
                self._send_json(400, {"error": str(err)})
            return

        if path == "/api/license/verify":
            key_in = str(body.get("licenseKey") or "")
            with DB_LOCK:
                res = verify_license_key(CONN, key_in)
            self._send_json(200, res)
            return

        if path == "/api/updates/check":
            manifest = body.get("manifestOverride") if isinstance(body.get("manifestOverride"), dict) else None
            with DB_LOCK:
                res = check_github_updates(
                    CONN,
                    actor=op["username"],
                    role=op["role"],
                    mode=_mode(body.get("mode")),
                    manifest_override=manifest,
                )
            self._send_json(200, res)
            return

        if path == "/api/updates/respond":
            uid = str(body.get("updateId") or "").strip()
            decision = str(body.get("decision") or "").strip()
            note = str(body.get("userNote") or "")
            try:
                with DB_LOCK:
                    upd = respond_to_github_update(
                        CONN,
                        update_id=uid,
                        decision=decision,
                        user_note=note,
                        actor=op["username"],
                        role=op["role"],
                        mode=_mode(body.get("mode")),
                    )
                    upd_stat = get_update_status(CONN)
                self._send_json(200, {"update": upd, "updateStatus": upd_stat})
            except ValueError as err:
                self._send_json(400, {"error": str(err)})
            return

        if path == "/api/shield/verify":
            with DB_LOCK:
                sh = evaluate_runtime_shield(CONN)
            self._send_json(200, sh)
            return

        if path == "/api/shield/reseal":
            if op["role"] != "admin":
                self._send_json(403, {"error": "Only admin operators can reseal the core vault."})
                return
            with DB_LOCK:
                res = seal_core_vault(CONN, reason="admin_manual_reseal")
                sh = evaluate_runtime_shield(CONN)
                log_audit_event(
                    CONN,
                    actor=op["username"],
                    role=op["role"],
                    mode=_mode(body.get("mode")),
                    action="SHIELD_RESEALED",
                    resource_type="sealed_code_vault",
                    resource_id="global",
                    outcome="success" if res.get("ok") else "blocked",
                    details=f"Admin vault reseal attempt: ok={res.get('ok')} files={res.get('sealedFiles', 0)}.",
                )
            self._send_json(200 if res.get("ok") else 423, {"reseal": res, "shield": sh})
            return

        if path == "/api/shield/vault/export":
            if op["role"] != "admin":
                self._send_json(403, {"error": "Only admin operators can export encrypted code vaults."})
                return
            passphrase = str(body.get("passphrase") or "")
            try:
                with DB_LOCK:
                    vault = export_encrypted_vault_bundle(
                        CONN,
                        passphrase=passphrase,
                        actor=op["username"],
                        role=op["role"],
                        mode=_mode(body.get("mode")),
                    )
                self._send_json(200, vault)
            except (ValueError, PermissionError) as err:
                self._send_json(400, {"error": str(err)})
            return

        if path == "/api/self-heal/watchdog":
            with DB_LOCK:
                wd = run_backend_watchdog(CONN)
            self._send_json(200, wd)
            return

        if path == "/api/self-heal/report":
            subsystem = str(body.get("subsystem") or "backend_runtime").strip()
            err_type = str(body.get("errorType") or "RuntimeFault").strip()
            err_msg = str(body.get("errorMessage") or "Reported platform capability issue").strip()
            tb = str(body.get("tracebackText") or "").strip()
            sev = str(body.get("severity") or "high").strip().lower()
            with DB_LOCK:
                res = report_and_self_heal_incident(
                    CONN,
                    subsystem=subsystem,
                    error_type=err_type,
                    error_message=err_msg,
                    traceback_text=tb,
                    severity=sev,
                    actor=op["username"],
                    role=op["role"],
                    mode=_mode(body.get("mode")),
                )
                wd = run_backend_watchdog(CONN)
            self._send_json(200, {**res, "selfHealing": wd})
            return

        if path == "/api/self-heal/modules":
            if op["role"] not in ("admin", "analyst"):
                self._send_json(403, {"error": "Only admin or analyst operators can register dynamic Python capabilities."})
                return
            try:
                with DB_LOCK:
                    mod = register_dynamic_module(
                        CONN,
                        name=str(body.get("name") or ""),
                        title=str(body.get("title") or ""),
                        category=str(body.get("category") or "AI Auto-Developed Capability"),
                        description=str(body.get("description") or ""),
                        source_code=str(body.get("sourceCode") or ""),
                        created_by=str(body.get("createdBy") or "operator"),
                        origin_incident_id=str(body.get("originIncidentId") or ""),
                        actor=op["username"],
                        role=op["role"],
                        mode=_mode(body.get("mode")),
                    )
                    wd = run_backend_watchdog(CONN)
                self._send_json(201, {"ok": True, "module": mod, "selfHealing": wd})
            except (ValueError, RuntimeError) as err:
                self._send_json(400, {"error": str(err)})
            return

        if path.startswith("/api/self-heal/modules/") and path.endswith("/run"):
            mid = path.split("/")[4]
            payload_obj = body.get("payload") if isinstance(body.get("payload"), dict) else {}
            try:
                with DB_LOCK:
                    res = run_dynamic_module(
                        CONN,
                        mid,
                        payload=payload_obj,
                        actor=op["username"],
                        role=op["role"],
                        mode=_mode(body.get("mode")),
                    )
                    wd = run_backend_watchdog(CONN)
                self._send_json(200, {**res, "selfHealing": wd})
            except (ValueError, RuntimeError) as err:
                self._send_json(400, {"error": str(err)})
            return

        if path.startswith("/api/self-heal/modules/") and path.endswith("/delete"):
            if op["role"] != "admin":
                self._send_json(403, {"error": "Only admin operators can delete dynamic Python modules."})
                return
            mid = path.split("/")[4]
            with DB_LOCK:
                ok = delete_dynamic_module(CONN, mid, actor=op["username"], role=op["role"], mode=_mode(body.get("mode")))
                wd = run_backend_watchdog(CONN)
            self._send_json(200 if ok else 404, {"ok": ok, "selfHealing": wd})
            return

        if path == "/internal/self-heal/apply-ai-solution":
            inc_id = str(body.get("incidentId") or "").strip()
            diagnosis = str(body.get("diagnosis") or "").strip()
            raw_steps = body.get("repairSteps")
            repair_steps = [str(s) for s in raw_steps] if isinstance(raw_steps, list) else []
            raw_acts = body.get("repairActions")
            repair_actions = [str(a) for a in raw_acts] if isinstance(raw_acts, list) else []
            mod_spec = body.get("moduleSpec") if isinstance(body.get("moduleSpec"), dict) else None
            try:
                with DB_LOCK:
                    res = apply_ai_repair_solution(
                        CONN,
                        incident_id=inc_id,
                        diagnosis=diagnosis,
                        repair_steps=repair_steps,
                        repair_actions=repair_actions,
                        module_spec=mod_spec,
                        actor=op["username"],
                        role=op["role"],
                        mode=_mode(body.get("mode")),
                    )
                    wd = run_backend_watchdog(CONN)
                self._send_json(200, {**res, "selfHealing": wd})
            except (ValueError, RuntimeError) as err:
                self._send_json(400, {"error": str(err)})
            return

        self._send_json(404, {"error": "Not found"})

    def do_PATCH(self) -> None:
        path = self.path.split("?")[0]
        body = self._read_json()
        try:
            self._dispatch_patch(path, body)
        except Exception as exc:
            self._handle_unexpected_error(path, exc, mode=_mode(body.get("mode")))

    def _dispatch_patch(self, path: str, body: Dict[str, Any]) -> None:
        op = _get_operator(self.headers)
        if not op:
            self._send_json(401, {"error": "Operator session required."})
            return

        if path.startswith("/api/scopes/") and path.endswith("/status"):
            if op["role"] != "admin":
                self._send_json(403, {"error": "Only admin operators can modify scope authorization status."})
                return
            sid = path.split("/")[3]
            status = str(body.get("status") or "")
            if status not in ("active", "revoked"):
                self._send_json(400, {"error": "Status must be active or revoked."})
                return
            with DB_LOCK:
                CONN.execute("UPDATE scopes SET status = ? WHERE id = ?", (status, sid))
                CONN.commit()
                log_audit_event(CONN, actor=op["username"], role=op["role"], mode=_mode(body.get("mode")), action=f"SCOPE_{status.upper()}", resource_type="scope", resource_id=sid, outcome="success", details=f"Scope {sid} set to {status}.")
                scopes = list_scopes(CONN)
            self._send_json(200, {"scopes": scopes})
            return

        if path.startswith("/api/plugins/"):
            if op["role"] != "admin":
                self._send_json(403, {"error": "Only admin operators can toggle plugins."})
                return
            pid = path.split("/")[3]
            enabled = 1 if body.get("enabled") else 0
            with DB_LOCK:
                CONN.execute("UPDATE plugins SET enabled = ? WHERE id = ?", (enabled, pid))
                CONN.commit()
                log_audit_event(CONN, actor=op["username"], role=op["role"], mode=_mode(body.get("mode")), action="PLUGIN_ENABLED" if enabled else "PLUGIN_DISABLED", resource_type="plugin", resource_id=pid, outcome="success", details=f"Plugin {pid} toggled.")
                plugins = list_plugins(CONN)
            self._send_json(200, {"plugins": plugins})
            return

        if path.startswith("/api/ai/providers/") and path.endswith("/activate"):
            pid = path.split("/")[4]
            model_override = str(body.get("modelName") or "").strip() or None
            try:
                with DB_LOCK:
                    active = activate_ai_provider(
                        CONN,
                        pid,
                        actor=op["username"],
                        role=op["role"],
                        mode=_mode(body.get("mode")),
                        model_override=model_override,
                    )
                self._send_json(200, {"activeProvider": active})
            except ValueError as err:
                self._send_json(404, {"error": str(err)})
            return

        if path == "/api/settings":
            if op["role"] != "admin":
                self._send_json(403, {"error": "Only admin operators can update platform governance settings."})
                return
            try:
                with DB_LOCK:
                    updated = update_platform_settings(CONN, body)
                    log_audit_event(
                        CONN,
                        actor=op["username"],
                        role=op["role"],
                        mode=_mode(body.get("mode")),
                        action="SETTINGS_UPDATED",
                        resource_type="platform_settings",
                        resource_id="global",
                        outcome="success",
                        details=f"Updated platform settings keys: {', '.join(sorted(k for k in body.keys() if k != 'mode'))}.",
                    )
                self._send_json(200, {"settings": updated})
            except PermissionError as err:
                with DB_LOCK:
                    log_audit_event(
                        CONN,
                        actor=op["username"],
                        role=op["role"],
                        mode=_mode(body.get("mode")),
                        action="FOUNDER_TAMPER_BLOCKED",
                        resource_type="platform_settings",
                        resource_id="founder_identity",
                        outcome="blocked",
                        details=str(err),
                    )
                self._send_json(403, {"error": str(err)})
            return

        if path == "/api/updates/preferences":
            if ("upstreamRepo" in body or "authorityApiUrl" in body) and op["role"] != "admin":
                self._send_json(403, {"error": "Only admin operators can change upstream GitHub repository or authority API settings."})
                return
            try:
                with DB_LOCK:
                    prefs = update_update_preferences(CONN, body)
                    upd_stat = get_update_status(CONN)
                    log_audit_event(
                        CONN,
                        actor=op["username"],
                        role=op["role"],
                        mode=_mode(body.get("mode")),
                        action="UPDATE_PREFERENCES_SAVED",
                        resource_type="update_preferences",
                        resource_id="default",
                        outcome="success",
                        details=f"Updated GitHub update preferences (mode={prefs['requirementMode']}, repo={prefs['upstreamRepo']}).",
                    )
                self._send_json(200, {"preferences": prefs, "updateStatus": upd_stat})
            except ValueError as err:
                self._send_json(400, {"error": str(err)})
            return

        self._send_json(404, {"error": "Not found"})


def main() -> None:
    _ensure_initial_snapshot()
    with DB_LOCK:
        from backend.provenance import ensure_default_license
        ensure_default_license(CONN)
        seal_core_vault(CONN, reason="startup_baseline_refresh")
    try:
        from backend.releases import ensure_release_artifacts
        ensure_release_artifacts()
    except Exception as exc:
        print(f"[BLACK TIGER Releases] Deferred artifact build note: {exc}", flush=True)
    server = ThreadingHTTPServer(("127.0.0.1", PORT), BlackTigerHandler)
    print(f"BLACK TIGER Python Core API listening on http://127.0.0.1:{PORT}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
