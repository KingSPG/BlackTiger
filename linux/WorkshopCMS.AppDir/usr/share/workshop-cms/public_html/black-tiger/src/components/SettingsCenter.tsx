import React, { useEffect, useState } from 'react';
import {
  Building2,
  CheckCircle2,
  Download,
  GitBranch,
  KeyRound,
  Lock,
  Play,
  Plug,
  Save,
  ShieldCheck,
  Sparkles,
  Terminal as TerminalIcon,
  Trash2,
  Wrench,
} from 'lucide-react';
import type {
  AiProviderPreset,
  AiProviderRecord,
  AttachedToolRecord,
  OperationalMode,
  OperatorRole,
  PlatformSettings,
  PluginRecord,
  ToolDefinition,
  ToolchainInstallPlan,
  ToolchainInventory,
  ToolchainRecommendationResult,
} from '../types/blacktiger';

interface SettingsCenterProps {
  section: string;
  mode: OperationalMode;
  role: OperatorRole;
  settings: PlatformSettings | null;
  plugins: PluginRecord[];
  tools: ToolDefinition[];
  toolchain: ToolchainInventory | null;
  attachedTools: AttachedToolRecord[];
  aiProviders: AiProviderRecord[];
  activeAiProvider: AiProviderRecord | null;
  aiProviderPresets: AiProviderPreset[];
  onUpdateSettings: (patch: Partial<PlatformSettings>) => Promise<PlatformSettings | null>;
  onInstallToolchainTool: (
    toolId: string,
    targetOs?: string,
    executePip?: boolean
  ) => Promise<Record<string, unknown> | null>;
  onExecuteTool: (
    toolId: string,
    target?: string,
    scopeId?: string | null,
    params?: Record<string, unknown>
  ) => Promise<Record<string, unknown> | null>;
  onTogglePlugin: (pluginId: string, enabled: boolean) => Promise<void>;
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
  onOpenSection: (sectionId: string) => void;
  busyAction: string | null;
}

const DEFAULT_LOCAL_SETTINGS: PlatformSettings = {
  readOnlyDefault: true,
  strictScopeEnforcement: true,
  ssrfGuardEnabled: true,
  autoPlanOnCritical: true,
  dlpAutoRedact: true,
  defaultRateLimitRpm: 30,
  autonomousMaxSteps: 8,
  auditRetentionDays: 365,
  enterpriseOrgName: 'Global Security Operations',
  complianceFrameworks: ['SOC2', 'ISO27001', 'NIST_CSF', 'PCI_DSS', 'HIPAA'],
  cinematicTelemetry: true,
};

