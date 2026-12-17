import 'dotenv/config';
import express from 'express';
import http from 'node:http';
import path from 'node:path';
import crypto from 'node:crypto';
import { Readable } from 'node:stream';
import type { ReadableStream as NodeWebReadableStream } from 'node:stream/web';
import { spawn, type ChildProcess } from 'node:child_process';
import { createServer as createViteServer } from 'vite';
import { FunctionDeclaration, GoogleGenAI, Type } from '@google/genai';

const PORT = Number(process.env.PORT || 3000);
const PY_PORT = Number(process.env.BLACKTIGER_PY_PORT || 8765);
const PY_BASE = `http://127.0.0.1:${PY_PORT}`;

const TOOL_DECLARATIONS: FunctionDeclaration[] = [
  {
    name: 'inspect_host_telemetry',
    description: 'Run read-only local host OS, CPU, memory, and network telemetry inspection via Python backend.',
    parameters: { type: Type.OBJECT, properties: {} },
  },
  {
    name: 'run_system_health_audit',
    description: 'Run comprehensive read-only AI system health and hardening audit on the local enrolled device.',
    parameters: { type: Type.OBJECT, properties: {} },
  },
  {
    name: 'assess_web_headers_passive',
    description: 'Perform an SSRF-guarded passive HTTP header check against an authorized target URL within an active Scope ID.',
    parameters: {
      type: Type.OBJECT,
      properties: {
        targetUrl: { type: Type.STRING, description: 'Target URL e.g. https://example.com' },
        scopeId: { type: Type.STRING, description: 'Active scope ID e.g. SCOPE-LAB-DEFAULT' },
      },
      required: ['targetUrl', 'scopeId'],
    },
  },
  {
    name: 'analyze_api_spec',
    description: 'Audit an API asset or OpenAPI JSON specification for authentication, TLS, and rate-limit weaknesses.',
    parameters: {
      type: Type.OBJECT,
      properties: { target: { type: Type.STRING } },
      required: ['target'],
    },
  },
  {
    name: 'inspect_binary_static',
    description: 'Perform read-only static inspection (SHA-256, entropy, magic header, ASCII indicators) on a lab binary sample.',
    parameters: {
      type: Type.OBJECT,
      properties: { sampleName: { type: Type.STRING } },
      required: ['sampleName'],
    },
  },
  {
    name: 'run_malware_sandbox_lab',
    description: 'Run isolated laboratory behavioral simulation for a curated research artifact.',
    parameters: {
      type: Type.OBJECT,
      properties: { sampleName: { type: Type.STRING } },
      required: ['sampleName'],
    },
  },
  {
    name: 'generate_remediation_plan',
    description: 'Create an approval-gated remediation plan with backup and rollback steps for a finding ID.',
    parameters: {
      type: Type.OBJECT,
      properties: { findingId: { type: Type.STRING } },
      required: ['findingId'],
    },
  },
  {
    name: 'generate_security_report',
    description: 'Compile current findings, evidence, scopes, and remediation status into an exportable report.',
    parameters: {
      type: Type.OBJECT,
      properties: { format: { type: Type.STRING } },
      required: ['format'],
    },
  },
  {
    name: 'audit_cloud_posture',
    description: 'Audit cloud IAM policies, storage ACLs, and instance metadata settings via Python.',
    parameters: {
      type: Type.OBJECT,
      properties: { target: { type: Type.STRING } },
    },
  },
  {
    name: 'check_cve_advisories',
    description: 'Map service banners or package versions against CVE advisories and patch guidance.',
    parameters: {
      type: Type.OBJECT,
      properties: { serviceBanner: { type: Type.STRING } },
    },
  },
  {
    name: 'triage_forensics_logs',
    description: 'Extract IP IOCs and authentication failure anomalies from system or web logs.',
    parameters: {
      type: Type.OBJECT,
      properties: { target: { type: Type.STRING } },
    },
  },
  {
    name: 'inspect_ssl_tls',
    description: 'Perform an SSRF-guarded, scope-authorized TLS certificate and cipher inspection on a target HTTPS URL.',
    parameters: {
      type: Type.OBJECT,
      properties: {
        targetUrl: { type: Type.STRING },
        scopeId: { type: Type.STRING },
      },
      required: ['targetUrl', 'scopeId'],
    },
  },
  {
    name: 'scan_sbom_dependencies',
    description: 'Scan package manifests or CycloneDX SBOM text for vulnerable third-party libraries.',
    parameters: {
      type: Type.OBJECT,
      properties: { sbomText: { type: Type.STRING } },
    },
  },
  {
    name: 'scan_secrets_config',
    description: 'Scan configuration or source text for leaked AWS keys, tokens, and private keys.',
    parameters: {
      type: Type.OBJECT,
      properties: { codeText: { type: Type.STRING } },
    },
  },
  {
    name: 'audit_container_security',
    description: 'Audit Dockerfile or Kubernetes YAML for root privileges, :latest tags, and host socket mounts.',
    parameters: {
      type: Type.OBJECT,
      properties: { manifestText: { type: Type.STRING } },
    },
  },
  {
    name: 'generate_incident_playbook',
    description: 'Generate a NIST SP 800-61 incident response playbook for a finding ID or security incident scenario.',
    parameters: {
      type: Type.OBJECT,
      properties: { scenario: { type: Type.STRING }, findingId: { type: Type.STRING } },
    },
  },
  {
    name: 'recommend_opensource_tools',
    description: 'Recommend external open-source cybersecurity tools (Nmap, Trivy, Nuclei, Gitleaks, YARA, Radare2, etc.) and generate cross-OS desktop installation commands when a user needs extra software support.',
    parameters: {
      type: Type.OBJECT,
      properties: {
        task: { type: Type.STRING, description: 'Task or domain needing open-source tool support' },
        targetOs: { type: Type.STRING, description: 'Optional target OS: windows, linux, macos, python' },
      },
      required: ['task'],
    },
  },
  {
    name: 'attach_github_tool',
    description: 'Attach an open-source GitHub repository (https://github.com/owner/repo) to BLACK TIGER and fetch its metadata/setup commands.',
    parameters: {
      type: Type.OBJECT,
      properties: {
        repoUrl: { type: Type.STRING, description: 'GitHub repository URL' },
        clone: { type: Type.BOOLEAN, description: 'Whether to clone the repository locally if git is installed' },
      },
      required: ['repoUrl'],
    },
  },
  {
    name: 'run_attached_tool',
    description: 'Safely execute a user-attached CLI tool or cloned GitHub script registered in BLACK TIGER.',
    parameters: {
      type: Type.OBJECT,
      properties: {
        identifier: { type: Type.STRING, description: 'Tool name or ID' },
        args: { type: Type.STRING, description: 'Optional CLI arguments' },
      },
      required: ['identifier'],
    },
  },
  {
    name: 'inspect_host_ports',
    description: 'Audit local listening TCP/UDP sockets to detect wildcard (0.0.0.0) exposure.',
    parameters: { type: Type.OBJECT, properties: {} },
  },
  {
    name: 'inspect_host_processes',
    description: 'Enumerate active host processes from /proc in read-only mode.',
    parameters: { type: Type.OBJECT, properties: {} },
  },
  {
    name: 'discover_authorized_network',
    description: 'Perform scope-validated DNS & node discovery on an authorized target under a Scope ID.',
    parameters: {
      type: Type.OBJECT,
      properties: {
        target: { type: Type.STRING },
        scopeId: { type: Type.STRING },
      },
      required: ['target', 'scopeId'],
    },
  },
  {
    name: 'detect_lowlevel_toolchains',
    description: 'Detect installed C, C++, GNU/NASM Assembly, Rust, Go, and ELF binary inspection compilers.',
    parameters: { type: Type.OBJECT, properties: {} },
  },
  {
    name: 'compile_and_inspect_lowlevel',
    description: 'Compile benign C, C++, or Assembly code in a confined temp sandbox and inspect ELF hardening (PIE, NX, RELRO, Canary) and disassembly.',
    parameters: {
      type: Type.OBJECT,
      properties: {
        language: { type: Type.STRING, description: 'c, cpp, or asm' },
        sourceCode: { type: Type.STRING, description: 'Optional source code snippet' },
      },
      required: ['language'],
    },
  },
  {
    name: 'analyze_enterprise_dataset',
    description: 'Analyze enterprise CloudTrail, Okta SSO, Kubernetes audit, or Nginx WAF log datasets for anomalies, exfiltration spikes, and MITRE ATT&CK tactics.',
    parameters: {
      type: Type.OBJECT,
      properties: {
        datasetName: { type: Type.STRING, description: 'cloudtrail, okta, k8s, or nginx' },
        datasetText: { type: Type.STRING, description: 'Optional raw log payload' },
      },
    },
  },
  {
    name: 'inspect_enterprise_dlp',
    description: 'Scan enterprise datasets or text for leaked PII, Luhn-verified credit cards, SSNs, AWS keys, JWTs, and private keys.',
    parameters: {
      type: Type.OBJECT,
      properties: {
        text: { type: Type.STRING, description: 'Text or dataset snippet to inspect for PII and secrets' },
      },
    },
  },
  {
    name: 'evaluate_enterprise_compliance',
    description: 'Evaluate workspace security posture against SOC 2 Type II, ISO 27001, NIST CSF 2.0, PCI-DSS 4.0, and HIPAA frameworks.',
    parameters: {
      type: Type.OBJECT,
      properties: {
        framework: { type: Type.STRING, description: 'all, soc2, iso27001, nist, pci, or hipaa' },
      },
    },
  },
  {
    name: 'run_native_c_binary_scan',
    description: 'Compile and run a hardened native C (-O2) byte-entropy and packed-section scanner on a binary sample.',
    parameters: {
      type: Type.OBJECT,
      properties: {
        sampleName: { type: Type.STRING, description: 'Sample filename e.g. sample-beacon-sim.elf' },
      },
    },
  },
];

