import React, { useState } from 'react';
import {
  AlertTriangle,
  Binary,
  CheckCircle2,
  Code2,
  Download,
  FileText,
  HardDrive,
  HeartPulse,
  Lock,
  Plus,
  RotateCcw,
  ShieldCheck,
  Wrench,
  XCircle,
} from 'lucide-react';
import type {
  AiProviderPreset,
  AiProviderRecord,
  AssetRecord,
  AttachedToolRecord,
  AuditEventRecord,
  DeviceRecord,
  DistributionCatalog,
  FindingRecord,
  JobRecord,
  LanguageMatrix,
  LicenseStatusResponse,
  OperationalMode,
  OperatorRole,
  PlatformSettings,
  PluginRecord,
  ProvenanceReport,
  ReleaseFileContent,
  RemediationPlanRecord,
  ReportRecord,
  ScopeRecord,
  SecurityShieldReport,
  SelfHealingWatchdogReport,
  SystemHealthSnapshot,
  ToolDefinition,
  ToolchainInstallPlan,
  ToolchainInventory,
  ToolchainRecommendationResult,
  UpdatePreferences,
  UpdateStatusResponse,
} from '../types/blacktiger';
import { HackingModules } from './HackingModules';
import { SettingsCenter } from './SettingsCenter';
import { AboutLicenseHub } from './AboutLicenseHub';
import { SelfHealingHub } from './SelfHealingHub';
import { DesktopReleasesHub } from './DesktopReleasesHub';

interface WorkspacesProps {
  section: string;
  mode: OperationalMode;
  role: OperatorRole;
  devices: DeviceRecord[];
  assets: AssetRecord[];
  scopes: ScopeRecord[];
  findings: FindingRecord[];
  remediationPlans: RemediationPlanRecord[];
  jobs: JobRecord[];
  auditEvents: AuditEventRecord[];
  plugins: PluginRecord[];
  reports: ReportRecord[];
  tools: ToolDefinition[];
  latestHealth: SystemHealthSnapshot | null;
  toolchain: ToolchainInventory | null;
  attachedTools: AttachedToolRecord[];
  aiProviders: AiProviderRecord[];
  activeAiProvider: AiProviderRecord | null;
  aiProviderPresets: AiProviderPreset[];
  languageMatrix: LanguageMatrix | null;
  languageSamples: Record<string, string>;
  settings: PlatformSettings | null;
  provenance: ProvenanceReport | null;
  licenseStatus: LicenseStatusResponse | null;
  updateStatus: UpdateStatusResponse | null;
  shield: SecurityShieldReport | null;
  selfHealing: SelfHealingWatchdogReport | null;
  distributionCatalog: DistributionCatalog | null;
  offlineMeta: {
    isOnline: boolean;
    offlineCached: boolean;
    cachedAt: string | null;
    queuedCount: number;
  };
  selectedFinding: FindingRecord | null;
  onSelectFinding: (finding: FindingRecord | null) => void;
  onExecuteTool: (
    toolId: string,
    target?: string,
    scopeId?: string | null,
    params?: Record<string, unknown>
  ) => Promise<Record<string, unknown> | null>;
  onUpdateSettings: (patch: Partial<PlatformSettings>) => Promise<PlatformSettings | null>;
  onRefreshProvenance: () => Promise<ProvenanceReport | null>;
  onDownloadClaimCertificate: () => Promise<Record<string, unknown> | null>;
  onActivateFreeLicense: (payload: {
    holderName: string;
    holderEmail: string;
    organization: string;
    tier: string;
    attributionAccepted: boolean;
  }) => Promise<Record<string, unknown> | null>;
  onVerifyLicenseKey: (licenseKey: string) => Promise<Record<string, unknown> | null>;
  onCheckGithubUpdates: (manifestOverride?: Record<string, unknown>) => Promise<UpdateStatusResponse | null>;
  onRespondGithubUpdate: (
    updateId: string,
    decision: 'accept' | 'defer',
    userNote?: string
  ) => Promise<Record<string, unknown> | null>;
  onSaveUpdatePreferences: (patch: Partial<UpdatePreferences>) => Promise<UpdateStatusResponse | null>;
  onVerifyShield: () => Promise<SecurityShieldReport | null>;
  onResealShield: () => Promise<SecurityShieldReport | null>;
  onExportVaultBundle: (passphrase: string) => Promise<Record<string, unknown> | null>;
  onRunWatchdog: () => Promise<void>;
  onReportAndHealFault: (payload: {
    subsystem: string;
    errorType: string;
    errorMessage: string;
    autoDispatchAi: boolean;
  }) => Promise<void>;
  onAiRepairIncident: (incidentId?: string, prompt?: string) => Promise<void>;
  onAiDevelopCapability: (requirement: string, moduleName?: string) => Promise<Record<string, unknown> | null>;
  onRunDynamicModule: (moduleId: string, targetInput: string) => Promise<Record<string, unknown> | null>;
  onDeleteDynamicModule: (moduleId: string) => Promise<void>;
  onSyncOfflineQueue: () => Promise<void>;
  onInstallToolchainTool: (
    toolId: string,
    targetOs?: string,
    executePip?: boolean
  ) => Promise<Record<string, unknown> | null>;
  onCreateAsset: (payload: { name: string; target: string; type: string; environment: string }) => Promise<void>;
  onCreateScope: (payload: { name: string; targets: string; ownerApproval: string }) => Promise<void>;
  onToggleScopeStatus: (scopeId: string, status: 'active' | 'revoked') => Promise<void>;
  onGeneratePlan: (findingId: string) => Promise<void>;
  onApprovePlan: (planId: string) => Promise<void>;
  onRejectPlan: (planId: string) => Promise<void>;
  onRollbackPlan: (planId: string) => Promise<void>;
  onTogglePlugin: (pluginId: string, enabled: boolean) => Promise<void>;
  onEnrollDevice: (payload: { hostname: string; osName: string; osRelease: string }) => Promise<void>;
  onGenerateReport: (format: 'html' | 'markdown' | 'json') => Promise<void>;
  onAskAi: (prompt: string) => Promise<void>;
  onOpenSection: (sectionId: string) => void;
  onRecommendToolchain: (task: string, targetOs?: string) => Promise<ToolchainRecommendationResult | null>;
  onPrepareToolchainPlan: (toolId: string, targetOs?: string) => Promise<ToolchainInstallPlan | null>;
  onDownloadToolchainScript: (
    toolIds: string[],
    targetOs: string
  ) => Promise<{ filename: string; os: string; script: string; toolCount: number } | null>;
  onAttachGithubRepo: (payload: {
    repoUrl: string;
    clone?: boolean;
    entrypoint?: string;
    name?: string;
  }) => Promise<Record<string, unknown> | null>;
  onAttachSoftware: (payload: {
    name: string;
    binaryOrEntry: string;
    defaultArgs?: string;
    sourceUrl?: string;
  }) => Promise<Record<string, unknown> | null>;
  onRunAttachedTool: (identifier: string, args?: string) => Promise<Record<string, unknown> | null>;
  onDetachAttachedTool: (toolId: string) => Promise<void>;
  onSaveAiProvider: (payload: {
    name: string;
    providerType: string;
    baseUrl: string;
    modelName: string;
    apiKey: string;
    activate?: boolean;
  }) => Promise<boolean>;
  onActivateAiProvider: (providerId: string, modelName?: string) => Promise<void>;
  onTestAiProvider: (providerId: string) => Promise<{ ok: boolean; message: string }>;
  onDeleteAiProvider: (providerId: string) => Promise<void>;
  onCompileInspectLanguage: (language: string, sourceCode: string) => Promise<Record<string, unknown> | null>;
  onAuditLanguageSource: (language: string, sourceCode: string) => Promise<Record<string, unknown> | null>;
  onFetchReleaseFile: (relPath: string) => Promise<ReleaseFileContent | null>;
  onFetchUserManual: () => Promise<ReleaseFileContent | null>;
  onRebuildBinaries: () => Promise<{ ok: boolean; catalog?: DistributionCatalog; message?: string }>;
  busyAction: string | null;
}

