import ipaddress
import json
import os
import secrets
import socket
import sqlite3
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional

from backend.db import get_active_ai_provider, list_ai_providers, log_audit_event, utc_now

AI_PROVIDER_PRESETS: List[Dict[str, Any]] = [
    {
        "providerType": "builtin_gemini",
        "company": "BLACK TIGER Built-in (Google Gemini)",
        "defaultBaseUrl": "https://generativelanguage.googleapis.com",
        "defaultModel": "gemini-4-hydrogen",
        "suggestedModels": ["gemini-4-hydrogen", "gemini-3.1-flash-lite"],
        "requiresUserCredential": False,
        "notes": "Uses platform server-side GEMINI_API_KEY automatically.",
    },
    {
        "providerType": "openai",
        "company": "OpenAI",
        "defaultBaseUrl": "https://api.openai.com/v1",
        "defaultModel": "gpt-4o",
        "suggestedModels": ["gpt-4o", "gpt-4.1", "o3-mini"],
        "requiresUserCredential": True,
        "notes": "Official OpenAI Chat Completions API with BLACK TIGER tool calling.",
    },
    {
        "providerType": "anthropic",
        "company": "Anthropic (Claude)",
        "defaultBaseUrl": "https://api.anthropic.com/v1",
        "defaultModel": "claude-sonnet-4-20250514",
        "suggestedModels": ["claude-sonnet-4-20250514", "claude-3-7-sonnet-latest", "claude-3-5-haiku-latest"],
        "requiresUserCredential": True,
        "notes": "Anthropic Messages API with full BLACK TIGER tool execution support.",
    },
    {
        "providerType": "gemini",
        "company": "Google Gemini (Custom Key)",
        "defaultBaseUrl": "https://generativelanguage.googleapis.com",
        "defaultModel": "gemini-4-hydrogen",
        "suggestedModels": ["gemini-4-hydrogen", "gemini-3.1-flash-lite", "gemini-2.5-flash"],
        "requiresUserCredential": True,
        "notes": "Connect your own Google AI Studio / Gemini credential.",
    },
    {
        "providerType": "groq",
        "company": "Groq Cloud",
        "defaultBaseUrl": "https://api.groq.com/openai/v1",
        "defaultModel": "llama-3.3-70b-versatile",
        "suggestedModels": ["llama-3.3-70b-versatile", "mixtral-8x7b-32768"],
        "requiresUserCredential": True,
        "notes": "Ultra-low-latency OpenAI-compatible inference.",
    },
    {
        "providerType": "openrouter",
        "company": "OpenRouter",
        "defaultBaseUrl": "https://openrouter.ai/api/v1",
        "defaultModel": "anthropic/claude-sonnet-4",
        "suggestedModels": ["anthropic/claude-sonnet-4", "openai/gpt-4o", "deepseek/deepseek-chat"],
        "requiresUserCredential": True,
        "notes": "Unified gateway to 100+ models from OpenAI, Anthropic, Meta, and DeepSeek.",
    },
    {
        "providerType": "deepseek",
        "company": "DeepSeek",
        "defaultBaseUrl": "https://api.deepseek.com/v1",
        "defaultModel": "deepseek-chat",
        "suggestedModels": ["deepseek-chat", "deepseek-reasoner"],
        "requiresUserCredential": True,
        "notes": "DeepSeek V3 / R1 OpenAI-compatible endpoint.",
    },
    {
        "providerType": "mistral",
        "company": "Mistral AI",
        "defaultBaseUrl": "https://api.mistral.ai/v1",
        "defaultModel": "mistral-large-latest",
        "suggestedModels": ["mistral-large-latest", "codestral-latest"],
        "requiresUserCredential": True,
        "notes": "Mistral AI platform endpoint.",
    },
    {
        "providerType": "xai",
        "company": "xAI (Grok)",
        "defaultBaseUrl": "https://api.x.ai/v1",
        "defaultModel": "grok-3-mini",
        "suggestedModels": ["grok-3", "grok-3-mini"],
        "requiresUserCredential": True,
        "notes": "xAI Grok OpenAI-compatible API.",
    },
    {
        "providerType": "ollama_local",
        "company": "Ollama / Local Desktop LLM",
        "defaultBaseUrl": "http://127.0.0.1:11434/v1",
        "defaultModel": "llama3.2",
        "suggestedModels": ["llama3.2", "qwen2.5-coder", "deepseek-r1"],
        "requiresUserCredential": False,
        "notes": "Connect local desktop models running via Ollama without cloud keys.",
    },
    {
        "providerType": "custom_openai",
        "company": "Custom AI API (Any OpenAI-Compatible)",
        "defaultBaseUrl": "https://api.example-ai.com/v1",
        "defaultModel": "custom-model",
        "suggestedModels": ["custom-model"],
        "requiresUserCredential": True,
        "notes": "Connect any enterprise or third-party OpenAI-compatible HTTPS API.",
    },
]

