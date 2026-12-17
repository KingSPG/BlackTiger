import base64
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
from typing import Any, Dict, List

from backend.db import IMMUTABLE_FOUNDER_FIELDS, log_audit_event, utc_now

CANONICAL_BRAND = "BLACK TIGER"
CANONICAL_VERSION = "4.0.0"
CANONICAL_REPO = "biswakosh/BLACK-TIGER"
CANONICAL_FOUNDER_NAME = IMMUTABLE_FOUNDER_FIELDS["founderName"]
CANONICAL_FOUNDER_EMAIL = IMMUTABLE_FOUNDER_FIELDS["founderEmail"]

# Deterministic SHA-256 identity seal anchoring Founder, Brand & Repository
CANONICAL_IDENTITY_SHA256 = hashlib.sha256(
    f"{CANONICAL_BRAND}|{CANONICAL_FOUNDER_NAME}|{CANONICAL_FOUNDER_EMAIL}|{CANONICAL_REPO}".encode("utf-8")
).hexdigest()

PROTECTED_CORE_MODULES: List[str] = [
    "metadata.json",
    "backend/api.py",
    "backend/btcl.py",
    "backend/db.py",
    "backend/enterprise.py",
    "backend/lowlevel.py",
    "backend/policy.py",
    "backend/provenance.py",
    "backend/releases.py",
    "backend/security_shield.py",
    "backend/self_heal.py",
    "backend/tools.py",
    "backend/toolchain.py",
    "src/App.tsx",
    "src/components/AboutLicenseHub.tsx",
    "src/components/DesktopReleasesHub.tsx",
    "src/components/SelfHealingHub.tsx",
    "src/components/Workspaces.tsx",
]


def _get_vault_secret(conn: sqlite3.Connection) -> bytes:
    env_secret = (os.environ.get("BLACKTIGER_PROVENANCE_SECRET") or "").strip()
    if env_secret:
        return env_secret.encode("utf-8")

    row = conn.execute("SELECT value FROM server_secrets WHERE key = ?", ("provenance_hmac_key",)).fetchone()
    if row and row["value"]:
        return str(row["value"]).encode("utf-8")

    generated = secrets.token_hex(32)
    conn.execute(
        "INSERT OR IGNORE INTO server_secrets (key, value, created_at) VALUES (?, ?, ?)",
        ("provenance_hmac_key", generated, utc_now()),
    )
    conn.commit()
    row2 = conn.execute("SELECT value FROM server_secrets WHERE key = ?", ("provenance_hmac_key",)).fetchone()
    return str(row2["value"] if row2 else generated).encode("utf-8")


def _derive_stream_keys(master_secret: bytes, salt: bytes, iterations: int = 120_000) -> tuple[bytes, bytes]:
    derived = hashlib.pbkdf2_hmac("sha256", master_secret, salt, iterations, dklen=64)
    return derived[:32], derived[32:]


def _ctr_keystream_xor(enc_key: bytes, nonce: bytes, data: bytes) -> bytes:
    out = bytearray(len(data))
    offset = 0
    counter = 0
    while offset < len(data):
        block = hashlib.sha256(enc_key + nonce + counter.to_bytes(8, "big")).digest()
        chunk_len = min(len(block), len(data) - offset)
        for i in range(chunk_len):
            out[offset + i] = data[offset + i] ^ block[i]
        offset += chunk_len
        counter += 1
    return bytes(out)


def encrypt_authenticated_payload(master_secret: bytes, plaintext: bytes, iterations: int = 120_000) -> Dict[str, str]:
    salt = secrets.token_bytes(16)
    nonce = secrets.token_bytes(16)
    enc_key, mac_key = _derive_stream_keys(master_secret, salt, iterations=iterations)
    ciphertext = _ctr_keystream_xor(enc_key, nonce, plaintext)
    mac_input = b"BT-VAULT-V1|" + salt + b"|" + nonce + b"|" + ciphertext
    tag = hmac.new(mac_key, mac_input, hashlib.sha256).hexdigest()
    return {
        "saltHex": salt.hex(),
        "nonceHex": nonce.hex(),
        "ciphertextB64": base64.b64encode(ciphertext).decode("ascii"),
        "macHex": tag,
    }


def decrypt_authenticated_payload(
    master_secret: bytes,
    *,
    salt_hex: str,
    nonce_hex: str,
    ciphertext_b64: str,
    mac_hex: str,
    iterations: int = 120_000,
) -> bytes:
    salt = bytes.fromhex(salt_hex)
    nonce = bytes.fromhex(nonce_hex)
    ciphertext = base64.b64decode(ciphertext_b64.encode("ascii"))
    enc_key, mac_key = _derive_stream_keys(master_secret, salt, iterations=iterations)
    mac_input = b"BT-VAULT-V1|" + salt + b"|" + nonce + b"|" + ciphertext
    expected_tag = hmac.new(mac_key, mac_input, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected_tag, mac_hex):
        raise ValueError("Encrypted vault HMAC-SHA256 verification failed: invalid passphrase or tampered data.")
    return _ctr_keystream_xor(enc_key, nonce, ciphertext)


