import React, { useState } from 'react';
import {
  Activity,
  AlertTriangle,
  Binary,
  Bug,
  Building2,
  CheckCircle2,
  Cloud,
  Code2,
  Cpu,
  Database,
  FileCode2,
  FileSearch,
  Fingerprint,
  FlaskConical,
  Globe,
  KeyRound,
  Layers,
  Lock,
  MailWarning,
  Network,
  Play,
  Radio,
  ScanSearch,
  ShieldAlert,
  ShieldCheck,
  Smartphone,
  Terminal as TerminalIcon,
  Upload,
  Wrench,
} from 'lucide-react';
import type {
  FindingRecord,
  OperationalMode,
  ScopeRecord,
} from '../types/blacktiger';

interface HackingModulesProps {
  section: string;
  mode: OperationalMode;
  scopes: ScopeRecord[];
  findings: FindingRecord[];
  languageSamples: Record<string, string>;
  onExecuteTool: (
    toolId: string,
    target?: string,
    scopeId?: string | null,
    params?: Record<string, unknown>
  ) => Promise<Record<string, unknown> | null>;
  onCompileInspectLanguage: (
    language: string,
    sourceCode: string
  ) => Promise<Record<string, unknown> | null>;
  onGeneratePlan: (findingId: string) => Promise<void>;
  onOpenSection: (sectionId: string) => void;
  busyAction: string | null;
}

const ENTERPRISE_PRESET_PREVIEWS: Record<string, { label: string; sample: string }> = {
  cloudtrail: {
    label: 'AWS CloudTrail IAM & S3 Audit Stream',
    sample:
      '{"eventTime":"2026-12-09T07:12:04Z","eventName":"ConsoleLogin","userIdentity":{"type":"IAMUser","userName":"deploy-bot"},"sourceIPAddress":"198.51.100.77","responseElements":{"ConsoleLogin":"Failure"},"errorMessage":"Failed authentication"}\n' +
      '{"eventTime":"2026-12-09T07:13:18Z","eventName":"PutBucketPolicy","userIdentity":{"type":"AssumedRole","userName":"ops-contractor"},"sourceIPAddress":"203.0.113.44","requestParameters":{"bucketName":"corp-finance-backups","policy":"Principal:*"}}\n' +
      '{"eventTime":"2026-12-09T07:14:02Z","eventName":"CreateAccessKey","userIdentity":{"type":"Root"},"sourceIPAddress":"198.51.100.77","requestParameters":{"userName":"root-backup"}}',
  },
  okta: {
    label: 'Okta SSO & MFA Fatigue Telemetry',
    sample:
      '2026-12-09T08:00:01Z okta user=cfo@corp.example status=FAILURE reason=INVALID_CREDENTIALS ip=198.51.100.88 country=DE\n' +
      '2026-12-09T08:00:04Z okta user=cfo@corp.example status=FAILURE reason=MFA_DENIED ip=198.51.100.88 country=DE\n' +
      '2026-12-09T08:01:12Z okta user=cfo@corp.example status=SUCCESS reason=MFA_PUSH_ACCEPTED ip=198.51.100.88 country=BR\n' +
      '2026-12-09T08:02:18Z okta user=svc-payroll@corp.example event=OAUTH2_ADMIN_SCOPE_GRANT app=unverified-cli ip=203.0.113.19',
  },
  k8s: {
    label: 'Kubernetes API Server Audit Log',
    sample:
      '2026-12-09T09:10:00Z k8s-audit verb=create resource=pods/exec namespace=payments user=ci-runner ip=198.51.100.12 status=200\n' +
      '2026-12-09T09:10:21Z k8s-audit verb=get resource=secrets namespace=kube-system user=compromised-sa ip=203.0.113.99 status=200\n' +
      '2026-12-09T09:11:03Z k8s-audit verb=create resource=clusterrolebindings role=cluster-admin user=compromised-sa status=201\n' +
      '2026-12-09T09:12:45Z k8s-audit verb=create resource=pods privileged=true hostPath=/var/run/docker.sock namespace=default status=201',
  },
  nginx: {
    label: 'Edge Gateway / WAF Access Log',
    sample:
      '198.51.100.51 - - [09/Dec/2026:10:00:01 +0000] "GET /api/v2/users?id=1%20UNION%20SELECT%20password%20FROM%20users HTTP/2" 403 512\n' +
      '198.51.100.51 - - [09/Dec/2026:10:00:04 +0000] "GET /../../etc/passwd HTTP/2" 400 280\n' +
      '203.0.113.73 - - [09/Dec/2026:10:00:09 +0000] "POST /api/v2/export/customers HTTP/2" 200 184520000\n' +
      '203.0.113.73 - - [09/Dec/2026:10:00:12 +0000] "GET /proxy?url=http://169.254.169.254/latest/meta-data/iam/ HTTP/2" 502 190',
  },
};