VALID_PROVIDER_TYPES = {p["providerType"] for p in AI_PROVIDER_PRESETS}


def validate_ai_provider_url(base_url: str, provider_type: str) -> Dict[str, Any]:
    cleaned = (base_url or "").strip().rstrip("/")
    if not cleaned:
        return {"valid": False, "reason": "Provider base URL is required."}
    try:
        parsed = urllib.parse.urlparse(cleaned)
    except Exception:
        return {"valid": False, "reason": "Malformed provider URL."}

    host = (parsed.hostname or "").lower()
    if not host:
        return {"valid": False, "reason": "Provider URL must include a valid hostname."}

    if host in ("169.254.169.254", "metadata.google.internal", "metadata"):
        return {"valid": False, "reason": "Cloud metadata addresses are blocked."}

    if provider_type == "ollama_local":
        if parsed.scheme not in ("http", "https"):
            return {"valid": False, "reason": "Local Ollama URL must use http:// or https://."}
        return {"valid": True, "normalizedUrl": cleaned}

    if parsed.scheme != "https":
        return {"valid": False, "reason": "External AI provider endpoints must use HTTPS."}

    if host in ("localhost", "127.0.0.1", "0.0.0.0", "::1"):
        return {"valid": False, "reason": "Loopback endpoints are only permitted under the Ollama / Local LLM provider type."}

    try:
        ip_obj = ipaddress.ip_address(host)
        if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local:
            return {"valid": False, "reason": "Private or link-local IP endpoints are blocked for remote AI providers."}
    except ValueError:
        pass

    return {"valid": True, "normalizedUrl": cleaned}


