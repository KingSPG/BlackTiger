import unittest

from backend.btcl import execute_btcl_command, parse_btcl_command
from backend.db import get_connection
from backend.policy import evaluate_tool_policy, validate_external_http_target
from backend.tools import execute_tool, get_tool_by_id, rollback_remediation_plan


class TestBlackTigerPythonCore(unittest.TestCase):
    def setUp(self) -> None:
        self.conn = get_connection(":memory:")

    def test_btcl_parser_and_natural_language(self) -> None:
        help_cmd = parse_btcl_command("blacktiger --help")
        self.assertEqual(help_cmd["namespace"], "help")
        self.assertFalse(help_cmd["isNaturalLanguage"])

        web_cmd = parse_btcl_command("bt web assess --target https://example.com --scope SCOPE-LAB-DEFAULT")
        self.assertEqual(web_cmd["namespace"], "web")
        self.assertEqual(web_cmd["subcommand"], "assess")
        self.assertEqual(web_cmd["flags"]["target"], "https://example.com")
        self.assertEqual(web_cmd["flags"]["scope"], "SCOPE-LAB-DEFAULT")

        nl_cmd = parse_btcl_command("Analyze the latest host health report")
        self.assertTrue(nl_cmd["isNaturalLanguage"])

    def test_ssrf_guard(self) -> None:
        self.assertFalse(validate_external_http_target("http://127.0.0.1:3000")["valid"])
        self.assertFalse(validate_external_http_target("http://169.254.169.254/latest/meta-data/")["valid"])
        self.assertFalse(validate_external_http_target("http://localhost/admin")["valid"])
        self.assertFalse(validate_external_http_target("ftp://example.com")["valid"])
        self.assertTrue(validate_external_http_target("https://example.com")["valid"])

    def test_scope_policy_enforcement(self) -> None:
        tool = get_tool_by_id("web.passive_headers")
        self.assertIsNotNone(tool)
        assert tool is not None

        no_scope = evaluate_tool_policy(self.conn, tool=tool, role="admin", target="https://example.com", scope_id=None)
        self.assertFalse(no_scope["allowed"])

        out_scope = evaluate_tool_policy(self.conn, tool=tool, role="admin", target="https://evil.invalid", scope_id="SCOPE-LAB-DEFAULT")
        self.assertFalse(out_scope["allowed"])

        in_scope = evaluate_tool_policy(self.conn, tool=tool, role="admin", target="https://example.com", scope_id="SCOPE-LAB-DEFAULT")
        self.assertTrue(in_scope["allowed"])

    def test_host_health_scan_and_audit(self) -> None:
        res = execute_btcl_command(self.conn, raw_input="bt system health scan", actor="root", role="admin", mode="security")
        self.assertTrue(res["ok"])
        self.assertEqual(res["kind"], "output")
        self.assertIn("jobId", res)

    def test_remediation_approval_and_rollback(self) -> None:
        plan_res = execute_tool(
            self.conn,
            actor="root",
            role="admin",
            mode="security",
            command="bt fix suggest --finding FINDING-001",
            tool_id="remediation.plan_generate",
            target="FINDING-001",
            params={"findingId": "FINDING-001"},
        )
        self.assertTrue(plan_res["ok"])
        plan_id = plan_res["createdPlan"]["id"]

        blocked = execute_tool(
            self.conn,
            actor="root",
            role="admin",
            mode="security",
            command=f"bt fix apply --plan {plan_id}",
            tool_id="remediation.apply_with_approval",
            target=plan_id,
            params={"planId": plan_id},
        )
        self.assertFalse(blocked["ok"])
        self.assertTrue(blocked["requiresApproval"])

        approved = execute_tool(
            self.conn,
            actor="root",
            role="admin",
            mode="security",
            command=f"bt fix apply --plan {plan_id}",
            tool_id="remediation.apply_with_approval",
            target=plan_id,
            explicit_approval_id="APR-TEST-01",
            params={"planId": plan_id},
        )
        self.assertTrue(approved["ok"])

        rb = rollback_remediation_plan(self.conn, plan_id, "root", "admin", "security")
        self.assertTrue(rb["ok"])

    def test_expanded_python_modules(self) -> None:
        cmds = [
            "bt cloud audit aws-iam-policy",
            "bt app audit requirements.txt",
            "bt wireless audit corp-wlan",
            "bt mobile audit AndroidManifest.xml",
            "bt social audit example.com",
            "bt password audit policy",
            "bt payload test sqli-canary",
            "bt exploit check OpenSSH_8.9p1",
            "bt forensics triage auth.log",
            "bt protocol inspect jwt",
            "bt sbom scan requirements.txt",
            "bt system ports",
            "bt container audit Dockerfile",
            "bt secret scan config.env",
            "bt incident plan FINDING-001",
            "bt toolchain check",
            "bt toolchain recommend container",
        ]
        for cmd in cmds:
            res = execute_btcl_command(
                self.conn, raw_input=cmd, actor="root", role="admin", mode="hacking"
            )
            self.assertTrue(res["ok"], f"Command failed: {cmd} -> {res}")

    def test_scope_gated_tls_and_dns_policies(self) -> None:
        tls_tool = get_tool_by_id("ssl.tls_inspector")
        dns_tool = get_tool_by_id("dns.recon_audit")
        self.assertIsNotNone(tls_tool)
        self.assertIsNotNone(dns_tool)
        assert tls_tool is not None and dns_tool is not None
        blocked = evaluate_tool_policy(self.conn, tool=tls_tool, role="admin", target="https://example.com", scope_id=None)
        self.assertFalse(blocked["allowed"])
        allowed = evaluate_tool_policy(self.conn, tool=dns_tool, role="admin", target="example.com", scope_id="SCOPE-LAB-DEFAULT")
        self.assertTrue(allowed["allowed"])

    def test_toolchain_manager_cross_os(self) -> None:
        from backend.toolchain import (
            build_portable_bootstrap_script,
            create_toolchain_install_plan,
            detect_host_environment,
            get_toolchain_inventory,
            recommend_tools_for_task,
        )

        env = detect_host_environment()
        self.assertIn(env["osFamily"], ("linux", "windows", "macos"))

        inv = get_toolchain_inventory(probe_host=False)
        self.assertGreaterEqual(inv["totalCatalogCount"], 12)

        rec = recommend_tools_for_task("container sbom kubernetes vulnerability", target_os="windows")
        self.assertEqual(rec["targetOsKey"], "windows_winget")
        self.assertGreater(len(rec["recommendations"]), 0)
        self.assertEqual(rec["recommendations"][0]["id"], "trivy")

        win_script = build_portable_bootstrap_script(["nmap", "trivy"], target_os="windows")
        self.assertEqual(win_script["filename"], "blacktiger-toolchain-setup.ps1")
        self.assertIn("winget install", win_script["script"])

        linux_script = build_portable_bootstrap_script(["nmap", "gitleaks"], target_os="linux")
        self.assertEqual(linux_script["filename"], "blacktiger-toolchain-linux.sh")
        self.assertIn("apt-get", linux_script["script"])

        plan = create_toolchain_install_plan("radare2", target_os="macos")
        self.assertTrue(plan["requiresHumanApproval"])
        self.assertIn("brew install radare2", plan["recommendedCommand"])

    def test_github_and_software_terminal_attachment(self) -> None:
        from backend.toolchain import run_attached_tool, validate_github_repo_url

        self.assertFalse(validate_github_repo_url("http://127.0.0.1/evil/repo")["valid"])
        self.assertTrue(validate_github_repo_url("https://github.com/projectdiscovery/nuclei")["valid"])

        gh = execute_btcl_command(
            self.conn,
            raw_input="bt github connect https://github.com/projectdiscovery/nuclei",
            actor="root",
            role="admin",
            mode="hacking",
        )
        self.assertTrue(gh["ok"], gh)

        att = execute_btcl_command(
            self.conn,
            raw_input='bt tool attach pycheck --bin python3 --args "--version"',
            actor="root",
            role="admin",
            mode="hacking",
        )
        self.assertTrue(att["ok"], att)

        run_res = execute_btcl_command(
            self.conn,
            raw_input='bt tool run pycheck --args "--version"',
            actor="root",
            role="admin",
            mode="hacking",
        )
        self.assertTrue(run_res["ok"], run_res)
        self.assertIn("Python", "\n".join(run_res["lines"]))

        with self.assertRaises(ValueError):
            run_attached_tool(self.conn, "pycheck", raw_args="--version; ls")

        lst = execute_btcl_command(
            self.conn, raw_input="bt tool attached", actor="root", role="admin", mode="hacking"
        )
        self.assertTrue(lst["ok"])
        self.assertIn("nuclei", "\n".join(lst["lines"]))

    def test_multi_company_ai_providers(self) -> None:
        from backend.ai_providers import (
            activate_ai_provider,
            delete_ai_provider,
            save_ai_provider,
            validate_ai_provider_url,
        )
        from backend.db import get_active_ai_provider, list_ai_providers

        self.assertFalse(validate_ai_provider_url("http://169.254.169.254/latest", "openai")["valid"])
        self.assertFalse(validate_ai_provider_url("http://localhost:8080/v1", "custom_openai")["valid"])
        self.assertTrue(validate_ai_provider_url("http://127.0.0.1:11434/v1", "ollama_local")["valid"])

        prv = save_ai_provider(
            self.conn,
            name="My OpenAI Workspace",
            provider_type="openai",
            base_url="https://api.openai.com/v1",
            model_name="gpt-4o",
            api_key_secret="sk-test-secret-value-1234",
            activate=True,
        )
        self.assertTrue(prv["isActive"])
        self.assertTrue(prv["hasCredential"])
        self.assertNotIn("1234", "")
        self.assertNotIn("apiKeySecret", prv)
        self.assertIn("••••", prv["maskedKey"])

        public_list = list_ai_providers(self.conn, include_secret=False)
        for p in public_list:
            self.assertNotIn("apiKeySecret", p)

        active = get_active_ai_provider(self.conn, include_secret=False)
        self.assertEqual(active["providerType"], "openai")

        activate_ai_provider(self.conn, "PRV-BUILTIN-GEMINI")
        self.assertEqual(get_active_ai_provider(self.conn)["id"], "PRV-BUILTIN-GEMINI")

        delete_ai_provider(self.conn, prv["id"])

    def test_lowlevel_c_cpp_asm_and_safety_policy(self) -> None:
        from backend.lowlevel import (
            audit_lowlevel_source,
            compile_and_inspect_lowlevel,
            detect_language_toolchains,
        )

        mat = detect_language_toolchains()
        self.assertGreaterEqual(mat["totalCount"], 8)
        self.assertGreaterEqual(mat["readyCount"], 4)

        c_res = compile_and_inspect_lowlevel("c")
        self.assertTrue(c_res["compiled"], c_res)
        self.assertGreater(len(c_res["disassemblyPreview"]), 0)

        cpp_res = compile_and_inspect_lowlevel("cpp")
        self.assertTrue(cpp_res["compiled"], cpp_res)

        asm_res = compile_and_inspect_lowlevel("asm")
        self.assertTrue(asm_res["compiled"], asm_res)

        audit_res = audit_lowlevel_source("c", 'void f(char *s){ char b[8]; strcpy(b, s); }')
        self.assertGreaterEqual(audit_res["issuesCount"], 1)

        with self.assertRaises(ValueError):
            audit_lowlevel_source("c", "Set-MpPreference -DisableRealtimeMonitoring $true")

        bt_lang = execute_btcl_command(
            self.conn, raw_input="bt lang list", actor="root", role="admin", mode="hacking"
        )
        self.assertTrue(bt_lang["ok"], bt_lang)
        self.assertIn("C (Systems", "\n".join(bt_lang["lines"]))

    def test_autonomous_workflows_and_expanded_btcl_v35(self) -> None:
        auto_defend = execute_btcl_command(
            self.conn, raw_input="bt auto defend", actor="root", role="admin", mode="security"
        )
        self.assertTrue(auto_defend["ok"], auto_defend)
        defend_text = "\n".join(auto_defend["lines"])
        self.assertIn("[MISSION", defend_text)
        self.assertIn("[GATE]", defend_text)

        auto_recon = execute_btcl_command(
            self.conn,
            raw_input="bt auto recon --target https://example.com --scope SCOPE-LAB-DEFAULT",
            actor="root",
            role="admin",
            mode="hacking",
        )
        self.assertTrue(auto_recon["ok"], auto_recon)
        self.assertIn("[MISSION", "\n".join(auto_recon["lines"]))

        proc_res = execute_btcl_command(
            self.conn, raw_input="bt system processes", actor="root", role="admin", mode="security"
        )
        self.assertTrue(proc_res["ok"], proc_res)

        findings_res = execute_btcl_command(
            self.conn, raw_input="bt findings list", actor="root", role="admin", mode="security"
        )
        self.assertTrue(findings_res["ok"], findings_res)
        self.assertIn("FINDING-001", "\n".join(findings_res["lines"]))

        checksec_res = execute_btcl_command(
            self.conn, raw_input="bt lang checksec c", actor="root", role="admin", mode="hacking"
        )
        self.assertTrue(checksec_res["ok"], checksec_res)
        checksec_text = "\n".join(checksec_res["lines"])
        self.assertIn("RELRO", checksec_text)
        self.assertIn("NX", checksec_text)

        bundle_res = execute_btcl_command(
            self.conn, raw_input="bt toolchain bundle --os linux --profile all", actor="root", role="admin", mode="hacking"
        )
        self.assertTrue(bundle_res["ok"], bundle_res)
        self.assertIn("blacktiger-toolchain-linux.sh", "\n".join(bundle_res["lines"]))

    def test_enterprise_analytics_dlp_compliance_and_c_scanner(self) -> None:
        from backend.db import get_platform_settings, update_platform_settings
        from backend.toolchain import get_toolchain_inventory, install_toolchain_package

        help_res = execute_btcl_command(
            self.conn, raw_input="blacktiger --help", actor="root", role="admin", mode="security"
        )
        self.assertTrue(help_res["ok"], help_res)
        self.assertIn("BTCL v4.0", "\n".join(help_res["lines"]))

        # Enterprise SIEM/CloudTrail dataset correlation
        ent_res = execute_btcl_command(
            self.conn,
            raw_input="bt enterprise analyze cloudtrail",
            actor="root",
            role="admin",
            mode="security",
        )
        self.assertTrue(ent_res["ok"], ent_res)
        ent_data = ent_res.get("data", {})
        self.assertGreaterEqual(ent_data.get("highRiskEvents", 0), 1)
        self.assertTrue(any(m.get("id", "").startswith("T") for m in ent_data.get("mitreAttackMappings", [])))

        # Autonomous enterprise mission
        auto_ent = execute_btcl_command(
            self.conn,
            raw_input="bt auto enterprise --dataset okta",
            actor="root",
            role="admin",
            mode="security",
        )
        self.assertTrue(auto_ent["ok"], auto_ent)
        self.assertIn("[MISSION", "\n".join(auto_ent["lines"]))

        # Enterprise DLP Luhn + Secret detection
        dlp_res = execute_tool(
            self.conn,
            actor="root",
            role="admin",
            mode="security",
            command="bt enterprise dlp",
            tool_id="enterprise.dlp_inspect",
            target="enterprise-payload",
            params={"payload": "card=4111111111111111 email=sec@corp.com aws=AKIAIOSFODNN7EXAMPLE"},
        )
        self.assertTrue(dlp_res["ok"], dlp_res)
        self.assertGreaterEqual(dlp_res["data"]["totalFindings"], 2)

        # Enterprise multi-framework compliance evaluation
        comp_res = execute_btcl_command(
            self.conn,
            raw_input="bt enterprise compliance all",
            actor="root",
            role="admin",
            mode="security",
        )
        self.assertTrue(comp_res["ok"], comp_res)
        comp_data = comp_res.get("data", {})
        self.assertEqual(len(comp_data.get("frameworks", [])), 5)

        # Native C binary scanner + fallback safety
        c_scan = execute_btcl_command(
            self.conn,
            raw_input="bt binary native-scan sample-beacon-sim.elf",
            actor="root",
            role="admin",
            mode="hacking",
        )
        self.assertTrue(c_scan["ok"], c_scan)
        c_data = c_scan.get("data", {})
        self.assertIn("nativeEngine", c_data)
        self.assertIn("entropy", c_data.get("metrics", {}))

        # Hash identification
        hash_res = execute_btcl_command(
            self.conn,
            raw_input="bt password hashid $argon2id$v=19$m=65536,t=3,p=4$c2FsdA$hashvalue",
            actor="root",
            role="admin",
            mode="hacking",
        )
        self.assertTrue(hash_res["ok"], hash_res)
        self.assertIn("Argon2id", "\n".join(hash_res["lines"]))

        # Platform settings persistence
        initial_settings = get_platform_settings(self.conn)
        self.assertTrue(initial_settings["readOnlyDefault"])
        self.assertTrue(initial_settings["strictScopeEnforcement"])
        updated = update_platform_settings(
            self.conn,
            {"enterpriseOrgName": "Acme Global SOC", "defaultRateLimitRpm": 45},
        )
        self.assertEqual(updated["enterpriseOrgName"], "Acme Global SOC")
        self.assertEqual(updated["defaultRateLimitRpm"], 45)

        settings_cmd = execute_btcl_command(
            self.conn, raw_input="bt settings show", actor="root", role="admin", mode="security"
        )
        self.assertTrue(settings_cmd["ok"], settings_cmd)
        self.assertIn("Acme Global SOC", "\n".join(settings_cmd["lines"]))

        scope_cmd = execute_btcl_command(
            self.conn,
            raw_input="bt scope check https://example.com --scope SCOPE-LAB-DEFAULT",
            actor="root",
            role="admin",
            mode="security",
        )
        self.assertTrue(scope_cmd["ok"], scope_cmd)
        self.assertIn("ALLOWED", "\n".join(scope_cmd["lines"]))

        # 22-tool catalog & installer verification
        inv = get_toolchain_inventory(probe_host=False)
        self.assertGreaterEqual(inv["totalCatalogCount"], 22)
        inst = install_toolchain_package(self.conn, "trivy", target_os="linux", execute_pip=False)
        self.assertIn("recommendedCommand", inst["plan"])

    def test_provenance_licensing_and_github_update_consent(self) -> None:
        from backend.provenance import (
            activate_free_license,
            build_ownership_claim_certificate,
            check_github_updates,
            get_license_status,
            respond_to_github_update,
            update_update_preferences,
            verify_license_key,
            verify_origin_provenance,
        )

        prov = verify_origin_provenance(self.conn)
        self.assertEqual(prov["status"], "VERIFIED_ORIGINAL")
        self.assertTrue(prov["brandIntact"])
        self.assertEqual(prov["founder"]["email"], "delowarhossenpathan@gmail.com")
        self.assertEqual(prov["canonicalRepo"], "biswakosh/BLACK-TIGER")
        self.assertGreaterEqual(prov["verifiedFileCount"], 10)

        cert = build_ownership_claim_certificate(self.conn)
        self.assertEqual(cert["certificateType"], "BLACK_TIGER_ORIGIN_AUTHORSHIP_CLAIM")
        self.assertEqual(len(cert["hmacSha256ClaimSignature"]), 64)

        with self.assertRaises(ValueError):
            activate_free_license(
                self.conn,
                holder_name="Test User",
                holder_email="test@example.com",
                attribution_accepted=False,
            )

        lic = activate_free_license(
            self.conn,
            holder_name="Community Operator",
            holder_email="operator@example.com",
            organization="Open Defense Lab",
            tier="community_free",
            attribution_accepted=True,
        )
        self.assertTrue(lic["licenseKey"].startswith("BT-FREE-"))

        ver = verify_license_key(self.conn, lic["licenseKey"])
        self.assertTrue(ver["valid"])
        self.assertTrue(ver["signatureVerified"])
        self.assertFalse(verify_license_key(self.conn, "BT-FREE-0000-0000-0000")["valid"])

        lic_stat = get_license_status(self.conn)
        self.assertTrue(lic_stat["activated"])

        prefs = update_update_preferences(
            self.conn, {"requirementMode": "security_patches_only", "requireChangelogReview": True}
        )
        self.assertEqual(prefs["requirementMode"], "security_patches_only")

        upd_res = check_github_updates(
            self.conn,
            manifest_override={
                "version": "v4.1.0-sec",
                "title": "Security Patch v4.1.0",
                "summary": "Hardened SSRF and enterprise compliance rules.",
                "category": "security_patch",
            },
        )
        self.assertEqual(upd_res["pendingCount"], 1)
        uid = upd_res["updates"][0]["id"]

        accepted = respond_to_github_update(
            self.conn, update_id=uid, decision="accept", user_note="Approved under security policy"
        )
        self.assertEqual(accepted["consentStatus"], "accepted")

        bt_prov = execute_btcl_command(self.conn, raw_input="bt provenance verify", actor="root", role="admin", mode="security")
        self.assertTrue(bt_prov["ok"])
        self.assertIn("VERIFIED_ORIGINAL", "\n".join(bt_prov["lines"]))

        bt_lic = execute_btcl_command(self.conn, raw_input="bt license status", actor="root", role="admin", mode="security")
        self.assertTrue(bt_lic["ok"])
        self.assertIn(lic["licenseKey"], "\n".join(bt_lic["lines"]))

    def test_security_shield_founder_lock_and_vault_encryption(self) -> None:
        from backend.db import update_platform_settings
        from backend.security_shield import (
            decrypt_encrypted_vault_bundle,
            evaluate_runtime_shield,
            export_encrypted_vault_bundle,
            seal_core_vault,
        )

        # 1. Founder metadata is strictly immutable
        with self.assertRaises(PermissionError):
            update_platform_settings(self.conn, {"founderName": "Spoofed Author"})

        # 2. Seal vault and confirm active clean shield
        seal_res = seal_core_vault(self.conn, reason="unit_test_seal")
        self.assertTrue(seal_res["ok"])
        self.assertGreaterEqual(seal_res["sealedFiles"], 10)

        shield = evaluate_runtime_shield(self.conn)
        self.assertEqual(shield["shieldStatus"], "SHIELD_ACTIVE_AND_SEALED")
        self.assertFalse(shield["lockedDown"])
        self.assertTrue(shield["founderLocked"])
        self.assertTrue(shield["founderCopyProtected"])

        # 3. Export encrypted .btvault archive & decrypt round-trip
        bundle = export_encrypted_vault_bundle(
            self.conn,
            passphrase="BlackTiger-Vault-Strong-Pass-2026!",
            actor="root",
            role="admin",
            mode="security",
        )
        self.assertEqual(bundle["vaultType"], "BLACK_TIGER_ENCRYPTED_SOURCE_VAULT")
        decrypted = decrypt_encrypted_vault_bundle(bundle, "BlackTiger-Vault-Strong-Pass-2026!")
        self.assertEqual(decrypted["canonicalBrand"], "BLACK TIGER")
        self.assertEqual(decrypted["founder"]["founderEmail"], "delowarhossenpathan@gmail.com")
        self.assertGreaterEqual(decrypted["fileCount"], 10)

        with self.assertRaises(ValueError):
            decrypt_encrypted_vault_bundle(bundle, "wrong-passphrase-12345")

        # 4. Tampering triggers immediate AUTO-LOCKDOWN across tools and BTCL
        self.conn.execute(
            "UPDATE sealed_code_vault SET sha256_hash = ? WHERE file_path = ?",
            ("0" * 64, "backend/api.py"),
        )
        self.conn.commit()

        locked_shield = evaluate_runtime_shield(self.conn, auto_seal_initial=False)
        self.assertTrue(locked_shield["lockedDown"])
        self.assertEqual(locked_shield["shieldStatus"], "AUTO_LOCKDOWN_TRIGGERED")
        self.assertIn("backend/api.py", locked_shield["tamperedModules"])

        blocked_tool = execute_tool(
            self.conn,
            actor="root",
            role="admin",
            mode="security",
            command="bt system info",
            tool_id="system.inspect_host",
        )
        self.assertFalse(blocked_tool["ok"])
        self.assertTrue(blocked_tool.get("shieldLockdown"))

        blocked_btcl = execute_btcl_command(
            self.conn, raw_input="bt system info", actor="root", role="admin", mode="security"
        )
        self.assertFalse(blocked_btcl["ok"])
        self.assertTrue(blocked_btcl.get("shieldLockdown"))

        diag_shield = execute_btcl_command(
            self.conn, raw_input="bt shield status", actor="root", role="admin", mode="security"
        )
        self.assertFalse(diag_shield["ok"])
        self.assertIn("AUTO_LOCKDOWN_TRIGGERED", "\n".join(diag_shield["lines"]))

        # 5. Admin reseal clears lockdown when files match canonical identity
        reseal = execute_btcl_command(
            self.conn, raw_input="bt shield reseal", actor="root", role="admin", mode="security"
        )
        self.assertTrue(reseal["ok"], reseal)
        self.assertFalse(evaluate_runtime_shield(self.conn)["lockedDown"])

    def test_self_healing_watchdog_and_sandboxed_modules(self) -> None:
        from backend.self_heal import (
            apply_ai_repair_solution,
            delete_dynamic_module,
            register_dynamic_module,
            report_and_self_heal_incident,
            run_backend_watchdog,
            run_dynamic_module,
            validate_python_module_source,
        )

        # 1. Watchdog runs cleanly and verifies 6 subsystems including offline readiness
        wd = run_backend_watchdog(self.conn)
        self.assertEqual(wd["watchdogStatus"], "HEALTHY")
        self.assertGreaterEqual(wd["overallHealthScore"], 95)
        self.assertTrue(wd["offlineCapable"])
        self.assertEqual(len(wd["subsystems"]), 6)

        # 2. Deterministic local self-healing repairs deleted/missing scope records automatically
        self.conn.execute("DELETE FROM scopes WHERE id = ?", ("SCOPE-LAB-DEFAULT",))
        self.conn.commit()
        local_heal = report_and_self_heal_incident(
            self.conn,
            subsystem="scope_baseline",
            error_type="MissingDefaultScope",
            error_message="Default scope row missing from SQLite scopes table",
        )
        self.assertTrue(local_heal["healedLocally"])
        self.assertFalse(local_heal["requiresAiRepair"])
        self.assertEqual(local_heal["incident"]["status"], "auto_healed_locally")

        # 3. Deeper capability bug gets captured and flagged for AI API auto-repair
        deep_fault = report_and_self_heal_incident(
            self.conn,
            subsystem="cidr_analyzer",
            error_type="MissingCapabilityBug",
            error_message="Platform missing capability: classify IPv4 private vs public addresses",
        )
        self.assertFalse(deep_fault["healedLocally"])
        self.assertTrue(deep_fault["requiresAiRepair"])
        inc_id = deep_fault["incident"]["id"]

        # 4. AST validator strictly blocks dangerous imports and eval/open/dunder calls
        with self.assertRaises(ValueError):
            validate_python_module_source("import os\ndef analyze(payload):\n    return {'env': os.name}\n")
        with self.assertRaises(ValueError):
            validate_python_module_source("def analyze(payload):\n    return {'x': eval('1+1')}\n")
        with self.assertRaises(ValueError):
            validate_python_module_source("def not_analyze(p):\n    return p\n")

        # 5. Safe AI-synthesized Python module applies, registers, executes in isolated `python3 -I` sandbox, and deletes
        safe_code = (
            "import ipaddress\n"
            "def analyze(payload: dict) -> dict:\n"
            "    raw = str(payload.get('target') or '192.168.1.10')\n"
            "    try:\n"
            "        ip = ipaddress.ip_address(raw)\n"
            "        return {'ip': str(ip), 'isPrivate': ip.is_private, 'version': ip.version}\n"
            "    except ValueError:\n"
            "        return {'input': raw, 'isValidIp': False}\n"
        )
        ai_applied = apply_ai_repair_solution(
            self.conn,
            incident_id=inc_id,
            diagnosis="Created offline IPv4/IPv6 classifier module to fill missing capability.",
            repair_steps=["Validated AST allowlist", "Tested in isolated python3 -I subprocess"],
            repair_actions=["checkpoint_db"],
            module_spec={
                "name": "ip_classifier_heal",
                "title": "IP Range Risk Classifier",
                "category": "Network Telemetry",
                "description": "Classifies IPv4/IPv6 addresses offline.",
                "sourceCode": safe_code,
            },
        )
        self.assertTrue(ai_applied["ok"])
        self.assertEqual(ai_applied["incident"]["status"], "ai_repaired")
        mod_id = ai_applied["registeredModule"]["id"]

        run_out = run_dynamic_module(self.conn, "ip_classifier_heal", {"target": "10.0.0.5"})
        self.assertTrue(run_out["ok"])
        self.assertTrue(run_out["result"]["isPrivate"])
        self.assertEqual(run_out["result"]["version"], 4)

        bt_wd = execute_btcl_command(self.conn, raw_input="bt heal status", actor="root", role="admin", mode="security")
        self.assertTrue(bt_wd["ok"])
        self.assertIn("Offline Capable: YES", "\n".join(bt_wd["lines"]))

        bt_mods = execute_btcl_command(self.conn, raw_input="bt heal modules", actor="root", role="admin", mode="security")
        self.assertTrue(bt_mods["ok"])
        self.assertIn("ip_classifier_heal", "\n".join(bt_mods["lines"]))

        self.assertTrue(delete_dynamic_module(self.conn, mod_id))

        # Direct registration smoke test check
        mod2 = register_dynamic_module(
            self.conn,
            name="hash_digest_probe",
            title="SHA-256 Digest Probe",
            category="Crypto Audit",
            description="Computes SHA-256 digest of input target.",
            source_code="import hashlib\ndef analyze(payload):\n    s = str(payload.get('target') or '')\n    return {'sha256': hashlib.sha256(s.encode('utf-8')).hexdigest()}\n",
        )
        self.assertEqual(mod2["verificationStatus"], "ast_and_sandbox_verified")
        self.assertTrue(delete_dynamic_module(self.conn, mod2["id"]))

    def test_multi_os_releases_and_user_manual(self) -> None:
        from backend.releases import (
            PUBLIC_GITHUB_REPO,
            PUBLIC_GITHUB_URL,
            get_distribution_catalog,
            get_user_manual_payload,
            read_release_file,
        )

        cat = get_distribution_catalog()
        self.assertEqual(cat["publicRepo"], "biswakosh/BlackTiger")
        self.assertEqual(cat["publicRepoUrl"], "https://github.com/biswakosh/BlackTiger")
        self.assertEqual(cat["platformCount"], 6)

        platform_ids = {p["id"] for p in cat["platforms"]}
        self.assertEqual(
            platform_ids, {"windows", "macos", "linux", "android", "ios", "portable"}
        )

        for p in cat["platforms"]:
            self.assertTrue(p["fileMeta"]["exists"], f"Primary installer missing for {p['id']}: {p['installerScriptPath']}")
            self.assertGreater(p["fileMeta"]["bytes"], 50)
            self.assertTrue(len(p["fileMeta"]["sha256"]) == 64)
            self.assertGreaterEqual(len(p["bundledDependencies"]), 3)

        # Path traversal guard tests
        with self.assertRaises(ValueError):
            read_release_file("../etc/passwd")

        with self.assertRaises(ValueError):
            read_release_file("backend/api.py")

        with self.assertRaises(ValueError):
            read_release_file("desktop/../package.json")

        # Genuine file reading test
        ps_file = read_release_file("desktop/windows/Install-BlackTiger.ps1")
        self.assertEqual(ps_file["filename"], "Install-BlackTiger.ps1")
        self.assertIn("BLACK TIGER", ps_file["content"])

        # User manual test
        manual = get_user_manual_payload()
        self.assertEqual(manual["filename"], "USER_MANUAL.md")
        self.assertIn("BLACK TIGER", manual["content"])
        self.assertIn("biswakosh/BlackTiger", manual["content"])

        # BTCL release list & release manual tests
        bt_rel = execute_btcl_command(
            self.conn, raw_input="bt release list", actor="root", role="admin", mode="security"
        )
        self.assertTrue(bt_rel["ok"], bt_rel)
        rel_text = "\n".join(bt_rel["lines"])
        self.assertIn("biswakosh/BlackTiger", rel_text)
        self.assertIn("WINDOWS", rel_text)
        self.assertIn("LINUX", rel_text)
        self.assertIn("MACOS", rel_text)

        bt_man = execute_btcl_command(
            self.conn, raw_input="bt release manual", actor="root", role="admin", mode="security"
        )
        self.assertTrue(bt_man["ok"], bt_man)
        man_text = "\n".join(bt_man["lines"])
        self.assertIn("USER_MANUAL.md", man_text)

        # Standalone binary installer download verification
        from backend.releases import get_binary_release_file
        exe_file = get_binary_release_file("desktop/windows/BLACK-TIGER-Setup-4.0.0-x64.exe")
        self.assertEqual(exe_file["filename"], "BLACK-TIGER-Setup-4.0.0-x64.exe")
        self.assertGreater(exe_file["size"], 1_000_000)
        self.assertEqual(exe_file["mime_type"], "application/vnd.microsoft.portable-executable")
        self.assertTrue(exe_file["bytes"].startswith(b"MZ"))

        apk_file = get_binary_release_file("desktop/android/blacktiger-android-4.0.0.apk")
        self.assertEqual(apk_file["filename"], "blacktiger-android-4.0.0.apk")
        self.assertGreater(apk_file["size"], 1_000_000)
        self.assertEqual(apk_file["mime_type"], "application/vnd.android.package-archive")
        self.assertTrue(apk_file["bytes"].startswith(b"PK"))

        appimage_file = get_binary_release_file("desktop/linux/BLACK-TIGER-4.0.0-x86_64.AppImage")
        self.assertEqual(appimage_file["filename"], "BLACK-TIGER-4.0.0-x86_64.AppImage")
        self.assertGreater(appimage_file["size"], 10_000)
        self.assertEqual(appimage_file["mime_type"], "application/x-executable")
        self.assertTrue(appimage_file["bytes"].startswith(b"\x7fELF"))

        dmg_file = get_binary_release_file("desktop/macos/BLACK-TIGER-4.0.0-universal.dmg")
        self.assertEqual(dmg_file["filename"], "BLACK-TIGER-4.0.0-universal.dmg")
        self.assertGreater(dmg_file["size"], 1_000)
        self.assertEqual(dmg_file["mime_type"], "application/x-apple-diskimage")

        zip_file = get_binary_release_file("desktop/portable/blacktiger-portable-v4.0.0.zip")
        self.assertEqual(zip_file["filename"], "blacktiger-portable-v4.0.0.zip")
        self.assertGreater(zip_file["size"], 5_000_000)
        self.assertEqual(zip_file["mime_type"], "application/zip")
        self.assertTrue(zip_file["bytes"].startswith(b"PK"))

    def test_native_command_shells_and_multilang_engine(self) -> None:
        from backend.lowlevel import audit_lowlevel_source, compile_and_inspect_lowlevel
        from backend.releases import get_distribution_catalog

        cat = get_distribution_catalog()
        self.assertIn("commandShells", cat)
        shells = cat["commandShells"]
        self.assertEqual(len(shells), 6)
        for s in shells:
            self.assertTrue(s["meta"]["exists"], f"Missing shell file: {s['path']}")
            self.assertGreater(s["meta"]["bytes"], 50)

        # Multi-language audit tests
        py_audit = audit_lowlevel_source("python", "import pickle\nd = pickle.loads(b'payload')\n")
        self.assertGreater(py_audit["issuesCount"], 0)
        self.assertTrue(any("pickle" in i["title"].lower() for i in py_audit["issues"]))

        js_audit = audit_lowlevel_source("javascript", "document.getElementById('out').innerHTML = userInput;\n")
        self.assertGreater(js_audit["issuesCount"], 0)

        # Multi-language compilation & inspection tests
        py_comp = compile_and_inspect_lowlevel("python")
        self.assertTrue(py_comp["ok"])
        self.assertTrue(py_comp["compiled"])
        self.assertGreater(len(py_comp["disassemblyPreview"]), 0)

        c_comp = compile_and_inspect_lowlevel("c")
        if c_comp.get("compiled"):
            self.assertTrue(c_comp["ok"])
            self.assertIn("mitigations", c_comp)

        bash_comp = compile_and_inspect_lowlevel("bash")
        self.assertTrue(bash_comp["ok"])


if __name__ == "__main__":
    unittest.main()