def _safe_read_workspace_file(rel_path: str) -> bytes | None:
    root = os.path.abspath(os.getcwd())
    target = os.path.abspath(os.path.join(root, rel_path))
    if not target.startswith(root + os.sep):
        return None
    if not os.path.isfile(target):
        return None
    with open(target, "rb") as fh:
        return fh.read()


def _check_canonical_brand_and_founder() -> List[str]:
    alerts: List[str] = []
    expected_identity = hashlib.sha256(
        f"{CANONICAL_BRAND}|{CANONICAL_FOUNDER_NAME}|{CANONICAL_FOUNDER_EMAIL}|{CANONICAL_REPO}".encode("utf-8")
    ).hexdigest()
    if not hmac.compare_digest(expected_identity, CANONICAL_IDENTITY_SHA256):
        alerts.append("Canonical Founder & Copyright Seal mismatch detected.")

    meta_bytes = _safe_read_workspace_file("metadata.json")
    if not meta_bytes:
        alerts.append("Missing metadata.json canonical manifest.")
    else:
        try:
            meta_obj = json.loads(meta_bytes.decode("utf-8"))
            if str(meta_obj.get("name") or "").strip() != CANONICAL_BRAND:
                alerts.append(
                    f"Unauthorized rebrand detected in metadata.json: expected '{CANONICAL_BRAND}', found '{meta_obj.get('name')}'."
                )
        except Exception:
            alerts.append("Corrupted metadata.json manifest.")

    return alerts


def seal_core_vault(conn: sqlite3.Connection, *, reason: str = "boot_seal") -> Dict[str, Any]:
    brand_alerts = _check_canonical_brand_and_founder()
    if brand_alerts:
        return {"ok": False, "lockedDown": True, "alerts": brand_alerts}

    secret = _get_vault_secret(conn)
    now = utc_now()
    sealed_count = 0

    for rel in PROTECTED_CORE_MODULES:
        raw = _safe_read_workspace_file(rel)
        if raw is None:
            continue
        digest = hashlib.sha256(raw).hexdigest()
        enc = encrypt_authenticated_payload(secret, raw, iterations=20_000)
        conn.execute(
            """
            INSERT INTO sealed_code_vault (
                file_path, sha256_hash, salt_hex, nonce_hex, ciphertext_b64, mac_hex, byte_length, sealed_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(file_path) DO UPDATE SET
                sha256_hash = excluded.sha256_hash,
                salt_hex = excluded.salt_hex,
                nonce_hex = excluded.nonce_hex,
                ciphertext_b64 = excluded.ciphertext_b64,
                mac_hex = excluded.mac_hex,
                byte_length = excluded.byte_length,
                sealed_at = excluded.sealed_at
            """,
            (
                rel,
                digest,
                enc["saltHex"],
                enc["nonceHex"],
                enc["ciphertextB64"],
                enc["macHex"],
                len(raw),
                now,
            ),
        )
        sealed_count += 1

    conn.commit()
    return {"ok": True, "sealedFiles": sealed_count, "reason": reason, "sealedAt": now}


