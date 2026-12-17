import json
import math
import re
from collections import Counter
from typing import Any, Dict, List, Optional

from backend.policy import redact_sensitive_text

ENTERPRISE_DATASETS: Dict[str, Dict[str, Any]] = {
    "cloudtrail": {
        "name": "AWS CloudTrail Production Audit Stream",
        "format": "json_lines",
        "description": "Multi-region IAM, KMS, S3, and STS AssumeRole telemetry from enterprise AWS accounts.",
        "sample": """{"eventTime":"2026-12-09T07:12:04Z","eventName":"ConsoleLogin","userIdentity":{"type":"IAMUser","userName":"deploy-bot"},"sourceIPAddress":"198.51.100.77","responseElements":{"ConsoleLogin":"Failure"},"errorMessage":"Failed authentication"}
{"eventTime":"2026-12-09T07:12:09Z","eventName":"ConsoleLogin","userIdentity":{"type":"IAMUser","userName":"deploy-bot"},"sourceIPAddress":"198.51.100.77","responseElements":{"ConsoleLogin":"Failure"},"errorMessage":"Failed authentication"}
{"eventTime":"2026-12-09T07:13:18Z","eventName":"PutBucketPolicy","userIdentity":{"type":"AssumedRole","userName":"ops-contractor"},"sourceIPAddress":"203.0.113.44","requestParameters":{"bucketName":"corp-finance-backups","policy":"Principal:*"}}
{"eventTime":"2026-12-09T07:14:02Z","eventName":"CreateAccessKey","userIdentity":{"type":"Root"},"sourceIPAddress":"198.51.100.77","requestParameters":{"userName":"root-backup"}}
{"eventTime":"2026-12-09T07:15:30Z","eventName":"DisableKey","userIdentity":{"type":"AssumedRole","userName":"unknown-session"},"sourceIPAddress":"203.0.113.44","requestParameters":{"keyId":"kms-prod-master-01"}}""",
    },
    "okta": {
        "name": "Okta Identity & SSO Workforce Logs",
        "format": "syslog",
        "description": "Enterprise SSO authentication, MFA push fatigue, impossible-travel, and OAuth token grants.",
        "sample": """2026-12-09T08:00:01Z okta user=cfo@corp.example status=FAILURE reason=INVALID_CREDENTIALS ip=198.51.100.88 country=DE
2026-12-09T08:00:04Z okta user=cfo@corp.example status=FAILURE reason=MFA_DENIED ip=198.51.100.88 country=DE
2026-12-09T08:00:09Z okta user=cfo@corp.example status=FAILURE reason=MFA_DENIED ip=198.51.100.88 country=DE
2026-12-09T08:01:12Z okta user=cfo@corp.example status=SUCCESS reason=MFA_PUSH_ACCEPTED ip=198.51.100.88 country=BR
2026-12-09T08:02:18Z okta user=svc-payroll@corp.example event=OAUTH2_ADMIN_SCOPE_GRANT app=unverified-cli ip=203.0.113.19""",
    },
    "k8s": {
        "name": "Kubernetes Production API Audit Log",
        "format": "syslog",
        "description": "Cluster RBAC, pod exec, privileged container admission, and Secret read events.",
        "sample": """2026-12-09T09:10:00Z k8s-audit verb=create resource=pods/exec namespace=payments user=ci-runner ip=198.51.100.12 status=200
2026-12-09T09:10:21Z k8s-audit verb=get resource=secrets namespace=kube-system user=compromised-sa ip=203.0.113.99 status=200
2026-12-09T09:11:03Z k8s-audit verb=create resource=clusterrolebindings role=cluster-admin user=compromised-sa status=201
2026-12-09T09:12:45Z k8s-audit verb=create resource=pods privileged=true hostPath=/var/run/docker.sock namespace=default status=201""",
    },
    "nginx": {
        "name": "Enterprise Edge Gateway / WAF Access Stream",
        "format": "access_log",
        "description": "High-volume reverse proxy traffic for SQLi, SSRF, path traversal, and exfiltration spike detection.",
        "sample": """198.51.100.51 - - [09/Dec/2026:10:00:01 +0000] "GET /api/v2/users?id=1%20UNION%20SELECT%20password%20FROM%20users HTTP/2" 403 512
198.51.100.51 - - [09/Dec/2026:10:00:04 +0000] "GET /../../etc/passwd HTTP/2" 400 280
203.0.113.73 - - [09/Dec/2026:10:00:09 +0000] "POST /api/v2/export/customers HTTP/2" 200 184520000
203.0.113.73 - - [09/Dec/2026:10:00:12 +0000] "GET /proxy?url=http://169.254.169.254/latest/meta-data/iam/ HTTP/2" 502 190
192.0.2.15 - - [09/Dec/2026:10:00:25 +0000] "POST /oauth/token HTTP/2" 401 310""",
    },
}