export const HackingModules: React.FC<HackingModulesProps> = ({
  section,
  mode,
  scopes,
  findings,
  languageSamples,
  onExecuteTool,
  onCompileInspectLanguage,
  onGeneratePlan,
  onOpenSection,
  busyAction,
}) => {
  const isSecurity = mode === 'security';
  const accentBtn = isSecurity
    ? 'bg-orange-500 text-zinc-950 hover:bg-orange-400'
    : 'bg-red-600 text-white hover:bg-red-500';
  const accentBorder = isSecurity ? 'border-orange-500/25' : 'border-red-500/30';
  const accentText = isSecurity ? 'text-orange-400' : 'text-red-400';

  const [selectedScopeId, setSelectedScopeId] = useState<string>(
    scopes.find((s) => s.status === 'active')?.id || ''
  );
  const [targetUrl, setTargetUrl] = useState('https://example.com');
  const [result, setResult] = useState<Record<string, unknown> | null>(null);
  const [secondaryResult, setSecondaryResult] = useState<Record<string, unknown> | null>(null);
  const [showRawJson, setShowRawJson] = useState(false);

  // Domain-specific editable inputs
  const [apiSpecInput, setApiSpecInput] = useState(
    '{\n  "openapi": "3.0.3",\n  "servers": [{"url": "http://api.example.com"}],\n  "paths": {\n    "/auth/login": {"post": {"summary": "Login"}},\n    "/admin/users/{id}": {"get": {"summary": "User lookup"}}\n  }\n}'
  );
  const [jwtInput, setJwtInput] = useState(
    'eyJhbGciOiJub25lIiwidHlwIjoiSldUIn0.eyJzdWIiOiJsYWItdXNlciIsInJvbGUiOiJhZG1pbiIsImV4cCI6MTc5OTk5OTk5OX0.'
  );
  const [wirelessProfile, setWirelessProfile] = useState(
    'ssid=CorpGuest; encryption=WPA2-PSK; pmf=disabled; wps=enabled; band=2.4GHz'
  );
  const [socialDns, setSocialDns] = useState(
    'v=spf1 ~all\nv=DMARC1; p=none; rua=mailto:sec@example.com'
  );
  const [passwordCandidate, setPasswordCandidate] = useState('Winter2024!');
  const [hashInput, setHashInput] = useState(
    '$2b$12$examplebcryptsalt000000000000000000000000000000000000'
  );
  const [mobileManifest, setMobileManifest] = useState(
    '<application\n  android:debuggable="true"\n  android:allowBackup="true"\n  android:usesCleartextTraffic="true"\n  android:networkSecurityConfig="@xml/network_security_config" />'
  );
  const [cloudPolicy, setCloudPolicy] = useState(
    '{\n  "Version": "2012-10-17",\n  "Statement": [{"Effect": "Allow", "Action": "*", "Resource": "*"}],\n  "bucketAcl": "public-read",\n  "imds": "v1"\n}'
  );
  const [containerSpec, setContainerSpec] = useState(
    'FROM python:latest\nUSER root\nADD http://example.invalid/agent.tar.gz /app/\n# k8s: privileged: true\n# mount: /var/run/docker.sock'
  );
  const [sbomText, setSbomText] = useState(
    'flask==2.0.1\npyyaml==5.3.1\nurllib3==1.26.5\nrequests==2.31.0'
  );
  const [appCodeText, setAppCodeText] = useState(
    'import subprocess\nsubprocess.run(user_cmd, shell=True)\nresult = eval(raw_payload)\nflask==2.0.1'
  );
  const [secretText, setSecretText] = useState(
    'AWS_ACCESS_KEY_ID="AKIAIOSFODNN7EXAMPLE"\nGITHUB_TOKEN="ghp_example1234567890abcdefghijklmnop"\nJWT_SECRET="hardcoded-dev-secret-value-99"'
  );
  const [payloadProbe, setPayloadProbe] = useState(
    "SELECT * FROM users WHERE id='1' OR '1'='1' -- canary\n<script>alert(1)</script>\n../../etc/passwd"
  );
  const [cveBanner, setCveBanner] = useState(
    'OpenSSH 8.9p1 / Apache 2.4.57 / app-server v1.2.3'
  );
  const [selectedSample, setSelectedSample] = useState('sample-beacon-sim.elf');
  const [uploadedFilePayload, setUploadedFilePayload] = useState<{
    name: string;
    b64: string;
  } | null>(null);
  const [reverseLang, setReverseLang] = useState<'c' | 'cpp' | 'asm'>('c');
  const [reverseCode, setReverseCode] = useState<string>(
    languageSamples?.c ||
      '#include <stdio.h>\nint main(void) {\n    printf("BLACK TIGER Reverse Lab\\n");\n    return 0;\n}\n'
  );
  const [datasetKey, setDatasetKey] = useState<'cloudtrail' | 'okta' | 'k8s' | 'nginx'>('cloudtrail');
  const [datasetText, setDatasetText] = useState<string>(ENTERPRISE_PRESET_PREVIEWS.cloudtrail.sample);
  const [forensicLogText, setForensicLogText] = useState(
    '2026-12-09T08:01:12Z sshd Failed password for invalid user admin from 198.51.100.42 port 51204\n2026-12-09T08:01:15Z sshd Failed password for root from 198.51.100.42 port 51209\n2026-12-09T08:02:01Z nginx GET /admin/login 401 203.0.113.17'
  );
  const [dlpText, setDlpText] = useState(
    'Customer billing export: email=alice@corp.example card=4111-1111-1111-1111 ssn=123-45-6789\nDeploy log: AWS_KEY=AKIAIOSFODNN7EXAMPLE GH=ghp_example1234567890abcdefghijklmnop'
  );
  const [cryptoConfig, setCryptoConfig] = useState(
    'tls_min=TLSv1.2; hash=SHA256; legacy_token_hash=MD5; cipher_fallback=AES-128-ECB'
  );

  const runPrimary = async (
    toolId: string,
    target?: string,
    scopeId?: string | null,
    params?: Record<string, unknown>
  ) => {
    const res = await onExecuteTool(toolId, target, scopeId, params);
    if (res) setResult(res);
  };

  const runSecondary = async (
    toolId: string,
    target?: string,
    scopeId?: string | null,
    params?: Record<string, unknown>
  ) => {
    const res = await onExecuteTool(toolId, target, scopeId, params);
    if (res) setSecondaryResult(res);
  };

  const renderScopeBar = () => (
    <div className="grid grid-cols-1 md:grid-cols-12 gap-3 text-xs">
      <div className="md:col-span-6">
        <label className="block text-zinc-400 mb-1">Target Host / URL / Domain</label>
        <input
          type="text"
          value={targetUrl}
          onChange={(e) => setTargetUrl(e.target.value)}
          className="w-full rounded-lg border border-zinc-800 bg-[#090b10] px-3 py-2 font-mono text-xs text-white"
        />
      </div>
      <div className="md:col-span-6">
        <label className="block text-zinc-400 mb-1">Active Authorization Scope (Backend Enforced)</label>
        <select
          value={selectedScopeId}
          onChange={(e) => setSelectedScopeId(e.target.value)}
          className="w-full rounded-lg border border-zinc-800 bg-[#090b10] px-3 py-2 font-mono text-xs text-white"
        >
          <option value="">-- Unscoped (Verify Policy Block) --</option>
          {scopes.map((s) => (
            <option key={s.id} value={s.id}>
              {s.id} ({s.status}) — {s.name}
            </option>
          ))}
        </select>
      </div>
    </div>
  );

  const renderStructuredResult = (payload: Record<string, unknown> | null, title: string) => {
    if (!payload) return null;
    const data = (payload.data as Record<string, unknown> | undefined) || payload;
    const summary = typeof payload.summary === 'string' ? payload.summary : null;
    const createdFindings = Array.isArray(payload.createdFindings)
      ? (payload.createdFindings as Array<Record<string, unknown>>)
      : [];

    // Extract common structured shapes cleanly
    const mitreHits = Array.isArray(data.mitreAttackMappings)
      ? (data.mitreAttackMappings as Array<Record<string, unknown>>)
      : [];
    const anomalies = Array.isArray(data.anomalies)
      ? (data.anomalies as Array<Record<string, unknown>>)
      : [];
    const topIps = Array.isArray(data.topSourceIps)
      ? (data.topSourceIps as Array<Record<string, unknown>>)
      : [];
    const dlpFindings = Array.isArray(data.findings)
      ? (data.findings as Array<Record<string, unknown>>)
      : [];
    const issues = Array.isArray(data.issues)
      ? (data.issues as Array<Record<string, unknown>>)
      : [];
    const checks = Array.isArray(data.checks)
      ? (data.checks as Array<Record<string, unknown>>)
      : [];
    const listeners = Array.isArray(data.listeners)
      ? (data.listeners as Array<Record<string, unknown>>)
      : [];
    const detections = Array.isArray(data.detections)
      ? (data.detections as Array<Record<string, unknown>>)
      : [];
    const advisories = Array.isArray(data.advisories)
      ? (data.advisories as Array<Record<string, unknown>>)
      : [];
    const hashCandidates = Array.isArray(data.candidates)
      ? (data.candidates as Array<Record<string, unknown>>)
      : [];
    const resolvedRecords = Array.isArray(data.resolvedRecords)
      ? (data.resolvedRecords as Array<Record<string, unknown>>)
      : [];
    const missingHeaders = Array.isArray(data.missingHeaders)
      ? (data.missingHeaders as string[])
      : null;
    const observedHeaders =
      data.observedHeaders && typeof data.observedHeaders === 'object'
        ? (data.observedHeaders as Record<string, string>)
        : null;
    const weaknesses = Array.isArray(data.weaknesses)
      ? (data.weaknesses as Array<Record<string, unknown>>)
      : [];
    const mitreSandbox = Array.isArray(data.mitreTechniques)
      ? (data.mitreTechniques as string[])
      : [];
    const disasmLines = Array.isArray(data.disassemblyPreview)
      ? (data.disassemblyPreview as string[])
      : [];
    const elfHeaders = Array.isArray(data.elfHeadersPreview)
      ? (data.elfHeadersPreview as string[])
      : [];

    return (
      <div className={`rounded-xl border ${accentBorder} bg-[#0d1017] p-4 space-y-3`}>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="font-display text-sm font-bold text-white">{title}</div>
          <button
            type="button"
            onClick={() => setShowRawJson((v) => !v)}
            className="text-[11px] font-mono text-zinc-400 hover:text-white cursor-pointer"
          >
            {showRawJson ? 'Hide Raw JSON' : 'Show Raw JSON'}
          </button>
        </div>

        {summary && (
          <div className="rounded-lg border border-emerald-500/25 bg-emerald-950/20 px-3 py-2 text-xs text-emerald-200 font-mono">
            {summary}
          </div>
        )}

        {/* Native C Binary Scanner Metrics */}
        {typeof data.nativeEngine === 'string' && Boolean(data.metrics) && typeof data.metrics === 'object' && (
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5 text-xs">
            {(() => {
              const m = data.metrics as Record<string, number>;
              return (
                <>
                  <div className="rounded-lg border border-zinc-800 bg-[#090b10] p-2.5">
                    <div className="text-[11px] text-zinc-400">Compiled Engine</div>
                    <div className="mt-1 font-mono font-semibold text-emerald-300 truncate">{String(data.nativeEngine)}</div>
                  </div>
                  <div className="rounded-lg border border-zinc-800 bg-[#090b10] p-2.5">
                    <div className="text-[11px] text-zinc-400">Bytes Scanned</div>
                    <div className="mt-1 font-mono font-bold text-white tabular-nums">{m.bytes ?? 0}</div>
                  </div>
                  <div className="rounded-lg border border-zinc-800 bg-[#090b10] p-2.5">
                    <div className="text-[11px] text-zinc-400">Shannon Entropy</div>
                    <div className="mt-1 font-mono font-bold text-amber-300 tabular-nums">{m.entropy ?? 0} / 8.0</div>
                  </div>
                  <div className="rounded-lg border border-zinc-800 bg-[#090b10] p-2.5">
                    <div className="text-[11px] text-zinc-400">Printable ASCII</div>
                    <div className="mt-1 font-mono font-bold text-white tabular-nums">{m.asciiCount ?? 0}</div>
                  </div>
                  <div className="rounded-lg border border-zinc-800 bg-[#090b10] p-2.5">
                    <div className="text-[11px] text-zinc-400">Packed Suspect</div>
                    <div className={`mt-1 font-mono font-bold ${data.packedOrEncryptedSuspect ? 'text-rose-400' : 'text-emerald-400'}`}>
                      {data.packedOrEncryptedSuspect ? 'YES (>=6.8)' : 'Clean'}
                    </div>
                  </div>
                </>
              );
            })()}
          </div>
        )}

        {/* Static Binary Inspector Cards */}
        {typeof data.sha256 === 'string' && (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5 text-xs">
            <div className="rounded-lg border border-zinc-800 bg-[#090b10] p-2.5">
              <div className="text-[11px] text-zinc-400">Format & Size</div>
              <div className="mt-1 font-semibold text-white">{String(data.detectedFormat)}</div>
              <div className="font-mono text-[11px] text-zinc-400">{String(data.sizeBytes)} bytes</div>
            </div>
            <div className="rounded-lg border border-zinc-800 bg-[#090b10] p-2.5">
              <div className="text-[11px] text-zinc-400">Entropy & Magic</div>
              <div className="mt-1 font-mono font-bold text-amber-300">{String(data.entropy)} / 8.0</div>
              <div className="font-mono text-[11px] text-zinc-400 truncate">0x{String(data.magicHex)}</div>
            </div>
            <div className="sm:col-span-2 rounded-lg border border-zinc-800 bg-[#090b10] p-2.5">
              <div className="text-[11px] text-zinc-400">SHA-256 Digest</div>
              <div className="mt-1 font-mono text-[11px] text-emerald-300 break-all">{String(data.sha256)}</div>
            </div>
          </div>
        )}

        {/* Extracted Strings */}
        {Array.isArray(data.extractedStrings) && (data.extractedStrings as string[]).length > 0 && (
          <div className="rounded-lg border border-zinc-800 bg-[#090b10] p-3 text-xs space-y-1.5">
            <div className="font-semibold text-zinc-200">
              Extracted ASCII Strings ({(data.extractedStrings as string[]).length})
            </div>
            <div className="flex flex-wrap gap-1.5 font-mono text-[11px]">
              {(data.extractedStrings as string[]).map((s, idx) => (
                <span key={idx} className="rounded border border-zinc-800 bg-black/50 px-2 py-0.5 text-zinc-300">
                  {s}
                </span>
              ))}
            </div>
          </div>
        )}

        {/* Enterprise Analytics Scoreboard */}
        {typeof data.enterpriseRiskScore === 'number' && (
          <div className="space-y-3">
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 text-xs">
              <div className="rounded-lg border border-zinc-800 bg-[#090b10] p-3">
                <div className="text-zinc-400">Enterprise Risk Score</div>
                <div className={`mt-1 font-display text-lg font-bold tabular-nums ${Number(data.enterpriseRiskScore) >= 60 ? 'text-rose-400' : 'text-amber-300'}`}>
                  {String(data.enterpriseRiskScore)} / 100
                </div>
              </div>
              <div className="rounded-lg border border-zinc-800 bg-[#090b10] p-3">
                <div className="text-zinc-400">Records Analyzed</div>
                <div className="mt-1 font-display text-lg font-bold text-white tabular-nums">{String(data.recordsAnalyzed)}</div>
              </div>
              <div className="rounded-lg border border-zinc-800 bg-[#090b10] p-3">
                <div className="text-zinc-400">High-Risk Alerts</div>
                <div className="mt-1 font-display text-lg font-bold text-orange-400 tabular-nums">{String(data.highRiskEvents)}</div>
              </div>
              <div className="rounded-lg border border-zinc-800 bg-[#090b10] p-3">
                <div className="text-zinc-400">MITRE ATT&CK Hits</div>
                <div className="mt-1 font-display text-lg font-bold text-red-400 tabular-nums">{mitreHits.length}</div>
              </div>
            </div>

            {mitreHits.length > 0 && (
              <div className="space-y-1.5 text-xs">
                <div className="font-semibold text-zinc-200">Correlated MITRE ATT&CK Techniques</div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                  {mitreHits.map((m, idx) => (
                    <div key={idx} className="rounded-lg border border-red-500/25 bg-[#090b10] p-2.5 space-y-1">
                      <div className="flex items-center justify-between font-mono text-[11px]">
                        <span className="font-bold text-red-300">{String(m.id)} · {String(m.tactic)}</span>
                        <span className="text-zinc-500">Line {String(m.sampleLine)}</span>
                      </div>
                      <div className="font-medium text-white">{String(m.name)}</div>
                      <div className="text-[11px] text-emerald-300">Mitigation: {String(m.mitigation)}</div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {topIps.length > 0 && (
              <div className="rounded-lg border border-zinc-800 bg-[#090b10] p-3 text-xs">
                <div className="font-semibold text-zinc-200 mb-1.5">Top Source IP Addresses</div>
                <div className="flex flex-wrap gap-2 font-mono text-[11px]">
                  {topIps.map((ip, idx) => (
                    <span key={idx} className="rounded border border-zinc-800 bg-black/50 px-2.5 py-1 text-zinc-200">
                      {String(ip.ip)} ({String(ip.events)}x)
                    </span>
                  ))}
                </div>
              </div>
            )}

            {anomalies.length > 0 && (
              <div className="space-y-1.5 text-xs">
                <div className="font-semibold text-zinc-200">Flagged Telemetry Events ({anomalies.length})</div>
                <div className="max-h-48 overflow-y-auto space-y-1.5">
                  {anomalies.map((an, idx) => (
                    <div key={idx} className="rounded border border-zinc-800 bg-[#090b10] p-2 font-mono text-[11px]">
                      <div className="flex items-center justify-between text-zinc-400">
                        <span>Line {String(an.line)} · {(an.techniques as string[])?.join(', ')}</span>
                        <span className={an.severity === 'critical' ? 'text-rose-400 uppercase' : 'text-amber-300 uppercase'}>
                          {String(an.severity)}
                        </span>
                      </div>
                      <div className="text-zinc-200 truncate mt-0.5">{String(an.preview)}</div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {/* Enterprise DLP Findings */}
        {dlpFindings.length > 0 && (
          <div className="space-y-2 text-xs">
            <div className="font-semibold text-zinc-200">DLP & Sensitive PII Classifications ({dlpFindings.length})</div>
            {dlpFindings.map((f, idx) => (
              <div key={idx} className="rounded-lg border border-amber-500/30 bg-amber-950/15 p-2.5 space-y-1">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-white">{String(f.type)} ({String(f.occurrences)}x)</span>
                  <span className="font-mono text-[11px] uppercase text-rose-300">{String(f.severity)} · {String(f.complianceControl)}</span>
                </div>
                <div className="font-mono text-[11px] text-zinc-400">Sample: {String(f.maskedSample)}</div>
                <div className="text-[11px] text-emerald-300">{String(f.recommendation)}</div>
              </div>
            ))}
          </div>
        )}

        {/* Missing HTTP Headers / TLS */}
        {missingHeaders && (
          <div className="space-y-2 text-xs">
            <div className="grid grid-cols-2 sm:grid-cols-5 gap-2">
              {[
                'strict-transport-security',
                'content-security-policy',
                'x-frame-options',
                'x-content-type-options',
                'referrer-policy',
              ].map((hdr) => {
                const isMissing = missingHeaders.includes(hdr);
                return (
                  <div
                    key={hdr}
                    className={`rounded-lg border p-2 font-mono text-[11px] ${
                      isMissing
                        ? 'border-amber-500/35 bg-amber-950/20 text-amber-300'
                        : 'border-emerald-500/35 bg-emerald-950/20 text-emerald-300'
                    }`}
                  >
                    <div className="truncate font-semibold">{hdr}</div>
                    <div>{isMissing ? 'MISSING' : 'PRESENT'}</div>
                  </div>
                );
              })}
            </div>
            {observedHeaders && Object.keys(observedHeaders).length > 0 && (
              <div className="rounded-lg border border-zinc-800 bg-[#090b10] p-2.5 max-h-40 overflow-y-auto font-mono text-[11px]">
                {Object.entries(observedHeaders).map(([k, v]) => (
                  <div key={k} className="flex gap-2">
                    <span className="text-zinc-400 shrink-0">{k}:</span>
                    <span className="text-zinc-200 break-all">{v}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {typeof data.cipher === 'string' && (
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
            <div className="rounded-lg border border-zinc-800 bg-[#090b10] p-2.5">
              <div className="text-[11px] text-zinc-400">Protocol</div>
              <div className="mt-1 font-mono font-bold text-emerald-300">{String(data.protocol)}</div>
            </div>
            <div className="rounded-lg border border-zinc-800 bg-[#090b10] p-2.5">
              <div className="text-[11px] text-zinc-400">Cipher Suite</div>
              <div className="mt-1 font-mono text-white truncate">{String(data.cipher)} ({String(data.cipherBits)}b)</div>
            </div>
            <div className="rounded-lg border border-zinc-800 bg-[#090b10] p-2.5">
              <div className="text-[11px] text-zinc-400">Issuer</div>
              <div className="mt-1 text-zinc-200 truncate">{String(data.issuerCN || 'Verified CA')}</div>
            </div>
            <div className="rounded-lg border border-zinc-800 bg-[#090b10] p-2.5">
              <div className="text-[11px] text-zinc-400">Expires</div>
              <div className="mt-1 font-mono text-[11px] text-zinc-200 truncate">{String(data.notAfter || 'N/A')}</div>
            </div>
          </div>
        )}

        {/* DNS Resolved Records */}
        {resolvedRecords.length > 0 && (
          <div className="rounded-lg border border-zinc-800 bg-[#090b10] p-3 text-xs space-y-1.5">
            <div className="font-semibold text-zinc-200">Resolved Host Records ({resolvedRecords.length})</div>
            {resolvedRecords.map((rec, idx) => (
              <div key={idx} className="flex items-center justify-between font-mono text-[11px] border-b border-zinc-800/60 pb-1 last:border-b-0">
                <span className="text-white">{String(rec.hostname)}</span>
                <span className="text-emerald-300">{(rec.addresses as string[])?.join(', ')}</span>
              </div>
            ))}
          </div>
        )}

        {/* Listening Sockets Table */}
        {listeners.length > 0 && (
          <div className="overflow-x-auto max-h-56 rounded-lg border border-zinc-800 bg-[#090b10] p-2.5">
            <table className="w-full text-left text-[11px] font-mono">
              <thead>
                <tr className="border-b border-zinc-800 text-zinc-400">
                  <th className="py-1.5 pr-3">Proto</th>
                  <th className="py-1.5 pr-3">Local Socket</th>
                  <th className="py-1.5 pr-3">State</th>
                  <th className="py-1.5">Exposure</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-800/60">
                {listeners.slice(0, 20).map((ln, idx) => (
                  <tr key={idx}>
                    <td className="py-1.5 pr-3 text-zinc-300">{String(ln.protocol)}</td>
                    <td className="py-1.5 pr-3 text-white">{String(ln.localAddress)}:{String(ln.localPort)}</td>
                    <td className="py-1.5 pr-3 text-zinc-400">{String(ln.state)}</td>
                    <td className={ln.wildcardExposed ? 'py-1.5 text-amber-300' : 'py-1.5 text-emerald-400'}>
                      {ln.wildcardExposed ? 'Wildcard (0.0.0.0)' : 'Loopback / Bound'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {/* Generic Issues / Checks / Advisories / Detections / Hash Candidates */}
        {(issues.length > 0 || checks.length > 0 || advisories.length > 0 || detections.length > 0 || hashCandidates.length > 0 || weaknesses.length > 0) && (
          <div className="space-y-2 text-xs">
            {[...issues, ...checks].map((it, idx) => (
              <div key={idx} className="rounded-lg border border-zinc-800 bg-[#090b10] p-2.5 flex items-start justify-between gap-3">
                <div>
                  <div className="font-semibold text-white">{String(it.title || it.issue)}</div>
                  <div className="text-zinc-400 mt-0.5">{String(it.detail || '')}</div>
                </div>
                {Boolean(it.severity) && (
                  <span className="font-mono text-[10px] uppercase text-amber-300 shrink-0">{String(it.severity)}</span>
                )}
              </div>
            ))}
            {advisories.map((adv, idx) => (
              <div key={idx} className="rounded-lg border border-red-500/25 bg-[#090b10] p-2.5 space-y-1">
                <div className="flex items-center justify-between font-mono">
                  <span className="font-bold text-white">{String(adv.service)} · {String(adv.cve)}</span>
                  <span className="text-amber-300">CVSS {String(adv.cvss)}</span>
                </div>
                <div className="text-emerald-300">{String(adv.status)}</div>
              </div>
            ))}
            {detections.map((d, idx) => (
              <div key={idx} className="rounded-lg border border-emerald-500/30 bg-[#090b10] p-2.5 space-y-1">
                <div className="font-mono font-bold text-emerald-300">{String(d.rule)} — MATCHED</div>
                <div className="text-zinc-300">{String(d.mitigation)}</div>
              </div>
            ))}
            {hashCandidates.map((c, idx) => (
              <div key={idx} className="rounded-lg border border-zinc-800 bg-[#090b10] p-2.5 space-y-1">
                <div className="flex items-center justify-between">
                  <span className="font-display font-bold text-white">{String(c.algorithm)}</span>
                  <span className="font-mono text-[11px] text-amber-300">{String(c.strength)}</span>
                </div>
                <div className="text-zinc-400">{String(c.note)}</div>
              </div>
            ))}
            {weaknesses.map((w, idx) => (
              <div key={idx} className="rounded-lg border border-amber-500/30 bg-[#090b10] p-2.5 space-y-1">
                <div className="font-semibold text-white">{String(w.algorithm)} — {String(w.risk)}</div>
                <div className="text-emerald-300">{String(w.recommendation)}</div>
              </div>
            ))}
          </div>
        )}

        {/* Sandbox MITRE & Syscalls */}
        {mitreSandbox.length > 0 && (
          <div className="rounded-lg border border-red-500/25 bg-[#090b10] p-3 text-xs space-y-2">
            <div className="font-semibold text-red-300">Isolated Sandbox Behavioral Telemetry</div>
            <div className="flex flex-wrap gap-1.5 font-mono text-[11px]">
              {mitreSandbox.map((t, i) => (
                <span key={i} className="rounded border border-red-500/35 bg-red-950/30 px-2 py-0.5 text-red-200">{t}</span>
              ))}
            </div>
            {Array.isArray(data.syscalls) && (
              <div className="font-mono text-[11px] text-zinc-300">
                Syscalls: {(data.syscalls as string[]).join(' · ')}
              </div>
            )}
          </div>
        )}

        {/* Reverse Disassembly & ELF checksec */}
        {disasmLines.length > 0 && (
          <div className="space-y-1 text-xs">
            <div className="font-semibold text-zinc-200">Intel Disassembly (`objdump -d -M intel`)</div>
            <pre className="rounded-lg border border-zinc-800 bg-[#07090e] p-2.5 font-mono text-[11px] text-zinc-300 overflow-x-auto max-h-52">
              {disasmLines.join('\n')}
            </pre>
          </div>
        )}
        {elfHeaders.length > 0 && (
          <div className="space-y-1 text-xs">
            <div className="font-semibold text-zinc-200">ELF Headers (`readelf -h -S`)</div>
            <pre className="rounded-lg border border-zinc-800 bg-[#07090e] p-2.5 font-mono text-[11px] text-zinc-400 overflow-x-auto max-h-44">
              {elfHeaders.join('\n')}
            </pre>
          </div>
        )}

        {createdFindings.length > 0 && (
          <div className="text-[11px] font-mono text-zinc-400">
            Persisted {createdFindings.length} finding(s) to Vulnerability Center & SQLite.
          </div>
        )}

        {showRawJson && (
          <pre className="overflow-x-auto rounded-lg border border-zinc-800 bg-[#07090e] p-3 font-mono text-[11px] text-zinc-300 max-h-64">
            {JSON.stringify(payload, null, 2)}
          </pre>
        )}
      </div>
    );
  };

  // =========================================================================
  // 1. WEB SECURITY / WEB HACKING
  // =========================================================================
  if (section === 'web-security') {
    return (
      <div className="space-y-5">
        <div className={`rounded-xl border ${accentBorder} bg-[#0d1017] p-5 flex flex-col md:flex-row md:items-center justify-between gap-4`}>
          <div className="flex items-start gap-3">
            <Globe className={`w-7 h-7 shrink-0 mt-0.5 ${accentText}`} />
            <div>
              <h2 className="font-display text-xl font-bold text-white">
                {isSecurity ? 'Web Security Posture' : 'Web Hacking & Recon Workbench'}
              </h2>
              <p className="text-xs text-zinc-400 mt-0.5">
                Inspect HTTP security headers (HSTS/CSP), TLS handshake ciphers, authorized subdomains, and edge WAF canary triggers under the SSRF Guard & Scope Gate.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => onOpenSection('scopes')}
            className="rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-1.5 text-xs text-zinc-200 hover:text-white cursor-pointer shrink-0"
          >
            Manage Scopes
          </button>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <div className="lg:col-span-7 rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-4">
            {renderScopeBar()}
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                disabled={busyAction !== null}
                onClick={() => void runPrimary('web.passive_headers', targetUrl, selectedScopeId || null)}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold cursor-pointer disabled:opacity-50 ${accentBtn}`}
              >
                <Play className="w-3.5 h-3.5" />
                <span>Audit HTTP Headers</span>
              </button>
              <button
                type="button"
                disabled={busyAction !== null}
                onClick={() => void runPrimary('ssl.tls_inspector', targetUrl, selectedScopeId || null)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-900 px-3.5 py-2 text-xs font-medium text-zinc-200 hover:text-white cursor-pointer"
              >
                <Lock className="w-3.5 h-3.5" />
                <span>TLS Handshake & Cert</span>
              </button>
              <button
                type="button"
                disabled={busyAction !== null}
                onClick={() => void runPrimary('dns.recon_audit', targetUrl, selectedScopeId || null)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-900 px-3.5 py-2 text-xs font-medium text-zinc-200 hover:text-white cursor-pointer"
              >
                <Globe className="w-3.5 h-3.5" />
                <span>Subdomain & DNS Audit</span>
              </button>
            </div>
          </div>

          <div className="lg:col-span-5 rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-2.5 text-xs">
            <h3 className="font-display text-sm font-semibold text-white">WAF / Input Filter Canary Check</h3>
            <textarea
              rows={3}
              value={payloadProbe}
              onChange={(e) => setPayloadProbe(e.target.value)}
              className="w-full rounded-lg border border-zinc-800 bg-[#090b10] p-2.5 font-mono text-xs text-zinc-200"
            />
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={() =>
                void runSecondary('payload.detection_lab', 'waf-canary', null, {
                  probeText: payloadProbe,
                })
              }
              className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-1.5 text-xs font-medium text-zinc-200 hover:text-white cursor-pointer"
            >
              <ScanSearch className="w-3.5 h-3.5" />
              <span>Verify Detection Coverage</span>
            </button>
          </div>
        </div>

        {renderStructuredResult(result, 'Web & TLS Assessment Results')}
        {renderStructuredResult(secondaryResult, 'WAF Canary Rule Verification')}
      </div>
    );
  }

  // =========================================================================
  // 2. NETWORK SECURITY / NETWORK HACKING
  // =========================================================================
  if (section === 'network-security') {
    return (
      <div className="space-y-5">
        <div className={`rounded-xl border ${accentBorder} bg-[#0d1017] p-5 flex flex-col md:flex-row md:items-center justify-between gap-4`}>
          <div className="flex items-start gap-3">
            <Network className={`w-7 h-7 shrink-0 mt-0.5 ${accentText}`} />
            <div>
              <h2 className="font-display text-xl font-bold text-white">
                {isSecurity ? 'Network Security & Socket Exposure' : 'Network Hacking & Node Discovery'}
              </h2>
              <p className="text-xs text-zinc-400 mt-0.5">
                Perform scope-authorized infrastructure resolution, inspect live kernel listening sockets (`/proc/net/tcp`), and correlate external gateway logs.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => onOpenSection('scopes')}
            className="rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-1.5 text-xs text-zinc-200 hover:text-white cursor-pointer"
          >
            Authorization Scopes
          </button>
        </div>

        <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-4">
          {renderScopeBar()}
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={() => void runPrimary('network.scope_discovery', targetUrl, selectedScopeId || null)}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold cursor-pointer ${accentBtn}`}
            >
              <Network className="w-3.5 h-3.5" />
              <span>Authorized Node Discovery</span>
            </button>
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={() => void runPrimary('system.port_baseline', 'localhost')}
              className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-900 px-3.5 py-2 text-xs font-medium text-zinc-200 hover:text-white cursor-pointer"
            >
              <Activity className="w-3.5 h-3.5" />
              <span>Kernel Listening Socket Baseline</span>
            </button>
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={() =>
                void runSecondary('enterprise.data_analyze', 'nginx', null, {
                  datasetName: 'nginx',
                  datasetText: ENTERPRISE_PRESET_PREVIEWS.nginx.sample,
                })
              }
              className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-900 px-3.5 py-2 text-xs font-medium text-zinc-200 hover:text-white cursor-pointer"
            >
              <Building2 className="w-3.5 h-3.5" />
              <span>Analyze Edge Gateway Stream</span>
            </button>
          </div>
        </div>

        {renderStructuredResult(result, 'Network & Socket Discovery Output')}
        {renderStructuredResult(secondaryResult, 'Edge Gateway Telemetry Analysis')}
      </div>
    );
  }

  // =========================================================================
  // 3. API SECURITY / API HACKING
  // =========================================================================
  if (section === 'api-security') {
    return (
      <div className="space-y-5">
        <div className={`rounded-xl border ${accentBorder} bg-[#0d1017] p-5 flex items-start gap-3`}>
          <Layers className={`w-7 h-7 shrink-0 mt-0.5 ${accentText}`} />
          <div>
            <h2 className="font-display text-xl font-bold text-white">
              {isSecurity ? 'API Contract & Schema Security' : 'API Hacking & Auth Audit Lab'}
            </h2>
            <p className="text-xs text-zinc-400 mt-0.5">
              Audit OpenAPI/REST contracts for missing `securitySchemes`, cleartext HTTP servers, and BOLA risks, plus inspect Bearer/JWT tokens for `alg:none`.
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-3 text-xs">
            <div className="flex items-center justify-between">
              <h3 className="font-display text-sm font-bold text-white">OpenAPI / REST Spec Auditor</h3>
              <span className="font-mono text-[11px] text-zinc-500">api.spec_audit</span>
            </div>
            <textarea
              rows={7}
              value={apiSpecInput}
              onChange={(e) => setApiSpecInput(e.target.value)}
              className="w-full rounded-lg border border-zinc-800 bg-[#090b10] p-3 font-mono text-xs text-zinc-200"
            />
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={() =>
                void runPrimary('api.spec_audit', 'submitted-openapi-spec', null, {
                  specContent: apiSpecInput,
                })
              }
              className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold cursor-pointer ${accentBtn}`}
            >
              <Play className="w-3.5 h-3.5" />
              <span>Analyze API Contract</span>
            </button>
          </div>

          <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-3 text-xs">
            <div className="flex items-center justify-between">
              <h3 className="font-display text-sm font-bold text-white">JWT / OAuth2 Bearer Inspector</h3>
              <span className="font-mono text-[11px] text-zinc-500">protocol.header_audit</span>
            </div>
            <textarea
              rows={5}
              value={jwtInput}
              onChange={(e) => setJwtInput(e.target.value)}
              className="w-full rounded-lg border border-zinc-800 bg-[#090b10] p-3 font-mono text-xs text-zinc-200"
            />
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                disabled={busyAction !== null}
                onClick={() =>
                  void runSecondary('protocol.header_audit', 'api-jwt-token', null, {
                    protocolInput: jwtInput,
                  })
                }
                className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-zinc-800 cursor-pointer"
              >
                <KeyRound className="w-3.5 h-3.5" />
                <span>Inspect JWT Header</span>
              </button>
              <button
                type="button"
                disabled={busyAction !== null}
                onClick={() => void runSecondary('ssl.tls_inspector', targetUrl, selectedScopeId || null)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-2 text-xs text-zinc-300 hover:text-white cursor-pointer"
              >
                <Lock className="w-3.5 h-3.5" />
                <span>Check API TLS</span>
              </button>
            </div>
          </div>
        </div>

        {renderStructuredResult(result, 'API Contract Audit Findings')}
        {renderStructuredResult(secondaryResult, 'JWT / TLS Inspection Results')}
      </div>
    );
  }

  // =========================================================================
  // 4. WIRELESS HACKING
  // =========================================================================
  if (section === 'wireless-security') {
    return (
      <div className="space-y-5">
        <div className={`rounded-xl border ${accentBorder} bg-[#0d1017] p-5 flex items-start gap-3`}>
          <Radio className={`w-7 h-7 shrink-0 mt-0.5 ${accentText}`} />
          <div>
            <h2 className="font-display text-xl font-bold text-white">
              Wireless Security & 802.11 Profile Auditor
            </h2>
            <p className="text-xs text-zinc-400 mt-0.5">
              Evaluate SSID security profiles for deprecated WEP/TKIP ciphers, missing Protected Management Frames (802.11w), WPS PIN vulnerabilities, and WPA3 readiness.
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <div className="lg:col-span-7 rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-3 text-xs">
            <div className="flex flex-wrap gap-1.5">
              {[
                { label: 'CorpGuest (Weak PMF/WPS)', val: 'ssid=CorpGuest; encryption=WPA2-PSK; pmf=disabled; wps=enabled' },
                { label: 'Legacy Warehouse (TKIP/WEP)', val: 'ssid=Warehouse-Legacy; encryption=WEP-TKIP; pmf=disabled; wps=enabled' },
                { label: 'Enterprise Zero-Trust (WPA3)', val: 'ssid=Corp-8021X; encryption=WPA3-Enterprise-EAP-TLS; pmf=required; wps=disabled' },
              ].map((p) => (
                <button
                  key={p.label}
                  type="button"
                  onClick={() => setWirelessProfile(p.val)}
                  className="rounded border border-zinc-800 bg-[#090b10] px-2.5 py-1 text-[11px] text-zinc-300 hover:text-white cursor-pointer"
                >
                  {p.label}
                </button>
              ))}
            </div>
            <textarea
              rows={5}
              value={wirelessProfile}
              onChange={(e) => setWirelessProfile(e.target.value)}
              className="w-full rounded-lg border border-zinc-800 bg-[#090b10] p-3 font-mono text-xs text-zinc-200"
            />
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={() =>
                void runPrimary('wireless.audit_profile', 'wlan-profile', null, {
                  profileText: wirelessProfile,
                })
              }
              className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold cursor-pointer ${accentBtn}`}
            >
              <Play className="w-3.5 h-3.5" />
              <span>Audit 802.11 Wireless Profile</span>
            </button>
          </div>

          <div className="lg:col-span-5 rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-2.5 text-xs">
            <h3 className="font-display text-sm font-bold text-white">Enterprise Wireless Hardening Baseline</h3>
            {[
              { k: 'Encryption', v: 'WPA3-SAE (PSK) or WPA3-Enterprise 192-bit (802.1X EAP-TLS)' },
              { k: '802.11w (PMF)', v: 'Required — mitigates deauthentication & disassociation spoofing' },
              { k: 'WPS PIN/PBC', v: 'Disabled permanently across all corporate access points' },
              { k: 'Client Isolation', v: 'Enforced on Guest / IoT VLANs with strict firewall egress ACLs' },
            ].map((row) => (
              <div key={row.k} className="rounded-lg border border-zinc-800 bg-[#090b10] p-2.5">
                <div className="font-semibold text-zinc-200">{row.k}</div>
                <div className="text-zinc-400 mt-0.5">{row.v}</div>
              </div>
            ))}
          </div>
        </div>

        {renderStructuredResult(result, '802.11 Wireless Hardening Audit Output')}
      </div>
    );
  }

  // =========================================================================
  // 5. SOCIAL ENGINEERING & ANTI-SPOOFING
  // =========================================================================
  if (section === 'social-engineering') {
    return (
      <div className="space-y-5">
        <div className={`rounded-xl border ${accentBorder} bg-[#0d1017] p-5 flex items-start gap-3`}>
          <MailWarning className={`w-7 h-7 shrink-0 mt-0.5 ${accentText}`} />
          <div>
            <h2 className="font-display text-xl font-bold text-white">
              Social Engineering & Anti-Spoofing Defense Workbench
            </h2>
            <p className="text-xs text-zinc-400 mt-0.5">
              Audit organizational email authentication (SPF, DKIM, DMARC) and analyze corporate SSO logs for MFA push-fatigue & impossible travel without sending phishing emails.
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-3 text-xs">
            <h3 className="font-display text-sm font-bold text-white">SPF / DMARC Anti-Spoofing Auditor</h3>
            <div className="flex flex-wrap gap-1.5">
              <button
                type="button"
                onClick={() => setSocialDns('v=spf1 ~all\nv=DMARC1; p=none; rua=mailto:sec@example.com')}
                className="rounded border border-zinc-800 bg-[#090b10] px-2 py-1 text-[11px] text-zinc-300 hover:text-white cursor-pointer"
              >
                Weak (p=none ~all)
              </button>
              <button
                type="button"
                onClick={() => setSocialDns('v=spf1 include:_spf.corp.example -all\nv=DMARC1; p=reject; sp=reject; adkim=s; aspf=s')}
                className="rounded border border-zinc-800 bg-[#090b10] px-2 py-1 text-[11px] text-zinc-300 hover:text-white cursor-pointer"
              >
                Strict (p=reject -all)
              </button>
            </div>
            <textarea
              rows={5}
              value={socialDns}
              onChange={(e) => setSocialDns(e.target.value)}
              className="w-full rounded-lg border border-zinc-800 bg-[#090b10] p-3 font-mono text-xs text-zinc-200"
            />
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={() =>
                void runPrimary('phishing.defense_audit', 'corp-email-domain', null, {
                  dnsRecordText: socialDns,
                })
              }
              className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold cursor-pointer ${accentBtn}`}
            >
              <Play className="w-3.5 h-3.5" />
              <span>Audit Email Anti-Spoofing</span>
            </button>
          </div>

          <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-3 text-xs">
            <h3 className="font-display text-sm font-bold text-white">SSO MFA-Fatigue & Pretext Telemetry Hunt</h3>
            <p className="text-zinc-400">
              Correlate corporate Okta/SSO logs to catch repeated MFA push rejections followed by anomalous foreign acceptance (MITRE ATT&CK T1110 / T1621).
            </p>
            <textarea
              rows={4}
              value={ENTERPRISE_PRESET_PREVIEWS.okta.sample}
              readOnly
              className="w-full rounded-lg border border-zinc-800 bg-[#090b10] p-2.5 font-mono text-[11px] text-zinc-300"
            />
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={() =>
                void runSecondary('enterprise.data_analyze', 'okta', null, {
                  datasetName: 'okta',
                  datasetText: ENTERPRISE_PRESET_PREVIEWS.okta.sample,
                })
              }
              className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-zinc-800 cursor-pointer"
            >
              <Building2 className="w-3.5 h-3.5" />
              <span>Hunt Okta MFA Fatigue Stream</span>
            </button>
          </div>
        </div>

        {renderStructuredResult(result, 'Anti-Spoofing DNS Evaluation')}
        {renderStructuredResult(secondaryResult, 'SSO MFA-Fatigue Correlation')}
      </div>
    );
  }

  // =========================================================================
  // 6. PASSWORD SECURITY & HASH AUDIT
  // =========================================================================
  if (section === 'password-audit') {
    return (
      <div className="space-y-5">
        <div className={`rounded-xl border ${accentBorder} bg-[#0d1017] p-5 flex items-start gap-3`}>
          <KeyRound className={`w-7 h-7 shrink-0 mt-0.5 ${accentText}`} />
          <div>
            <h2 className="font-display text-xl font-bold text-white">
              Password Security, NIST 800-63B & Hash Identifier Lab
            </h2>
            <p className="text-xs text-zinc-400 mt-0.5">
              Measure password entropy against NIST 800-63B rules and identify cryptographic hash / KDF formats (Argon2id, bcrypt, SHA-512, MD5/NTLM) locally in Python.
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-3 text-xs">
            <h3 className="font-display text-sm font-bold text-white">Password Entropy & Policy Evaluator</h3>
            <input
              type="text"
              value={passwordCandidate}
              onChange={(e) => setPasswordCandidate(e.target.value)}
              placeholder="Enter synthetic test password..."
              className="w-full rounded-lg border border-zinc-800 bg-[#090b10] px-3 py-2 font-mono text-xs text-white"
            />
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={() =>
                void runPrimary('auth.password_audit', 'password-policy', null, {
                  candidate: passwordCandidate,
                })
              }
              className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold cursor-pointer ${accentBtn}`}
            >
              <Play className="w-3.5 h-3.5" />
              <span>Analyze Entropy & NIST Compliance</span>
            </button>
          </div>

          <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-3 text-xs">
            <h3 className="font-display text-sm font-bold text-white">Cryptographic Hash & KDF Classifier</h3>
            <div className="flex flex-wrap gap-1.5">
              {[
                { label: 'bcrypt', val: '$2b$12$examplebcryptsalt000000000000000000000000000000000000' },
                { label: 'Argon2id', val: '$argon2id$v=19$m=65536,t=3,p=4$c2FsdA$hash' },
                { label: 'SHA-256', val: 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855' },
                { label: 'MD5/NTLM', val: '5d41402abc4b2a76b9719d911017c592' },
              ].map((h) => (
                <button
                  key={h.label}
                  type="button"
                  onClick={() => setHashInput(h.val)}
                  className="rounded border border-zinc-800 bg-[#090b10] px-2 py-1 text-[11px] text-zinc-300 hover:text-white cursor-pointer"
                >
                  {h.label}
                </button>
              ))}
            </div>
            <input
              type="text"
              value={hashInput}
              onChange={(e) => setHashInput(e.target.value)}
              placeholder="Paste hash string..."
              className="w-full rounded-lg border border-zinc-800 bg-[#090b10] px-3 py-2 font-mono text-xs text-white"
            />
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={() =>
                void runSecondary('auth.hash_identify', 'hash-sample', null, {
                  hashValue: hashInput,
                })
              }
              className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-zinc-800 cursor-pointer"
            >
              <KeyRound className="w-3.5 h-3.5" />
              <span>Identify Hash / KDF Format</span>
            </button>
          </div>
        </div>

        {renderStructuredResult(result, 'Password Policy Assessment')}
        {renderStructuredResult(secondaryResult, 'Hash & KDF Identification')}
      </div>
    );
  }

  // =========================================================================
  // 7. MOBILE SECURITY
  // =========================================================================
  if (section === 'mobile-security') {
    return (
      <div className="space-y-5">
        <div className={`rounded-xl border ${accentBorder} bg-[#0d1017] p-5 flex items-start gap-3`}>
          <Smartphone className={`w-7 h-7 shrink-0 mt-0.5 ${accentText}`} />
          <div>
            <h2 className="font-display text-xl font-bold text-white">
              Mobile Application Security & Manifest Auditor
            </h2>
            <p className="text-xs text-zinc-400 mt-0.5">
              Inspect Android `AndroidManifest.xml` and iOS `Info.plist` App Transport Security configurations for debuggable flags, unencrypted ADB backups, and cleartext traffic.
            </p>
          </div>
        </div>

        <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-3 text-xs">
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() =>
                setMobileManifest(
                  '<application android:debuggable="true" android:allowBackup="true" android:usesCleartextTraffic="true" />'
                )
              }
              className="rounded border border-zinc-800 bg-[#090b10] px-2.5 py-1 text-[11px] text-zinc-300 hover:text-white cursor-pointer"
            >
              Android Vulnerable Sample
            </button>
            <button
              type="button"
              onClick={() =>
                setMobileManifest(
                  '<dict><key>NSAppTransportSecurity</key><dict><key>NSAllowsArbitraryLoads</key><true/></dict></dict>'
                )
              }
              className="rounded border border-zinc-800 bg-[#090b10] px-2.5 py-1 text-[11px] text-zinc-300 hover:text-white cursor-pointer"
            >
              iOS ATS Vulnerable Sample
            </button>
            <button
              type="button"
              onClick={() =>
                setMobileManifest(
                  '<application android:debuggable="false" android:allowBackup="false" android:usesCleartextTraffic="false" />'
                )
              }
              className="rounded border border-zinc-800 bg-[#090b10] px-2.5 py-1 text-[11px] text-zinc-300 hover:text-white cursor-pointer"
            >
              Hardened Release Manifest
            </button>
          </div>
          <textarea
            rows={6}
            value={mobileManifest}
            onChange={(e) => setMobileManifest(e.target.value)}
            className="w-full rounded-lg border border-zinc-800 bg-[#090b10] p-3 font-mono text-xs text-zinc-200"
          />
          <button
            type="button"
            disabled={busyAction !== null}
            onClick={() =>
              void runPrimary('mobile.manifest_audit', 'AndroidManifest.xml', null, {
                manifestText: mobileManifest,
              })
            }
            className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold cursor-pointer ${accentBtn}`}
          >
            <Play className="w-3.5 h-3.5" />
            <span>Audit Mobile Manifest</span>
          </button>
        </div>

        {renderStructuredResult(result, 'Mobile Manifest Audit Findings')}
      </div>
    );
  }

  // =========================================================================
  // 8. CLOUD SECURITY & APPLICATION SECURITY
  // =========================================================================
  if (section === 'cloud-security' || section === 'app-security') {
    const isCloud = section === 'cloud-security';
    return (
      <div className="space-y-5">
        <div className={`rounded-xl border ${accentBorder} bg-[#0d1017] p-5 flex items-start gap-3`}>
          {isCloud ? (
            <Cloud className={`w-7 h-7 shrink-0 mt-0.5 ${accentText}`} />
          ) : (
            <Layers className={`w-7 h-7 shrink-0 mt-0.5 ${accentText}`} />
          )}
          <div>
            <h2 className="font-display text-xl font-bold text-white">
              {isCloud
                ? 'Enterprise Cloud IAM, Kubernetes & CloudTrail Security'
                : 'Application Security, SBOM CVEs & Enterprise DLP'}
            </h2>
            <p className="text-xs text-zinc-400 mt-0.5">
              {isCloud
                ? 'Audit multi-cloud IAM policies, Dockerfile/Kubernetes manifests, and real-time CloudTrail/K8s audit logs.'
                : 'Scan application SBOM dependencies, Python SAST execution sinks, leaked repository tokens, and PCI/PII data exposure.'}
            </p>
          </div>
        </div>

        {isCloud ? (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-3 text-xs">
              <h3 className="font-display text-sm font-bold text-white">Cloud IAM & Storage Posture</h3>
              <textarea
                rows={5}
                value={cloudPolicy}
                onChange={(e) => setCloudPolicy(e.target.value)}
                className="w-full rounded-lg border border-zinc-800 bg-[#090b10] p-3 font-mono text-xs text-zinc-200"
              />
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  disabled={busyAction !== null}
                  onClick={() =>
                    void runPrimary('cloud.posture_audit', 'cloud-iam-policy', null, {
                      policyText: cloudPolicy,
                    })
                  }
                  className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold cursor-pointer ${accentBtn}`}
                >
                  <Play className="w-3.5 h-3.5" />
                  <span>Audit Cloud IAM Policy</span>
                </button>
                <button
                  type="button"
                  disabled={busyAction !== null}
                  onClick={() =>
                    void runSecondary('enterprise.data_analyze', 'cloudtrail', null, {
                      datasetName: 'cloudtrail',
                      datasetText: ENTERPRISE_PRESET_PREVIEWS.cloudtrail.sample,
                    })
                  }
                  className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-900 px-3.5 py-2 text-xs font-medium text-white hover:bg-zinc-800 cursor-pointer"
                >
                  <Building2 className="w-3.5 h-3.5" />
                  <span>Analyze CloudTrail Stream</span>
                </button>
              </div>
            </div>

            <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-3 text-xs">
              <h3 className="font-display text-sm font-bold text-white">Container & Kubernetes Hardening</h3>
              <textarea
                rows={5}
                value={containerSpec}
                onChange={(e) => setContainerSpec(e.target.value)}
                className="w-full rounded-lg border border-zinc-800 bg-[#090b10] p-3 font-mono text-xs text-zinc-200"
              />
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  disabled={busyAction !== null}
                  onClick={() =>
                    void runPrimary('container.hardening_audit', 'Dockerfile', null, {
                      manifestText: containerSpec,
                    })
                  }
                  className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-zinc-800 cursor-pointer"
                >
                  <Play className="w-3.5 h-3.5" />
                  <span>Audit Container / K8s Spec</span>
                </button>
                <button
                  type="button"
                  disabled={busyAction !== null}
                  onClick={() =>
                    void runSecondary('enterprise.data_analyze', 'k8s', null, {
                      datasetName: 'k8s',
                      datasetText: ENTERPRISE_PRESET_PREVIEWS.k8s.sample,
                    })
                  }
                  className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-900 px-3.5 py-2 text-xs font-medium text-zinc-200 hover:text-white cursor-pointer"
                >
                  <Building2 className="w-3.5 h-3.5" />
                  <span>Hunt K8s Audit Log</span>
                </button>
              </div>
            </div>
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-3 text-xs">
              <h3 className="font-display text-sm font-bold text-white">SBOM Dependency & Python SAST Scanner</h3>
              <textarea
                rows={4}
                value={sbomText}
                onChange={(e) => setSbomText(e.target.value)}
                className="w-full rounded-lg border border-zinc-800 bg-[#090b10] p-3 font-mono text-xs text-zinc-200"
              />
              <textarea
                rows={3}
                value={appCodeText}
                onChange={(e) => setAppCodeText(e.target.value)}
                className="w-full rounded-lg border border-zinc-800 bg-[#090b10] p-3 font-mono text-xs text-zinc-200"
              />
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  disabled={busyAction !== null}
                  onClick={() =>
                    void runPrimary('vuln.sbom_scanner', 'requirements.txt', null, {
                      sbomText,
                    })
                  }
                  className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold cursor-pointer ${accentBtn}`}
                >
                  <Play className="w-3.5 h-3.5" />
                  <span>Scan SBOM CVEs</span>
                </button>
                <button
                  type="button"
                  disabled={busyAction !== null}
                  onClick={() =>
                    void runPrimary('app.dependency_audit', 'app.py', null, {
                      manifestText: appCodeText,
                    })
                  }
                  className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-900 px-3.5 py-2 text-xs font-medium text-white hover:bg-zinc-800 cursor-pointer"
                >
                  <Code2 className="w-3.5 h-3.5" />
                  <span>Run Python SAST Audit</span>
                </button>
              </div>
            </div>

            <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-3 text-xs">
              <h3 className="font-display text-sm font-bold text-white">Repository Secret & Enterprise DLP Inspector</h3>
              <textarea
                rows={7}
                value={secretText}
                onChange={(e) => setSecretText(e.target.value)}
                className="w-full rounded-lg border border-zinc-800 bg-[#090b10] p-3 font-mono text-xs text-zinc-200"
              />
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  disabled={busyAction !== null}
                  onClick={() =>
                    void runSecondary('secret.repo_scanner', 'config.env', null, {
                      codeText: secretText,
                    })
                  }
                  className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-zinc-800 cursor-pointer"
                >
                  <Lock className="w-3.5 h-3.5" />
                  <span>Scan Leaked Secrets</span>
                </button>
                <button
                  type="button"
                  disabled={busyAction !== null}
                  onClick={() =>
                    void runSecondary('enterprise.dlp_inspect', 'config.env', null, {
                      text: secretText,
                    })
                  }
                  className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-900 px-3.5 py-2 text-xs font-medium text-zinc-200 hover:text-white cursor-pointer"
                >
                  <ShieldCheck className="w-3.5 h-3.5" />
                  <span>Run Enterprise DLP Scan</span>
                </button>
              </div>
            </div>
          </div>
        )}

        {renderStructuredResult(result, isCloud ? 'Cloud & Container Audit Results' : 'SBOM & SAST Results')}
        {renderStructuredResult(secondaryResult, isCloud ? 'Enterprise CloudTrail / K8s Telemetry' : 'Secret & DLP Results')}
      </div>
    );
  }

  // =========================================================================
  // 9. PAYLOAD & DETECTION LAB
  // =========================================================================
  if (section === 'payload-lab') {
    return (
      <div className="space-y-5">
        <div className={`rounded-xl border ${accentBorder} bg-[#0d1017] p-5 flex items-start gap-3`}>
          <FileCode2 className={`w-7 h-7 shrink-0 mt-0.5 ${accentText}`} />
          <div>
            <h2 className="font-display text-xl font-bold text-white">
              Payload Signature & Detection Rule Lab
            </h2>
            <p className="text-xs text-zinc-400 mt-0.5">
              Test benign canary inputs against WAF / SIEM SQLi, XSS, and path-traversal signatures, and verify detection telemetry across edge proxy logs.
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-3 text-xs">
            <h3 className="font-display text-sm font-bold text-white">WAF / Sigma Canary Rule Verifier</h3>
            <textarea
              rows={5}
              value={payloadProbe}
              onChange={(e) => setPayloadProbe(e.target.value)}
              className="w-full rounded-lg border border-zinc-800 bg-[#090b10] p-3 font-mono text-xs text-zinc-200"
            />
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={() =>
                void runPrimary('payload.detection_lab', 'waf-canary', null, {
                  probeText: payloadProbe,
                })
              }
              className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold cursor-pointer ${accentBtn}`}
            >
              <Play className="w-3.5 h-3.5" />
              <span>Run Detection Signature Test</span>
            </button>
          </div>

          <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-3 text-xs">
            <h3 className="font-display text-sm font-bold text-white">Edge Gateway Attack Stream Correlation</h3>
            <textarea
              rows={5}
              value={ENTERPRISE_PRESET_PREVIEWS.nginx.sample}
              readOnly
              className="w-full rounded-lg border border-zinc-800 bg-[#090b10] p-3 font-mono text-[11px] text-zinc-300"
            />
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={() =>
                void runSecondary('enterprise.data_analyze', 'nginx', null, {
                  datasetName: 'nginx',
                  datasetText: ENTERPRISE_PRESET_PREVIEWS.nginx.sample,
                })
              }
              className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-zinc-800 cursor-pointer"
            >
              <Building2 className="w-3.5 h-3.5" />
              <span>Correlate Edge WAF Telemetry</span>
            </button>
          </div>
        </div>

        {renderStructuredResult(result, 'Canary Rule Matches & Mitigations')}
        {renderStructuredResult(secondaryResult, 'Gateway Telemetry Analysis')}
      </div>
    );
  }

  // =========================================================================
  // 10. EXPLOIT & CVE LAB
  // =========================================================================
  if (section === 'exploit-lab') {
    const openFindings = findings.filter((f) => f.status !== 'resolved').slice(0, 5);
    return (
      <div className="space-y-5">
        <div className={`rounded-xl border ${accentBorder} bg-[#0d1017] p-5 flex items-start gap-3`}>
          <FlaskConical className={`w-7 h-7 shrink-0 mt-0.5 ${accentText}`} />
          <div>
            <h2 className="font-display text-xl font-bold text-white">
              Exploit Advisory, CVE Mapper & Patch Lab
            </h2>
            <p className="text-xs text-zinc-400 mt-0.5">
              Map detected service banners to CVSS scores and vendor advisories, inspect open attack paths, and generate rollback-safe remediation plans.
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <div className="lg:col-span-7 rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-3 text-xs">
            <h3 className="font-display text-sm font-bold text-white">Service Banner → CVE Advisory Mapper</h3>
            <div className="flex flex-wrap gap-1.5">
              {[
                'OpenSSH 8.9p1 / Apache 2.4.57 / app-server v1.2.3',
                'OpenSSH 9.3p1 Debian-1',
                'Apache 2.4.57 (Ubuntu)',
              ].map((b) => (
                <button
                  key={b}
                  type="button"
                  onClick={() => setCveBanner(b)}
                  className="rounded border border-zinc-800 bg-[#090b10] px-2 py-1 text-[11px] text-zinc-300 hover:text-white cursor-pointer"
                >
                  {b.split('/')[0]}
                </button>
              ))}
            </div>
            <input
              type="text"
              value={cveBanner}
              onChange={(e) => setCveBanner(e.target.value)}
              className="w-full rounded-lg border border-zinc-800 bg-[#090b10] px-3 py-2 font-mono text-xs text-white"
            />
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={() =>
                void runPrimary('exploit.cve_mapper', cveBanner, null, {
                  serviceBanner: cveBanner,
                })
              }
              className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold cursor-pointer ${accentBtn}`}
            >
              <Play className="w-3.5 h-3.5" />
              <span>Map CVEs & Advisories</span>
            </button>
          </div>

          <div className="lg:col-span-5 rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-2.5 text-xs">
            <h3 className="font-display text-sm font-bold text-white">Open Attack Surface Findings ({openFindings.length})</h3>
            {openFindings.length === 0 ? (
              <div className="text-zinc-400">No open findings queued.</div>
            ) : (
              openFindings.map((f) => (
                <div key={f.id} className="rounded-lg border border-zinc-800 bg-[#090b10] p-2.5 flex items-center justify-between gap-2">
                  <div className="min-w-0">
                    <div className="font-mono text-[10px] text-zinc-400">{f.id} · {f.severity.toUpperCase()}</div>
                    <div className="text-white truncate font-medium">{f.title}</div>
                  </div>
                  <button
                    type="button"
                    disabled={busyAction !== null}
                    onClick={() => void onGeneratePlan(f.id)}
                    className="inline-flex items-center gap-1 rounded border border-zinc-700 bg-zinc-900 px-2.5 py-1 text-[11px] text-zinc-200 hover:text-white cursor-pointer shrink-0"
                  >
                    <Wrench className="w-3 h-3" />
                    <span>Draft Fix</span>
                  </button>
                </div>
              ))
            )}
          </div>
        </div>

        {renderStructuredResult(result, 'CVE Advisory Correlation Output')}
      </div>
    );
  }

  // =========================================================================
  // 11. REVERSE ENGINEERING
  // =========================================================================
  if (section === 'reverse-engineering') {
    return (
      <div className="space-y-5">
        <div className={`rounded-xl border ${accentBorder} bg-[#0d1017] p-5 flex items-start gap-3`}>
          <Cpu className={`w-7 h-7 shrink-0 mt-0.5 ${accentText}`} />
          <div>
            <h2 className="font-display text-xl font-bold text-white">
              Reverse Engineering, ELF Disassembly & Checksec Lab
            </h2>
            <p className="text-xs text-zinc-400 mt-0.5">
              Compile C/C++/Assembly snippets into isolated ELF objects, inspect Intel-syntax disassembly (`objdump`), ELF sections (`readelf`), and NX/PIE/RELRO/Canary protections.
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-3 text-xs">
            <div className="flex items-center justify-between">
              <h3 className="font-display text-sm font-bold text-white">C / C++ / ASM Disassembly & Checksec</h3>
              <select
                value={reverseLang}
                onChange={(e) => {
                  const next = e.target.value as 'c' | 'cpp' | 'asm';
                  setReverseLang(next);
                  if (languageSamples?.[next]) setReverseCode(languageSamples[next]);
                }}
                className="rounded border border-zinc-700 bg-[#090b10] px-2 py-1 font-mono text-xs text-white"
              >
                <option value="c">C (gcc)</option>
                <option value="cpp">C++ (g++)</option>
                <option value="asm">GNU Assembly (as/ld)</option>
              </select>
            </div>
            <textarea
              rows={9}
              value={reverseCode}
              onChange={(e) => setReverseCode(e.target.value)}
              spellCheck={false}
              className="w-full rounded-lg border border-zinc-800 bg-[#090b10] p-3 font-mono text-xs text-zinc-100"
            />
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={async () => {
                const res = await onCompileInspectLanguage(reverseLang, reverseCode);
                if (res) setResult(res);
              }}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold cursor-pointer ${accentBtn}`}
            >
              <Binary className="w-3.5 h-3.5" />
              <span>Compile, Disassemble & Checksec</span>
            </button>
          </div>

          <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-3 text-xs">
            <h3 className="font-display text-sm font-bold text-white">Static ELF / PE Artifact Inspector</h3>
            <select
              value={selectedSample}
              onChange={(e) => setSelectedSample(e.target.value)}
              className="w-full rounded-lg border border-zinc-800 bg-[#090b10] px-3 py-2 font-mono text-xs text-white"
            >
              <option value="sample-beacon-sim.elf">sample-beacon-sim.elf (ELF64)</option>
              <option value="lab-dll-loader.pe">lab-dll-loader.pe (PE32+)</option>
              <option value="lab-script-obf.js">lab-script-obf.js (JS Obfuscated)</option>
            </select>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                disabled={busyAction !== null}
                onClick={() =>
                  void runSecondary('binary.static_inspect', selectedSample, null, {
                    sampleName: selectedSample,
                  })
                }
                className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-2 text-xs font-semibold text-white hover:bg-zinc-800 cursor-pointer"
              >
                <Binary className="w-3.5 h-3.5" />
                <span>Inspect Magic & Strings</span>
              </button>
              <button
                type="button"
                disabled={busyAction !== null}
                onClick={() =>
                  void runSecondary('binary.native_scan', selectedSample, null, {
                    sampleName: selectedSample,
                  })
                }
                className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-500/35 bg-emerald-950/25 px-3 py-2 text-xs font-semibold text-emerald-300 hover:bg-emerald-900/35 cursor-pointer"
              >
                <Code2 className="w-3.5 h-3.5" />
                <span>Run Compiled Native C Scanner</span>
              </button>
            </div>
          </div>
        </div>

        {renderStructuredResult(result, 'ELF Disassembly, Headers & Hardening')}
        {renderStructuredResult(secondaryResult, 'Static Binary & Native C Entropy Scan')}
      </div>
    );
  }

  // =========================================================================
  // 12. BINARY ANALYSIS & MALWARE ANALYSIS
  // =========================================================================
  if (section === 'binary-analysis' || section === 'malware-analysis') {
    const isMalware = section === 'malware-analysis';
    return (
      <div className="space-y-5">
        <div className={`rounded-xl border ${accentBorder} bg-[#0d1017] p-5 flex items-start gap-3`}>
          {isMalware ? (
            <Bug className={`w-7 h-7 shrink-0 mt-0.5 ${accentText}`} />
          ) : (
            <Binary className={`w-7 h-7 shrink-0 mt-0.5 ${accentText}`} />
          )}
          <div>
            <h2 className="font-display text-xl font-bold text-white">
              {isMalware
                ? 'Malware Analysis & Zero-Network Behavioral Sandbox'
                : 'Binary Analysis & Compiled Native C Entropy Engine'}
            </h2>
            <p className="text-xs text-zinc-400 mt-0.5">
              Inspect hashes, magic bytes, printable strings, MITRE ATT&CK sandbox behaviors, and run compiled Native C (`gcc -O2 -fstack-protector-strong`) byte-entropy telemetry.
            </p>
          </div>
        </div>

        <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-4 text-xs">
          <div className="grid grid-cols-1 md:grid-cols-12 gap-3 items-end">
            <div className="md:col-span-6">
              <label className="block text-zinc-400 mb-1">Curated Research Artifact</label>
              <select
                value={selectedSample}
                onChange={(e) => {
                  setSelectedSample(e.target.value);
                  setUploadedFilePayload(null);
                }}
                className="w-full rounded-lg border border-zinc-800 bg-[#090b10] px-3 py-2 font-mono text-xs text-white"
              >
                <option value="sample-beacon-sim.elf">sample-beacon-sim.elf (ELF64 Lab Simulation)</option>
                <option value="lab-script-obf.js">lab-script-obf.js (Obfuscated JS Artifact)</option>
                <option value="lab-dll-loader.pe">lab-dll-loader.pe (PE32+ Import Table Lab)</option>
              </select>
            </div>
            <div className="md:col-span-6">
              <label className="inline-flex items-center gap-2 rounded-lg border border-zinc-700 bg-zinc-900 px-3.5 py-2 text-xs text-zinc-200 hover:text-white cursor-pointer">
                <Upload className="w-3.5 h-3.5" />
                <span>
                  {uploadedFilePayload
                    ? `Loaded: ${uploadedFilePayload.name}`
                    : 'Upload Local File (Read-Only Inspect)'}
                </span>
                <input
                  type="file"
                  className="hidden"
                  onChange={async (e) => {
                    const file = e.target.files?.[0];
                    if (!file) return;
                    const buf = await file.slice(0, 65536).arrayBuffer();
                    const bytes = new Uint8Array(buf);
                    let binStr = '';
                    for (let i = 0; i < bytes.length; i++) binStr += String.fromCharCode(bytes[i]);
                    const b64 = btoa(binStr);
                    setUploadedFilePayload({ name: file.name, b64 });
                    await runPrimary('binary.static_inspect', file.name, null, {
                      sampleName: file.name,
                      contentBase64: b64,
                    });
                  }}
                />
              </label>
            </div>
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={() =>
                void runPrimary('binary.static_inspect', uploadedFilePayload?.name || selectedSample, null, {
                  sampleName: uploadedFilePayload?.name || selectedSample,
                  ...(uploadedFilePayload ? { contentBase64: uploadedFilePayload.b64 } : {}),
                })
              }
              className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold cursor-pointer ${accentBtn}`}
            >
              <Binary className="w-3.5 h-3.5" />
              <span>Python Static Inspect (SHA-256 / Strings)</span>
            </button>
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={() =>
                void runSecondary('binary.native_scan', uploadedFilePayload?.name || selectedSample, null, {
                  sampleName: uploadedFilePayload?.name || selectedSample,
                  ...(uploadedFilePayload ? { contentBase64: uploadedFilePayload.b64 } : {}),
                })
              }
              className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-500/35 bg-emerald-950/25 px-3.5 py-2 text-xs font-semibold text-emerald-300 hover:bg-emerald-900/35 cursor-pointer"
            >
              <Code2 className="w-3.5 h-3.5" />
              <span>Compiled Native C (-O2) Entropy Scan</span>
            </button>
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={() =>
                void runPrimary('malware.sandbox_lab', selectedSample, null, {
                  sampleName: selectedSample,
                })
              }
              className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-900 px-3.5 py-2 text-xs font-medium text-zinc-200 hover:text-white cursor-pointer"
            >
              <Bug className="w-3.5 h-3.5" />
              <span>Run Isolated Sandbox Telemetry</span>
            </button>
          </div>
        </div>

        {renderStructuredResult(result, isMalware ? 'Malware Sandbox & Static Report' : 'Static Binary Inspection')}
        {renderStructuredResult(secondaryResult, 'Native Compiled C Engine Telemetry')}
      </div>
    );
  }

  // =========================================================================
  // 13. FORENSICS & ENTERPRISE BIG-COMPANY DATA ANALYTICS HUB
  // =========================================================================
  if (section === 'forensics') {
    return (
      <div className="space-y-5">
        <div className={`rounded-xl border ${accentBorder} bg-[#0d1017] p-5 flex items-start gap-3`}>
          <Fingerprint className={`w-7 h-7 shrink-0 mt-0.5 ${accentText}`} />
          <div>
            <h2 className="font-display text-xl font-bold text-white">
              Enterprise Telemetry Analytics, Digital Forensics & DLP Hub
            </h2>
            <p className="text-xs text-zinc-400 mt-0.5">
              Analyze corporate CloudTrail, Okta SSO, Kubernetes audit, and WAF gateway data streams with MITRE ATT&CK correlation, IOC checksum triage, and Luhn-verified PII/Secret DLP scanning.
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          {/* Enterprise SIEM & Big-Data Stream Analyzer */}
          <div className="lg:col-span-7 rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-3 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="font-display text-sm font-bold text-white flex items-center gap-2">
                <Database className={`w-4 h-4 ${accentText}`} />
                <span>Enterprise SIEM & Cloud Dataset Analyzer</span>
              </h3>
              <div className="flex flex-wrap gap-1">
                {(['cloudtrail', 'okta', 'k8s', 'nginx'] as const).map((k) => (
                  <button
                    key={k}
                    type="button"
                    onClick={() => {
                      setDatasetKey(k);
                      setDatasetText(ENTERPRISE_PRESET_PREVIEWS[k].sample);
                    }}
                    className={`rounded px-2 py-1 font-mono text-[11px] uppercase cursor-pointer ${
                      datasetKey === k ? accentBtn : 'border border-zinc-800 bg-[#090b10] text-zinc-300'
                    }`}
                  >
                    {k}
                  </button>
                ))}
              </div>
            </div>

            <div className="text-[11px] text-zinc-400">
              Active Stream: <strong className="text-zinc-200">{ENTERPRISE_PRESET_PREVIEWS[datasetKey].label}</strong>
            </div>

            <textarea
              rows={7}
              value={datasetText}
              onChange={(e) => setDatasetText(e.target.value)}
              className="w-full rounded-lg border border-zinc-800 bg-[#090b10] p-3 font-mono text-[11px] text-zinc-200"
            />

            <button
              type="button"
              disabled={busyAction !== null}
              onClick={() =>
                void runPrimary('enterprise.data_analyze', datasetKey, null, {
                  datasetName: datasetKey,
                  datasetText,
                })
              }
              className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold cursor-pointer ${accentBtn}`}
            >
              <Building2 className="w-3.5 h-3.5" />
              <span>Analyze Corporate Data & Map MITRE ATT&CK</span>
            </button>
          </div>

          {/* Right Column: Forensic IOC Triage + Enterprise DLP */}
          <div className="lg:col-span-5 space-y-4">
            <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-2.5 text-xs">
              <h3 className="font-display text-sm font-bold text-white">Forensic Auth / Access Log Triage</h3>
              <textarea
                rows={3}
                value={forensicLogText}
                onChange={(e) => setForensicLogText(e.target.value)}
                className="w-full rounded-lg border border-zinc-800 bg-[#090b10] p-2.5 font-mono text-[11px] text-zinc-200"
              />
              <button
                type="button"
                disabled={busyAction !== null}
                onClick={() =>
                  void runSecondary('forensics.log_triage', 'auth.log', null, {
                    logText: forensicLogText,
                  })
                }
                className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-zinc-800 cursor-pointer"
              >
                <Fingerprint className="w-3.5 h-3.5" />
                <span>Extract IP IOCs & SHA-256</span>
              </button>
            </div>

            <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-2.5 text-xs">
              <h3 className="font-display text-sm font-bold text-white">Enterprise DLP & Luhn Card Scanner</h3>
              <textarea
                rows={3}
                value={dlpText}
                onChange={(e) => setDlpText(e.target.value)}
                className="w-full rounded-lg border border-zinc-800 bg-[#090b10] p-2.5 font-mono text-[11px] text-zinc-200"
              />
              <button
                type="button"
                disabled={busyAction !== null}
                onClick={() =>
                  void runSecondary('enterprise.dlp_inspect', 'corp-export', null, {
                    text: dlpText,
                  })
                }
                className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-zinc-800 cursor-pointer"
              >
                <ShieldAlert className="w-3.5 h-3.5" />
                <span>Inspect PII, Cards & Keys</span>
              </button>
            </div>
          </div>
        </div>

        {renderStructuredResult(result, 'Enterprise SIEM & Threat Analytics Output')}
        {renderStructuredResult(secondaryResult, 'Forensic / DLP Inspection Results')}
      </div>
    );
  }

  // =========================================================================
  // 14. PROTOCOL ANALYSIS
  // =========================================================================
  if (section === 'protocol-analysis') {
    return (
      <div className="space-y-5">
        <div className={`rounded-xl border ${accentBorder} bg-[#0d1017] p-5 flex items-start gap-3`}>
          <FileSearch className={`w-7 h-7 shrink-0 mt-0.5 ${accentText}`} />
          <div>
            <h2 className="font-display text-xl font-bold text-white">
              Protocol, JWT/OAuth2 & TLS Handshake Inspector
            </h2>
            <p className="text-xs text-zinc-400 mt-0.5">
              Decode JWT headers to detect `alg:none` signature bypasses alongside live TLS protocol version & cipher-suite handshakes.
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-3 text-xs">
            <h3 className="font-display text-sm font-bold text-white">JWT / Token Header Decoder</h3>
            <textarea
              rows={5}
              value={jwtInput}
              onChange={(e) => setJwtInput(e.target.value)}
              className="w-full rounded-lg border border-zinc-800 bg-[#090b10] p-3 font-mono text-xs text-zinc-200"
            />
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={() =>
                void runPrimary('protocol.header_audit', 'jwt-header', null, {
                  protocolInput: jwtInput,
                })
              }
              className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold cursor-pointer ${accentBtn}`}
            >
              <Play className="w-3.5 h-3.5" />
              <span>Decode & Audit Protocol Token</span>
            </button>
          </div>

          <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-3 text-xs">
            <h3 className="font-display text-sm font-bold text-white">TLS Transport Handshake Inspector</h3>
            {renderScopeBar()}
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={() => void runSecondary('ssl.tls_inspector', targetUrl, selectedScopeId || null)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-zinc-800 cursor-pointer"
            >
              <Lock className="w-3.5 h-3.5" />
              <span>Inspect TLS Handshake</span>
            </button>
          </div>
        </div>

        {renderStructuredResult(result, 'Protocol / JWT Decode Output')}
        {renderStructuredResult(secondaryResult, 'TLS Transport Inspection')}
      </div>
    );
  }

  // =========================================================================
  // 15. CRYPTO ANALYSIS
  // =========================================================================
  return (
    <div className="space-y-5">
      <div className={`rounded-xl border ${accentBorder} bg-[#0d1017] p-5 flex items-start gap-3`}>
        <Lock className={`w-7 h-7 shrink-0 mt-0.5 ${accentText}`} />
        <div>
          <h2 className="font-display text-xl font-bold text-white">
            Cryptographic Policy, Cipher & Hash Audit Lab
          </h2>
          <p className="text-xs text-zinc-400 mt-0.5">
            Identify weak ciphers (AES-ECB), deprecated hashes (MD5/SHA-1), KDF configurations, and inspect TLS cipher negotiation strength.
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-3 text-xs">
          <h3 className="font-display text-sm font-bold text-white">Cryptographic Suite Policy Auditor</h3>
          <textarea
            rows={5}
            value={cryptoConfig}
            onChange={(e) => setCryptoConfig(e.target.value)}
            className="w-full rounded-lg border border-zinc-800 bg-[#090b10] p-3 font-mono text-xs text-zinc-200"
          />
          <button
            type="button"
            disabled={busyAction !== null}
            onClick={() =>
              void runPrimary('crypto.audit_config', 'crypto-policy-snippet', null, {
                configText: cryptoConfig,
              })
            }
            className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold cursor-pointer ${accentBtn}`}
          >
            <Play className="w-3.5 h-3.5" />
            <span>Audit Cryptographic Suite</span>
          </button>
        </div>

        <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-3 text-xs">
          <h3 className="font-display text-sm font-bold text-white">Hash & KDF Algorithm Classifier</h3>
          <input
            type="text"
            value={hashInput}
            onChange={(e) => setHashInput(e.target.value)}
            className="w-full rounded-lg border border-zinc-800 bg-[#090b10] px-3 py-2 font-mono text-xs text-white"
          />
          <button
            type="button"
            disabled={busyAction !== null}
            onClick={() =>
              void runSecondary('auth.hash_identify', 'hash-sample', null, {
                hashValue: hashInput,
              })
            }
            className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-zinc-800 cursor-pointer"
          >
            <KeyRound className="w-3.5 h-3.5" />
            <span>Classify Hash / KDF</span>
          </button>
        </div>
      </div>

      {renderStructuredResult(result, 'Cryptographic Policy Findings')}
      {renderStructuredResult(secondaryResult, 'Hash Classifier Results')}
    </div>
  );
};