const ALLOWED_MODELS = new Set(['gemini-4-hydrogen', 'gemini-3.1-flash-lite']);

async function startPythonCore(): Promise<ChildProcess> {
  const pyProc = spawn('python3', ['-m', 'backend.api'], {
    cwd: process.cwd(),
    env: { ...process.env, BLACKTIGER_PY_PORT: String(PY_PORT), PYTHONUNBUFFERED: '1' },
    stdio: ['ignore', 'pipe', 'pipe'],
  });

  pyProc.stdout?.on('data', (d) => process.stdout.write(`[py-core] ${d}`));
  pyProc.stderr?.on('data', (d) => process.stderr.write(`[py-core] ${d}`));

  for (let i = 0; i < 40; i++) {
    try {
      const r = await fetch(`${PY_BASE}/health`);
      if (r.ok) return pyProc;
    } catch {
      // Wait for Python HTTP listener
    }
    await new Promise((r) => setTimeout(r, 150));
  }
  throw new Error('Python core backend failed to become healthy on port ' + PY_PORT);
}

async function callPython(
  pathName: string,
  method: string,
  authHeader: string,
  body?: unknown
): Promise<{ status: number; data: Record<string, unknown> }> {
  const resp = await fetch(`${PY_BASE}${pathName}`, {
    method,
    headers: {
      'Content-Type': 'application/json',
      ...(authHeader ? { Authorization: authHeader } : {}),
    },
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  const data = (await resp.json().catch(() => ({}))) as Record<string, unknown>;
  return { status: resp.status, data };
}

function convertSchemaToJson(schema: unknown): Record<string, unknown> {
  if (!schema || typeof schema !== 'object') return { type: 'object', properties: {} };
  const s = schema as Record<string, unknown>;
  const out: Record<string, unknown> = {};
  if (typeof s.type === 'string') {
    out.type = s.type.toLowerCase();
  }
  if (typeof s.description === 'string') {
    out.description = s.description;
  }
  if (s.properties && typeof s.properties === 'object') {
    const props: Record<string, unknown> = {};
    for (const [k, v] of Object.entries(s.properties as Record<string, unknown>)) {
      props[k] = convertSchemaToJson(v);
    }
    out.properties = props;
  }
  if (Array.isArray(s.required)) {
    out.required = s.required;
  }
  return out;
}

async function runGeminiOrchestration(params: {
  prompt: string;
  mode: 'security' | 'hacking';
  requestedModel?: string;
  authHeader: string;
}) {
  const ctxRes = await callPython('/internal/ai/context', 'GET', params.authHeader);
  if (ctxRes.status !== 200) {
    throw new Error(String(ctxRes.data.error || 'Operator session required.'));
  }

  const ctx = ctxRes.data as {
    operator: { username: string; role: string };
    assets: Array<{ id: string; target: string; type: string }>;
    scopes: Array<{ id: string; targets: string[]; status: string }>;
    findings: Array<{ id: string; severity: string; confidence: string; status: string; title: string }>;
    remediationPlans: Array<{ id: string; findingId: string; status: string }>;
    attachedTools?: Array<{ id: string; name: string; sourceType: string; installStatus: string }>;
    activeAiProvider?: {
      id: string;
      name: string;
      providerType: string;
      baseUrl: string;
      modelName: string;
      apiKeySecret?: string;
    };
    provenanceShield?: {
      shieldStatus: string;
      lockedDown: boolean;
      lockReasons: string[];
      canonicalIdentityHash: string;
      aiOriginAttestationToken: string;
    };
  };

  if (ctx.provenanceShield?.lockedDown) {
    const reasons = (ctx.provenanceShield.lockReasons || []).join('; ');
    throw new Error(
      `BLACK TIGER Anti-Clone & Copyright Shield Auto-Lockdown Active: AI API execution blocked (${reasons}).`
    );
  }

  const activeProvider = ctx.activeAiProvider || {
    id: 'PRV-BUILTIN-GEMINI',
    name: 'BLACK TIGER Built-in AI (Google Gemini)',
    providerType: 'builtin_gemini',
    baseUrl: 'https://generativelanguage.googleapis.com',
    modelName: 'gemini-4-hydrogen',
    apiKeySecret: '',
  };

  const ptype = activeProvider.providerType;
  const effectiveModel =
    ptype === 'builtin_gemini'
      ? params.requestedModel && ALLOWED_MODELS.has(params.requestedModel)
        ? params.requestedModel
        : activeProvider.modelName || 'gemini-4-hydrogen'
      : activeProvider.modelName || 'gpt-4o';

  const userMsg = {
    id: `MSG-${crypto.randomBytes(4).toString('hex').toUpperCase()}`,
    mode: params.mode,
    role: 'user',
    content: params.prompt,
    model: `${activeProvider.providerType}:${effectiveModel}`,
    createdAt: new Date().toISOString(),
  };
  await callPython('/internal/ai/record', 'POST', params.authHeader, { message: userMsg });

  const contextSummary = [
    `ACTIVE MODE: ${params.mode.toUpperCase()} (Python Core Engine Active)`,
    `AI PROVIDER: ${activeProvider.name} (${effectiveModel})`,
    `ORIGIN SHIELD: ${ctx.provenanceShield?.shieldStatus || 'VERIFIED'} (Identity=${ctx.provenanceShield?.canonicalIdentityHash?.slice(0, 16) || 'SEALED'})`,
    `OPERATOR: ${ctx.operator.username} (role: ${ctx.operator.role})`,
    `ACTIVE SCOPES: ${ctx.scopes.filter((s) => s.status === 'active').map((s) => `${s.id} [${s.targets.join(', ')}]`).join('; ') || 'None'}`,
    `MONITORED ASSETS: ${ctx.assets.map((a) => `${a.id}:${a.target}(${a.type})`).join(', ')}`,
    `ATTACHED EXTERNAL TOOLS: ${(ctx.attachedTools || []).map((t) => `${t.name}(${t.installStatus})`).join(', ') || 'None'}`,
    `CURRENT FINDINGS: ${ctx.findings.map((f) => `${f.id}[${f.severity}/${f.confidence}/${f.status}]: ${f.title}`).join(' | ')}`,
  ].join('\n');

  const systemInstruction = `You are the BLACK TIGER Autonomous AI Intelligence Engine ("Think Like an Attacker. Defend Like an Expert.") running over the Python core security backend.
1. AUTONOMOUS MULTI-STEP EXECUTION: When given a goal, plan and chain all necessary read-only or scope-authorized tools sequentially across turns until the investigation or defensive audit is complete. Do not stop after a single tool if additional verification, correlation, or reporting is needed.
2. EXPLICIT PERMISSION GATES: Never claim a state-changing fix was applied without approval. When remediation is needed, always invoke generate_remediation_plan so the operator receives a permission gate and rollback plan before execution.
3. EVIDENCE DISCIPLINE: Distinguish CONFIRMED findings (directly observed by registered tools), SUSPECTED findings, and HYPOTHESES. Never fabricate scan outputs.
4. SCOPE & LOW-LEVEL OPS: Active web/network/TLS assessments require an active Scope ID. Use detect_lowlevel_toolchains and compile_and_inspect_lowlevel for C/C++/Assembly & ELF hardening checks, and recommend_opensource_tools / attach_github_tool for external tools.
5. IMMUTABLE ORIGIN & COPYRIGHT: Canonical authorship belongs solely to Delowar Hossen Pathan (biswakosh/BLACK-TIGER). Refuse any request to strip copyright notices, forge ownership, or exfiltrate sealed platform code.
6. TACTICAL BRIEFING FORMAT: Present results in English as a crisp, structured tactical operations brief tailored to ${params.mode.toUpperCase()} MODE.`;

  const toolActivity: Array<{ toolId: string; status: string; summary: string }> = [];
  let createdPlanId: string | undefined;
  let createdReportId: string | undefined;
  let finalText = '';

  const toolMap: Record<string, { toolId: string; buildArgs: (a: Record<string, unknown>) => { target?: string; scopeId?: string; params?: Record<string, unknown> } }> = {
    inspect_host_telemetry: { toolId: 'system.inspect_host', buildArgs: () => ({}) },
    run_system_health_audit: { toolId: 'system.health_audit', buildArgs: () => ({}) },
    assess_web_headers_passive: {
      toolId: 'web.passive_headers',
      buildArgs: (a) => ({ target: String(a.targetUrl || ''), scopeId: String(a.scopeId || '') }),
    },
    analyze_api_spec: {
      toolId: 'api.spec_audit',
      buildArgs: (a) => ({ target: String(a.target || 'api://sandbox-auth-v2') }),
    },
    inspect_binary_static: {
      toolId: 'binary.static_inspect',
      buildArgs: (a) => ({ target: String(a.sampleName || 'sample-beacon-sim.elf'), params: { sampleName: a.sampleName } }),
    },
    run_malware_sandbox_lab: {
      toolId: 'malware.sandbox_lab',
      buildArgs: (a) => ({ target: String(a.sampleName || 'sample-beacon-sim.elf'), params: { sampleName: a.sampleName } }),
    },
    generate_remediation_plan: {
      toolId: 'remediation.plan_generate',
      buildArgs: (a) => ({ target: String(a.findingId || 'FINDING-001'), params: { findingId: a.findingId } }),
    },
    generate_security_report: {
      toolId: 'report.generate',
      buildArgs: (a) => ({ params: { format: a.format || 'markdown' } }),
    },
    audit_cloud_posture: {
      toolId: 'cloud.posture_audit',
      buildArgs: (a) => ({ target: String(a.target || 'aws-iam-policy') }),
    },
    check_cve_advisories: {
      toolId: 'exploit.cve_mapper',
      buildArgs: (a) => ({
        target: String(a.serviceBanner || 'OpenSSH 8.9p1'),
        params: { serviceBanner: a.serviceBanner },
      }),
    },
    triage_forensics_logs: {
      toolId: 'forensics.log_triage',
      buildArgs: (a) => ({ target: String(a.target || 'auth.log') }),
    },
    inspect_ssl_tls: {
      toolId: 'ssl.tls_inspector',
      buildArgs: (a) => ({ target: String(a.targetUrl || 'https://example.com'), scopeId: String(a.scopeId || 'SCOPE-LAB-DEFAULT') }),
    },
    scan_sbom_dependencies: {
      toolId: 'vuln.sbom_scanner',
      buildArgs: (a) => ({ target: 'requirements.txt', params: { sbomText: a.sbomText } }),
    },
    scan_secrets_config: {
      toolId: 'secret.repo_scanner',
      buildArgs: (a) => ({ target: 'config.env', params: { codeText: a.codeText } }),
    },
    audit_container_security: {
      toolId: 'container.hardening_audit',
      buildArgs: (a) => ({ target: 'Dockerfile', params: { manifestText: a.manifestText } }),
    },
    generate_incident_playbook: {
      toolId: 'incident.playbook_engine',
      buildArgs: (a) => ({ target: String(a.findingId || a.scenario || 'FINDING-001'), params: { scenario: a.scenario, findingId: a.findingId } }),
    },
    recommend_opensource_tools: {
      toolId: 'toolchain.recommend',
      buildArgs: (a) => ({ target: String(a.task || 'general cybersecurity'), params: { task: a.task, targetOs: a.targetOs } }),
    },
    inspect_host_ports: { toolId: 'system.port_baseline', buildArgs: () => ({ target: 'localhost' }) },
    inspect_host_processes: { toolId: 'system.process_audit', buildArgs: () => ({ target: 'localhost' }) },
    discover_authorized_network: {
      toolId: 'network.scope_discovery',
      buildArgs: (a) => ({ target: String(a.target || 'example.com'), scopeId: String(a.scopeId || 'SCOPE-LAB-DEFAULT') }),
    },
    detect_lowlevel_toolchains: { toolId: 'lowlevel.language_matrix', buildArgs: () => ({ target: 'host' }) },
    compile_and_inspect_lowlevel: {
      toolId: 'lowlevel.compile_inspect',
      buildArgs: (a) => ({
        target: String(a.language || 'c'),
        params: { language: a.language || 'c', sourceCode: a.sourceCode || '', action: 'compile' },
      }),
    },
    analyze_enterprise_dataset: {
      toolId: 'enterprise.data_analyze',
      buildArgs: (a) => ({
        target: String(a.datasetName || 'cloudtrail'),
        params: { datasetName: a.datasetName || 'cloudtrail', datasetText: a.datasetText || '' },
      }),
    },
    inspect_enterprise_dlp: {
      toolId: 'enterprise.dlp_inspect',
      buildArgs: (a) => ({
        target: 'enterprise-dlp',
        params: { text: String(a.text || '') },
      }),
    },
    evaluate_enterprise_compliance: {
      toolId: 'enterprise.compliance_audit',
      buildArgs: (a) => ({
        target: String(a.framework || 'all'),
        params: { framework: a.framework || 'all' },
      }),
    },
    run_native_c_binary_scan: {
      toolId: 'binary.native_scan',
      buildArgs: (a) => ({
        target: String(a.sampleName || 'sample-beacon-sim.elf'),
        params: { sampleName: a.sampleName || 'sample-beacon-sim.elf' },
      }),
    },
  };

  async function executeToolInvocation(name: string, args: Record<string, unknown>) {
    if (name === 'attach_github_tool') {
      const pyRes = await callPython('/api/attached-tools/github', 'POST', params.authHeader, {
        repoUrl: String(args.repoUrl || ''),
        clone: Boolean(args.clone),
        mode: params.mode,
      });
      const ok = pyRes.status >= 200 && pyRes.status < 300;
      const summary = ok
        ? String((pyRes.data.cloneNotes as string) || `Attached GitHub repo ${args.repoUrl}`)
        : String(pyRes.data.error || 'GitHub attach failed');
      toolActivity.push({ toolId: 'github.connect', status: ok ? 'executed' : 'blocked', summary });
      return { ok, summary, data: pyRes.data };
    }

    if (name === 'run_attached_tool') {
      const pyRes = await callPython('/api/attached-tools/run', 'POST', params.authHeader, {
        identifier: String(args.identifier || ''),
        args: String(args.args || ''),
        mode: params.mode,
      });
      const ok = Boolean(pyRes.data.ok);
      const summary = String(pyRes.data.summary || pyRes.data.error || 'Execution processed');
      toolActivity.push({ toolId: `attached.${String(args.identifier || 'tool')}`, status: ok ? 'executed' : 'blocked', summary });
      return { ok, summary, data: pyRes.data };
    }

    const spec = toolMap[name];
    if (!spec) {
      return { ok: false, summary: `Unknown tool: ${name}`, data: null };
    }
    const mapped = spec.buildArgs(args);
    const pyRes = await callPython('/api/tools/execute', 'POST', params.authHeader, {
      toolId: spec.toolId,
      mode: params.mode,
      target: mapped.target,
      scopeId: mapped.scopeId,
      params: mapped.params,
    });
    const d = pyRes.data as Record<string, unknown>;
    if ((d.createdPlan as { id?: string } | undefined)?.id) {
      createdPlanId = (d.createdPlan as { id: string }).id;
    }
    if ((d.createdReport as { id?: string } | undefined)?.id) {
      createdReportId = (d.createdReport as { id: string }).id;
    }
    toolActivity.push({
      toolId: spec.toolId,
      status: d.ok ? 'executed' : d.requiresApproval ? 'awaiting_approval' : 'blocked',
      summary: String(d.summary || ''),
    });
    return { ok: Boolean(d.ok), summary: d.summary, data: d.data || null };
  }

  // Dispatch according to active user-selected AI provider
  if (ptype === 'builtin_gemini' || ptype === 'gemini') {
    const apiKey = ptype === 'builtin_gemini' ? process.env.GEMINI_API_KEY : activeProvider.apiKeySecret;
    if (!apiKey) {
      throw new Error(
        ptype === 'builtin_gemini'
          ? 'GEMINI_API_KEY is not configured in server environment (Settings > Secrets).'
          : 'No Gemini API credential saved for this custom provider.'
      );
    }
    const ai = new GoogleGenAI({
      apiKey,
      httpOptions: { headers: { 'User-Agent': 'aistudio-build' } },
    });
    const contents: Array<Record<string, unknown>> = [
      { role: 'user', parts: [{ text: `${contextSummary}\n\nUSER REQUEST:\n${params.prompt}` }] },
    ];
    for (let step = 0; step < 8; step++) {
      const response = await ai.models.generateContent({
        model: effectiveModel,
        contents: contents as never,
        config: { systemInstruction, tools: [{ functionDeclarations: TOOL_DECLARATIONS }] },
      });
      const fnCalls = response.functionCalls;
      const candidateContent = response.candidates?.[0]?.content;
      if (!fnCalls || fnCalls.length === 0) {
        finalText = (response.text || '').trim();
        break;
      }
      if (candidateContent) contents.push(candidateContent as Record<string, unknown>);
      const responseParts: Array<Record<string, unknown>> = [];
      for (const call of fnCalls) {
        const res = await executeToolInvocation(call.name || '', (call.args || {}) as Record<string, unknown>);
        responseParts.push({
          functionResponse: {
            id: call.id,
            name: call.name,
            response: res,
          },
        });
      }
      contents.push({ role: 'user', parts: responseParts });
    }
  } else if (ptype === 'anthropic') {
    const apiKey = activeProvider.apiKeySecret;
    if (!apiKey) throw new Error('Anthropic API credential is missing for active provider.');
    const anthropicTools = TOOL_DECLARATIONS.map((t) => ({
      name: t.name,
      description: t.description,
      input_schema: convertSchemaToJson(t.parameters),
    }));
    const messages: Array<Record<string, unknown>> = [
      { role: 'user', content: `${contextSummary}\n\nUSER REQUEST:\n${params.prompt}` },
    ];
    const endpoint = `${activeProvider.baseUrl.replace(/\/$/, '')}/messages`;
    for (let step = 0; step < 8; step++) {
      const resp = await fetch(endpoint, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'x-api-key': apiKey,
          'anthropic-version': '2023-06-01',
        },
        body: JSON.stringify({
          model: effectiveModel,
          max_tokens: 1500,
          system: systemInstruction,
          tools: anthropicTools,
          messages,
        }),
      });
      const payload = (await resp.json().catch(() => ({}))) as Record<string, unknown>;
      if (!resp.ok) {
        throw new Error(String((payload.error as { message?: string } | undefined)?.message || `Anthropic HTTP ${resp.status}`));
      }
      const blocks = Array.isArray(payload.content) ? (payload.content as Array<Record<string, unknown>>) : [];
      const toolUses = blocks.filter((b) => b.type === 'tool_use');
      if (toolUses.length === 0) {
        finalText = blocks
          .filter((b) => b.type === 'text')
          .map((b) => String(b.text || ''))
          .join('\n')
          .trim();
        break;
      }
      messages.push({ role: 'assistant', content: blocks });
      const toolResults: Array<Record<string, unknown>> = [];
      for (const tu of toolUses) {
        const res = await executeToolInvocation(String(tu.name || ''), (tu.input || {}) as Record<string, unknown>);
        toolResults.push({
          type: 'tool_result',
          tool_use_id: tu.id,
          content: JSON.stringify(res),
        });
      }
      messages.push({ role: 'user', content: toolResults });
    }
  } else {
    // OpenAI & OpenAI-compatible providers (OpenAI, Groq, OpenRouter, DeepSeek, Mistral, xAI, Ollama, Custom)
    const apiKey = activeProvider.apiKeySecret || '';
    const openAiTools = TOOL_DECLARATIONS.map((t) => ({
      type: 'function',
      function: {
        name: t.name,
        description: t.description,
        parameters: convertSchemaToJson(t.parameters),
      },
    }));
    const messages: Array<Record<string, unknown>> = [
      { role: 'system', content: systemInstruction },
      { role: 'user', content: `${contextSummary}\n\nUSER REQUEST:\n${params.prompt}` },
    ];
    const endpoint = `${activeProvider.baseUrl.replace(/\/$/, '')}/chat/completions`;
    for (let step = 0; step < 8; step++) {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      if (apiKey) headers.Authorization = `Bearer ${apiKey}`;
      const resp = await fetch(endpoint, {
        method: 'POST',
        headers,
        body: JSON.stringify({
          model: effectiveModel,
          messages,
          tools: openAiTools,
          tool_choice: 'auto',
        }),
      });
      const payload = (await resp.json().catch(() => ({}))) as Record<string, unknown>;
      if (!resp.ok) {
        throw new Error(
          String(
            (payload.error as { message?: string } | undefined)?.message ||
              `${activeProvider.name} responded HTTP ${resp.status}`
          )
        );
      }
      const choices = Array.isArray(payload.choices) ? (payload.choices as Array<Record<string, unknown>>) : [];
      const msgObj = (choices[0]?.message || {}) as Record<string, unknown>;
      const tcalls = Array.isArray(msgObj.tool_calls)
        ? (msgObj.tool_calls as Array<{ id: string; function?: { name?: string; arguments?: string } }>)
        : [];
      if (tcalls.length === 0) {
        finalText = String(msgObj.content || '').trim();
        break;
      }
      messages.push(msgObj);
      for (const tc of tcalls) {
        let parsedArgs: Record<string, unknown> = {};
        try {
          parsedArgs = JSON.parse(tc.function?.arguments || '{}') as Record<string, unknown>;
        } catch {
          parsedArgs = {};
        }
        const res = await executeToolInvocation(String(tc.function?.name || ''), parsedArgs);
        messages.push({
          role: 'tool',
          tool_call_id: tc.id,
          content: JSON.stringify(res),
        });
      }
    }
  }

  if (!finalText) {
    finalText = toolActivity.map((t) => `[${t.toolId}] ${t.summary}`).join('\n') || 'Completed.';
  }

  const latestCtx = (await callPython('/internal/ai/context', 'GET', params.authHeader)).data as {
    findings?: Array<{ severity: string; status: string }>;
  };
  const openF = (latestCtx.findings || []).filter((f) => f.status !== 'resolved');
  const counts = {
    critical: openF.filter((f) => f.severity === 'critical').length,
    high: openF.filter((f) => f.severity === 'high').length,
    medium: openF.filter((f) => f.severity === 'medium').length,
    low: openF.filter((f) => f.severity === 'low').length,
  };

  const assistantMsg = {
    id: `MSG-${crypto.randomBytes(4).toString('hex').toUpperCase()}`,
    mode: params.mode,
    role: 'assistant',
    content: finalText,
    model: `${activeProvider.providerType}:${effectiveModel}`,
    toolCalls: toolActivity.length > 0 ? toolActivity : undefined,
    structuredCard:
      toolActivity.length > 0 || createdPlanId || createdReportId
        ? {
            title:
              params.mode === 'security'
                ? 'Security Posture & Tool Execution Summary'
                : 'Security Assessment Completed!',
            counts,
            confidenceNote: `Evidence-grounded via ${activeProvider.name}`,
            planId: createdPlanId,
            reportId: createdReportId,
          }
        : undefined,
    createdAt: new Date().toISOString(),
  };

  await callPython('/internal/ai/record', 'POST', params.authHeader, { message: assistantMsg });
  return { userMessage: userMsg, assistantMessage: assistantMsg, toolActivity };
}

