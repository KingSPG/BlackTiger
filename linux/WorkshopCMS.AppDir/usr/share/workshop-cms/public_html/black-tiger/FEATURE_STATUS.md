# BLACK TIGER — Feature Status Matrix

Status Legend: **Completed** | **Tested** | **In Development** | **Pending** | **Blocked** | **Not Verified**

| Feature Area | Capability | Status | Notes |
| :--- | :--- | :--- | :--- |
| **Core Platform** | Unified Dual-Mode Shell (`Security Mode` ⇄ `Hacking Mode`) | Completed & Tested | Preserves terminal tabs, AI chat context, and active jobs across mode transitions. |
| **Core Platform** | Python 3.11 Core & SQLite Persistent Store (`backend/db.py`) | Completed & Tested | Stores devices, assets, scopes, findings, remediation plans, jobs, audit logs, plugins, and reports. |
| **Core Platform** | RBAC Operator Roles & Session Auth (`backend/api.py`) | Completed & Tested | Bearer sessions with `admin`, `analyst`, `researcher`, and `auditor` enforcement. |
| **AI Engine** | Server-Side Gemini Integration (`@google/genai` + Python Core) | Completed | Uses `gemini-4-hydrogen` / `gemini-3.1-flash-lite` dispatching into Python registered tools. |
| **BTCL** | BLACK TIGER Command Language Parser (`backend/btcl.py`) | Completed & Tested | Parses structured `bt ...` commands, validates flags/scopes, and routes natural language to AI. |
| **BTCL** | Multi-Tab Interactive Terminal | Completed | Tab management, autocomplete (`Tab`), command history (`↑`/`↓`), and log export. |
| **Security Mode** | Security Overview Dashboard & Telemetry Charts | Completed | KPI sparklines, Security Activity line chart, Severity donut, Recent Activity, Priority Findings. |
| **Security Mode** | AI System Health (`backend/tools.py`) | Completed & Tested | Read-only Linux/Python host diagnostics, memory/disk/network inspection, and AI explanation. |
| **Security Mode** | Approval-Gated Remediation & Rollback (`backend/tools.py`) | Completed & Tested | Generates backup/rollback plans in `pending_approval`; blocks unapproved execution; supports rollback. |
| **Hacking Mode** | Hacking Workstation Dashboard & SOC Map | Completed | Hero workstation, integrated BTCL Terminal, AI Hacking Assistant, SOC vector map, Risk gauge. |
| **Authorization** | Scope Validation & SSRF Policy Engine (`backend/policy.py`) | Completed & Tested | Blocks out-of-scope targets, missing scope IDs, private/loopback/metadata IPs. |
| **Research Labs** | Static Binary Inspector & Isolated Sandbox Lab | Completed & Tested | Real SHA-256, MD5, Shannon entropy, magic-byte inspection, plus curated isolated lab simulations. |
| **Research Labs** | API Contract & Cryptographic Policy Auditors | Completed & Tested | Analyzes OpenAPI JSON contracts and cryptographic primitive policies. |
| **Reporting** | HTML / Markdown / JSON Security Reports & Audit Trail | Completed & Tested | Compiles live findings, evidence, and remediation status with one-click download. |
| **Desktop / Mobile** | Native Tauri Desktop Shell & Android/iOS Companion Apps | Pending | Architecture ready via REST API contracts; native packaging planned for Phase 8. |
| **Network Active** | Deep Packet Capture & Wireless RF Hardware Adapters | Pending | Requires privileged local native OS drivers outside browser-hosted container sandbox. |
