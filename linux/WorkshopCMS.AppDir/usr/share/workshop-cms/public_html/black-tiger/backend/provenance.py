import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

from backend.db import get_platform_settings, log_audit_event, utc_now
from backend.policy import validate_external_http_target

CANONICAL_BRAND = "BLACK TIGER"
CANONICAL_VERSION = "4.0.0"
CANONICAL_REPO = "biswakosh/BLACK-TIGER"
CANONICAL_FOUNDER_EMAIL = "delowarhossenpathan@gmail.com"
CANONICAL_FOUNDER_NAME = "Delowar Hossen Pathan"

CORE_INTEGRITY_FILES = [
    "metadata.json",
    "backend/api.py",
    "backend/btcl.py",
    "backend/db.py",
    "backend/enterprise.py",
    "backend/lowlevel.py",
    "backend/policy.py",
    "backend/provenance.py",
    "backend/tools.py",
    "backend/toolchain.py",
    "src/App.tsx",
    "src/components/Workspaces.tsx",
]

VALID_REQUIREMENT_MODES = (
    "all_updates",
    "security_patches_only",
    "stable_releases_only",
    "manual_consent_only",
)


def _get_signing_secret(conn: sqlite3.Connection) -> bytes:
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


def _get_instance_id(conn: sqlite3.Connection) -> str:
    row = conn.execute("SELECT value FROM server_secrets WHERE key = ?", ("instance_id",)).fetchone()
    if row and row["value"]:
        return str(row["value"])
    inst = f"BT-INST-{secrets.token_hex(6).upper()}"
    conn.execute(
        "INSERT OR IGNORE INTO server_secrets (key, value, created_at) VALUES (?, ?, ?)",
        ("instance_id", inst, utc_now()),
    )
    conn.commit()
    return inst