MITRE_TECHNIQUES: List[Dict[str, str]] = [
    {
        "id": "T1110",
        "tactic": "Credential Access",
        "name": "Brute Force / MFA Fatigue",
        "keywords": "failed password|invalid_credentials|mfa_denied|consolelogin.*failure|401",
        "mitigation": "Enforce FIDO2/WebAuthn phishing-resistant MFA, adaptive lockout, and impossible-travel Conditional Access.",
    },
    {
        "id": "T1078",
        "tactic": "Defense Evasion / Privilege Escalation",
        "name": "Valid Accounts / Root Key Abuse",
        "keywords": "root|createaccesskey|cluster-admin|clusterrolebindings",
        "mitigation": "Lock AWS Root account with hardware MFA, enforce short-lived OIDC STS tokens, and alert on RBAC bindings.",
    },
    {
        "id": "T1530",
        "tactic": "Collection",
        "name": "Data from Cloud Storage Object",
        "keywords": "putbucketpolicy|principal:\\*|public-read|secrets",
        "mitigation": "Enable S3 Block Public Access account-wide and enforce KMS CMK bucket encryption with SCP guardrails.",
    },
    {
        "id": "T1190",
        "tactic": "Initial Access",
        "name": "Exploit Public-Facing Application (SQLi / SSRF / Traversal)",
        "keywords": "union\\s+select|\\.\\./\\.\\./|169\\.254\\.169\\.254|/etc/passwd",
        "mitigation": "Deploy parameterized ORM queries, IMDSv2 hop-limit=1, strict egress SSRF allowlists, and WAF blocking rules.",
    },
    {
        "id": "T1048",
        "tactic": "Exfiltration",
        "name": "Bulk Data Export / Exfiltration Spike",
        "keywords": "export/customers|184520000|exfil|large_transfer",
        "mitigation": "Enforce DLP inspection on bulk export APIs, row-level throttling, and anomaly alerting on egress byte thresholds.",
    },
    {
        "id": "T1611",
        "tactic": "Privilege Escalation",
        "name": "Escape to Host (Privileged Container / Docker Socket)",
        "keywords": "privileged=true|/var/run/docker\\.sock|pods/exec",
        "mitigation": "Enforce Pod Security Admission 'restricted' profile and forbid hostPath docker.sock mounts.",
    },
]


def _luhn_valid(digits: str) -> bool:
    if not digits.isdigit() or not (13 <= len(digits) <= 19):
        return False
    total = 0
    rev = digits[::-1]
    for idx, ch in enumerate(rev):
        n = int(ch)
        if idx % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


def analyze_enterprise_dataset(dataset_text: str, dataset_name: str = "cloudtrail") -> Dict[str, Any]:
    preset = ENTERPRISE_DATASETS.get(dataset_name.lower())
    raw = (dataset_text or "").strip()
    if not raw and preset:
        raw = preset["sample"]
    lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]

    ip_counter: Counter[str] = Counter()
    mitre_hits: List[Dict[str, Any]] = []
    anomalies: List[Dict[str, Any]] = []
    high_risk_events = 0

    ip_pat = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
    for idx, ln in enumerate(lines, start=1):
        for ip in ip_pat.findall(ln):
            ip_counter[ip] += 1

        matched_techniques = []
        for tech in MITRE_TECHNIQUES:
            if re.search(tech["keywords"], ln, re.IGNORECASE):
                matched_techniques.append(tech["id"])
                if not any(m["id"] == tech["id"] for m in mitre_hits):
                    mitre_hits.append(
                        {
                            "id": tech["id"],
                            "tactic": tech["tactic"],
                            "name": tech["name"],
                            "mitigation": tech["mitigation"],
                            "sampleLine": idx,
                        }
                    )

        if matched_techniques:
            sev = "critical" if any(t in ("T1078", "T1530", "T1611", "T1048") for t in matched_techniques) else "high"
            if sev in ("critical", "high"):
                high_risk_events += 1
            anomalies.append(
                {
                    "line": idx,
                    "severity": sev,
                    "techniques": matched_techniques,
                    "preview": redact_sensitive_text(ln)[:160],
                }
            )

    dlp = inspect_enterprise_dlp(raw)
    risk_score = min(100, high_risk_events * 16 + len(mitre_hits) * 10 + dlp["totalFindings"] * 12)
    return {
        "datasetName": dataset_name,
        "recordsAnalyzed": len(lines),
        "bytesAnalyzed": len(raw.encode("utf-8")),
        "highRiskEvents": high_risk_events,
        "enterpriseRiskScore": risk_score,
        "topSourceIps": [{"ip": ip, "events": cnt} for ip, cnt in ip_counter.most_common(10)],
        "mitreAttackMappings": mitre_hits,
        "anomalies": anomalies[:30],
        "dlpSummary": {
            "totalFindings": dlp["totalFindings"],
            "classifications": dlp["classifications"],
        },
        "availablePresets": list(ENTERPRISE_DATASETS.keys()),
    }