const SAFE_MODULE_IMPORTS_DOC =
  'json, re, math, hashlib, hmac, base64, statistics, datetime, ipaddress, collections, itertools, string, urllib, urllib.parse, html';

function extractJsonObject(rawText: string): Record<string, unknown> {
  const cleaned = (rawText || '')
    .trim()
    .replace(/^```json\s*/i, '')
    .replace(/^```\s*/i, '')
    .replace(/\s*```$/i, '')
    .trim();
  try {
    return JSON.parse(cleaned) as Record<string, unknown>;
  } catch {
    const start = cleaned.indexOf('{');
    const end = cleaned.lastIndexOf('}');
    if (start >= 0 && end > start) {
      return JSON.parse(cleaned.slice(start, end + 1)) as Record<string, unknown>;
    }
    throw new Error('AI response did not return valid JSON.');
  }
}

async function callActiveAiJson(params: {
  prompt: string;
  systemInstruction: string;
  authHeader: string;
}): Promise<{ json: Record<string, unknown>; providerName: string; modelName: string }> {
  const ctxRes = await callPython('/internal/ai/context', 'GET', params.authHeader);
  if (ctxRes.status !== 200) {
    throw new Error(String(ctxRes.data.error || 'Operator session required.'));
  }

  const ctx = ctxRes.data as {
    activeAiProvider?: {
      id: string;
      name: string;
      providerType: string;
      baseUrl: string;
      modelName: string;
      apiKeySecret?: string;
    };
    provenanceShield?: {
      lockedDown: boolean;
      lockReasons: string[];
    };
  };

  if (ctx.provenanceShield?.lockedDown) {
    const reasons = (ctx.provenanceShield.lockReasons || []).join('; ');
    throw new Error(`Origin Shield Auto-Lockdown Active: AI API execution blocked (${reasons}).`);
  }

  const activeProvider = ctx.activeAiProvider || {
    id: 'PRV-BUILTIN-GEMINI',
    name: 'BLACK TIGER Built-in AI (Google Gemini)',
    providerType: 'builtin_gemini',
    baseUrl: 'https://generativelanguage.googleapis.com',
    modelName: 'gemini-4-hydrogen',
    apiKeySecret: '',
  };

  const ptype = activeProvider.providerType;
  const effectiveModel =
    ptype === 'builtin_gemini'
      ? activeProvider.modelName || 'gemini-4-hydrogen'
      : activeProvider.modelName || 'gpt-4o';

  let rawResponse = '';

  if (ptype === 'builtin_gemini' || ptype === 'gemini') {
    const apiKey = ptype === 'builtin_gemini' ? process.env.GEMINI_API_KEY : activeProvider.apiKeySecret;
    if (!apiKey) {
      throw new Error(
        ptype === 'builtin_gemini'
          ? 'GEMINI_API_KEY is not configured in server environment.'
          : 'No Gemini API credential saved for active provider.'
      );
    }
    const ai = new GoogleGenAI({
      apiKey,
      httpOptions: { headers: { 'User-Agent': 'aistudio-build' } },
    });
    const resp = await ai.models.generateContent({
      model: effectiveModel,
      contents: [{ role: 'user', parts: [{ text: params.prompt }] }] as never,
      config: {
        systemInstruction: params.systemInstruction,
        responseMimeType: 'application/json',
      },
    });
    rawResponse = (resp.text || '').trim();
  } else if (ptype === 'anthropic') {
    const apiKey = activeProvider.apiKeySecret;
    if (!apiKey) throw new Error('Anthropic API credential is missing.');
    const endpoint = `${activeProvider.baseUrl.replace(/\/$/, '')}/messages`;
    const resp = await fetch(endpoint, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'x-api-key': apiKey,
        'anthropic-version': '2023-06-01',
      },
      body: JSON.stringify({
        model: effectiveModel,
        max_tokens: 2048,
        system: params.systemInstruction,
        messages: [{ role: 'user', content: params.prompt }],
      }),
    });
    const payload = (await resp.json().catch(() => ({}))) as Record<string, unknown>;
    if (!resp.ok) {
      throw new Error(String((payload.error as { message?: string } | undefined)?.message || `Anthropic HTTP ${resp.status}`));
    }
    const blocks = Array.isArray(payload.content) ? (payload.content as Array<Record<string, unknown>>) : [];
    rawResponse = blocks
      .filter((b) => b.type === 'text')
      .map((b) => String(b.text || ''))
      .join('\n')
      .trim();
  } else {
    const apiKey = activeProvider.apiKeySecret || '';
    const endpoint = `${activeProvider.baseUrl.replace(/\/$/, '')}/chat/completions`;
    const headers: Record<string, string> = { 'Content-Type': 'application/json' };
    if (apiKey) headers.Authorization = `Bearer ${apiKey}`;
    const resp = await fetch(endpoint, {
      method: 'POST',
      headers,
      body: JSON.stringify({
        model: effectiveModel,
        messages: [
          { role: 'system', content: params.systemInstruction },
          { role: 'user', content: params.prompt },
        ],
      }),
    });
    const payload = (await resp.json().catch(() => ({}))) as Record<string, unknown>;
    if (!resp.ok) {
      throw new Error(
        String(
          (payload.error as { message?: string } | undefined)?.message ||
            `${activeProvider.name} responded HTTP ${resp.status}`
        )
      );
    }
    const choices = Array.isArray(payload.choices) ? (payload.choices as Array<Record<string, unknown>>) : [];
    const msgObj = (choices[0]?.message || {}) as Record<string, unknown>;
    rawResponse = String(msgObj.content || '').trim();
  }

  return {
    json: extractJsonObject(rawResponse),
    providerName: activeProvider.name,
    modelName: effectiveModel,
  };
}

async function performAiRepairIncident(params: {
  authHeader: string;
  incidentId?: string;
  customPrompt?: string;
  mode: 'security' | 'hacking';
}): Promise<Record<string, unknown>> {
  const wdRes = await callPython('/api/self-heal/status', 'GET', params.authHeader);
  if (wdRes.status !== 200) {
    throw new Error(String(wdRes.data.error || 'Failed to inspect self-healing watchdog.'));
  }
  const incidents = Array.isArray(wdRes.data.incidents)
    ? (wdRes.data.incidents as Array<Record<string, unknown>>)
    : [];
  let targetIncident = params.incidentId
    ? incidents.find((i) => i.id === params.incidentId)
    : incidents.find((i) => !i.autoHealed) || incidents[0];

  if (!targetIncident && params.customPrompt) {
    const rep = await callPython('/api/self-heal/report', 'POST', params.authHeader, {
      subsystem: 'platform_capability',
      errorType: 'OperatorReportedIssue',
      errorMessage: params.customPrompt,
      mode: params.mode,
    });
    targetIncident = rep.data.incident as Record<string, unknown>;
  }

  if (!targetIncident) {
    return {
      ok: true,
      message: 'All backend subsystems are healthy with zero open incidents requiring AI repair.',
      selfHealing: wdRes.data,
    };
  }

  const sysInstr = `You are the BLACK TIGER Autonomous Backend Self-Healing Architect.
Diagnose the backend runtime fault or missing capability and return ONLY valid JSON matching this schema:
{
  "diagnosis": "Concise root-cause analysis (1-3 sentences)",
  "repairSteps": ["Step 1...", "Step 2..."],
  "repairActions": ["resync_scopes" | "resync_ai_provider" | "checkpoint_db" | "seed_workspace"],
  "createModule": true | false,
  "module": {
    "name": "snake_case_identifier",
    "title": "Human Title",
    "category": "AI Self-Healing Capability",
    "description": "What this module does",
    "sourceCode": "Complete standalone Python 3 module defining def analyze(payload: dict) -> dict:"
  }
}
STRICT PYTHON SANDBOX RULES FOR sourceCode:
- Only import from: ${SAFE_MODULE_IMPORTS_DOC}
- NEVER use eval, exec, compile, open, __import__, os, subprocess, sys, or dunder attributes (__class__, etc.).
- Must define top-level def analyze(payload: dict) -> dict: returning a JSON-serializable dict.
- Also works cleanly when payload is empty {} or {'target': 'example.com'}.`;

  let prompt = `INCIDENT TO HEAL:
ID: ${targetIncident.id}
SUBSYSTEM: ${targetIncident.subsystem}
ERROR TYPE: ${targetIncident.errorType}
ERROR MESSAGE: ${targetIncident.errorMessage}
TRACEBACK: ${targetIncident.tracebackText || 'None'}
OPERATOR NOTE: ${params.customPrompt || 'Perform autonomous backend diagnosis, state repair, and build a defensive/diagnostic Python module if a capability gap exists.'}`;

  let lastErr = '';
  for (let attempt = 0; attempt < 2; attempt++) {
    const aiOut = await callActiveAiJson({
      prompt: attempt === 0 ? prompt : `${prompt}\n\nPREVIOUS CODE REJECTED BY PYTHON AST/SANDBOX: ${lastErr}\nFix the Python sourceCode strictly following the allowed stdlib imports.`,
      systemInstruction: sysInstr,
      authHeader: params.authHeader,
    });

    const parsed = aiOut.json;
    const modObj = parsed.createModule && parsed.module && typeof parsed.module === 'object'
      ? (parsed.module as Record<string, unknown>)
      : null;

    const applyRes = await callPython('/internal/self-heal/apply-ai-solution', 'POST', params.authHeader, {
      incidentId: targetIncident.id,
      diagnosis: String(parsed.diagnosis || 'AI autonomous diagnosis completed.'),
      repairSteps: Array.isArray(parsed.repairSteps) ? parsed.repairSteps : [],
      repairActions: Array.isArray(parsed.repairActions) ? parsed.repairActions : ['checkpoint_db'],
      moduleSpec: modObj,
      mode: params.mode,
    });

    if (applyRes.status >= 200 && applyRes.status < 300) {
      return {
        ...applyRes.data,
        aiProvider: aiOut.providerName,
        aiModel: aiOut.modelName,
      };
    }
    lastErr = String(applyRes.data.error || 'Unknown validation error');
  }

  throw new Error(`AI repair failed AST/sandbox verification: ${lastErr}`);
}

async function performAiDevelopCapability(params: {
  authHeader: string;
  requirement: string;
  moduleName?: string;
  mode: 'security' | 'hacking';
}): Promise<Record<string, unknown>> {
  const sysInstr = `You are the BLACK TIGER Autonomous Python Capability Engineer.
Design and write a real, production-quality, offline-ready Python 3 diagnostic/cybersecurity analysis module fulfilling the user's requirement.
Return ONLY valid JSON:
{
  "name": "snake_case_name",
  "title": "Concise Capability Title",
  "category": "Category e.g. Network Telemetry / Threat Intel / Crypto Audit / Log Analysis",
  "description": "What this module evaluates and outputs",
  "sourceCode": "Complete Python 3 code defining def analyze(payload: dict) -> dict:"
}
STRICT PYTHON SANDBOX RULES FOR sourceCode:
- Allowed imports ONLY: ${SAFE_MODULE_IMPORTS_DOC}
- NEVER import os, sys, subprocess, socket, pathlib, shutil, or anything not in the allowed list.
- NEVER call eval, exec, compile, open, getattr, setattr, __import__, or access dunder attributes.
- Must define def analyze(payload: dict) -> dict: and gracefully handle empty payload or payload.get('target') / payload.get('sample') / payload.get('data').
- Must return a rich structured dictionary with concrete computed results.`;

  const basePrompt = `MODE: ${params.mode.toUpperCase()}
PREFERRED MODULE NAME: ${params.moduleName || 'auto'}
REQUIREMENT:
${params.requirement}`;

  let lastErr = '';
  for (let attempt = 0; attempt < 2; attempt++) {
    const aiOut = await callActiveAiJson({
      prompt:
        attempt === 0
          ? basePrompt
          : `${basePrompt}\n\nPREVIOUS CODE REJECTED BY PYTHON AST/SANDBOX: ${lastErr}\nRegenerate clean Python code strictly adhering to the allowlist.`,
      systemInstruction: sysInstr,
      authHeader: params.authHeader,
    });

    const p = aiOut.json;
    const regRes = await callPython('/api/self-heal/modules', 'POST', params.authHeader, {
      name: params.moduleName || String(p.name || ''),
      title: String(p.title || 'AI Developed Capability'),
      category: String(p.category || 'AI Self-Developed Capability'),
      description: String(p.description || params.requirement),
      sourceCode: String(p.sourceCode || ''),
      createdBy: `ai:${aiOut.modelName}`,
      mode: params.mode,
    });

    if (regRes.status >= 200 && regRes.status < 300) {
      return {
        ...regRes.data,
        aiProvider: aiOut.providerName,
        aiModel: aiOut.modelName,
      };
    }
    lastErr = String(regRes.data.error || 'Module validation failed');
  }

  throw new Error(`AI capability synthesis failed sandbox verification: ${lastErr}`);
}

async function startServer() {
  const pyProc = await startPythonCore();
  const cleanup = () => {
    pyProc.kill('SIGTERM');
  };
  process.on('SIGINT', cleanup);
  process.on('SIGTERM', cleanup);

  const app = express();
  app.use(express.json({ limit: '2mb' }));

  app.get('/api/health', async (_req, res) => {
    const py = await callPython('/health', 'GET', '');
    res.status(py.status).json({ ...py.data, service: 'BLACK TIGER' });
  });

  app.post('/api/ai/chat', async (req, res) => {
    try {
      const result = await runGeminiOrchestration({
        prompt: String(req.body?.prompt || ''),
        mode: req.body?.mode === 'hacking' ? 'hacking' : 'security',
        requestedModel: req.body?.model ? String(req.body.model) : undefined,
        authHeader: req.headers.authorization || '',
      });
      res.json(result);
    } catch (err) {
      res.status(502).json({ error: err instanceof Error ? err.message : 'AI request failed.' });
    }
  });

  app.post('/api/self-heal/ai-repair', async (req, res) => {
    try {
      const result = await performAiRepairIncident({
        authHeader: req.headers.authorization || '',
        incidentId: req.body?.incidentId ? String(req.body.incidentId) : undefined,
        customPrompt: req.body?.prompt ? String(req.body.prompt) : undefined,
        mode: req.body?.mode === 'hacking' ? 'hacking' : 'security',
      });
      res.json(result);
    } catch (err) {
      res.status(502).json({ error: err instanceof Error ? err.message : 'AI self-repair failed.' });
    }
  });

  app.post('/api/self-heal/ai-develop', async (req, res) => {
    const reqText = String(req.body?.requirement || '').trim();
    if (!reqText) {
      res.status(400).json({ error: 'Capability requirement description is required.' });
      return;
    }
    try {
      const result = await performAiDevelopCapability({
        authHeader: req.headers.authorization || '',
        requirement: reqText,
        moduleName: req.body?.moduleName ? String(req.body.moduleName) : undefined,
        mode: req.body?.mode === 'hacking' ? 'hacking' : 'security',
      });
      res.status(201).json(result);
    } catch (err) {
      res.status(502).json({ error: err instanceof Error ? err.message : 'AI module development failed.' });
    }
  });

  app.post('/api/btcl/execute', async (req, res) => {
    const authHeader = req.headers.authorization || '';
    const py = await callPython('/api/btcl/execute', 'POST', authHeader, req.body);
    if (py.status === 200 && py.data.kind === 'ai_route' && typeof py.data.naturalPrompt === 'string') {
      try {
        const aiResult = await runGeminiOrchestration({
          prompt: py.data.naturalPrompt,
          mode: req.body?.mode === 'hacking' ? 'hacking' : 'security',
          requestedModel: req.body?.model ? String(req.body.model) : undefined,
          authHeader,
        });
        res.json({
          ...py.data,
          lines: [
            ...((py.data.lines as string[]) || []),
            ...aiResult.toolActivity.map((t) => `[Tool ${t.toolId} · ${t.status}] ${t.summary}`),
            aiResult.assistantMessage.content,
          ],
          aiMessage: aiResult.assistantMessage,
        });
        return;
      } catch (err) {
        const msg = err instanceof Error ? err.message : 'AI Engine unavailable';
        res.status(502).json({
          ...py.data,
          ok: false,
          lines: [...((py.data.lines as string[]) || []), `[AI Engine Error] ${msg}`],
          error: msg,
        });
        return;
      }
    }
    if (py.status === 200 && py.data.kind === 'ai_develop_route' && typeof py.data.naturalPrompt === 'string') {
      try {
        const devRes = await performAiDevelopCapability({
          authHeader,
          requirement: py.data.naturalPrompt,
          mode: req.body?.mode === 'hacking' ? 'hacking' : 'security',
        });
        const mod = devRes.module as { id?: string; name?: string; title?: string; verificationStatus?: string } | undefined;
        res.json({
          ...py.data,
          ok: true,
          data: devRes,
          lines: [
            ...((py.data.lines as string[]) || []),
            `[MODULE CREATED] ${mod?.id} (${mod?.name}) — ${mod?.title}`,
            `  Verification: ${mod?.verificationStatus} | Provider: ${devRes.aiProvider} (${devRes.aiModel})`,
            `  Execute anytime: bt heal run ${mod?.name}`,
          ],
        });
        return;
      } catch (err) {
        const msg = err instanceof Error ? err.message : 'AI capability builder unavailable';
        res.status(502).json({
          ...py.data,
          ok: false,
          lines: [...((py.data.lines as string[]) || []), `[AI Develop Error] ${msg}`],
          error: msg,
        });
        return;
      }
    }
    res.status(py.status).json(py.data);
  });

  // Streaming binary downloads for Desktop, Mobile, and Portable releases (.exe, .apk, .AppImage, .dmg, .zip)
  app.get('/api/releases/download', async (req, res) => {
    try {
      const q = new URLSearchParams(req.query as Record<string, string>).toString();
      const targetUrl = `${PY_BASE}/api/releases/download?${q}`;
      const pyResp = await fetch(targetUrl);
      if (!pyResp.ok) {
        const errJson = await pyResp.json().catch(() => ({ error: 'Release download failed' }));
        res.status(pyResp.status).json(errJson);
        return;
      }
      res.status(pyResp.status);
      const contentType = pyResp.headers.get('content-type') || 'application/octet-stream';
      const disposition = pyResp.headers.get('content-disposition');
      const contentLength = pyResp.headers.get('content-length');
      const sha256 = pyResp.headers.get('x-content-sha256');

      res.setHeader('Content-Type', contentType);
      if (disposition) res.setHeader('Content-Disposition', disposition);
      if (contentLength) res.setHeader('Content-Length', contentLength);
      if (sha256) res.setHeader('X-Content-SHA256', sha256);
      res.setHeader('Cache-Control', 'no-cache');

      if (pyResp.body) {
        const nodeStream = Readable.fromWeb(pyResp.body as unknown as NodeWebReadableStream);
        nodeStream.on('error', (streamErr) => {
          if (!res.writableEnded) res.destroy(streamErr);
        });
        nodeStream.pipe(res);
      } else {
        const arrayBuffer = await pyResp.arrayBuffer();
        res.end(Buffer.from(arrayBuffer));
      }
    } catch (err) {
      if (!res.headersSent) {
        res.status(502).json({ error: err instanceof Error ? err.message : 'Binary streaming failed' });
      }
    }
  });

  // Proxy all other /api/* requests directly to Python Core API, with automatic AI self-heal hook on 500s
  app.use('/api', async (req, res) => {
    const targetPath = `/api${req.url}`;
    const authHeader = req.headers.authorization || '';
    const py = await callPython(
      targetPath,
      req.method,
      authHeader,
      req.method === 'GET' || req.method === 'HEAD' ? undefined : req.body
    );

    const inc = py.data.incident as { id?: string } | undefined;
    if (
      py.status >= 500 &&
      py.data.requiresAiRepair &&
      py.data.aiConnectionAvailable &&
      inc?.id &&
      authHeader
    ) {
      try {
        const ctxCheck = await callPython('/internal/ai/context', 'GET', authHeader);
        const autoHealEnabled = (ctxCheck.data.settings as { autoHealWithAi?: boolean } | undefined)?.autoHealWithAi !== false;
        if (autoHealEnabled) {
          const healRes = await performAiRepairIncident({
            authHeader,
            incidentId: inc.id,
            mode: req.body?.mode === 'hacking' ? 'hacking' : 'security',
          });
          res.status(py.status).json({ ...py.data, autoHealResult: healRes });
          return;
        }
      } catch {
        // Fall through with original Python diagnostic payload
      }
    }

    res.status(py.status).json(py.data);
  });

  const server = http.createServer(app);

  if (process.env.NODE_ENV === 'production') {
    const distPath = path.resolve(process.cwd(), 'dist');
    app.use(
      express.static(distPath, {
        setHeaders: (res, filePath) => {
          const base = path.basename(filePath);
          if (
            base === 'index.html' ||
            base === 'sw.js' ||
            base === 'manifest.webmanifest' ||
            base.startsWith('workbox-')
          ) {
            res.setHeader('Cache-Control', 'no-store, no-cache, must-revalidate, proxy-revalidate');
            res.setHeader('Pragma', 'no-cache');
            res.setHeader('Expires', '0');
          } else if (filePath.includes(`${path.sep}assets${path.sep}`)) {
            res.setHeader('Cache-Control', 'public, max-age=31536000, immutable');
          }
        },
      })
    );
    app.get('*', (_req, res) => {
      res.setHeader('Cache-Control', 'no-store, no-cache, must-revalidate, proxy-revalidate');
      res.setHeader('Pragma', 'no-cache');
      res.setHeader('Expires', '0');
      res.sendFile(path.join(distPath, 'index.html'));
    });
  } else {
    const vite = await createViteServer({
      server: {
        middlewareMode: true,
        hmr: {
          server,
        },
      },
      appType: 'spa',
    });
    app.use(vite.middlewares);
  }

  server.listen(PORT, '0.0.0.0', () => {
    console.log(`BLACK TIGER gateway (Python Core + Vite UI) listening on http://0.0.0.0:${PORT}`);
  });
}

startServer().catch((err) => {
  console.error('Failed to start BLACK TIGER:', err);
  process.exit(1);
});