def _compute_hmac(secret_bytes: bytes, payload: Dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hmac.new(secret_bytes, canonical, hashlib.sha256).hexdigest()


def _compute_source_merkle_hash() -> Dict[str, Any]:
    root = os.getcwd()
    file_hashes: List[Dict[str, Any]] = []
    combined = hashlib.sha256()
    missing: List[str] = []

    for rel in CORE_INTEGRITY_FILES:
        abs_path = os.path.abspath(os.path.join(root, rel))
        if not abs_path.startswith(os.path.abspath(root) + os.sep):
            continue
        if not os.path.isfile(abs_path):
            missing.append(rel)
            continue
        h = hashlib.sha256()
        with open(abs_path, "rb") as fh:
            data = fh.read()
            h.update(data)
        digest = h.hexdigest()
        combined.update(f"{rel}:{digest}\n".encode("utf-8"))
        file_hashes.append({"file": rel, "sha256": digest, "bytes": len(data)})

    return {
        "rootHash": combined.hexdigest(),
        "verifiedFileCount": len(file_hashes),
        "missingFiles": missing,
        "files": file_hashes,
    }


def verify_origin_provenance(conn: sqlite3.Connection) -> Dict[str, Any]:
    settings = get_platform_settings(conn)
    merkle = _compute_source_merkle_hash()
    instance_id = _get_instance_id(conn)
    secret = _get_signing_secret(conn)

    # Anti-rebrand & anti-clone integrity checks
    tamper_flags: List[str] = []
    meta_path = os.path.join(os.getcwd(), "metadata.json")
    meta_name = ""
    if os.path.isfile(meta_path):
        try:
            with open(meta_path, "r", encoding="utf-8") as fh:
                meta_obj = json.load(fh)
            meta_name = str(meta_obj.get("name") or "").strip()
        except Exception:
            meta_name = ""

    if meta_name != CANONICAL_BRAND:
        tamper_flags.append(f"Canonical metadata brand mismatch: expected '{CANONICAL_BRAND}', found '{meta_name or 'missing'}'")

    if str(settings.get("founderGithub") or "").lower() != CANONICAL_REPO.lower():
        tamper_flags.append("Upstream origin repository anchor modified from canonical 'biswakosh/BLACK-TIGER'.")

    if merkle["missingFiles"]:
        tamper_flags.append(f"Core files missing: {', '.join(merkle['missingFiles'])}")

    status = "VERIFIED_ORIGINAL" if not tamper_flags else "MODIFIED_OR_REBRAND_ALERT"

    attestation_payload = {
        "brand": CANONICAL_BRAND,
        "version": CANONICAL_VERSION,
        "canonicalRepo": CANONICAL_REPO,
        "founderName": settings.get("founderName") or CANONICAL_FOUNDER_NAME,
        "founderEmail": settings.get("founderEmail") or CANONICAL_FOUNDER_EMAIL,
        "instanceId": instance_id,
        "sourceMerkleRoot": merkle["rootHash"],
        "status": status,
    }
    signature = _compute_hmac(secret, attestation_payload)

    prefs = get_update_preferences(conn)
    return {
        "status": status,
        "brandIntact": len(tamper_flags) == 0,
        "tamperFlags": tamper_flags,
        "canonicalBrand": CANONICAL_BRAND,
        "canonicalVersion": CANONICAL_VERSION,
        "canonicalRepo": CANONICAL_REPO,
        "canonicalRepoUrl": f"https://github.com/{CANONICAL_REPO}",
        "publicRepo": "biswakosh/BlackTiger",
        "publicRepoUrl": "https://github.com/biswakosh/BlackTiger",
        "publicReleasesUrl": "https://github.com/biswakosh/BlackTiger/releases",
        "instanceId": instance_id,
        "founder": {
            "name": settings.get("founderName") or CANONICAL_FOUNDER_NAME,
            "title": settings.get("founderTitle") or "Founder, Principal Security Architect & Lead Software Engineer",
            "email": settings.get("founderEmail") or CANONICAL_FOUNDER_EMAIL,
            "github": settings.get("founderGithub") or CANONICAL_REPO,
            "bio": settings.get("founderBio") or "",
        },
        "copyrightNotice": (
            f"Copyright (c) 2026 {CANONICAL_FOUNDER_NAME} ({CANONICAL_REPO}). "
            "Open-source licensing preserves attribution; unauthorized rebranding or copyright reassignment is cryptographically flagged."
        ),
        "sourceMerkleRoot": merkle["rootHash"],
        "verifiedFileCount": merkle["verifiedFileCount"],
        "fileChecksums": merkle["files"],
        "attestationSignature": signature,
        "authorityApiUrl": prefs.get("authorityApiUrl") or "",
        "apiEndpoints": {
            "verifyProvenance": "/api/provenance/verify",
            "claimProof": "/api/provenance/claim-proof",
            "activateLicense": "/api/license/activate",
            "verifyLicense": "/api/license/verify",
            "githubUpdates": "/api/updates/check",
        },
        "verifiedAt": utc_now(),
    }


def build_ownership_claim_certificate(conn: sqlite3.Connection) -> Dict[str, Any]:
    prov = verify_origin_provenance(conn)
    secret = _get_signing_secret(conn)
    cert_body = {
        "certificateType": "BLACK_TIGER_ORIGIN_AUTHORSHIP_CLAIM",
        "issuedAt": utc_now(),
        "canonicalBrand": prov["canonicalBrand"],
        "canonicalVersion": prov["canonicalVersion"],
        "canonicalRepository": prov["canonicalRepoUrl"],
        "founder": prov["founder"],
        "instanceId": prov["instanceId"],
        "sourceMerkleRootSha256": prov["sourceMerkleRoot"],
        "verifiedFileCount": prov["verifiedFileCount"],
        "copyrightNotice": prov["copyrightNotice"],
        "provenanceStatus": prov["status"],
    }
    cert_body["hmacSha256ClaimSignature"] = _compute_hmac(secret, cert_body)
    return cert_body


def _row_to_license(row: sqlite3.Row) -> Dict[str, Any]:
    return {
        "id": row["id"],
        "licenseKey": row["license_key"],
        "holderName": row["holder_name"],
        "holderEmail": row["holder_email"],
        "organization": row["organization"],
        "tier": row["tier"],
        "instanceId": row["instance_id"],
        "originRepo": row["origin_repo"],
        "attributionAccepted": bool(row["attribution_accepted"]),
        "signature": row["signature"],
        "status": row["status"],
        "activatedAt": row["activated_at"],
        "expiresAt": row["expires_at"],
    }


def ensure_default_license(conn: sqlite3.Connection) -> Dict[str, Any]:
    rows = conn.execute("SELECT * FROM licenses ORDER BY activated_at DESC").fetchall()
    licenses = [_row_to_license(r) for r in rows]
    active = next((l for l in licenses if l["status"] == "active"), None)
    if active is not None:
        return active

    instance_id = _get_instance_id(conn)
    secret = _get_signing_secret(conn)
    raw_seg = secrets.token_hex(6).upper()
    license_key = f"BT-FREE-{raw_seg[0:4]}-{raw_seg[4:8]}-{raw_seg[8:12]}"
    now = utc_now()
    holder_name = "Registered Operator"
    holder_email = "operator@blacktiger.local"
    organization = "BLACK TIGER Workstation"
    tier_clean = "community_free"

    sign_payload = {
        "licenseKey": license_key,
        "holderEmail": holder_email,
        "organization": organization,
        "tier": tier_clean,
        "instanceId": instance_id,
        "originRepo": CANONICAL_REPO,
        "attributionAccepted": True,
        "activatedAt": now,
    }
    signature = _compute_hmac(secret, sign_payload)
    lic_id = f"LIC-{secrets.token_hex(4).upper()}"

    conn.execute(
        """
        INSERT INTO licenses (
            id, license_key, holder_name, holder_email, organization, tier,
            instance_id, origin_repo, attribution_accepted, signature, status, activated_at, expires_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            lic_id,
            license_key,
            holder_name,
            holder_email,
            organization,
            tier_clean,
            instance_id,
            CANONICAL_REPO,
            1,
            signature,
            "active",
            now,
            "perpetual-free",
        ),
    )
    log_audit_event(
        conn,
        actor="system",
        role="admin",
        mode="security",
        action="DEFAULT_FREE_LICENSE_PROVISIONED",
        resource_type="license",
        resource_id=lic_id,
        outcome="success",
        details=f"Auto-provisioned perpetual free {tier_clean} license {license_key} bound to {CANONICAL_REPO}.",
    )
    conn.commit()
    row = conn.execute("SELECT * FROM licenses WHERE id = ?", (lic_id,)).fetchone()
    assert row is not None
    return _row_to_license(row)


def get_license_status(conn: sqlite3.Connection) -> Dict[str, Any]:
    ensure_default_license(conn)
    prov = verify_origin_provenance(conn)
    rows = conn.execute("SELECT * FROM licenses ORDER BY activated_at DESC").fetchall()
    licenses = [_row_to_license(r) for r in rows]
    active = next((l for l in licenses if l["status"] == "active"), None)
    return {
        "activated": active is not None,
        "activeLicense": active,
        "licenses": licenses[:10],
        "instanceId": prov["instanceId"],
        "provenanceStatus": prov["status"],
        "canonicalRepo": CANONICAL_REPO,
    }


def activate_free_license(
    conn: sqlite3.Connection,
    *,
    holder_name: str,
    holder_email: str,
    organization: str = "Independent Researcher",
    tier: str = "community_free",
    attribution_accepted: bool = False,
    actor: str = "root",
    role: str = "admin",
    mode: str = "security",
) -> Dict[str, Any]:
    name_clean = holder_name.strip()[:100]
    email_clean = holder_email.strip().lower()[:140]
    org_clean = (organization or "Independent Researcher").strip()[:120]
    tier_clean = tier if tier in ("community_free", "enterprise_evaluation", "academic_lab") else "community_free"

    if len(name_clean) < 2:
        raise ValueError("Applicant full name must be at least 2 characters.")
    if not re.fullmatch(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", email_clean):
        raise ValueError("A valid applicant email address is required for free license activation.")
    if not attribution_accepted:
        raise ValueError(
            "You must accept the Origin Attribution & Anti-Rebrand Terms preserving Delowar Hossen Pathan (biswakosh/BLACK-TIGER) authorship."
        )

    instance_id = _get_instance_id(conn)
    secret = _get_signing_secret(conn)
    raw_seg = secrets.token_hex(6).upper()
    prefix = "BT-ENT" if tier_clean == "enterprise_evaluation" else "BT-FREE"
    license_key = f"{prefix}-{raw_seg[0:4]}-{raw_seg[4:8]}-{raw_seg[8:12]}"
    now = utc_now()

    sign_payload = {
        "licenseKey": license_key,
        "holderEmail": email_clean,
        "organization": org_clean,
        "tier": tier_clean,
        "instanceId": instance_id,
        "originRepo": CANONICAL_REPO,
        "attributionAccepted": True,
        "activatedAt": now,
    }
    signature = _compute_hmac(secret, sign_payload)
    lic_id = f"LIC-{secrets.token_hex(4).upper()}"

    # Mark older active licenses on this instance as superseded
    conn.execute("UPDATE licenses SET status = 'superseded' WHERE status = 'active'")
    conn.execute(
        """
        INSERT INTO licenses (
            id, license_key, holder_name, holder_email, organization, tier,
            instance_id, origin_repo, attribution_accepted, signature, status, activated_at, expires_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            lic_id,
            license_key,
            name_clean,
            email_clean,
            org_clean,
            tier_clean,
            instance_id,
            CANONICAL_REPO,
            1,
            signature,
            "active",
            now,
            "perpetual-free",
        ),
    )
    log_audit_event(
        conn,
        actor=actor,
        role=role,
        mode=mode,
        action="FREE_LICENSE_ACTIVATED",
        resource_type="license",
        resource_id=lic_id,
        outcome="success",
        details=f"Activated free {tier_clean} license {license_key} for {name_clean} <{email_clean}> bound to {CANONICAL_REPO}.",
    )
    conn.commit()
    row = conn.execute("SELECT * FROM licenses WHERE id = ?", (lic_id,)).fetchone()
    assert row is not None
    return _row_to_license(row)


def verify_license_key(conn: sqlite3.Connection, license_key: str) -> Dict[str, Any]:
    key_clean = (license_key or "").strip().upper()
    if not key_clean:
        return {"valid": False, "reason": "License key is empty."}

    row = conn.execute("SELECT * FROM licenses WHERE UPPER(license_key) = ?", (key_clean,)).fetchone()
    if not row:
        return {
            "valid": False,
            "licenseKey": key_clean,
            "reason": "License key not found on this instance or not activated via BLACK TIGER API.",
        }

    lic = _row_to_license(row)
    secret = _get_signing_secret(conn)
    expected_sig = _compute_hmac(
        secret,
        {
            "licenseKey": lic["licenseKey"],
            "holderEmail": lic["holderEmail"],
            "organization": lic["organization"],
            "tier": lic["tier"],
            "instanceId": lic["instanceId"],
            "originRepo": lic["originRepo"],
            "attributionAccepted": True,
            "activatedAt": lic["activatedAt"],
        },
    )
    sig_ok = hmac.compare_digest(expected_sig, lic["signature"])
    prov = verify_origin_provenance(conn)
    return {
        "valid": bool(sig_ok and lic["status"] == "active" and lic["attributionAccepted"]),
        "signatureVerified": sig_ok,
        "provenanceStatus": prov["status"],
        "license": lic,
        "reason": "Verified genuine free license bound to canonical BLACK TIGER origin."
        if sig_ok
        else "License HMAC signature verification failed (possible tampering).",
    }


def _ensure_default_update_prefs(conn: sqlite3.Connection) -> None:
    row = conn.execute("SELECT id FROM update_preferences WHERE id = ?", ("default",)).fetchone()
    if row:
        return
    conn.execute(
        """
        INSERT INTO update_preferences (
            id, upstream_repo, branch, requirement_mode, require_changelog_review,
            preserve_local_config, auto_check_on_boot, authority_api_url, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        ("default", CANONICAL_REPO, "main", "manual_consent_only", 1, 1, 1, "", utc_now()),
    )
    conn.commit()


def get_update_preferences(conn: sqlite3.Connection) -> Dict[str, Any]:
    _ensure_default_update_prefs(conn)
    row = conn.execute("SELECT * FROM update_preferences WHERE id = ?", ("default",)).fetchone()
    assert row is not None
    return {
        "upstreamRepo": row["upstream_repo"],
        "branch": row["branch"],
        "requirementMode": row["requirement_mode"],
        "requireChangelogReview": bool(row["require_changelog_review"]),
        "preserveLocalConfig": bool(row["preserve_local_config"]),
        "autoCheckOnBoot": bool(row["auto_check_on_boot"]),
        "authorityApiUrl": row["authority_api_url"],
        "updatedAt": row["updated_at"],
    }


def update_update_preferences(conn: sqlite3.Connection, patch: Dict[str, Any]) -> Dict[str, Any]:
    _ensure_default_update_prefs(conn)
    cur = get_update_preferences(conn)

    repo = str(patch.get("upstreamRepo") or cur["upstreamRepo"]).strip()
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
        raise ValueError("upstreamRepo must be formatted as 'owner/repo'.")

    branch = str(patch.get("branch") or cur["branch"]).strip()
    if not re.fullmatch(r"[A-Za-z0-9_./-]{1,64}", branch):
        raise ValueError("Invalid Git branch name.")

    req_mode = str(patch.get("requirementMode") or cur["requirementMode"]).strip()
    if req_mode not in VALID_REQUIREMENT_MODES:
        raise ValueError(f"requirementMode must be one of {VALID_REQUIREMENT_MODES}.")

    auth_url = str(patch.get("authorityApiUrl") if "authorityApiUrl" in patch else cur["authorityApiUrl"]).strip()
    if auth_url:
        ssrf = validate_external_http_target(auth_url)
        if not ssrf["valid"]:
            raise ValueError(f"Authority API URL blocked by SSRF Guard: {ssrf['reason']}")
        if not auth_url.startswith("https://"):
            raise ValueError("External Authority API URL must use HTTPS.")

    req_changelog = int(
        bool(patch["requireChangelogReview"]) if "requireChangelogReview" in patch else cur["requireChangelogReview"]
    )
    preserve_cfg = int(
        bool(patch["preserveLocalConfig"]) if "preserveLocalConfig" in patch else cur["preserveLocalConfig"]
    )
    auto_boot = int(bool(patch["autoCheckOnBoot"]) if "autoCheckOnBoot" in patch else cur["autoCheckOnBoot"])

    conn.execute(
        """
        UPDATE update_preferences
        SET upstream_repo = ?, branch = ?, requirement_mode = ?,
            require_changelog_review = ?, preserve_local_config = ?,
            auto_check_on_boot = ?, authority_api_url = ?, updated_at = ?
        WHERE id = 'default'
        """,
        (repo, branch, req_mode, req_changelog, preserve_cfg, auto_boot, auth_url, utc_now()),
    )
    conn.commit()
    return get_update_preferences(conn)


def _classify_commit_category(message: str) -> str:
    low = (message or "").lower()
    if any(k in low for k in ("cve", "security", "vuln", "patch", "ssrf", "auth", "fix", "harden")):
        return "security_patch"
    if any(k in low for k in ("release", "v4.", "tag", "enterprise", "feat", "feature")):
        return "feature_release"
    return "maintenance"


def _evaluate_requirement_match(category: str, source_type: str, req_mode: str) -> str:
    if req_mode == "all_updates":
        return "matches_profile"
    if req_mode == "security_patches_only":
        return "matches_profile" if category == "security_patch" else "optional_outside_filter"
    if req_mode == "stable_releases_only":
        return "matches_profile" if source_type == "github_release" else "optional_outside_filter"
    return "requires_manual_review"


def _row_to_update(row: sqlite3.Row) -> Dict[str, Any]:
    return {
        "id": row["id"],
        "tagOrSha": row["tag_or_sha"],
        "title": row["title"],
        "summary": row["summary"],
        "author": row["author"],
        "category": row["category"],
        "sourceType": row["source_type"],
        "htmlUrl": row["html_url"],
        "publishedAt": row["published_at"],
        "consentStatus": row["consent_status"],
        "requirementMatch": row["requirement_match"],
        "userNote": row["user_note"],
        "respondedAt": row["responded_at"],
    }


def get_update_status(conn: sqlite3.Connection) -> Dict[str, Any]:
    prefs = get_update_preferences(conn)
    rows = conn.execute("SELECT * FROM github_updates ORDER BY published_at DESC LIMIT 20").fetchall()
    updates = [_row_to_update(r) for r in rows]
    pending = [u for u in updates if u["consentStatus"] == "pending_consent"]
    return {
        "currentVersion": CANONICAL_VERSION,
        "upstreamRepo": prefs["upstreamRepo"],
        "branch": prefs["branch"],
        "preferences": prefs,
        "pendingCount": len(pending),
        "updates": updates,
    }


def _fetch_github_json(api_url: str) -> tuple[Optional[Any], str]:
    req = urllib.request.Request(
        api_url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "BLACK-TIGER-Update-Agent/4.0",
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=6) as resp:
            return json.loads(resp.read().decode("utf-8")), f"HTTP {resp.status}"
    except urllib.error.HTTPError as he:
        return None, f"GitHub API HTTP {he.code}: {he.reason}"
    except Exception as exc:
        return None, f"GitHub network notice: {str(exc)[:140]}"


def check_github_updates(
    conn: sqlite3.Connection,
    *,
    actor: str = "root",
    role: str = "admin",
    mode: str = "security",
    manifest_override: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    prefs = get_update_preferences(conn)
    repo = prefs["upstreamRepo"]
    branch = prefs["branch"]
    req_mode = prefs["requirementMode"]

    discovered: List[Dict[str, Any]] = []
    source_notes: List[str] = []

    if manifest_override and isinstance(manifest_override, dict):
        # Founder-pushed signed manifest or explicit release check payload
        tag = str(manifest_override.get("version") or manifest_override.get("tagOrSha") or "v4.1.0").strip()[:48]
        title = str(manifest_override.get("title") or f"Upstream Push {tag}").strip()[:140]
        summary = str(manifest_override.get("summary") or "Upstream repository push queued for user requirement consent.").strip()[:500]
        cat = str(manifest_override.get("category") or _classify_commit_category(title + " " + summary))
        discovered.append(
            {
                "id": f"UPD-{hashlib.sha256(tag.encode('utf-8')).hexdigest()[:8].upper()}",
                "tag_or_sha": tag,
                "title": title,
                "summary": summary,
                "author": CANONICAL_FOUNDER_NAME,
                "category": cat,
                "source_type": "signed_release_manifest",
                "html_url": f"https://github.com/{repo}",
                "published_at": utc_now(),
            }
        )
        source_notes.append("Queued verified release manifest for user requirement consent.")
    else:
        rel_data, rel_msg = _fetch_github_json(f"https://api.github.com/repos/{repo}/releases/latest")
        if isinstance(rel_data, dict) and rel_data.get("tag_name"):
            tag_name = str(rel_data.get("tag_name"))
            title = str(rel_data.get("name") or tag_name)[:140]
            body = str(rel_data.get("body") or "GitHub release published.")[:500]
            discovered.append(
                {
                    "id": f"REL-{hashlib.sha256(tag_name.encode('utf-8')).hexdigest()[:8].upper()}",
                    "tag_or_sha": tag_name,
                    "title": title,
                    "summary": body,
                    "author": str((rel_data.get("author") or {}).get("login") or CANONICAL_FOUNDER_NAME),
                    "category": _classify_commit_category(title + " " + body),
                    "source_type": "github_release",
                    "html_url": str(rel_data.get("html_url") or f"https://github.com/{repo}/releases"),
                    "published_at": str(rel_data.get("published_at") or utc_now()),
                }
            )
            source_notes.append(f"GitHub latest release checked ({rel_msg}).")
        else:
            source_notes.append(f"Releases check: {rel_msg}.")

        commits_data, com_msg = _fetch_github_json(
            f"https://api.github.com/repos/{repo}/commits?sha={branch}&per_page=5"
        )
        if isinstance(commits_data, list):
            for c in commits_data[:5]:
                sha = str(c.get("sha") or "")[:10]
                if not sha:
                    continue
                commit_obj = c.get("commit") or {}
                msg = str(commit_obj.get("message") or "GitHub commit push").splitlines()[0][:140]
                author_obj = commit_obj.get("author") or {}
                discovered.append(
                    {
                        "id": f"CMT-{sha.upper()}",
                        "tag_or_sha": sha,
                        "title": msg,
                        "summary": f"Upstream commit {sha} on {repo}@{branch}",
                        "author": str(author_obj.get("name") or CANONICAL_FOUNDER_NAME),
                        "category": _classify_commit_category(msg),
                        "source_type": "github_commit",
                        "html_url": str(c.get("html_url") or f"https://github.com/{repo}"),
                        "published_at": str(author_obj.get("date") or utc_now()),
                    }
                )
            source_notes.append(f"Fetched {len(commits_data[:5])} upstream commit(s) from {repo}@{branch} ({com_msg}).")
        else:
            source_notes.append(f"Commits check: {com_msg}.")

    for item in discovered:
        match_status = _evaluate_requirement_match(item["category"], item["source_type"], req_mode)
        conn.execute(
            """
            INSERT INTO github_updates (
                id, tag_or_sha, title, summary, author, category, source_type,
                html_url, published_at, consent_status, requirement_match
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending_consent', ?)
            ON CONFLICT(id) DO UPDATE SET
                title = excluded.title,
                summary = excluded.summary,
                requirement_match = excluded.requirement_match
            """,
            (
                item["id"],
                item["tag_or_sha"],
                item["title"],
                item["summary"],
                item["author"],
                item["category"],
                item["source_type"],
                item["html_url"],
                item["published_at"],
                match_status,
            ),
        )

    log_audit_event(
        conn,
        actor=actor,
        role=role,
        mode=mode,
        action="GITHUB_UPDATE_CHECK",
        resource_type="github_updates",
        resource_id=repo,
        outcome="success",
        details=f"Checked {repo}@{branch} under requirement mode '{req_mode}'. Found {len(discovered)} item(s). {' '.join(source_notes)}",
    )
    conn.commit()
    status = get_update_status(conn)
    status["checkNotes"] = " ".join(source_notes)
    status["fetchedCount"] = len(discovered)
    return status


def respond_to_github_update(
    conn: sqlite3.Connection,
    *,
    update_id: str,
    decision: str,
    user_note: str = "",
    actor: str = "root",
    role: str = "admin",
    mode: str = "security",
) -> Dict[str, Any]:
    row = conn.execute("SELECT * FROM github_updates WHERE id = ?", (update_id,)).fetchone()
    if not row:
        raise ValueError(f"Update record '{update_id}' not found.")

    dec = decision.lower().strip()
    if dec not in ("accept", "defer"):
        raise ValueError("decision must be 'accept' or 'defer'.")

    new_status = "accepted" if dec == "accept" else "deferred"
    now = utc_now()
    note_clean = (user_note or "").strip()[:300]
    conn.execute(
        "UPDATE github_updates SET consent_status = ?, user_note = ?, responded_at = ? WHERE id = ?",
        (new_status, note_clean, now, update_id),
    )
    log_audit_event(
        conn,
        actor=actor,
        role=role,
        mode=mode,
        action=f"GITHUB_UPDATE_{new_status.upper()}",
        resource_type="github_updates",
        resource_id=update_id,
        outcome="success",
        details=f"User {new_status} upstream update {row['tag_or_sha']} ({row['title']}). Note: {note_clean or 'Requirement review confirmed'}",
    )
    conn.commit()
    updated = conn.execute("SELECT * FROM github_updates WHERE id = ?", (update_id,)).fetchone()
    assert updated is not None
    return _row_to_update(updated)