export const SettingsCenter: React.FC<SettingsCenterProps> = ({
  section,
  mode,
  role,
  settings,
  plugins,
  tools,
  toolchain,
  attachedTools,
  aiProviders,
  activeAiProvider,
  aiProviderPresets,
  onUpdateSettings,
  onInstallToolchainTool,
  onExecuteTool,
  onTogglePlugin,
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
  onOpenSection,
  busyAction,
}) => {
  const isSecurity = mode === 'security';
  const accentBtn = isSecurity
    ? 'bg-orange-500 text-zinc-950 hover:bg-orange-400'
    : 'bg-red-600 text-white hover:bg-red-500';
  const accentBorder = isSecurity ? 'border-orange-500/25' : 'border-red-500/30';
  const accentText = isSecurity ? 'text-orange-400' : 'text-red-400';

  const [govForm, setGovForm] = useState<PlatformSettings>(settings || DEFAULT_LOCAL_SETTINGS);
  const [savingSettings, setSavingSettings] = useState(false);
  const [complianceResult, setComplianceResult] = useState<Record<string, unknown> | null>(null);

  useEffect(() => {
    if (settings) setGovForm(settings);
  }, [settings]);

  // Toolchain & Installer states
  const [toolchainQuery, setToolchainQuery] = useState('container kubernetes sbom');
  const [toolchainOs, setToolchainOs] = useState('auto');
  const [toolchainRecs, setToolchainRecs] = useState<ToolchainRecommendationResult | null>(null);
  const [activeInstallPlan, setActiveInstallPlan] = useState<ToolchainInstallPlan | null>(null);
  const [installNotice, setInstallNotice] = useState<Record<string, unknown> | null>(null);
  const [installingId, setInstallingId] = useState<string | null>(null);
  const [selectedInstallIds, setSelectedInstallIds] = useState<string[]>([
    'nmap',
    'nuclei',
    'trivy',
    'gitleaks',
    'suricata',
    'yara-python',
  ]);

  // Multi-Company AI API Hub state
  const defaultPreset =
    aiProviderPresets.find((p) => p.providerType === 'openai') || aiProviderPresets[0] || null;
  const [selectedPresetType, setSelectedPresetType] = useState<string>(
    defaultPreset?.providerType || 'openai'
  );
  const [providerName, setProviderName] = useState<string>(defaultPreset?.company || 'OpenAI (GPT)');
  const [providerBaseUrl, setProviderBaseUrl] = useState<string>(
    defaultPreset?.defaultBaseUrl || 'https://api.openai.com/v1'
  );
  const [providerModelName, setProviderModelName] = useState<string>(
    defaultPreset?.defaultModel || 'gpt-4o'
  );
  const [providerApiKey, setProviderApiKey] = useState<string>('');
  const [providerBusy, setProviderBusy] = useState<boolean>(false);
  const [providerTestMsg, setProviderTestMsg] = useState<{ ok: boolean; text: string } | null>(null);

  // GitHub & External CLI Software Connector state
  const [githubUrl, setGithubUrl] = useState<string>('https://github.com/projectdiscovery/nuclei');
  const [githubClone, setGithubClone] = useState<boolean>(false);
  const [githubEntry, setGithubEntry] = useState<string>('');
  const [githubAlias, setGithubAlias] = useState<string>('');
  const [softName, setSoftName] = useState<string>('');
  const [softBinary, setSoftBinary] = useState<string>('');
  const [softArgs, setSoftArgs] = useState<string>('--version');
  const [runArgsMap, setRunArgsMap] = useState<Record<string, string>>({});
  const [attachedRunOutput, setAttachedRunOutput] = useState<Record<string, unknown> | null>(null);
  const [attachBusy, setAttachBusy] = useState<boolean>(false);

  const displayedToolchain = toolchainRecs
    ? toolchainRecs.recommendations
    : (toolchain?.tools || []).map((t) => ({
        id: t.id,
        name: t.name,
        binary: t.binary,
        category: t.category,
        license: t.license,
        repoUrl: t.repoUrl,
        purpose: t.purpose,
        pythonBridgeTool: t.pythonBridgeTool,
        installed: t.installed,
        detectedVersion: t.detectedVersion,
        installCommand:
          toolchainOs === 'windows'
            ? t.installCommands.windows_winget
            : toolchainOs === 'macos'
              ? t.installCommands.macos_brew
              : toolchainOs === 'linux'
                ? t.installCommands.linux_apt
                : toolchainOs === 'python'
                  ? t.installCommands.python_pkg
                  : t.recommendedInstallCommand,
        allInstallCommands: t.installCommands,
      }));

  const triggerScriptDownload = async () => {
    const osTarget =
      toolchainOs === 'auto'
        ? toolchain?.environment.osFamily || 'linux'
        : toolchainOs === 'python'
          ? 'linux'
          : toolchainOs;
    const res = await onDownloadToolchainScript(selectedInstallIds, osTarget);
    if (!res) return;
    const blob = new Blob([res.script], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = res.filename;
    a.click();
    URL.revokeObjectURL(url);
  };

  const selectedPreset =
    aiProviderPresets.find((p) => p.providerType === selectedPresetType) || null;

  const handleSelectPreset = (ptype: string) => {
    setSelectedPresetType(ptype);
    const preset = aiProviderPresets.find((p) => p.providerType === ptype);
    if (preset) {
      setProviderName(preset.company);
      setProviderBaseUrl(preset.defaultBaseUrl);
      setProviderModelName(preset.defaultModel);
    }
  };

  const complianceData =
    ((complianceResult?.data as Record<string, unknown> | undefined) || complianceResult) ?? null;
  const complianceFrameworks = Array.isArray(complianceData?.frameworks)
    ? (complianceData.frameworks as Array<Record<string, unknown>>)
    : [];

  const renderEnterpriseGovernance = () => (
    <div className="space-y-4">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        {/* Governance Policy Controls */}
        <div className="lg:col-span-7 rounded-xl border border-zinc-800 bg-[#0d1017] p-5 space-y-4">
          <div className="flex items-center justify-between gap-2">
            <div>
              <h3 className="font-display text-base font-bold text-white flex items-center gap-2">
                <ShieldCheck className={`w-4 h-4 ${accentText}`} />
                <span>Enterprise Governance, Safety Guardrails & Runtime Policy</span>
              </h3>
              <p className="text-xs text-zinc-400 mt-0.5">
                Persisted in SQLite (`platform_settings`). Enforced by Python Core across Security Mode & Hacking Mode.
              </p>
            </div>
            <span className="font-mono text-[11px] text-zinc-400 shrink-0">Role: {role.toUpperCase()}</span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
            <div>
              <label className="block text-zinc-400 mb-1">Enterprise Organization Label</label>
              <input
                type="text"
                value={govForm.enterpriseOrgName}
                onChange={(e) => setGovForm({ ...govForm, enterpriseOrgName: e.target.value })}
                className="w-full rounded-lg border border-zinc-800 bg-[#090b10] px-3 py-2 text-xs text-white"
              />
            </div>
            <div className="grid grid-cols-3 gap-2">
              <div>
                <label className="block text-zinc-400 mb-1">Rate RPM</label>
                <input
                  type="number"
                  min={5}
                  max={120}
                  value={govForm.defaultRateLimitRpm}
                  onChange={(e) =>
                    setGovForm({ ...govForm, defaultRateLimitRpm: Number(e.target.value) || 30 })
                  }
                  className="w-full rounded-lg border border-zinc-800 bg-[#090b10] px-2.5 py-2 font-mono text-xs text-white"
                />
              </div>
              <div>
                <label className="block text-zinc-400 mb-1">AI Steps</label>
                <input
                  type="number"
                  min={1}
                  max={12}
                  value={govForm.autonomousMaxSteps}
                  onChange={(e) =>
                    setGovForm({ ...govForm, autonomousMaxSteps: Number(e.target.value) || 8 })
                  }
                  className="w-full rounded-lg border border-zinc-800 bg-[#090b10] px-2.5 py-2 font-mono text-xs text-white"
                />
              </div>
              <div>
                <label className="block text-zinc-400 mb-1">Log Days</label>
                <input
                  type="number"
                  min={30}
                  max={3650}
                  value={govForm.auditRetentionDays}
                  onChange={(e) =>
                    setGovForm({ ...govForm, auditRetentionDays: Number(e.target.value) || 365 })
                  }
                  className="w-full rounded-lg border border-zinc-800 bg-[#090b10] px-2.5 py-2 font-mono text-xs text-white"
                />
              </div>
            </div>
          </div>

          {/* Toggle Matrix */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 text-xs">
            {(
              [
                ['readOnlyDefault', 'Read-Only Tool Default', 'Require approval before state changes'],
                ['strictScopeEnforcement', 'Strict Authorization Scope Gate', 'Verify owner attestation on active scans'],
                ['ssrfGuardEnabled', 'SSRF Guard (Loopback / Metadata Block)', 'Block private IP & 169.254.169.254 requests'],
                ['dlpAutoRedact', 'DLP Auto-Redaction in Findings & Logs', 'Mask AWS keys, JWTs, PAN cards & SSNs'],
                ['autoPlanOnCritical', 'Auto-Draft Remediation on Critical', 'Prepare rollback plans for critical hits'],
                ['cinematicTelemetry', 'Cinematic Live Telemetry Stream', 'Show step-by-step tactical stage logs'],
              ] as const
            ).map(([key, title, desc]) => (
              <label
                key={key}
                className="flex items-start gap-2.5 rounded-lg border border-zinc-800 bg-[#090b10] p-2.5 cursor-pointer hover:border-zinc-700"
              >
                <input
                  type="checkbox"
                  checked={Boolean(govForm[key])}
                  onChange={(e) => setGovForm({ ...govForm, [key]: e.target.checked })}
                  className="mt-0.5 rounded border-zinc-700 bg-zinc-900"
                />
                <div>
                  <div className="font-semibold text-white">{title}</div>
                  <div className="text-[11px] text-zinc-400">{desc}</div>
                </div>
              </label>
            ))}
          </div>

          {/* Active Compliance Frameworks */}
          <div className="space-y-1.5 text-xs">
            <div className="text-zinc-400">Monitored Enterprise Compliance Frameworks</div>
            <div className="flex flex-wrap gap-2">
              {['SOC2', 'ISO27001', 'NIST_CSF', 'PCI_DSS', 'HIPAA'].map((fw) => {
                const active = govForm.complianceFrameworks.includes(fw);
                return (
                  <button
                    key={fw}
                    type="button"
                    onClick={() =>
                      setGovForm({
                        ...govForm,
                        complianceFrameworks: active
                          ? govForm.complianceFrameworks.filter((x) => x !== fw)
                          : [...govForm.complianceFrameworks, fw],
                      })
                    }
                    className={`rounded-lg px-2.5 py-1 font-mono text-[11px] cursor-pointer border ${
                      active
                        ? 'border-emerald-500/40 bg-emerald-500/15 text-emerald-300'
                        : 'border-zinc-800 bg-[#090b10] text-zinc-400'
                    }`}
                  >
                    {fw}
                  </button>
                );
              })}
            </div>
          </div>

          <button
            type="button"
            disabled={savingSettings || role !== 'admin'}
            onClick={async () => {
              setSavingSettings(true);
              try {
                await onUpdateSettings(govForm);
              } finally {
                setSavingSettings(false);
              }
            }}
            className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-xs font-semibold cursor-pointer disabled:opacity-50 ${accentBtn}`}
          >
            <Save className="w-3.5 h-3.5" />
            <span>
              {role !== 'admin'
                ? 'Admin Role Required to Persist Settings'
                : savingSettings
                  ? 'Saving Settings...'
                  : 'Save Enterprise Governance Policy'}
            </span>
          </button>
        </div>

        {/* Compliance Readiness Evaluator */}
        <div className="lg:col-span-5 rounded-xl border border-zinc-800 bg-[#0d1017] p-5 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h3 className="font-display text-base font-bold text-white flex items-center gap-2">
              <Building2 className={`w-4 h-4 ${accentText}`} />
              <span>Enterprise Compliance Readiness</span>
            </h3>
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={async () => {
                const res = await onExecuteTool('enterprise.compliance_audit', 'all', null, {
                  framework: 'all',
                });
                if (res) setComplianceResult(res);
              }}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold cursor-pointer ${accentBtn}`}
            >
              <Play className="w-3.5 h-3.5" />
              <span>Run Audit</span>
            </button>
          </div>
          <p className="text-xs text-zinc-400">
            Score live workspace posture against SOC 2 Type II, ISO/IEC 27001:2022, NIST CSF 2.0, PCI-DSS v4.0, and HIPAA controls.
          </p>

          {complianceFrameworks.length === 0 ? (
            <div className="rounded-lg border border-dashed border-zinc-800 p-6 text-center text-xs text-zinc-400">
              Click <strong className="text-zinc-200">Run Audit</strong> or execute{' '}
              <span className="font-mono text-zinc-300">bt enterprise compliance all</span> to compute live control readiness.
            </div>
          ) : (
            <div className="space-y-2.5 text-xs">
              <div className="rounded-lg border border-emerald-500/30 bg-emerald-950/20 px-3 py-2 flex items-center justify-between">
                <span className="text-zinc-200 font-medium">Aggregate Enterprise Readiness</span>
                <span className="font-display text-base font-bold text-emerald-300 tabular-nums">
                  {String(complianceData?.overallReadinessPct ?? 0)}%
                </span>
              </div>
              <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
                {complianceFrameworks.map((fw) => (
                  <div key={String(fw.id)} className="rounded-lg border border-zinc-800 bg-[#090b10] p-3 space-y-1.5">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-white">{String(fw.name)}</span>
                      <span className="font-mono font-bold text-emerald-300">{String(fw.readinessScore)}%</span>
                    </div>
                    <div className="space-y-1">
                      {Array.isArray(fw.controls) &&
                        (fw.controls as Array<Record<string, string>>).map((c) => (
                          <div key={c.id} className="flex items-center justify-between text-[11px]">
                            <span className="text-zinc-400 truncate">
                              {c.id} · {c.title}
                            </span>
                            <span
                              className={
                                c.status === 'pass'
                                  ? 'font-mono text-emerald-400'
                                  : c.status === 'warn'
                                    ? 'font-mono text-amber-300'
                                    : 'font-mono text-rose-400'
                              }
                            >
                              {c.status.toUpperCase()}
                            </span>
                          </div>
                        ))}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );

  const renderAiProviderHub = () => (
    <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-5 space-y-4">
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
        <div>
          <h3 className="font-display text-base font-bold text-white flex items-center gap-2">
            <KeyRound className={`w-4 h-4 ${accentText}`} />
            <span>Multi-Company AI API Hub (Bring Your Own AI Engine)</span>
          </h3>
          <p className="text-xs text-zinc-400 mt-0.5">
            Connect any AI platform API (OpenAI, Anthropic Claude, Google Gemini, Groq, OpenRouter, DeepSeek, Mistral, xAI Grok, Ollama Local, or Custom HTTPS endpoints). Credentials remain strictly server-side and masked.
          </p>
        </div>
        {activeAiProvider && (
          <div className="rounded-lg border border-emerald-500/35 bg-emerald-950/20 px-3 py-1.5 text-xs font-mono text-emerald-300 shrink-0">
            Active: {activeAiProvider.name} · {activeAiProvider.modelName}
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div className="lg:col-span-6 space-y-2.5">
          <div className="text-xs font-semibold text-zinc-200">
            Configured AI Providers ({aiProviders.length})
          </div>
          <div className="space-y-2 max-h-80 overflow-y-auto pr-1">
            {aiProviders.map((prv) => (
              <div
                key={prv.id}
                className={`rounded-xl border p-3 text-xs space-y-2 ${
                  prv.isActive ? `${accentBorder} bg-zinc-900/80` : 'border-zinc-800 bg-[#090b10]'
                }`}
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="font-display font-bold text-white truncate">{prv.name}</span>
                    {prv.isActive && (
                      <span className="rounded bg-emerald-500/20 px-1.5 py-0.5 text-[10px] font-mono text-emerald-300">
                        ACTIVE
                      </span>
                    )}
                  </div>
                  <div className="font-mono text-[11px] text-zinc-400 truncate mt-0.5">
                    {prv.providerType} · {prv.modelName}
                  </div>
                  <div className="font-mono text-[11px] text-zinc-500 truncate">
                    {prv.baseUrl || 'Platform Managed Endpoint'} · Key: {prv.maskedKey}
                  </div>
                </div>
                <div className="flex flex-wrap gap-1.5 pt-1">
                  {!prv.isActive && (
                    <button
                      type="button"
                      disabled={providerBusy}
                      onClick={async () => {
                        setProviderBusy(true);
                        try {
                          await onActivateAiProvider(prv.id);
                        } finally {
                          setProviderBusy(false);
                        }
                      }}
                      className={`rounded-md px-2.5 py-1 text-[11px] font-semibold cursor-pointer ${accentBtn}`}
                    >
                      Activate
                    </button>
                  )}
                  <button
                    type="button"
                    disabled={providerBusy}
                    onClick={async () => {
                      setProviderBusy(true);
                      try {
                        const res = await onTestAiProvider(prv.id);
                        setProviderTestMsg({ ok: res.ok, text: `${prv.name}: ${res.message}` });
                      } finally {
                        setProviderBusy(false);
                      }
                    }}
                    className="rounded-md border border-zinc-700 bg-zinc-900 px-2.5 py-1 text-[11px] text-zinc-200 hover:text-white cursor-pointer"
                  >
                    Test Connection
                  </button>
                  {prv.id !== 'PRV-BUILTIN-GEMINI' && (
                    <button
                      type="button"
                      disabled={providerBusy}
                      onClick={() => void onDeleteAiProvider(prv.id)}
                      className="rounded-md border border-rose-500/35 bg-rose-950/30 px-2 py-1 text-[11px] text-rose-300 hover:text-white cursor-pointer inline-flex items-center gap-1"
                    >
                      <Trash2 className="w-3 h-3" />
                      <span>Remove</span>
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
          {providerTestMsg && (
            <div
              className={`rounded-lg border px-3 py-2 text-xs ${
                providerTestMsg.ok
                  ? 'border-emerald-500/35 bg-emerald-950/25 text-emerald-200'
                  : 'border-amber-500/35 bg-amber-950/25 text-amber-200'
              }`}
            >
              {providerTestMsg.text}
            </div>
          )}
        </div>

        <form
          onSubmit={async (e) => {
            e.preventDefault();
            setProviderBusy(true);
            try {
              const saved = await onSaveAiProvider({
                name: providerName.trim(),
                providerType: selectedPresetType,
                baseUrl: providerBaseUrl.trim(),
                modelName: providerModelName.trim(),
                apiKey: providerApiKey.trim(),
                activate: true,
              });
              if (saved) setProviderApiKey('');
            } finally {
              setProviderBusy(false);
            }
          }}
          className="lg:col-span-6 rounded-xl border border-zinc-800 bg-[#090b10] p-4 space-y-3"
        >
          <div className="flex items-center justify-between">
            <h4 className="font-display text-sm font-bold text-white flex items-center gap-2">
              <Sparkles className={`w-4 h-4 ${accentText}`} />
              <span>Add Custom AI Company API</span>
            </h4>
            <span className="font-mono text-[10px] text-zinc-500">BTCL: bt ai providers</span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 text-xs">
            <div>
              <label className="block text-zinc-400 mb-1">AI Company / Protocol</label>
              <select
                value={selectedPresetType}
                onChange={(e) => handleSelectPreset(e.target.value)}
                className="w-full rounded-lg border border-zinc-800 bg-[#0d1017] px-2.5 py-2 text-xs text-white"
              >
                {aiProviderPresets
                  .filter((p) => p.providerType !== 'builtin_gemini')
                  .map((p) => (
                    <option key={p.providerType} value={p.providerType}>
                      {p.company}
                    </option>
                  ))}
              </select>
            </div>
            <div>
              <label className="block text-zinc-400 mb-1">Display Label</label>
              <input
                type="text"
                required
                value={providerName}
                onChange={(e) => setProviderName(e.target.value)}
                placeholder="e.g. My Company OpenAI"
                className="w-full rounded-lg border border-zinc-800 bg-[#0d1017] px-3 py-2 text-xs text-white"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 text-xs">
            <div>
              <label className="block text-zinc-400 mb-1">API Base URL</label>
              <input
                type="url"
                required
                value={providerBaseUrl}
                onChange={(e) => setProviderBaseUrl(e.target.value)}
                className="w-full rounded-lg border border-zinc-800 bg-[#0d1017] px-3 py-2 font-mono text-xs text-white"
              />
            </div>
            <div>
              <label className="block text-zinc-400 mb-1">Model Name</label>
              <input
                type="text"
                required
                value={providerModelName}
                onChange={(e) => setProviderModelName(e.target.value)}
                className="w-full rounded-lg border border-zinc-800 bg-[#0d1017] px-3 py-2 font-mono text-xs text-white"
              />
              {selectedPreset && selectedPreset.suggestedModels.length > 0 && (
                <div className="mt-1.5 flex flex-wrap gap-1">
                  {selectedPreset.suggestedModels.map((m) => (
                    <button
                      key={m}
                      type="button"
                      onClick={() => setProviderModelName(m)}
                      className="rounded border border-zinc-800 bg-zinc-900 px-1.5 py-0.5 text-[10px] font-mono text-zinc-300 hover:text-white cursor-pointer"
                    >
                      {m}
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>

          <div className="text-xs">
            <label className="block text-zinc-400 mb-1">
              API Credential {selectedPreset?.requiresUserCredential === false ? '(Optional for Local Ollama)' : '(Stored Server-Side Only)'}
            </label>
            <input
              type="password"
              required={selectedPreset?.requiresUserCredential !== false}
              value={providerApiKey}
              onChange={(e) => setProviderApiKey(e.target.value)}
              placeholder="sk-... / anthropic-... / AIza... / gsk_..."
              autoComplete="off"
              className="w-full rounded-lg border border-zinc-800 bg-[#0d1017] px-3 py-2 font-mono text-xs text-white"
            />
          </div>

          <button
            type="submit"
            disabled={providerBusy}
            className={`w-full rounded-lg py-2 text-xs font-semibold cursor-pointer disabled:opacity-50 ${accentBtn}`}
          >
            Save & Activate Custom AI Provider
          </button>
        </form>
      </div>
    </div>
  );

  const renderExternalConnector = () => (
    <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-5 space-y-4">
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
        <div>
          <h3 className="font-display text-base font-bold text-white flex items-center gap-2">
            <Plug className={`w-4 h-4 ${accentText}`} />
            <span>GitHub Open-Source & External CLI Software Connector</span>
          </h3>
          <p className="text-xs text-zinc-400 mt-0.5">
            Attach any GitHub repository or desktop CLI tool directly into BLACK TIGER (<span className="font-mono text-zinc-300">bt github connect</span>, <span className="font-mono text-zinc-300">bt tool attach</span>, <span className="font-mono text-zinc-300">bt tool run</span>).
          </p>
        </div>
        <button
          type="button"
          onClick={() => onOpenSection('terminal')}
          className="rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-1.5 text-xs font-medium text-zinc-200 hover:text-white cursor-pointer whitespace-nowrap"
        >
          Open BTCL Terminal
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            if (!githubUrl.trim()) return;
            setAttachBusy(true);
            try {
              await onAttachGithubRepo({
                repoUrl: githubUrl.trim(),
                clone: githubClone,
                entrypoint: githubEntry.trim() || undefined,
                name: githubAlias.trim() || undefined,
              });
              setGithubEntry('');
              setGithubAlias('');
            } finally {
              setAttachBusy(false);
            }
          }}
          className="rounded-xl border border-zinc-800 bg-[#090b10] p-4 space-y-2.5 text-xs"
        >
          <div className="font-display text-sm font-bold text-white flex items-center gap-2">
            <GitBranch className={`w-4 h-4 ${accentText}`} />
            <span>Connect GitHub Repository</span>
          </div>
          <input
            type="url"
            required
            value={githubUrl}
            onChange={(e) => setGithubUrl(e.target.value)}
            placeholder="https://github.com/owner/repository"
            className="w-full rounded-lg border border-zinc-800 bg-[#0d1017] px-3 py-2 font-mono text-xs text-white"
          />
          <div className="grid grid-cols-2 gap-2">
            <input
              type="text"
              value={githubAlias}
              onChange={(e) => setGithubAlias(e.target.value)}
              placeholder="Alias (optional)"
              className="rounded-lg border border-zinc-800 bg-[#0d1017] px-3 py-2 text-xs text-white"
            />
            <input
              type="text"
              value={githubEntry}
              onChange={(e) => setGithubEntry(e.target.value)}
              placeholder="Entry script (e.g. main.py)"
              className="rounded-lg border border-zinc-800 bg-[#0d1017] px-3 py-2 font-mono text-xs text-white"
            />
          </div>
          <label className="inline-flex items-center gap-2 text-zinc-300 cursor-pointer">
            <input
              type="checkbox"
              checked={githubClone}
              onChange={(e) => setGithubClone(e.target.checked)}
              className="rounded border-zinc-700 bg-zinc-900"
            />
            <span>Clone shallowly into confined workspace (`git clone --depth 1`)</span>
          </label>
          <button
            type="submit"
            disabled={attachBusy}
            className={`w-full rounded-lg py-2 text-xs font-semibold cursor-pointer disabled:opacity-50 ${accentBtn}`}
          >
            Attach GitHub Repository
          </button>
        </form>

        <form
          onSubmit={async (e) => {
            e.preventDefault();
            if (!softName.trim() || !softBinary.trim()) return;
            setAttachBusy(true);
            try {
              await onAttachSoftware({
                name: softName.trim(),
                binaryOrEntry: softBinary.trim(),
                defaultArgs: softArgs.trim() || '--version',
              });
              setSoftName('');
              setSoftBinary('');
            } finally {
              setAttachBusy(false);
            }
          }}
          className="rounded-xl border border-zinc-800 bg-[#090b10] p-4 space-y-2.5 text-xs"
        >
          <div className="font-display text-sm font-bold text-white flex items-center gap-2">
            <TerminalIcon className={`w-4 h-4 ${accentText}`} />
            <span>Connect External Software / CLI Binary</span>
          </div>
          <div className="grid grid-cols-2 gap-2">
            <input
              type="text"
              required
              value={softName}
              onChange={(e) => setSoftName(e.target.value)}
              placeholder="Tool Name (e.g. httpx)"
              className="rounded-lg border border-zinc-800 bg-[#0d1017] px-3 py-2 text-xs text-white"
            />
            <input
              type="text"
              required
              value={softBinary}
              onChange={(e) => setSoftBinary(e.target.value)}
              placeholder="Executable (e.g. python3, nmap)"
              className="rounded-lg border border-zinc-800 bg-[#0d1017] px-3 py-2 font-mono text-xs text-white"
            />
          </div>
          <input
            type="text"
            value={softArgs}
            onChange={(e) => setSoftArgs(e.target.value)}
            placeholder="Default args (e.g. --version)"
            className="w-full rounded-lg border border-zinc-800 bg-[#0d1017] px-3 py-2 font-mono text-xs text-white"
          />
          <button
            type="submit"
            disabled={attachBusy}
            className="w-full rounded-lg border border-zinc-700 bg-zinc-900 py-2 text-xs font-semibold text-white hover:bg-zinc-800 cursor-pointer disabled:opacity-50"
          >
            Connect Software to BLACK TIGER
          </button>
        </form>
      </div>

      {/* Connected Tools */}
      <div className="space-y-2.5">
        <div className="text-xs font-semibold text-zinc-200">
          Connected External Software & GitHub Tools ({attachedTools.length})
        </div>
        {attachedTools.length === 0 ? (
          <div className="rounded-lg border border-dashed border-zinc-800 p-4 text-center text-xs text-zinc-400">
            No custom external CLI tools attached yet. Use the installer below or attach any tool above.
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {attachedTools.map((tool) => (
              <div
                key={tool.id}
                className="rounded-xl border border-zinc-800 bg-[#090b10] p-3.5 space-y-2 text-xs"
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="font-display font-bold text-white truncate">{tool.name}</span>
                      <span className="font-mono text-[10px] text-zinc-500">{tool.id}</span>
                    </div>
                    <div className="font-mono text-[11px] text-zinc-400 truncate mt-0.5">
                      {tool.sourceType} · Entry: {tool.binaryOrEntry}
                    </div>
                  </div>
                  <span
                    className={`rounded px-2 py-0.5 text-[10px] font-mono shrink-0 ${
                      tool.installStatus === 'cloned' || tool.installStatus === 'binary_found'
                        ? 'bg-emerald-500/20 text-emerald-300'
                        : 'bg-amber-500/20 text-amber-300'
                    }`}
                  >
                    {tool.installStatus}
                  </span>
                </div>

                <div className="flex items-center gap-2 pt-1">
                  <input
                    type="text"
                    value={runArgsMap[tool.id] ?? tool.defaultArgs}
                    onChange={(e) => setRunArgsMap((prev) => ({ ...prev, [tool.id]: e.target.value }))}
                    className="flex-1 rounded-md border border-zinc-800 bg-[#0d1017] px-2.5 py-1 font-mono text-[11px] text-white"
                  />
                  <button
                    type="button"
                    disabled={attachBusy}
                    onClick={async () => {
                      setAttachBusy(true);
                      try {
                        const res = await onRunAttachedTool(
                          tool.id,
                          runArgsMap[tool.id] ?? tool.defaultArgs
                        );
                        if (res) setAttachedRunOutput(res);
                      } finally {
                        setAttachBusy(false);
                      }
                    }}
                    className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 text-[11px] font-semibold cursor-pointer shrink-0 ${accentBtn}`}
                  >
                    <Play className="w-3 h-3" />
                    <span>Run</span>
                  </button>
                  <button
                    type="button"
                    disabled={attachBusy}
                    onClick={() => void onDetachAttachedTool(tool.id)}
                    className="rounded-md border border-zinc-700 bg-zinc-900 p-1 text-zinc-400 hover:text-rose-300 cursor-pointer shrink-0"
                    title="Detach Tool"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}

        {attachedRunOutput && (
          <div className="rounded-xl border border-zinc-800 bg-[#07090e] p-3 space-y-1.5">
            <div className="flex items-center justify-between text-xs font-semibold text-white">
              <span>Attached Tool Execution Output</span>
              <button
                type="button"
                onClick={() => setAttachedRunOutput(null)}
                className="text-zinc-400 hover:text-white cursor-pointer text-[11px]"
              >
                Clear
              </button>
            </div>
            <pre className="overflow-x-auto font-mono text-[11px] text-zinc-300 max-h-56">
              {JSON.stringify(attachedRunOutput, null, 2)}
            </pre>
          </div>
        )}
      </div>
    </div>
  );

  return (
    <div className="space-y-5">
      <div className={`rounded-xl border ${accentBorder} bg-[#0d1017] p-5`}>
        <h2 className="font-display text-xl font-bold text-white">
          {section === 'plugins'
            ? 'Plugins, Software Installer & Registered Modules'
            : 'Enterprise Governance, Compliance, AI APIs & Toolchain Installer'}
        </h2>
        <p className="text-xs text-zinc-400 mt-0.5">
          Configure platform security guardrails, run SOC2/ISO27001/NIST/PCI/HIPAA compliance audits, connect any company AI API, attach GitHub repos, and install/wire open-source cybersecurity software.
        </p>
      </div>

      {section === 'settings' ? (
        <>
          {renderEnterpriseGovernance()}
          {renderAiProviderHub()}
          {renderExternalConnector()}
        </>
      ) : (
        <>
          {renderExternalConnector()}
          {renderAiProviderHub()}
        </>
      )}

      {/* Open-Source Toolchain Recommender & One-Click Software Installer Center */}
      <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-5 space-y-4">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
          <div>
            <h3 className="font-display text-base font-bold text-white flex items-center gap-2">
              <Wrench className={`w-4 h-4 ${accentText}`} />
              <span>22-Tool Open-Source Cybersecurity Software Installer & Catalog</span>
            </h3>
            {toolchain && (
              <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-zinc-400 font-mono">
                <span>Host: {toolchain.environment.os} ({toolchain.environment.arch})</span>
                <span aria-hidden="true">·</span>
                <span>Python {toolchain.environment.pythonVersion}</span>
                <span aria-hidden="true">·</span>
                <span className="tabular-nums text-emerald-300">
                  {toolchain.installedCount}/{toolchain.totalCatalogCount} Binaries Ready on PATH
                </span>
              </div>
            )}
          </div>
          <button
            type="button"
            onClick={() => void triggerScriptDownload()}
            className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-xs font-semibold cursor-pointer whitespace-nowrap ${accentBtn}`}
          >
            <Download className="w-3.5 h-3.5" />
            <span>Download Cross-OS Setup Bundle ({selectedInstallIds.length} Selected)</span>
          </button>
        </div>

        <form
          onSubmit={async (e) => {
            e.preventDefault();
            const res = await onRecommendToolchain(
              toolchainQuery,
              toolchainOs === 'auto' ? undefined : toolchainOs
            );
            if (res) setToolchainRecs(res);
          }}
          className="grid grid-cols-1 md:grid-cols-12 gap-2.5"
        >
          <input
            type="text"
            value={toolchainQuery}
            onChange={(e) => setToolchainQuery(e.target.value)}
            placeholder="Describe task (e.g. suricata ids, volatility memory forensics, amass subdomain, yara, container)..."
            className="md:col-span-7 rounded-lg border border-zinc-800 bg-[#090b10] px-3 py-2 text-xs text-white focus:outline-none"
          />
          <select
            value={toolchainOs}
            onChange={(e) => setToolchainOs(e.target.value)}
            className="md:col-span-3 rounded-lg border border-zinc-800 bg-[#090b10] px-3 py-2 text-xs text-white"
          >
            <option value="auto">Auto-Detected Host OS</option>
            <option value="windows">Windows Desktop (winget)</option>
            <option value="linux">Linux / Kali / Ubuntu (apt)</option>
            <option value="macos">macOS (Homebrew)</option>
            <option value="python">Python Package (pip)</option>
          </select>
          <div className="md:col-span-2 flex gap-2">
            <button
              type="submit"
              className="flex-1 rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-2 text-xs font-semibold text-white hover:bg-zinc-800 cursor-pointer"
            >
              Recommend
            </button>
            {toolchainRecs && (
              <button
                type="button"
                onClick={() => setToolchainRecs(null)}
                className="rounded-lg border border-zinc-800 bg-[#090b10] px-2.5 py-2 text-xs text-zinc-400 hover:text-white cursor-pointer"
              >
                All
              </button>
            )}
          </div>
        </form>

        {installNotice && (
          <div className="rounded-xl border border-emerald-500/35 bg-emerald-950/20 p-3.5 text-xs space-y-1.5">
            <div className="flex items-center justify-between">
              <span className="font-semibold text-emerald-300 flex items-center gap-1.5">
                <CheckCircle2 className="w-4 h-4" />
                <span>{String(installNotice.message || 'Toolchain installation action processed.')}</span>
              </span>
              <button
                type="button"
                onClick={() => setInstallNotice(null)}
                className="text-zinc-400 hover:text-white cursor-pointer"
              >
                Dismiss
              </button>
            </div>
            {Boolean(installNotice.plan) && typeof installNotice.plan === 'object' && (
              <div className="rounded bg-black/50 border border-zinc-800 px-2.5 py-1.5 font-mono text-[11px] text-zinc-200">
                Desktop Command: {String((installNotice.plan as Record<string, unknown>).recommendedCommand || '')}
              </div>
            )}
          </div>
        )}

        {activeInstallPlan && (
          <div className={`rounded-xl border ${accentBorder} bg-[#090b10] p-4 space-y-2 text-xs`}>
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
              <div className="font-display font-bold text-white">
                {activeInstallPlan.planId} · {activeInstallPlan.name} ({activeInstallPlan.targetOsKey})
              </div>
              <button
                type="button"
                onClick={() => setActiveInstallPlan(null)}
                className="text-zinc-400 hover:text-white cursor-pointer self-start sm:self-auto"
              >
                Close Plan
              </button>
            </div>
            <p className="text-zinc-300">{activeInstallPlan.integrationNote}</p>
            <div className="rounded-lg border border-zinc-800 bg-black/50 p-2.5 font-mono text-[11px] text-emerald-300 overflow-x-auto">
              {activeInstallPlan.recommendedCommand}
            </div>
          </div>
        )}

        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-3">
          {displayedToolchain.map((item) => {
            const isChecked = selectedInstallIds.includes(item.id);
            const isBusy = installingId === item.id;
            return (
              <div
                key={item.id}
                className="rounded-xl border border-zinc-800/90 bg-[#090b10] p-3.5 flex flex-col justify-between gap-3"
              >
                <div className="space-y-1.5">
                  <div className="flex items-center justify-between gap-2 text-[11px] text-zinc-400 font-mono">
                    <span className="truncate">
                      {item.license} · {item.binary}
                    </span>
                    <span className={item.installed ? 'text-emerald-400 font-semibold' : 'text-amber-400'}>
                      {item.installed ? 'Installed on PATH' : 'Desktop Install Ready'}
                    </span>
                  </div>
                  <div className="font-display text-sm font-bold text-white">{item.name}</div>
                  <p className="text-xs text-zinc-400 leading-relaxed">{item.purpose}</p>
                  <div className="font-mono text-[11px] text-zinc-500">
                    Python Bridge: {item.pythonBridgeTool}
                  </div>
                  <div className="rounded bg-black/50 border border-zinc-800/80 px-2.5 py-1.5 font-mono text-[11px] text-zinc-300 overflow-x-auto whitespace-nowrap">
                    {item.installCommand || item.allInstallCommands.python_pkg}
                  </div>
                </div>

                <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                  <label className="inline-flex items-center gap-1.5 text-xs text-zinc-300 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={isChecked}
                      onChange={() =>
                        setSelectedInstallIds((prev) =>
                          prev.includes(item.id) ? prev.filter((x) => x !== item.id) : [...prev, item.id]
                        )
                      }
                      className="rounded border-zinc-700 bg-zinc-900"
                    />
                    <span>Bundle</span>
                  </label>
                  <div className="flex items-center gap-1.5">
                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={async () => {
                        setInstallingId(item.id);
                        try {
                          const res = await onInstallToolchainTool(
                            item.id,
                            toolchainOs === 'auto' ? undefined : toolchainOs,
                            true
                          );
                          if (res) setInstallNotice(res);
                        } finally {
                          setInstallingId(null);
                        }
                      }}
                      className={`rounded-lg px-2.5 py-1 text-xs font-semibold cursor-pointer disabled:opacity-50 whitespace-nowrap ${accentBtn}`}
                    >
                      {isBusy ? 'Working...' : item.installed ? 'Wire Tool' : 'Install / Wire'}
                    </button>
                    <button
                      type="button"
                      onClick={async () => {
                        const plan = await onPrepareToolchainPlan(
                          item.id,
                          toolchainOs === 'auto' ? undefined : toolchainOs
                        );
                        if (plan) setActiveInstallPlan(plan);
                      }}
                      className="rounded-lg border border-zinc-700 bg-zinc-900 px-2.5 py-1 text-xs font-medium text-zinc-200 hover:text-white cursor-pointer whitespace-nowrap"
                    >
                      Plan
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Plugins Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {plugins.map((plg) => (
          <div key={plg.id} className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4 flex flex-col justify-between gap-3">
            <div>
              <div className="flex items-center justify-between text-xs">
                <span className="font-mono text-zinc-400">{plg.category} · v{plg.version}</span>
                <span className="capitalize text-emerald-400">{plg.verificationStatus}</span>
              </div>
              <h3 className="mt-1 font-display text-sm font-bold text-white">{plg.name}</h3>
              <p className="mt-1 text-xs text-zinc-400">{plg.description}</p>
              <div className="mt-2 font-mono text-[11px] text-zinc-500">
                BTCL: {plg.btclCommands.join(', ')}
              </div>
            </div>
            <button
              type="button"
              onClick={() => void onTogglePlugin(plg.id, !plg.enabled)}
              className={`w-full rounded-lg py-1.5 text-xs font-semibold cursor-pointer ${
                plg.enabled
                  ? 'border border-emerald-500/35 bg-emerald-500/15 text-emerald-300'
                  : 'border border-zinc-700 bg-zinc-900 text-zinc-400'
              }`}
            >
              {plg.enabled ? 'Enabled' : 'Disabled'}
            </button>
          </div>
        ))}
      </div>

      {/* Registered Backend Tool Registry Table */}
      <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4">
        <h3 className="font-display text-sm font-semibold text-white mb-3">
          Registered Backend Tool Registry ({tools.length})
        </h3>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-zinc-800 text-zinc-400">
                <th className="py-2 pr-3">Tool ID</th>
                <th className="py-2 pr-3">Risk Class</th>
                <th className="py-2 pr-3">Scope Required</th>
                <th className="py-2 pr-3">Human Approval</th>
                <th className="py-2">Permitted Roles</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-800/60 font-mono">
              {tools.map((t) => (
                <tr key={t.id}>
                  <td className="py-2.5 pr-3 text-white">{t.id}</td>
                  <td className="py-2.5 pr-3 text-zinc-300">{t.riskClassification}</td>
                  <td className="py-2.5 pr-3 text-zinc-300">{t.requiresAuthorizationScope ? 'Yes' : 'No'}</td>
                  <td className="py-2.5 pr-3 text-zinc-300">{t.requiresApproval ? 'Required' : 'No'}</td>
                  <td className="py-2.5 text-zinc-400">{t.requiredPermissions.join(', ')}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