def evaluate_runtime_shield(conn: sqlite3.Connection, *, auto_seal_initial: bool = True) -> Dict[str, Any]:
    existing_rows = conn.execute(
        "SELECT file_path, sha256_hash, salt_hex, nonce_hex, ciphertext_b64, mac_hex, byte_length, sealed_at FROM sealed_code_vault"
    ).fetchall()

    if not existing_rows and auto_seal_initial:
        seal_core_vault(conn, reason="initial_auto_seal")
        existing_rows = conn.execute(
            "SELECT file_path, sha256_hash, salt_hex, nonce_hex, ciphertext_b64, mac_hex, byte_length, sealed_at FROM sealed_code_vault"
        ).fetchall()

    lock_reasons: List[str] = _check_canonical_brand_and_founder()
    verified_modules: List[Dict[str, Any]] = []
    tampered_modules: List[str] = []

    for row in existing_rows:
        fp = row["file_path"]
        raw = _safe_read_workspace_file(fp)
        if raw is None:
            tampered_modules.append(fp)
            lock_reasons.append(f"Protected module missing from disk: {fp}")
            continue
        live_hash = hashlib.sha256(raw).hexdigest()
        if not hmac.compare_digest(live_hash, row["sha256_hash"]):
            tampered_modules.append(fp)
            lock_reasons.append(f"Code integrity mismatch on '{fp}' (unauthorized modification or clone tampering).")
        else:
            verified_modules.append(
                {
                    "file": fp,
                    "sha256": live_hash,
                    "bytes": len(raw),
                    "encryptedVaultMac": row["mac_hex"][:16] + "...",
                    "sealedAt": row["sealed_at"],
                }
            )

    locked_down = len(lock_reasons) > 0
    secret = _get_vault_secret(conn)
    shield_token = hmac.new(
        secret,
        f"{CANONICAL_IDENTITY_SHA256}|{'LOCKED' if locked_down else 'ACTIVE'}|{len(verified_modules)}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    return {
        "shieldStatus": "AUTO_LOCKDOWN_TRIGGERED" if locked_down else "SHIELD_ACTIVE_AND_SEALED",
        "lockedDown": locked_down,
        "lockReasons": lock_reasons,
        "tamperedModules": tampered_modules,
        "canonicalIdentityHash": CANONICAL_IDENTITY_SHA256,
        "founderLocked": True,
        "founderCopyProtected": True,
        "encryptedModulesCount": len(existing_rows),
        "verifiedModulesCount": len(verified_modules),
        "protectedModules": verified_modules,
        "encryptionCipher": "PBKDF2-HMAC-SHA256 + SHA256-CTR + Encrypt-then-MAC",
        "aiOriginAttestationToken": shield_token,
        "checkedAt": utc_now(),
    }


def export_encrypted_vault_bundle(
    conn: sqlite3.Connection,
    *,
    passphrase: str,
    actor: str = "root",
    role: str = "admin",
    mode: str = "security",
) -> Dict[str, Any]:
    if len((passphrase or "").strip()) < 10:
        raise ValueError("Vault encryption passphrase must be at least 10 characters.")

    shield = evaluate_runtime_shield(conn)
    if shield["lockedDown"]:
        raise PermissionError("Cannot export vault while Auto-Lockdown is active due to tampering alerts.")

    bundle_files: List[Dict[str, Any]] = []
    for rel in PROTECTED_CORE_MODULES:
        raw = _safe_read_workspace_file(rel)
        if raw is None:
            continue
        bundle_files.append(
            {
                "path": rel,
                "sha256": hashlib.sha256(raw).hexdigest(),
                "contentB64": base64.b64encode(raw).decode("ascii"),
            }
        )

    plaintext_json = json.dumps(
        {
            "format": "BLACK_TIGER_ENCRYPTED_VAULT_V1",
            "canonicalBrand": CANONICAL_BRAND,
            "canonicalVersion": CANONICAL_VERSION,
            "canonicalRepo": CANONICAL_REPO,
            "founder": IMMUTABLE_FOUNDER_FIELDS,
            "exportedAt": utc_now(),
            "fileCount": len(bundle_files),
            "files": bundle_files,
        },
        separators=(",", ":"),
    ).encode("utf-8")

    enc = encrypt_authenticated_payload(passphrase.strip().encode("utf-8"), plaintext_json, iterations=120_000)
    log_audit_event(
        conn,
        actor=actor,
        role=role,
        mode=mode,
        action="ENCRYPTED_VAULT_EXPORTED",
        resource_type="sealed_code_vault",
        resource_id=CANONICAL_REPO,
        outcome="success",
        details=f"Exported PBKDF2-HMAC-SHA256 encrypted .btvault archive ({len(bundle_files)} protected modules).",
    )
    return {
        "vaultType": "BLACK_TIGER_ENCRYPTED_SOURCE_VAULT",
        "cipherSuite": "PBKDF2-HMAC-SHA256 (120k) + SHA256-CTR + Encrypt-then-MAC",
        "canonicalBrand": CANONICAL_BRAND,
        "canonicalRepo": CANONICAL_REPO,
        "founder": CANONICAL_FOUNDER_NAME,
        "fileCount": len(bundle_files),
        "exportedAt": utc_now(),
        **enc,
    }


def decrypt_encrypted_vault_bundle(bundle: Dict[str, Any], passphrase: str) -> Dict[str, Any]:
    raw = decrypt_authenticated_payload(
        (passphrase or "").strip().encode("utf-8"),
        salt_hex=str(bundle.get("saltHex") or ""),
        nonce_hex=str(bundle.get("nonceHex") or ""),
        ciphertext_b64=str(bundle.get("ciphertextB64") or ""),
        mac_hex=str(bundle.get("macHex") or ""),
        iterations=120_000,
    )
    return json.loads(raw.decode("utf-8"))
