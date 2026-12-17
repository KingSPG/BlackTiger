import ipaddress
import json
import re
import sqlite3
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse


PRIVATE_HOST_PATTERNS = [
    re.compile(r"^localhost$", re.IGNORECASE),
    re.compile(r"^127\."),
    re.compile(r"^10\."),
    re.compile(r"^192\.168\."),
    re.compile(r"^172\.(1[6-9]|2\d|3[0-1])\."),
    re.compile(r"^169\.254\."),
    re.compile(r"^0\.0\.0\.0$"),
    re.compile(r"^::1$"),
    re.compile(r"^fc00:", re.IGNORECASE),
    re.compile(r"^fe80:", re.IGNORECASE),
]


def validate_external_http_target(raw_url: str) -> Dict[str, Any]:
    candidate = raw_url.strip()
    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", candidate):
        candidate = f"https://{candidate}"
    try:
        parsed = urlparse(candidate)
    except Exception:
        return {"valid": False, "error": "Invalid URL format."}

    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return {"valid": False, "error": "Only http and https schemes are permitted."}

    host = parsed.hostname.lower()
    if any(p.match(host) for p in PRIVATE_HOST_PATTERNS):
        return {
            "valid": False,
            "error": f"Blocked outbound request to internal or link-local address ({host}) by SSRF policy.",
        }

    try:
        ip_obj = ipaddress.ip_address(host)
        if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_reserved:
            return {
                "valid": False,
                "error": f"Blocked outbound request to non-public IP ({host}) by SSRF policy.",
            }
    except ValueError:
        pass

    return {"valid": True, "normalizedUrl": parsed.geturl(), "hostname": host}


def normalize_target_token(target: str) -> str:
    trimmed = target.strip().lower()
    if trimmed.startswith("http://") or trimmed.startswith("https://"):
        parsed = urlparse(trimmed)
        if parsed.hostname:
            return parsed.hostname.lower()
    return trimmed


def target_matches_scope(target: str, scope_targets: List[str]) -> bool:
    norm = normalize_target_token(target)
    for entry in scope_targets:
        sc_norm = normalize_target_token(entry)
        if sc_norm == norm or entry.strip().lower() == target.strip().lower():
            return True
        if sc_norm.startswith("*.") and norm.endswith(sc_norm[1:]):
            return True
        if sc_norm.endswith(".0/24") and norm.startswith(sc_norm[:-4]):
            return True
    return False


def evaluate_tool_policy(
    conn: sqlite3.Connection,
    *,
    tool: Dict[str, Any],
    role: str,
    target: Optional[str] = None,
    scope_id: Optional[str] = None,
    explicit_approval_id: Optional[str] = None,
) -> Dict[str, Any]:
    if role not in tool["requiredPermissions"]:
        return {
            "allowed": False,
            "requiresApproval": False,
            "reason": f"Role '{role}' is not permitted to invoke '{tool['id']}'. Required: {', '.join(tool['requiredPermissions'])}.",
        }

    if tool["requiresApproval"] and not explicit_approval_id:
        return {
            "allowed": False,
            "requiresApproval": True,
            "reason": f"Tool '{tool['id']}' is classified as '{tool['riskClassification']}' and requires explicit human approval before execution.",
        }

    if tool["requiresAuthorizationScope"]:
        if not scope_id:
            return {
                "allowed": False,
                "requiresApproval": False,
                "reason": f"Authorization scope required: '{tool['id']}' cannot run without an active validated Scope ID.",
            }
        row = conn.execute("SELECT * FROM scopes WHERE id = ?", (scope_id,)).fetchone()
        if not row:
            return {
                "allowed": False,
                "requiresApproval": False,
                "reason": f"Scope '{scope_id}' not found in authorization registry.",
            }

        scope = {
            "id": row["id"],
            "name": row["name"],
            "targets": json.loads(row["targets_json"]),
            "permittedMethods": json.loads(row["permitted_methods_json"]),
            "status": row["status"],
            "validFrom": row["valid_from"],
            "validUntil": row["valid_until"],
            "ownerApproval": row["owner_approval"],
        }
        if scope["status"] != "active":
            return {
                "allowed": False,
                "requiresApproval": False,
                "reason": f"Scope '{scope['id']}' is currently '{scope['status']}' and cannot authorize operations.",
            }

        now_dt = datetime.now(timezone.utc)
        valid_from = datetime.fromisoformat(scope["validFrom"].replace("Z", "+00:00"))
        valid_until = datetime.fromisoformat(scope["validUntil"].replace("Z", "+00:00"))
        if now_dt < valid_from or now_dt > valid_until:
            return {
                "allowed": False,
                "requiresApproval": False,
                "reason": f"Scope '{scope['id']}' is outside its authorized time window.",
            }

        if tool["id"] not in scope["permittedMethods"]:
            return {
                "allowed": False,
                "requiresApproval": False,
                "reason": f"Method '{tool['id']}' is not permitted under scope '{scope['id']}'.",
            }

        if target and not target_matches_scope(target, scope["targets"]):
            return {
                "allowed": False,
                "requiresApproval": False,
                "reason": f"Target '{target}' is outside authorized scope '{scope['id']}' ({', '.join(scope['targets'])}).",
            }

        return {
            "allowed": True,
            "requiresApproval": False,
            "reason": f"Authorized under scope '{scope['id']}' ({scope['ownerApproval']}).",
            "matchedScope": scope,
        }

    return {"allowed": True, "requiresApproval": False, "reason": "Read-only policy check passed."}


def redact_sensitive_text(text: str) -> str:
    text = re.sub(r"AIza[0-9A-Za-z_-]{20,}", "[REDACTED_API_KEY]", text)
    text = re.sub(r"sk-[0-9A-Za-z_-]{16,}", "[REDACTED_SECRET_KEY]", text)
    text = re.sub(r"Bearer\s+[0-9A-Za-z._-]{16,}", "Bearer [REDACTED_TOKEN]", text, flags=re.IGNORECASE)
    text = re.sub(r"(password\s*[:=]\s*['\"]?)([^\s'\"]+)", r"\1[REDACTED]", text, flags=re.IGNORECASE)
    return text