export const Workspaces: React.FC<WorkspacesProps> = ({
  section,
  mode,
  role,
  devices,
  assets,
  scopes,
  findings,
  remediationPlans,
  jobs,
  auditEvents,
  plugins,
  reports,
  tools,
  latestHealth,
  toolchain,
  attachedTools,
  aiProviders,
  activeAiProvider,
  aiProviderPresets,
  languageMatrix,
  languageSamples,
  settings,
  provenance,
  licenseStatus,
  updateStatus,
  shield,
  selfHealing,
  distributionCatalog,
  offlineMeta,
  selectedFinding,
  onSelectFinding,
  onExecuteTool,
  onUpdateSettings,
  onRefreshProvenance,
  onDownloadClaimCertificate,
  onActivateFreeLicense,
  onVerifyLicenseKey,
  onCheckGithubUpdates,
  onRespondGithubUpdate,
  onSaveUpdatePreferences,
  onVerifyShield,
  onResealShield,
  onExportVaultBundle,
  onRunWatchdog,
  onReportAndHealFault,
  onAiRepairIncident,
  onAiDevelopCapability,
  onRunDynamicModule,
  onDeleteDynamicModule,
  onSyncOfflineQueue,
  onInstallToolchainTool,
  onCreateAsset,
  onCreateScope,
  onToggleScopeStatus,
  onGeneratePlan,
  onApprovePlan,
  onRejectPlan,
  onRollbackPlan,
  onTogglePlugin,
  onEnrollDevice,
  onGenerateReport,
  onAskAi,
  onOpenSection,
  onRecommendToolchain,
  onPrepareToolchainPlan,
  onDownloadToolchainScript,
  onAttachGithubRepo,
  onAttachSoftware,
  onRunAttachedTool,
  onDetachAttachedTool,
  onSaveAiProvider,
  onActivateAiProvider,
  onTestAiProvider,
  onDeleteAiProvider,
  onCompileInspectLanguage,
  onAuditLanguageSource,
  onFetchReleaseFile,
  onFetchUserManual,
  onRebuildBinaries,
  busyAction,
}) => {
  const isSecurity = mode === 'security';
  const accentBtn = isSecurity
    ? 'bg-orange-500 text-zinc-950 hover:bg-orange-400'
    : 'bg-red-600 text-white hover:bg-red-500';
  const accentBorder = isSecurity ? 'border-orange-500/25' : 'border-red-500/30';
  const accentText = isSecurity ? 'text-orange-400' : 'text-red-400';

  // Local form states
  const [severityFilter, setSeverityFilter] = useState<string>('all');
  const [assetForm, setAssetForm] = useState({ name: '', target: '', type: 'web', environment: 'lab' });
  const [scopeForm, setScopeForm] = useState({
    name: '',
    targets: '',
    ownerApproval: 'Authorized by Security Lead',
  });
  const [deviceForm, setDeviceForm] = useState({ hostname: '', osName: 'Linux', osRelease: '6.8.0' });
  const [portBaselineResult, setPortBaselineResult] = useState<Record<string, unknown> | null>(null);
  const [playbookResult, setPlaybookResult] = useState<Record<string, unknown> | null>(null);
  const [previewReport, setPreviewReport] = useState<ReportRecord | null>(reports[0] || null);

  // Low-Level C / C++ / Assembly & Multi-Language Workbench state
  const [llLang, setLlLang] = useState<string>('c');
  const [llSource, setLlSource] = useState<string>(
    languageSamples?.c ||
      '#include <stdio.h>\nint main(void) {\n    printf("BLACK TIGER C Check\\n");\n    return 0;\n}\n'
  );
  const [llBusy, setLlBusy] = useState<boolean>(false);
  const [llOutput, setLlOutput] = useState<Record<string, unknown> | null>(null);

  const downloadReport = (report: ReportRecord) => {
    const ext = report.format === 'html' ? 'html' : report.format === 'json' ? 'json' : 'md';
    const blob = new Blob([report.content], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${report.id}.${ext}`;
    a.click();
    URL.revokeObjectURL(url);
  };

  // 1. AI System Health & Device Management & System Audit
  if (section === 'system-health' || section === 'device-management' || section === 'system-audit') {
    const h = latestHealth;
    return (
      <div className="space-y-5">
        <div className={`rounded-xl border ${accentBorder} bg-[#0d1017] p-5 flex flex-col md:flex-row md:items-center justify-between gap-4`}>
          <div className="flex items-center gap-3">
            <HeartPulse className={`w-7 h-7 ${accentText}`} />
            <div>
              <h2 className="font-display text-xl font-bold text-white">
                {section === 'device-management'
                  ? 'Enrolled Devices & Local Agent'
                  : 'AI System Health & Read-Only Host Diagnostics'}
              </h2>
              <p className="text-xs text-zinc-400">
                Real host telemetry collected safely via registered read-only diagnostic adapters. Repairs always require explicit approval.
              </p>
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={() => onExecuteTool('system.inspect_host')}
              className="rounded-lg border border-zinc-700 bg-zinc-900 px-3.5 py-2 text-xs font-medium text-zinc-200 hover:text-white cursor-pointer disabled:opacity-50 whitespace-nowrap"
            >
              Refresh Host Telemetry
            </button>
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={async () => {
                const res = await onExecuteTool('system.port_baseline', 'localhost');
                if (res) setPortBaselineResult(res);
              }}
              className="rounded-lg border border-zinc-700 bg-zinc-900 px-3.5 py-2 text-xs font-medium text-zinc-200 hover:text-white cursor-pointer disabled:opacity-50 whitespace-nowrap"
            >
              Scan Listening Ports
            </button>
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={async () => {
                const res = await onExecuteTool('system.process_audit', 'localhost');
                if (res) setPortBaselineResult(res);
              }}
              className="rounded-lg border border-zinc-700 bg-zinc-900 px-3.5 py-2 text-xs font-medium text-zinc-200 hover:text-white cursor-pointer disabled:opacity-50 whitespace-nowrap"
            >
              Inspect Host Processes
            </button>
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={() => onExecuteTool('system.health_audit')}
              className={`rounded-lg px-3.5 py-2 text-xs font-semibold cursor-pointer disabled:opacity-50 whitespace-nowrap ${accentBtn}`}
            >
              Run Read-Only Health Audit
            </button>
          </div>
        </div>

        {portBaselineResult && (
          <div className="rounded-xl border border-zinc-800 bg-[#090b10] p-4 space-y-2">
            <div className="flex items-center justify-between text-xs font-semibold text-white">
              <span>Host Socket & Port Baseline Output</span>
              <span className="font-mono text-zinc-400">{String(portBaselineResult.summary || '')}</span>
            </div>
            <pre className="overflow-x-auto font-mono text-xs text-zinc-300 max-h-56">
              {JSON.stringify(portBaselineResult.data || portBaselineResult, null, 2)}
            </pre>
          </div>
        )}

        {h && (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4">
              <div className="text-xs text-zinc-400">Host & OS</div>
              <div className="mt-1 font-display text-base font-bold text-white truncate">{h.hostname}</div>
              <div className="text-xs font-mono text-zinc-400 mt-1">{h.platform} · {h.osRelease}</div>
            </div>
            <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4">
              <div className="text-xs text-zinc-400">CPU Architecture</div>
              <div className="mt-1 font-display text-base font-bold text-white tabular-nums">{h.cpuCores} Cores ({h.arch})</div>
              <div className="text-xs text-zinc-400 mt-1 truncate">{h.cpuModel}</div>
            </div>
            <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4">
              <div className="text-xs text-zinc-400">Memory Utilization</div>
              <div className="mt-1 font-display text-base font-bold text-white tabular-nums">{h.memoryUsagePct}% Used</div>
              <div className="text-xs font-mono text-zinc-400 mt-1">
                {(h.memoryUsedBytes / 1024 ** 3).toFixed(2)} GB / {(h.memoryTotalBytes / 1024 ** 3).toFixed(2)} GB
              </div>
            </div>
            <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4">
              <div className="text-xs text-zinc-400">Core Engine & Uptime</div>
              <div className="mt-1 font-display text-base font-bold text-white font-mono">{h.nodeVersion}</div>
              <div className="text-xs font-mono text-zinc-400 mt-1 tabular-nums">Uptime: {h.uptimeSeconds}s</div>
            </div>
          </div>
        )}

        {/* Hardening Checks + AI Explain */}
        {h && (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="font-display text-sm font-semibold text-white">
                  Configuration & Environment Hardening Checks
                </h3>
                <button
                  type="button"
                  onClick={async () => {
                    await onAskAi(
                      `Analyze the latest system health snapshot for host ${h.hostname} (${h.platform}, ${h.memoryUsagePct}% RAM used) and explain any hardening advisories.`
                    );
                    onOpenSection('ai-copilot');
                  }}
                  className={`text-xs font-medium cursor-pointer ${accentText}`}
                >
                  Ask AI to Explain →
                </button>
              </div>
              <div className="space-y-2">
                {[...h.envHardeningChecks, ...h.workspaceChecks].map((c) => (
                  <div
                    key={c.check}
                    className="flex items-start gap-2.5 rounded-lg border border-zinc-800/80 bg-[#090b10] p-3 text-xs"
                  >
                    {c.status === 'pass' ? (
                      <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
                    ) : (
                      <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
                    )}
                    <div>
                      <div className="font-semibold text-zinc-100">{c.check}</div>
                      <div className="text-zinc-400 mt-0.5">{c.detail}</div>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Network Interfaces */}
            <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-3">
              <h3 className="font-display text-sm font-semibold text-white">
                Observed Network Interfaces
              </h3>
              <div className="overflow-x-auto max-h-64">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-zinc-800 text-zinc-400">
                      <th className="py-2 pr-3">Interface</th>
                      <th className="py-2 pr-3">Family</th>
                      <th className="py-2 pr-3">Address</th>
                      <th className="py-2">Scope</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-zinc-800/60 font-mono">
                    {h.networkInterfaces.map((ni, idx) => (
                      <tr key={`${ni.name}-${idx}`}>
                        <td className="py-2 pr-3 text-zinc-200">{ni.name}</td>
                        <td className="py-2 pr-3 text-zinc-400">{ni.family}</td>
                        <td className="py-2 pr-3 text-zinc-300">{ni.address}</td>
                        <td className="py-2 text-zinc-400">{ni.internal ? 'loopback' : 'external'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}

        {/* Enrolled Devices & Enroll Form */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <div className="lg:col-span-8 rounded-xl border border-zinc-800 bg-[#0d1017] p-4">
            <h3 className="font-display text-sm font-semibold text-white mb-3">
              Enrolled Local Agents ({devices.length})
            </h3>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-zinc-800 text-zinc-400">
                    <th className="py-2 pr-3">Device ID</th>
                    <th className="py-2 pr-3">Hostname</th>
                    <th className="py-2 pr-3">OS</th>
                    <th className="py-2 pr-3">Agent</th>
                    <th className="py-2">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-zinc-800/60">
                  {devices.map((d) => (
                    <tr key={d.id}>
                      <td className="py-2.5 pr-3 font-mono text-zinc-300">{d.id}</td>
                      <td className="py-2.5 pr-3 font-medium text-white">
                        {d.hostname} {d.isLocalHost ? '(This Host)' : ''}
                      </td>
                      <td className="py-2.5 pr-3 text-zinc-400">{d.osName} {d.osRelease}</td>
                      <td className="py-2.5 pr-3 font-mono text-zinc-400">{d.agentVersion}</td>
                      <td className="py-2.5 text-emerald-400 capitalize">{d.enrollmentStatus}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <form
            onSubmit={async (e) => {
              e.preventDefault();
              if (!deviceForm.hostname.trim()) return;
              await onEnrollDevice(deviceForm);
              setDeviceForm({ hostname: '', osName: 'Linux', osRelease: '6.8.0' });
            }}
            className="lg:col-span-4 rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-3"
          >
            <h3 className="font-display text-sm font-semibold text-white flex items-center gap-2">
              <HardDrive className={`w-4 h-4 ${accentText}`} />
              <span>Enroll Remote Device Agent</span>
            </h3>
            <input
              type="text"
              required
              placeholder="Hostname (e.g. prod-api-02.internal)"
              value={deviceForm.hostname}
              onChange={(e) => setDeviceForm({ ...deviceForm, hostname: e.target.value })}
              className="w-full rounded-lg border border-zinc-800 bg-[#090b10] px-3 py-2 text-xs text-white"
            />
            <div className="grid grid-cols-2 gap-2">
              <select
                value={deviceForm.osName}
                onChange={(e) => setDeviceForm({ ...deviceForm, osName: e.target.value })}
                className="rounded-lg border border-zinc-800 bg-[#090b10] px-2.5 py-2 text-xs text-white"
              >
                <option value="Linux">Linux</option>
                <option value="Windows 11">Windows 11</option>
                <option value="macOS">macOS</option>
              </select>
              <input
                type="text"
                value={deviceForm.osRelease}
                onChange={(e) => setDeviceForm({ ...deviceForm, osRelease: e.target.value })}
                placeholder="OS Version"
                className="rounded-lg border border-zinc-800 bg-[#090b10] px-3 py-2 text-xs text-white"
              />
            </div>
            <button type="submit" className={`w-full rounded-lg py-2 text-xs font-semibold cursor-pointer ${accentBtn}`}>
              Enroll Device
            </button>
          </form>
        </div>
      </div>
    );
  }

  // 2. Vulnerability Center & Patch Management / Remediation Approval Gate
  if (section === 'vulnerabilities' || section === 'patch-management') {
    const filtered = findings.filter(
      (f) => severityFilter === 'all' || f.severity === severityFilter
    );
    const activeFinding = selectedFinding || filtered[0] || null;

    return (
      <div className="space-y-5">
        <div className={`rounded-xl border ${accentBorder} bg-[#0d1017] p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4`}>
          <div>
            <h2 className="font-display text-xl font-bold text-white">
              {section === 'patch-management'
                ? 'Approval-Gated Patch & Remediation Queue'
                : 'Vulnerability & Evidence Center'}
            </h2>
            <p className="text-xs text-zinc-400 mt-0.5">
              Review evidence-backed findings, prepare remediation plans, and enforce explicit human approval & rollback controls.
            </p>
          </div>
          <div className="flex items-center gap-1 rounded-lg border border-zinc-800 bg-[#090b10] p-1">
            {['all', 'critical', 'high', 'medium', 'low'].map((sev) => (
              <button
                key={sev}
                type="button"
                onClick={() => setSeverityFilter(sev)}
                className={`rounded-md px-2.5 py-1 text-xs capitalize cursor-pointer ${
                  severityFilter === sev ? accentBtn : 'text-zinc-400 hover:text-white'
                }`}
              >
                {sev}
              </button>
            ))}
          </div>
        </div>

        {/* Findings List + Evidence Detail */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <div className="lg:col-span-7 rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-2">
            <h3 className="font-display text-sm font-semibold text-white mb-2">
              Findings ({filtered.length})
            </h3>
            {filtered.map((f) => {
              const isSel = activeFinding?.id === f.id;
              return (
                <button
                  key={f.id}
                  type="button"
                  onClick={() => onSelectFinding(f)}
                  className={`w-full text-left rounded-lg border p-3 transition-colors cursor-pointer ${
                    isSel
                      ? `${accentBorder} bg-zinc-900/90`
                      : 'border-zinc-800/80 bg-[#090b10] hover:border-zinc-700'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2 text-xs">
                    <span className="font-mono text-zinc-400">
                      {f.id} · {f.category} · <span className="capitalize">{f.confidence}</span>
                    </span>
                    <span
                      className={`rounded px-2 py-0.5 text-[11px] font-semibold capitalize ${
                        f.severity === 'critical'
                          ? 'bg-red-500/20 text-red-300'
                          : f.severity === 'high'
                            ? 'bg-orange-500/20 text-orange-300'
                            : f.severity === 'medium'
                              ? 'bg-amber-500/20 text-amber-300'
                              : 'bg-sky-500/20 text-sky-300'
                      }`}
                    >
                      {f.severity}
                    </span>
                  </div>
                  <div className="mt-1 font-medium text-sm text-white">{f.title}</div>
                  <div className="mt-1 flex items-center justify-between text-[11px] text-zinc-400 font-mono">
                    <span className="truncate">{f.assetTarget}</span>
                    <span className="capitalize">{f.status.replace('_', ' ')}</span>
                  </div>
                </button>
              );
            })}
          </div>

          <div className="lg:col-span-5 rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-4">
            {activeFinding ? (
              <>
                <div>
                  <div className="text-xs font-mono text-zinc-400">
                    {activeFinding.id} · Confidence: {activeFinding.confidence.toUpperCase()}
                  </div>
                  <h3 className="mt-1 font-display text-base font-bold text-white">
                    {activeFinding.title}
                  </h3>
                  <p className="mt-2 text-xs text-zinc-300 leading-relaxed">
                    {activeFinding.description}
                  </p>
                </div>

                <div className="rounded-lg border border-zinc-800 bg-[#090b10] p-3 text-xs space-y-1">
                  <div className="font-semibold text-zinc-200">Why It Matters</div>
                  <p className="text-zinc-400">{activeFinding.whyItMatters}</p>
                </div>

                <div className="space-y-2">
                  <div className="text-xs font-semibold text-zinc-200">Collected Evidence</div>
                  {activeFinding.evidence.map((ev, idx) => (
                    <div
                      key={idx}
                      className="rounded-lg border border-zinc-800 bg-[#07090e] p-2.5 text-xs space-y-1"
                    >
                      <div className="font-mono text-[11px] text-zinc-400">
                        Source: {ev.source} · {ev.observedAt}
                      </div>
                      <div className="text-zinc-200">{ev.summary}</div>
                      {ev.rawSnippet && (
                        <pre className="mt-1 overflow-x-auto rounded bg-black/50 p-2 font-mono text-[11px] text-zinc-300">
                          {ev.rawSnippet}
                        </pre>
                      )}
                    </div>
                  ))}
                </div>

                <div className="rounded-lg border border-zinc-800 bg-[#090b10] p-3 text-xs space-y-1">
                  <div className="font-semibold text-zinc-200">Recommended Correction</div>
                  <p className="text-zinc-300">{activeFinding.recommendedFix}</p>
                </div>

                <div className="flex flex-col sm:flex-row gap-2">
                  <button
                    type="button"
                    disabled={busyAction !== null || activeFinding.status === 'resolved'}
                    onClick={() => onGeneratePlan(activeFinding.id)}
                    className={`flex-1 flex items-center justify-center gap-2 rounded-lg py-2.5 px-3 text-xs font-semibold cursor-pointer disabled:opacity-40 whitespace-nowrap ${accentBtn}`}
                  >
                    <Wrench className="w-4 h-4" />
                    <span>
                      {activeFinding.status === 'resolved'
                        ? 'Finding Resolved'
                        : 'Prepare Remediation Plan'}
                    </span>
                  </button>
                  <button
                    type="button"
                    disabled={busyAction !== null}
                    onClick={async () => {
                      const res = await onExecuteTool('incident.playbook_engine', activeFinding.id, null, {
                        findingId: activeFinding.id,
                      });
                      if (res) setPlaybookResult(res);
                    }}
                    className="flex items-center justify-center gap-2 rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-2.5 text-xs font-medium text-zinc-200 hover:text-white cursor-pointer disabled:opacity-40 whitespace-nowrap"
                  >
                    <FileText className="w-4 h-4" />
                    <span>Incident Playbook</span>
                  </button>
                </div>
                {playbookResult && (
                  <pre className="rounded-lg border border-zinc-800 bg-[#07090e] p-3 font-mono text-[11px] text-zinc-300 overflow-x-auto max-h-52">
                    {JSON.stringify(playbookResult.data || playbookResult, null, 2)}
                  </pre>
                )}
              </>
            ) : (
              <div className="text-xs text-zinc-400">Select a finding to inspect evidence.</div>
            )}
          </div>
        </div>

        {/* Remediation Approval Gate Queue */}
        <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="font-display text-base font-bold text-white flex items-center gap-2">
              <Lock className={`w-4 h-4 ${accentText}`} />
              <span>Human Approval & Rollback Gate ({remediationPlans.length})</span>
            </h3>
            <span className="text-xs text-zinc-400">Active Role: {role}</span>
          </div>

          {remediationPlans.length === 0 ? (
            <div className="rounded-lg border border-dashed border-zinc-800 p-6 text-center text-xs text-zinc-400">
              No remediation plans queued yet. Select any finding above and click "Prepare Approval-Gated Remediation Plan".
            </div>
          ) : (
            <div className="space-y-3">
              {remediationPlans.map((plan) => (
                <div
                  key={plan.id}
                  className="rounded-xl border border-zinc-800 bg-[#090b10] p-4 space-y-3"
                >
                  <div className="flex flex-col md:flex-row md:items-center justify-between gap-2">
                    <div>
                      <div className="font-mono text-xs text-zinc-400">
                        {plan.id} · Target: {plan.findingId} · Status:{' '}
                        <span className="text-white font-semibold uppercase">{plan.status.replace('_', ' ')}</span>
                      </div>
                      <h4 className="font-display text-sm font-bold text-white mt-0.5">{plan.title}</h4>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      {plan.status === 'pending_approval' && (
                        <>
                          <button
                            type="button"
                            disabled={busyAction !== null}
                            onClick={() => onApprovePlan(plan.id)}
                            className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-500 cursor-pointer disabled:opacity-50"
                          >
                            <CheckCircle2 className="w-3.5 h-3.5" />
                            <span>Approve & Apply</span>
                          </button>
                          <button
                            type="button"
                            disabled={busyAction !== null}
                            onClick={() => onRejectPlan(plan.id)}
                            className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-1.5 text-xs text-zinc-300 hover:text-white cursor-pointer"
                          >
                            <XCircle className="w-3.5 h-3.5" />
                            <span>Reject</span>
                          </button>
                        </>
                      )}
                      {plan.status === 'applied' && (
                        <button
                          type="button"
                          disabled={busyAction !== null}
                          onClick={() => onRollbackPlan(plan.id)}
                          className="inline-flex items-center gap-1.5 rounded-lg border border-amber-500/40 bg-amber-500/15 px-3 py-1.5 text-xs font-semibold text-amber-300 hover:bg-amber-500/25 cursor-pointer"
                        >
                          <RotateCcw className="w-3.5 h-3.5" />
                          <span>Rollback Change</span>
                        </button>
                      )}
                    </div>
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
                    <div className="rounded-lg border border-zinc-800/80 bg-[#0c0f16] p-2.5">
                      <div className="text-zinc-400">Impact & Reboot</div>
                      <div className="mt-1 text-zinc-200">{plan.impactSummary}</div>
                      <div className="mt-1 font-mono text-[11px] text-zinc-400">
                        Reboot Required: {plan.rebootRequired ? 'Yes' : 'No'}
                      </div>
                    </div>
                    <div className="rounded-lg border border-zinc-800/80 bg-[#0c0f16] p-2.5">
                      <div className="text-zinc-400">Backup & Rollback Plan</div>
                      <div className="mt-1 text-zinc-200">{plan.backupStrategy}</div>
                    </div>
                    <div className="rounded-lg border border-zinc-800/80 bg-[#0c0f16] p-2.5">
                      <div className="text-zinc-400">Verification Check</div>
                      <div className="mt-1 text-zinc-200">{plan.verificationCheck}</div>
                      {plan.verificationResult && (
                        <div className="mt-1 font-mono text-[11px] text-emerald-400">
                          {plan.verificationResult}
                        </div>
                      )}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    );
  }

  // 3. Assets & Authorization Scope Management
  if (section === 'assets' || section === 'scopes') {
    return (
      <div className="space-y-5">
        <div className={`rounded-xl border ${accentBorder} bg-[#0d1017] p-5`}>
          <h2 className="font-display text-xl font-bold text-white">
            Asset Inventory & Target Authorization Scope Gate
          </h2>
          <p className="text-xs text-zinc-400 mt-0.5">
            Active security testing tools enforce verified ownership, explicit scope targets, and time-bounded permissions on the backend.
          </p>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <div className="lg:col-span-8 rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-3">
            <h3 className="font-display text-sm font-semibold text-white">
              Authorization Scope Records ({scopes.length})
            </h3>
            <div className="space-y-2.5">
              {scopes.map((sc) => (
                <div
                  key={sc.id}
                  className="rounded-lg border border-zinc-800 bg-[#090b10] p-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                >
                  <div className="space-y-1 text-xs">
                    <div className="flex items-center gap-2">
                      <span className="font-mono font-bold text-white">{sc.id}</span>
                      <span
                        className={`rounded px-2 py-0.5 text-[10px] font-semibold uppercase ${
                          sc.status === 'active'
                            ? 'bg-emerald-500/20 text-emerald-300'
                            : 'bg-rose-500/20 text-rose-300'
                        }`}
                      >
                        {sc.status}
                      </span>
                    </div>
                    <div className="font-medium text-zinc-200">{sc.name}</div>
                    <div className="font-mono text-[11px] text-zinc-400">
                      Targets: {sc.targets.join(', ')}
                    </div>
                    <div className="text-[11px] text-zinc-500">
                      Attestation: {sc.ownerApproval} · Rate Limit: {sc.rateLimitRpm} rpm
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() =>
                      onToggleScopeStatus(sc.id, sc.status === 'active' ? 'revoked' : 'active')
                    }
                    className="rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-1.5 text-xs font-medium text-zinc-200 hover:text-white cursor-pointer shrink-0"
                  >
                    {sc.status === 'active' ? 'Revoke Scope' : 'Re-Activate Scope'}
                  </button>
                </div>
              ))}
            </div>
          </div>

          <form
            onSubmit={async (e) => {
              e.preventDefault();
              if (!scopeForm.name.trim() || !scopeForm.targets.trim()) return;
              await onCreateScope(scopeForm);
              setScopeForm({ name: '', targets: '', ownerApproval: 'Authorized by Security Lead' });
            }}
            className="lg:col-span-4 rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-3"
          >
            <h3 className="font-display text-sm font-semibold text-white flex items-center gap-2">
              <ShieldCheck className={`w-4 h-4 ${accentText}`} />
              <span>Create Authorization Scope</span>
            </h3>
            <input
              type="text"
              required
              placeholder="Scope Name (e.g. Staging Web Audit)"
              value={scopeForm.name}
              onChange={(e) => setScopeForm({ ...scopeForm, name: e.target.value })}
              className="w-full rounded-lg border border-zinc-800 bg-[#090b10] px-3 py-2 text-xs text-white"
            />
            <input
              type="text"
              required
              placeholder="Approved targets (comma separated domains/IPs)"
              value={scopeForm.targets}
              onChange={(e) => setScopeForm({ ...scopeForm, targets: e.target.value })}
              className="w-full rounded-lg border border-zinc-800 bg-[#090b10] px-3 py-2 text-xs text-white font-mono"
            />
            <input
              type="text"
              required
              placeholder="Owner Authorization Attestation"
              value={scopeForm.ownerApproval}
              onChange={(e) => setScopeForm({ ...scopeForm, ownerApproval: e.target.value })}
              className="w-full rounded-lg border border-zinc-800 bg-[#090b10] px-3 py-2 text-xs text-white"
            />
            <button type="submit" className={`w-full rounded-lg py-2 text-xs font-semibold cursor-pointer ${accentBtn}`}>
              Authorize Scope
            </button>
          </form>
        </div>

        {/* Assets Table & Form */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <div className="lg:col-span-8 rounded-xl border border-zinc-800 bg-[#0d1017] p-4">
            <h3 className="font-display text-sm font-semibold text-white mb-3">
              Monitored Assets ({assets.length})
            </h3>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-zinc-800 text-zinc-400">
                    <th className="py-2 pr-3">ID</th>
                    <th className="py-2 pr-3">Asset</th>
                    <th className="py-2 pr-3">Type</th>
                    <th className="py-2 pr-3">Target</th>
                    <th className="py-2 pr-3">Env</th>
                    <th className="py-2">Risk</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-zinc-800/60">
                  {assets.map((a) => (
                    <tr key={a.id}>
                      <td className="py-2.5 pr-3 font-mono text-zinc-400">{a.id}</td>
                      <td className="py-2.5 pr-3 font-medium text-white">{a.name}</td>
                      <td className="py-2.5 pr-3 uppercase font-mono text-zinc-300">{a.type}</td>
                      <td className="py-2.5 pr-3 font-mono text-zinc-400">{a.target}</td>
                      <td className="py-2.5 pr-3 capitalize text-zinc-300">{a.environment}</td>
                      <td className="py-2.5 font-mono tabular-nums text-zinc-200">{a.riskScore}/100</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <form
            onSubmit={async (e) => {
              e.preventDefault();
              if (!assetForm.name.trim() || !assetForm.target.trim()) return;
              await onCreateAsset(assetForm);
              setAssetForm({ name: '', target: '', type: 'web', environment: 'lab' });
            }}
            className="lg:col-span-4 rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-3"
          >
            <h3 className="font-display text-sm font-semibold text-white flex items-center gap-2">
              <Plus className={`w-4 h-4 ${accentText}`} />
              <span>Register Asset</span>
            </h3>
            <input
              type="text"
              required
              placeholder="Asset Name"
              value={assetForm.name}
              onChange={(e) => setAssetForm({ ...assetForm, name: e.target.value })}
              className="w-full rounded-lg border border-zinc-800 bg-[#090b10] px-3 py-2 text-xs text-white"
            />
            <input
              type="text"
              required
              placeholder="Target (URL, hostname, API URI)"
              value={assetForm.target}
              onChange={(e) => setAssetForm({ ...assetForm, target: e.target.value })}
              className="w-full rounded-lg border border-zinc-800 bg-[#090b10] px-3 py-2 text-xs text-white font-mono"
            />
            <div className="grid grid-cols-2 gap-2">
              <select
                value={assetForm.type}
                onChange={(e) => setAssetForm({ ...assetForm, type: e.target.value })}
                className="rounded-lg border border-zinc-800 bg-[#090b10] px-2.5 py-2 text-xs text-white"
              >
                <option value="web">Web</option>
                <option value="api">API</option>
                <option value="host">Host</option>
                <option value="network">Network</option>
                <option value="cloud">Cloud</option>
                <option value="binary">Binary</option>
              </select>
              <select
                value={assetForm.environment}
                onChange={(e) => setAssetForm({ ...assetForm, environment: e.target.value })}
                className="rounded-lg border border-zinc-800 bg-[#090b10] px-2.5 py-2 text-xs text-white"
              >
                <option value="lab">Lab</option>
                <option value="staging">Staging</option>
                <option value="production">Production</option>
              </select>
            </div>
            <button type="submit" className={`w-full rounded-lg py-2 text-xs font-semibold cursor-pointer ${accentBtn}`}>
              Add Asset
            </button>
          </form>
        </div>
      </div>
    );
  }

  // 4 & 5. Domain Workbenches & Isolated Research Labs (Web, Network, API, Wireless, Social, Password, Mobile, Cloud, App, Payload, Exploit, Reverse, Binary, Malware, Forensics/Enterprise SIEM, Protocol, Crypto)
  if (
    [
      'web-security',
      'network-security',
      'api-security',
      'cloud-security',
      'app-security',
      'wireless-security',
      'mobile-security',
      'binary-analysis',
      'reverse-engineering',
      'malware-analysis',
      'crypto-analysis',
      'forensics',
      'protocol-analysis',
      'exploit-lab',
      'payload-lab',
      'password-audit',
      'social-engineering',
    ].includes(section)
  ) {
    return (
      <HackingModules
        key={section}
        section={section}
        mode={mode}
        scopes={scopes}
        findings={findings}
        languageSamples={languageSamples}
        onExecuteTool={onExecuteTool}
        onCompileInspectLanguage={onCompileInspectLanguage}
        onGeneratePlan={onGeneratePlan}
        onOpenSection={onOpenSection}
        busyAction={busyAction}
      />
    );
  }

  // 5b. Low-Level C, C++, Assembly & Multi-Language Systems Workbench
  if (section === 'language-lab') {
    const canCompile = true;
    const disasm = Array.isArray(llOutput?.disassemblyPreview)
      ? (llOutput.disassemblyPreview as string[])
      : [];
    const elfHeaders = Array.isArray(llOutput?.elfHeadersPreview)
      ? (llOutput.elfHeadersPreview as string[])
      : [];
    const auditData = (llOutput?.audit || llOutput) as Record<string, unknown> | null;
    const issues = Array.isArray(auditData?.issues)
      ? (auditData.issues as Array<Record<string, unknown>>)
      : [];

    return (
      <div className="space-y-5">
        <div className={`rounded-xl border ${accentBorder} bg-[#0d1017] p-5 flex flex-col lg:flex-row lg:items-center justify-between gap-4`}>
          <div className="flex items-start gap-3">
            <Code2 className={`w-7 h-7 shrink-0 mt-0.5 ${accentText}`} />
            <div>
              <h2 className="font-display text-xl font-bold text-white">
                Low-Level C, C++, Assembly &amp; Multi-Language Workbench
              </h2>
              <p className="text-xs text-zinc-400 mt-0.5 max-w-3xl">
                Integrated multi-language compiler &amp; security workbench: C (gcc/clang), C++20 (g++), Assembly (GNU as), Rust (rustc), Go (golang), Java (javac &amp; javap bytecode), Python 3 (py_compile &amp; opcode disassembly), JavaScript / Node.js (V8 AST), TypeScript, Bash, and PowerShell.
              </p>
            </div>
          </div>
          {languageMatrix && (
            <div className="rounded-lg border border-zinc-800 bg-[#090b10] px-3.5 py-2 text-xs font-mono text-zinc-300 shrink-0">
              {languageMatrix.readyCount}/{languageMatrix.totalCount} Toolchains Ready · {languageMatrix.hostOs} ({languageMatrix.arch})
            </div>
          )}
        </div>

        {/* Multi-Language Compiler & Binary Matrix */}
        {languageMatrix && (
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-3">
            {languageMatrix.languages.map((lang) => (
              <div
                key={lang.id}
                className="rounded-xl border border-zinc-800 bg-[#0d1017] p-3.5 space-y-1.5 text-xs"
              >
                <div className="flex items-center justify-between gap-2 text-[11px] font-mono">
                  <span className="text-zinc-400">{lang.tier}</span>
                  <span className={lang.ready ? 'text-emerald-400 font-semibold' : 'text-amber-400'}>
                    {lang.ready ? `Ready (${lang.activeBinary})` : 'Desktop Install Ready'}
                  </span>
                </div>
                <div className="font-display text-sm font-bold text-white">{lang.name}</div>
                <p className="text-[11px] text-zinc-400 leading-relaxed">{lang.notes}</p>
                <div className="rounded bg-[#090b10] border border-zinc-800/80 px-2.5 py-1 font-mono text-[10px] text-zinc-300 truncate">
                  {lang.detectedVersion || lang.installCommands.linux_apt || lang.installCommands.windows_winget}
                </div>
              </div>
            ))}
          </div>
        )}

        {/* Interactive Compiler, Disassembler & Memory-Safety Auditor */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <div className="lg:col-span-6 rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="font-display text-sm font-bold text-white">
                Source Editor &amp; Hardening Inspector
              </h3>
              <select
                value={llLang}
                onChange={(e) => {
                  const next = e.target.value;
                  setLlLang(next);
                  if (languageSamples?.[next]) {
                    setLlSource(languageSamples[next]);
                  } else if (next === 'rust') {
                    setLlSource('fn inspect_memory_bounds(tag: &str) -> Result<usize, &\'static str> {\n    let payload = [0x42u8, 0x54, 0x43, 0x4c];\n    if tag.is_empty() { return Err("Empty tag rejected"); }\n    Ok(payload.len())\n}\n\nfn main() {\n    match inspect_memory_bounds("HARDENED-RUST-OK") {\n        Ok(sz) => println!("BLACK TIGER Rust Diagnostic: {} bytes verified", sz),\n        Err(e) => eprintln!("Error: {}", e),\n    }\n}\n');
                  } else if (next === 'go') {
                    setLlSource('package main\n\nimport (\n    "crypto/rand"\n    "encoding/hex"\n    "fmt"\n)\n\nfunc main() {\n    b := make([]byte, 16)\n    _, _ = rand.Read(b)\n    fmt.Printf("BLACK TIGER Go Diagnostic Token: %s\\n", hex.EncodeToString(b))\n}\n');
                  } else if (next === 'java') {
                    setLlSource('import java.security.MessageDigest;\n\npublic class Diag {\n    public static void main(String[] args) throws Exception {\n        MessageDigest md = MessageDigest.getInstance("SHA-256");\n        byte[] hash = md.digest("BLACK-TIGER-HARDENED-JVM".getBytes("UTF-8"));\n        StringBuilder sb = new StringBuilder();\n        for (byte b : hash) sb.append(String.format("%02x", b));\n        System.out.println("BLACK TIGER Java Diagnostic SHA-256: " + sb.toString());\n    }\n}\n');
                  } else if (next === 'python') {
                    setLlSource('import hmac\nimport secrets\n\ndef verify_session_token(token: str, key: bytes) -> bool:\n    expected = hmac.new(key, b"BLACK-TIGER-SESSION", "sha256").hexdigest()\n    return hmac.compare_digest(token, expected)\n\nif __name__ == "__main__":\n    k = secrets.token_bytes(32)\n    tok = hmac.new(k, b"BLACK-TIGER-SESSION", "sha256").hexdigest()\n    print("BLACK TIGER Python Diagnostic: Valid session =", verify_session_token(tok, k))\n');
                  } else if (next === 'node' || next === 'js') {
                    setLlSource('const crypto = require("crypto");\nfunction verifyTimingSafeToken(a, b) {\n  const bufA = Buffer.from(a, "utf-8");\n  const bufB = Buffer.from(b, "utf-8");\n  if (bufA.length !== bufB.length) return false;\n  return crypto.timingSafeEqual(bufA, bufB);\n}\nconst key = crypto.randomBytes(32).toString("hex");\nconsole.log("BLACK TIGER JavaScript Diagnostic: Key generated (" + key.length + " hex chars)");\n');
                  } else if (next === 'typescript') {
                    setLlSource('interface SecuritySession {\n  readonly sessionId: string;\n  readonly role: "operator" | "auditor";\n  readonly authorized: boolean;\n}\nfunction evaluateAccess(session: SecuritySession): string {\n  if (session.authorized && session.role === "operator") return `ACCESS_GRANTED:${session.sessionId}`;\n  return "ACCESS_DENIED";\n}\nconst testSession: SecuritySession = { sessionId: "SES-7F8A1B", role: "operator", authorized: true };\nconsole.log("BLACK TIGER TypeScript Diagnostic:", evaluateAccess(testSession));\n');
                  } else if (next === 'bash') {
                    setLlSource('#!/usr/bin/env bash\nset -euo pipefail\ninspect_env() {\n  local tag="${1:-DEFAULT-AUDIT}"\n  echo "BLACK TIGER Shell Diagnostic: [${tag}] PID=${$}"\n}\ninspect_env "POSIX-HARDENED-RUN"\n');
                  } else if (next === 'powershell') {
                    setLlSource('[CmdletBinding()]\nparam([string]$AuditScope = "LocalHost")\nSet-StrictMode -Version Latest\n$ErrorActionPreference = "Stop"\nWrite-Output "BLACK TIGER PowerShell Diagnostic: Scope=[$AuditScope] Date=$([DateTime]::UtcNow.ToString(\'o\'))"\n');
                  }
                }}
                className="rounded-lg border border-zinc-700 bg-[#090b10] px-2.5 py-1.5 text-xs font-mono text-white"
              >
                <option value="c">C (gcc / clang)</option>
                <option value="cpp">C++ (g++ / C++20)</option>
                <option value="asm">Assembly (GNU as / x86-64 ELF)</option>
                <option value="rust">Rust (rustc / Memory-Safe Systems)</option>
                <option value="go">Go (golang / Network Security)</option>
                <option value="java">Java / JVM (javac &amp; javap Bytecode)</option>
                <option value="python">Python 3 (py_compile &amp; dis opcodes)</option>
                <option value="node">JavaScript (Node.js / V8 Engine)</option>
                <option value="typescript">TypeScript (Strongly Typed)</option>
                <option value="bash">Bash &amp; POSIX Shell (bash -n)</option>
                <option value="powershell">PowerShell Core (pwsh ScriptBlock)</option>
              </select>
            </div>

            <textarea
              rows={12}
              value={llSource}
              onChange={(e) => setLlSource(e.target.value)}
              spellCheck={false}
              className="w-full rounded-lg border border-zinc-800 bg-[#090b10] p-3 font-mono text-xs text-zinc-100 focus:outline-none"
            />

            <div className="flex flex-wrap gap-2">
              {canCompile && (
                <button
                  type="button"
                  disabled={llBusy}
                  onClick={async () => {
                    setLlBusy(true);
                    try {
                      const res = await onCompileInspectLanguage(llLang, llSource);
                      if (res) setLlOutput(res);
                    } finally {
                      setLlBusy(false);
                    }
                  }}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold cursor-pointer disabled:opacity-50 ${accentBtn}`}
                >
                  <Binary className="w-3.5 h-3.5" />
                  <span>Compile, Inspect &amp; Disassemble</span>
                </button>
              )}
              <button
                type="button"
                disabled={llBusy}
                onClick={async () => {
                  setLlBusy(true);
                  try {
                    const res = await onAuditLanguageSource(llLang, llSource);
                    if (res) setLlOutput(res);
                  } finally {
                    setLlBusy(false);
                  }
                }}
                className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-900 px-3.5 py-2 text-xs font-medium text-zinc-200 hover:text-white cursor-pointer disabled:opacity-50"
              >
                <ShieldCheck className="w-3.5 h-3.5" />
                <span>Audit Memory Safety & CWEs</span>
              </button>
            </div>
          </div>

          {/* Disassembly / ELF Headers / Audit Results */}
          <div className="lg:col-span-6 rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-3">
            <h3 className="font-display text-sm font-bold text-white">
              Disassembly, ELF Binary Headers & Security Diagnostics
            </h3>

            {!llOutput ? (
              <div className="rounded-lg border border-dashed border-zinc-800 p-8 text-center text-xs text-zinc-400">
                Select C, C++, Assembly, or any language on the left and run <strong className="text-zinc-200">Compile & Inspect ELF Disassembly</strong> or <strong className="text-zinc-200">Audit Memory Safety</strong>.
              </div>
            ) : (
              <div className="space-y-3 text-xs">
                {Boolean(llOutput.summary) && (
                  <div className="rounded-lg border border-zinc-800 bg-[#090b10] p-2.5 font-mono text-emerald-300">
                    {String(llOutput.summary)}
                  </div>
                )}

                {issues.length > 0 && (
                  <div className="space-y-1.5">
                    <div className="font-semibold text-amber-300">
                      Detected Safety & CWE Issues ({issues.length})
                    </div>
                    {issues.map((iss, idx) => (
                      <div key={idx} className="rounded-lg border border-amber-500/30 bg-amber-950/20 p-2.5 space-y-1">
                        <div className="font-semibold text-white">
                          Line {String(iss.line)} · {String(iss.title)} ({String(iss.cwe)})
                        </div>
                        <div className="font-mono text-[11px] text-zinc-300">{String(iss.snippet)}</div>
                        <div className="text-emerald-300">Fix: {String(iss.remediation)}</div>
                      </div>
                    ))}
                  </div>
                )}

                {disasm.length > 0 && (
                  <div className="space-y-1">
                    <div className="font-semibold text-zinc-200">Intel Disassembly (`objdump -d -M intel`)</div>
                    <pre className="rounded-lg border border-zinc-800 bg-[#07090e] p-2.5 font-mono text-[11px] text-zinc-300 overflow-x-auto max-h-52">
                      {disasm.join('\n')}
                    </pre>
                  </div>
                )}

                {Boolean(llOutput.mitigations) && (
                  <div className="space-y-1.5">
                    <div className="font-semibold text-zinc-200">ELF Binary Hardening (`checksec`)</div>
                    <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 font-mono text-[11px]">
                      {(() => {
                        const m = llOutput.mitigations as Record<string, unknown>;
                        const items = [
                          { label: 'PIE', ok: Boolean(m.pie), val: m.pie ? 'Enabled' : 'Disabled' },
                          { label: 'NX Stack', ok: Boolean(m.nx), val: m.nx ? 'Protected' : 'Exec' },
                          { label: 'RELRO', ok: String(m.relro || '').toLowerCase() === 'full', val: String(m.relro || 'Unknown') },
                          { label: 'Canary', ok: Boolean(m.stackCanary), val: m.stackCanary ? 'Present' : 'Absent' },
                        ];
                        return items.map((item) => (
                          <div
                            key={item.label}
                            className={`rounded-lg border px-2.5 py-1.5 ${
                              item.ok
                                ? 'border-emerald-500/35 bg-emerald-950/20 text-emerald-300'
                                : 'border-amber-500/35 bg-amber-950/20 text-amber-300'
                            }`}
                          >
                            <div className="text-[10px] text-zinc-400">{item.label}</div>
                            <div className="font-semibold">{item.val}</div>
                          </div>
                        ));
                      })()}
                    </div>
                  </div>
                )}

                {elfHeaders.length > 0 && (
                  <div className="space-y-1">
                    <div className="font-semibold text-zinc-200">ELF Headers & Sections (`readelf -h -S`)</div>
                    <pre className="rounded-lg border border-zinc-800 bg-[#07090e] p-2.5 font-mono text-[11px] text-zinc-400 overflow-x-auto max-h-44">
                      {elfHeaders.join('\n')}
                    </pre>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    );
  }

  // 6. Reports, Jobs & Audit Logs
  if (section === 'reports' || section === 'monitoring') {
    return (
      <div className="space-y-5">
        <div className={`rounded-xl border ${accentBorder} bg-[#0d1017] p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4`}>
          <div>
            <h2 className="font-display text-xl font-bold text-white">
              Security Reports, Jobs & Immutable Audit Logs
            </h2>
            <p className="text-xs text-zinc-400 mt-0.5">
              Compile verified findings into HTML, Markdown, or JSON reports and review every recorded operation.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            {(['markdown', 'html', 'json'] as const).map((fmt) => (
              <button
                key={fmt}
                type="button"
                disabled={busyAction !== null}
                onClick={() => onGenerateReport(fmt)}
                className={`rounded-lg px-3 py-1.5 text-xs font-semibold uppercase cursor-pointer ${
                  fmt === 'markdown' ? accentBtn : 'border border-zinc-700 bg-zinc-900 text-zinc-200 hover:text-white'
                }`}
              >
                Generate {fmt}
              </button>
            ))}
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <div className="lg:col-span-5 rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-2.5">
            <h3 className="font-display text-sm font-semibold text-white">
              Generated Reports ({reports.length})
            </h3>
            {reports.length === 0 ? (
              <p className="text-xs text-zinc-400">No reports generated yet. Click a format above to compile one.</p>
            ) : (
              reports.map((r) => (
                <div
                  key={r.id}
                  onClick={() => setPreviewReport(r)}
                  className="rounded-lg border border-zinc-800 bg-[#090b10] p-3 flex items-center justify-between gap-2 cursor-pointer hover:border-zinc-700"
                >
                  <div className="min-w-0">
                    <div className="font-mono text-xs text-white truncate">
                      {r.id} · {r.format.toUpperCase()}
                    </div>
                    <div className="text-[11px] text-zinc-400 truncate">
                      {r.findingsCount} findings · {r.createdAt.slice(0, 19).replace('T', ' ')}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      downloadReport(r);
                    }}
                    className="rounded-lg border border-zinc-700 bg-zinc-900 p-1.5 text-zinc-300 hover:text-white cursor-pointer shrink-0"
                    title="Download Report"
                  >
                    <Download className="w-3.5 h-3.5" />
                  </button>
                </div>
              ))
            )}
          </div>

          <div className="lg:col-span-7 rounded-xl border border-zinc-800 bg-[#0d1017] p-4 space-y-2">
            <div className="flex items-center justify-between">
              <h3 className="font-display text-sm font-semibold text-white">Report Preview</h3>
              {previewReport && (
                <button
                  type="button"
                  onClick={() => downloadReport(previewReport)}
                  className={`text-xs font-medium cursor-pointer ${accentText}`}
                >
                  Download {previewReport.id}
                </button>
              )}
            </div>
            <pre className="rounded-lg border border-zinc-800 bg-[#07090e] p-3 font-mono text-xs text-zinc-300 overflow-auto max-h-72 whitespace-pre-wrap">
              {previewReport?.content || 'Select or generate a report to inspect its compiled contents.'}
            </pre>
          </div>
        </div>

        {/* Audit Events + Jobs */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4">
            <h3 className="font-display text-sm font-semibold text-white mb-3">
              Audit History ({auditEvents.length})
            </h3>
            <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
              {auditEvents.map((evt) => (
                <div key={evt.id} className="rounded-lg border border-zinc-800/80 bg-[#090b10] p-2.5 text-xs">
                  <div className="flex items-center justify-between font-mono text-[11px] text-zinc-400">
                    <span>{evt.action} ({evt.actor})</span>
                    <span className={evt.outcome === 'blocked' ? 'text-amber-400' : 'text-emerald-400'}>
                      {evt.outcome.toUpperCase()}
                    </span>
                  </div>
                  <div className="text-zinc-300 mt-0.5">{evt.details}</div>
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4">
            <h3 className="font-display text-sm font-semibold text-white mb-3">
              Execution Job Queue ({jobs.length})
            </h3>
            <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
              {jobs.map((j) => (
                <div key={j.id} className="rounded-lg border border-zinc-800/80 bg-[#090b10] p-2.5 text-xs">
                  <div className="flex items-center justify-between font-mono text-[11px] text-zinc-400">
                    <span>{j.id} · {j.toolId}</span>
                    <span className={j.status === 'completed' ? 'text-emerald-400' : 'text-amber-400'}>
                      {j.status.toUpperCase()}
                    </span>
                  </div>
                  <div className="text-zinc-300 mt-0.5">{j.summary}</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    );
  }

  // 7. Autonomous Self-Healing Watchdog, AI Capability Builder & Offline PWA Engine
  if (section === 'self-healing') {
    return (
      <SelfHealingHub
        mode={mode}
        role={role}
        selfHealing={selfHealing}
        isOnline={offlineMeta.isOnline}
        offlineCached={offlineMeta.offlineCached}
        cachedAt={offlineMeta.cachedAt}
        queuedCount={offlineMeta.queuedCount}
        onRunWatchdog={onRunWatchdog}
        onToggleAutoHealSettings={async (patch) => {
          await onUpdateSettings(patch);
        }}
        onReportAndHealFault={onReportAndHealFault}
        onAiRepairIncident={onAiRepairIncident}
        onAiDevelopCapability={onAiDevelopCapability}
        onRunDynamicModule={onRunDynamicModule}
        onDeleteDynamicModule={onDeleteDynamicModule}
        onSyncOfflineQueue={onSyncOfflineQueue}
        busyAction={busyAction}
      />
    );
  }

  // 8. About, Founder Profile, Provenance API, Free License Activation & GitHub Update Consent
  if (section === 'about') {
    return (
      <AboutLicenseHub
        mode={mode}
        role={role}
        tools={tools}
        toolchain={toolchain}
        settings={settings}
        provenance={provenance}
        licenseStatus={licenseStatus}
        updateStatus={updateStatus}
        shield={shield}
        onRefreshProvenance={onRefreshProvenance}
        onDownloadClaimCertificate={onDownloadClaimCertificate}
        onActivateFreeLicense={onActivateFreeLicense}
        onVerifyLicenseKey={onVerifyLicenseKey}
        onCheckGithubUpdates={onCheckGithubUpdates}
        onRespondGithubUpdate={onRespondGithubUpdate}
        onSaveUpdatePreferences={onSaveUpdatePreferences}
        onVerifyShield={onVerifyShield}
        onResealShield={onResealShield}
        onExportVaultBundle={onExportVaultBundle}
        onOpenReleases={() => onOpenSection('releases')}
      />
    );
  }

  // 9. Multi-OS Desktop & Mobile Apps, Installers & Open-Source User Manual
  if (section === 'releases') {
    return (
      <DesktopReleasesHub
        mode={mode}
        catalog={distributionCatalog}
        onFetchReleaseFile={onFetchReleaseFile}
        onFetchUserManual={onFetchUserManual}
        onRebuildBinaries={onRebuildBinaries}
      />
    );
  }

  // 8. Settings, Enterprise Compliance Governance, Plugins & Software Installer
  return (
    <SettingsCenter
      section={section}
      mode={mode}
      role={role}
      settings={settings}
      plugins={plugins}
      tools={tools}
      toolchain={toolchain}
      attachedTools={attachedTools}
      aiProviders={aiProviders}
      activeAiProvider={activeAiProvider}
      aiProviderPresets={aiProviderPresets}
      onUpdateSettings={onUpdateSettings}
      onInstallToolchainTool={onInstallToolchainTool}
      onExecuteTool={onExecuteTool}
      onTogglePlugin={onTogglePlugin}
      onRecommendToolchain={onRecommendToolchain}
      onPrepareToolchainPlan={onPrepareToolchainPlan}
      onDownloadToolchainScript={onDownloadToolchainScript}
      onAttachGithubRepo={onAttachGithubRepo}
      onAttachSoftware={onAttachSoftware}
      onRunAttachedTool={onRunAttachedTool}
      onDetachAttachedTool={onDetachAttachedTool}
      onSaveAiProvider={onSaveAiProvider}
      onActivateAiProvider={onActivateAiProvider}
      onTestAiProvider={onTestAiProvider}
      onDeleteAiProvider={onDeleteAiProvider}
      onOpenSection={onOpenSection}
      busyAction={busyAction}
    />
  );
};