def save_ai_provider(
    conn: sqlite3.Connection,
    *,
    name: str,
    provider_type: str,
    base_url: str,
    model_name: str,
    api_key_secret: str = "",
    activate: bool = True,
    actor: str = "root",
    role: str = "admin",
    mode: str = "security",
) -> Dict[str, Any]:
    ptype = provider_type.strip().lower()
    if ptype not in VALID_PROVIDER_TYPES:
        raise ValueError(f"Unsupported provider type '{provider_type}'.")

    preset = next(p for p in AI_PROVIDER_PRESETS if p["providerType"] == ptype)
    clean_name = (name or preset["company"]).strip()[:80]
    clean_model = (model_name or preset["defaultModel"]).strip()[:100]
    resolved_url = (base_url or preset["defaultBaseUrl"]).strip()

    url_check = validate_ai_provider_url(resolved_url, ptype)
    if not url_check["valid"]:
        raise ValueError(url_check["reason"])

    if preset["requiresUserCredential"] and not (api_key_secret or "").strip():
        raise ValueError(f"An API credential is required for {preset['company']}.")

    pid = f"PRV-{secrets.token_hex(3).upper()}"
    now = utc_now()
    if activate:
        conn.execute("UPDATE ai_providers SET is_active = 0")

    conn.execute(
        """
        INSERT INTO ai_providers (
            id, name, provider_type, base_url, model_name, api_key_secret, is_active, created_at, last_verified_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            pid,
            clean_name,
            ptype,
            url_check["normalizedUrl"],
            clean_model,
            (api_key_secret or "").strip(),
            1 if activate else 0,
            now,
            None,
        ),
    )
    conn.commit()

    log_audit_event(
        conn,
        actor=actor,
        role=role,
        mode=mode,
        action="AI_PROVIDER_CONFIGURED",
        resource_type="ai_provider",
        resource_id=pid,
        outcome="success",
        details=f"Configured AI provider '{clean_name}' ({ptype}, model={clean_model}). Secret stored server-side only.",
    )
    return next(p for p in list_ai_providers(conn, include_secret=False) if p["id"] == pid)


def activate_ai_provider(
    conn: sqlite3.Connection,
    provider_id: str,
    *,
    actor: str = "root",
    role: str = "admin",
    mode: str = "security",
    model_override: Optional[str] = None,
) -> Dict[str, Any]:
    existing = conn.execute("SELECT id, name, model_name FROM ai_providers WHERE id = ?", (provider_id,)).fetchone()
    if not existing:
        raise ValueError(f"AI provider '{provider_id}' not found.")

    conn.execute("UPDATE ai_providers SET is_active = 0")
    if model_override and model_override.strip():
        conn.execute(
            "UPDATE ai_providers SET is_active = 1, model_name = ? WHERE id = ?",
            (model_override.strip()[:100], provider_id),
        )
    else:
        conn.execute("UPDATE ai_providers SET is_active = 1 WHERE id = ?", (provider_id,))
    conn.commit()

    log_audit_event(
        conn,
        actor=actor,
        role=role,
        mode=mode,
        action="AI_PROVIDER_ACTIVATED",
        resource_type="ai_provider",
        resource_id=provider_id,
        outcome="success",
        details=f"Switched active AI Engine provider to '{existing['name']}'.",
    )
    return get_active_ai_provider(conn, include_secret=False)


def delete_ai_provider(
    conn: sqlite3.Connection,
    provider_id: str,
    *,
    actor: str = "root",
    role: str = "admin",
    mode: str = "security",
) -> None:
    if provider_id == "PRV-BUILTIN-GEMINI":
        raise ValueError("The built-in BLACK TIGER Gemini provider cannot be deleted.")
    row = conn.execute("SELECT id, name, is_active FROM ai_providers WHERE id = ?", (provider_id,)).fetchone()
    if not row:
        raise ValueError(f"AI provider '{provider_id}' not found.")
    was_active = bool(row["is_active"])
    conn.execute("DELETE FROM ai_providers WHERE id = ?", (provider_id,))
    if was_active:
        conn.execute("UPDATE ai_providers SET is_active = 1 WHERE id = ?", ("PRV-BUILTIN-GEMINI",))
    conn.commit()
    log_audit_event(
        conn,
        actor=actor,
        role=role,
        mode=mode,
        action="AI_PROVIDER_REMOVED",
        resource_type="ai_provider",
        resource_id=provider_id,
        outcome="success",
        details=f"Removed AI provider '{row['name']}'.",
    )


def test_ai_provider_connection(conn: sqlite3.Connection, provider_id: str) -> Dict[str, Any]:
    providers = list_ai_providers(conn, include_secret=True)
    prv = next((p for p in providers if p["id"] == provider_id), None)
    if not prv:
        raise ValueError(f"AI provider '{provider_id}' not found.")

    ptype = prv["providerType"]
    secret_val = prv.get("apiKeySecret", "")

    if ptype == "builtin_gemini":
        ok = bool(os.environ.get("GEMINI_API_KEY"))
        return {
            "ok": ok,
            "providerId": provider_id,
            "status": "ready" if ok else "missing_env",
            "message": "Built-in Gemini Engine has server GEMINI_API_KEY configured." if ok else "GEMINI_API_KEY is not set in environment secrets.",
        }

    if ptype == "gemini":
        url = f"{prv['baseUrl'].rstrip('/')}/v1beta/models"
        req = urllib.request.Request(
            url,
            headers={"x-goog-api-key": secret_val, "User-Agent": "BLACK-TIGER-AI-Check"},
            method="GET",
        )
    elif ptype == "anthropic":
        url = f"{prv['baseUrl'].rstrip('/')}/models"
        req = urllib.request.Request(
            url,
            headers={
                "x-api-key": secret_val,
                "anthropic-version": "2023-06-01",
                "User-Agent": "BLACK-TIGER-AI-Check",
            },
            method="GET",
        )
    else:
        url = f"{prv['baseUrl'].rstrip('/')}/models"
        headers = {"User-Agent": "BLACK-TIGER-AI-Check"}
        if secret_val:
            headers["Authorization"] = f"Bearer {secret_val}"
        req = urllib.request.Request(url, headers=headers, method="GET")

    try:
        with urllib.request.urlopen(req, timeout=6) as resp:
            if 200 <= resp.status < 300:
                conn.execute("UPDATE ai_providers SET last_verified_at = ? WHERE id = ?", (utc_now(), provider_id))
                conn.commit()
                return {
                    "ok": True,
                    "providerId": provider_id,
                    "status": "verified",
                    "message": f"Connected successfully to {prv['name']} ({resp.status}).",
                }
            return {"ok": False, "providerId": provider_id, "status": "error", "message": f"HTTP {resp.status}"}
    except urllib.error.HTTPError as err:
        return {
            "ok": False,
            "providerId": provider_id,
            "status": "auth_or_http_error",
            "message": f"Provider responded HTTP {err.code}: check credential or base URL.",
        }
    except Exception as exc:
        return {
            "ok": False,
            "providerId": provider_id,
            "status": "unreachable",
            "message": f"Could not reach {prv['baseUrl']}: {exc}",
        }