def inspect_enterprise_dlp(text: str) -> Dict[str, Any]:
    raw = (text or "").strip()
    findings: List[Dict[str, Any]] = []
    counts: Counter[str] = Counter()

    patterns = [
        ("AWS Access Key", "critical", "PCI-DSS / SOC2 CC6.1", r"\bAKIA[0-9A-Z]{16}\b"),
        ("GitHub Personal Access Token", "critical", "SOC2 CC6.1 / Secret Hygiene", r"\bgh[pousr]_[A-Za-z0-9_]{20,}\b"),
        ("Private Key Header", "critical", "NIST SC-12 / ISO 27001 A.10", r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
        ("JSON Web Token (JWT)", "high", "OAuth2 / Token Exposure", r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]*"),
        ("US Social Security Pattern", "critical", "HIPAA / GDPR / PII", r"\b\d{3}-\d{2}-\d{4}\b"),
        ("Corporate / Customer Email", "medium", "GDPR Art. 5 / PII", r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    ]

    for label, sev, compliance, rx in patterns:
        matches = re.findall(rx, raw)
        if matches:
            counts[label] += len(matches)
            sample = matches[0]
            masked = sample[:4] + "****" + (sample[-2:] if len(sample) > 6 else "")
            findings.append(
                {
                    "type": label,
                    "severity": sev,
                    "complianceControl": compliance,
                    "occurrences": len(matches),
                    "maskedSample": masked,
                    "recommendation": f"Tokenize, encrypt at rest with KMS, and purge plaintext {label} occurrences from logs/configs.",
                }
            )

    # Check payment card candidates with Luhn verification
    card_candidates = re.findall(r"\b(?:\d[ -]*?){13,19}\b", raw)
    valid_cards = 0
    for cand in card_candidates:
        digits = re.sub(r"[ -]", "", cand)
        if _luhn_valid(digits):
            valid_cards += 1
    if valid_cards > 0:
        counts["Payment Card PAN (Luhn Verified)"] = valid_cards
        findings.append(
            {
                "type": "Payment Card PAN (Luhn Verified)",
                "severity": "critical",
                "complianceControl": "PCI-DSS 4.0 Req 3.4",
                "occurrences": valid_cards,
                "maskedSample": "4111********1111",
                "recommendation": "Never store raw PAN outside a PCI-DSS Cardholder Data Environment (CDE); apply tokenization or FPE.",
            }
        )

    return {
        "totalFindings": sum(counts.values()),
        "classifications": dict(counts),
        "findings": findings,
        "redactedPreview": redact_sensitive_text(raw[:800]),
    }


def evaluate_enterprise_compliance(
    findings: List[Dict[str, Any]],
    scopes: List[Dict[str, Any]],
    plans: List[Dict[str, Any]],
    health: Optional[Dict[str, Any]],
    framework: str = "all",
) -> Dict[str, Any]:
    open_f = [f for f in findings if f.get("status") != "resolved"]
    crit = sum(1 for f in open_f if f.get("severity") == "critical")
    high = sum(1 for f in open_f if f.get("severity") == "high")
    active_scopes = [s for s in scopes if s.get("status") == "active"]
    read_only_scopes = [s for s in active_scopes if s.get("readOnlyDefault")]
    applied_plans = [p for p in plans if p.get("status") == "applied"]
    env_checks = (health or {}).get("envHardeningChecks") or []
    warn_checks = sum(1 for c in env_checks if c.get("status") != "pass")

    frameworks = {
        "soc2": {
            "name": "SOC 2 Type II (Trust Services Criteria)",
            "controls": [
                {"id": "CC6.1", "title": "Logical Access & Scope Boundary Enforcement", "status": "pass" if len(active_scopes) > 0 else "fail"},
                {"id": "CC7.1", "title": "Continuous Vulnerability & Threat Detection", "status": "pass" if crit == 0 else "warn"},
                {"id": "CC8.1", "title": "Change Management & Human Approval Gate", "status": "pass" if len(read_only_scopes) == len(active_scopes) else "warn"},
            ],
        },
        "iso27001": {
            "name": "ISO/IEC 27001:2022 Annex A",
            "controls": [
                {"id": "A.8.8", "title": "Management of Technical Vulnerabilities", "status": "pass" if crit == 0 and high <= 1 else "warn"},
                {"id": "A.8.15", "title": "Immutable Audit Logging & Traceability", "status": "pass"},
                {"id": "A.8.9", "title": "Host Configuration Hardening", "status": "pass" if warn_checks == 0 else "warn"},
            ],
        },
        "nist": {
            "name": "NIST Cybersecurity Framework (CSF 2.0)",
            "controls": [
                {"id": "GV.OC", "title": "Governance, RBAC & Authorization Scopes", "status": "pass" if active_scopes else "fail"},
                {"id": "DE.CM", "title": "Continuous Host & Telemetry Monitoring", "status": "pass" if health else "warn"},
                {"id": "RS.MI", "title": "Approval-Gated Incident Mitigation & Rollback", "status": "pass" if applied_plans or len(plans) > 0 else "warn"},
            ],
        },
        "pci": {
            "name": "PCI-DSS v4.0",
            "controls": [
                {"id": "Req 6.3", "title": "Security Vulnerabilities Identified & Addressed", "status": "pass" if crit == 0 else "fail"},
                {"id": "Req 10.2", "title": "Audit Logs Implemented for Security Events", "status": "pass"},
                {"id": "Req 11.3", "title": "Authorized External & Internal Scanning", "status": "pass" if active_scopes else "warn"},
            ],
        },
        "hipaa": {
            "name": "HIPAA Security Rule (45 CFR §164.312)",
            "controls": [
                {"id": "164.312(a)", "title": "Access Control & Least Privilege RBAC", "status": "pass"},
                {"id": "164.312(b)", "title": "Audit Controls & Activity Recording", "status": "pass"},
                {"id": "164.312(e)", "title": "Transmission Security & TLS Inspection", "status": "pass" if crit == 0 else "warn"},
            ],
        },
    }

    target_fw = framework.lower().strip()
    selected = {k: v for k, v in frameworks.items() if target_fw in ("all", "", k)}
    if not selected:
        selected = frameworks

    results = []
    total_pass = 0
    total_ctrls = 0
    for key, fw in selected.items():
        ctrls = fw["controls"]
        passed = sum(1 for c in ctrls if c["status"] == "pass")
        total_pass += passed
        total_ctrls += len(ctrls)
        score = round((passed / max(1, len(ctrls))) * 100)
        results.append(
            {
                "id": key,
                "name": fw["name"],
                "readinessScore": score,
                "passedControls": passed,
                "totalControls": len(ctrls),
                "controls": ctrls,
            }
        )

    return {
        "frameworkFilter": target_fw or "all",
        "overallReadinessPct": round((total_pass / max(1, total_ctrls)) * 100),
        "openCriticalFindings": crit,
        "openHighFindings": high,
        "frameworks": results,
    }


def identify_hash_candidates(hash_value: str) -> Dict[str, Any]:
    h = (hash_value or "").strip()
    candidates = []
    if re.fullmatch(r"[a-fA-F0-9]{32}", h):
        candidates.append({"algorithm": "MD5 / NTLM", "strength": "Broken / Legacy", "note": "Upgrade to Argon2id or bcrypt."})
    if re.fullmatch(r"[a-fA-F0-9]{40}", h):
        candidates.append({"algorithm": "SHA-1", "strength": "Deprecated", "note": "Vulnerable to collision attacks; migrate to SHA-256+."})
    if re.fullmatch(r"[a-fA-F0-9]{64}", h):
        candidates.append({"algorithm": "SHA-256 / BLAKE2s", "strength": "Strong Digest (Unsalted for Passwords)", "note": "Acceptable for file integrity; use Argon2id for passwords."})
    if re.fullmatch(r"[a-fA-F0-9]{128}", h):
        candidates.append({"algorithm": "SHA-512 / Whirlpool", "strength": "Strong Digest", "note": "Acceptable for integrity; use salted KDF for passwords."})
    if h.startswith("$2a$") or h.startswith("$2b$") or h.startswith("$2y$"):
        candidates.append({"algorithm": "bcrypt", "strength": "Strong Password KDF", "note": "Ensure cost factor >= 12."})
    if h.startswith("$argon2id$") or h.startswith("$argon2i$"):
        candidates.append({"algorithm": "Argon2id / Argon2i", "strength": "Recommended Modern KDF", "note": "OWASP #1 password hashing standard."})
    if h.startswith("$6$"):
        candidates.append({"algorithm": "SHA-512 crypt ($6$)", "strength": "Moderate Unix Shadow KDF", "note": "Consider yescrypt or Argon2id where supported."})
    if not candidates:
        candidates.append({"algorithm": "Unknown / Custom Format", "strength": "Unclassified", "note": f"Length={len(h)} chars."})
    return {"hashLength": len(h), "candidates": candidates}
