import React, { useState } from 'react';
import {
  Activity,
  Bot,
  CheckCircle2,
  Code2,
  Cpu,
  HardDriveDownload,
  Play,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Trash2,
  Wifi,
  WifiOff,
  Wrench,
} from 'lucide-react';
import type {
  DynamicPythonModule,
  OperationalMode,
  OperatorRole,
  PlatformSettings,
  SelfHealingWatchdogReport,
} from '../types/blacktiger';
import { PWAInstallButton } from './PWAInstallButton';

interface SelfHealingHubProps {
  mode: OperationalMode;
  role: OperatorRole;
  selfHealing: SelfHealingWatchdogReport | null;
  isOnline: boolean;
  offlineCached: boolean;
  cachedAt: string | null;
  queuedCount: number;
  onRunWatchdog: () => Promise<void>;
  onToggleAutoHealSettings: (patch: Partial<PlatformSettings>) => Promise<void>;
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
  busyAction: string | null;
}

export const SelfHealingHub: React.FC<SelfHealingHubProps> = ({
  mode,
  role,
  selfHealing,
  isOnline,
  offlineCached,
  cachedAt,
  queuedCount,
  onRunWatchdog,
  onToggleAutoHealSettings,
  onReportAndHealFault,
  onAiRepairIncident,
  onAiDevelopCapability,
  onRunDynamicModule,
  onDeleteDynamicModule,
  onSyncOfflineQueue,
  busyAction,
}) => {
  const isSecurity = mode === 'security';
  const accentBorder = isSecurity ? 'border-orange-500/25' : 'border-red-500/30';
  const accentText = isSecurity ? 'text-orange-400' : 'text-red-400';
  const accentBtn = isSecurity
    ? 'bg-orange-500 text-zinc-950 hover:bg-orange-400'
    : 'bg-red-600 text-white hover:bg-red-500';

  const [faultSubsystem, setFaultSubsystem] = useState('backend_capability');
  const [faultType, setFaultType] = useState('MissingCapabilityOrError');
  const [faultMessage, setFaultMessage] = useState('');
  const [devRequirement, setDevRequirement] = useState('');
  const [devModName, setDevModName] = useState('');
  const [moduleTargetInput, setModuleTargetInput] = useState<Record<string, string>>({});
  const [moduleRunOutputs, setModuleRunOutputs] = useState<Record<string, unknown>>({});
  const [expandedModuleId, setExpandedModuleId] = useState<string | null>(null);

  const subsystems = selfHealing?.subsystems || [];
  const incidents = selfHealing?.incidents || [];
  const dynamicModules: DynamicPythonModule[] = selfHealing?.dynamicModules || [];

  const handleSubmitFault = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!faultMessage.trim()) return;
    await onReportAndHealFault({
      subsystem: faultSubsystem,
      errorType: faultType,
      errorMessage: faultMessage.trim(),
      autoDispatchAi: true,
    });
    setFaultMessage('');
  };

  const handleDevelopSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!devRequirement.trim()) return;
    const res = await onAiDevelopCapability(devRequirement.trim(), devModName.trim() || undefined);
    if (res) {
      setDevRequirement('');
      setDevModName('');
    }
  };

  return (
    <div className="space-y-5">
      {/* Top Watchdog & Offline Capability Banner */}
      <div className={`rounded-xl border ${accentBorder} bg-[#0d1017] p-5 flex flex-col lg:flex-row lg:items-center justify-between gap-4`}>
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2.5">
            <RefreshCw className={`w-5 h-5 ${accentText}`} />
            <h2 className="font-display text-xl font-bold text-white">
              Autonomous Self-Healing &amp; Offline Engine
            </h2>
          </div>
          <p className="text-xs text-zinc-300 max-w-3xl leading-relaxed">
            Continuous Python core watchdog detects subsystem faults and automatically repairs database/scope corruption offline, or dispatches structured diagnostics to the connected AI API to repair bugs and synthesize AST-sandboxed Python modules. Full PWA caching keeps the interface and local Python backend usable offline.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5 shrink-0">
          <PWAInstallButton />
          <button
            type="button"
            disabled={busyAction !== null}
            onClick={() => void onRunWatchdog()}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold cursor-pointer disabled:opacity-50 ${accentBtn}`}
          >
            <Activity className="w-3.5 h-3.5" />
            <span>{busyAction === 'watchdog' ? 'Probing...' : 'Run Watchdog Probe'}</span>
          </button>
        </div>
      </div>

      {/* KPI Summary & Offline PWA Sync */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        {/* Watchdog Score & Subsystems */}
        <div className="lg:col-span-7 rounded-xl border border-zinc-800 bg-[#0d1017] p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="font-display text-sm font-bold text-white">
                Python Watchdog Health ({selfHealing?.overallHealthScore ?? 100}/100)
              </h3>
              <p className="text-xs text-zinc-400">
                Status: {selfHealing?.watchdogStatus || 'HEALTHY'} · Active AI:{' '}
                {selfHealing?.aiConnectionAvailable
                  ? `Connected (${selfHealing.activeAiProviderName})`
                  : 'Offline Standby'}
              </p>
            </div>
            <div className="flex items-center gap-3 text-xs">
              <span className="text-zinc-400">
                Auto-Healed: <strong className="text-emerald-400">{selfHealing?.healedIncidentsCount ?? 0}</strong>
              </span>
              <span className="text-zinc-400">
                Open: <strong className="text-amber-400">{selfHealing?.openIncidentsCount ?? 0}</strong>
              </span>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            {subsystems.map((sub) => {
              const healthy = sub.status === 'healthy';
              const standby = sub.status === 'offline_standby';
              return (
                <div
                  key={sub.id}
                  className={`rounded-lg border p-3 text-xs space-y-1 ${
                    healthy
                      ? 'border-emerald-500/25 bg-emerald-950/15'
                      : standby
                        ? 'border-amber-500/25 bg-amber-950/15'
                        : 'border-red-500/35 bg-red-950/20'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-white">{sub.name}</span>
                    <span
                      className={`font-mono text-[10px] uppercase ${
                        healthy ? 'text-emerald-400' : standby ? 'text-amber-300' : 'text-red-400'
                      }`}
                    >
                      {sub.status}
                    </span>
                  </div>
                  <p className="text-[11px] text-zinc-400 leading-snug">{sub.detail}</p>
                </div>
              );
            })}
          </div>
        </div>

        {/* Offline Capability, Queue Sync & Automation Toggles */}
        <div className="lg:col-span-5 rounded-xl border border-zinc-800 bg-[#0d1017] p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="font-display text-sm font-bold text-white flex items-center gap-2">
              {isOnline ? (
                <Wifi className="w-4 h-4 text-emerald-400" />
              ) : (
                <WifiOff className="w-4 h-4 text-amber-400" />
              )}
              <span>Offline PWA &amp; Auto-Repair Governance</span>
            </h3>
            <span className={`font-mono text-[11px] ${isOnline ? 'text-emerald-400' : 'text-amber-300'}`}>
              {isOnline ? 'ONLINE' : 'OFFLINE'}
            </span>
          </div>

          <div className="rounded-lg border border-zinc-800 bg-[#090b10] p-3 space-y-2 text-xs">
            <div className="flex items-center justify-between text-zinc-300">
              <span>Local Snapshot Cache</span>
              <span className="font-mono text-zinc-400">
                {cachedAt ? `Saved (${cachedAt.slice(11, 19)})` : offlineCached ? 'Cached' : 'Live Memory'}
              </span>
            </div>
            <div className="flex items-center justify-between text-zinc-300">
              <span>Queued Offline Requests</span>
              <span className="font-mono text-zinc-200">{queuedCount} pending</span>
            </div>
            <div className="flex items-center justify-between text-zinc-300">
              <span>Local Python &amp; SQLite Core</span>
              <span className="font-mono text-emerald-400">100% Offline Capable</span>
            </div>
          </div>

          {queuedCount > 0 && (
            <button
              type="button"
              disabled={!isOnline || busyAction !== null}
              onClick={() => void onSyncOfflineQueue()}
              className="w-full inline-flex items-center justify-center gap-1.5 rounded-lg border border-emerald-500/35 bg-emerald-500/15 px-3 py-2 text-xs font-semibold text-emerald-300 hover:bg-emerald-500/25 cursor-pointer disabled:opacity-50"
            >
              <HardDriveDownload className="w-3.5 h-3.5" />
              <span>Sync {queuedCount} Queued Offline Action(s)</span>
            </button>
          )}

          <div className="space-y-2.5 pt-1">
            <label className="flex items-center justify-between gap-3 rounded-lg border border-zinc-800 bg-[#090b10] px-3 py-2.5 text-xs cursor-pointer">
              <div>
                <div className="font-semibold text-white">Auto-Heal Backend Errors with AI API</div>
                <div className="text-[11px] text-zinc-400">
                  Automatically send runtime bugs/faults to active AI API when online
                </div>
              </div>
              <input
                type="checkbox"
                checked={selfHealing?.autoHealWithAi !== false}
                disabled={role !== 'admin' || busyAction !== null}
                onChange={(e) => void onToggleAutoHealSettings({ autoHealWithAi: e.target.checked })}
                className="h-4 w-4 accent-orange-500"
              />
            </label>

            <label className="flex items-center justify-between gap-3 rounded-lg border border-zinc-800 bg-[#090b10] px-3 py-2.5 text-xs cursor-pointer">
              <div>
                <div className="font-semibold text-white">Offline Cache &amp; Background Sync</div>
                <div className="text-[11px] text-zinc-400">
                  Cache workspaces locally and replay offline actions upon reconnect
                </div>
              </div>
              <input
                type="checkbox"
                checked={selfHealing?.offlineSyncEnabled !== false}
                disabled={role !== 'admin' || busyAction !== null}
                onChange={(e) => void onToggleAutoHealSettings({ offlineSyncEnabled: e.target.checked })}
                className="h-4 w-4 accent-orange-500"
              />
            </label>
          </div>
        </div>
      </div>

      {/* Fault Reporter / Self-Heal Trigger + AI Autonomous Capability Developer */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {/* Report / Simulate Fault Recovery */}
        <form onSubmit={handleSubmitFault} className="rounded-xl border border-zinc-800 bg-[#0d1017] p-5 space-y-3">
          <div className="flex items-center gap-2">
            <Wrench className={`w-4 h-4 ${accentText}`} />
            <h3 className="font-display text-sm font-bold text-white">
              Report Issue or Test Automatic Self-Healing
            </h3>
          </div>
          <p className="text-xs text-zinc-400">
            Python resolves structural/database faults deterministically right away. Deeper bugs or lost capabilities automatically route to the connected AI API when online.
          </p>

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={() =>
                void onReportAndHealFault({
                  subsystem: 'scope_baseline',
                  errorType: 'CorruptScopeDefinition',
                  errorMessage: 'Scope authorization config validation fault detected during local audit',
                  autoDispatchAi: false,
                })
              }
              className="rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-1.5 text-[11px] font-medium text-zinc-200 hover:text-white cursor-pointer"
            >
              Test Local Deterministic Heal
            </button>
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={() =>
                void onReportAndHealFault({
                  subsystem: 'jwt_security_analyzer',
                  errorType: 'MissingCapabilityBug',
                  errorMessage:
                    'Platform missing capability: need offline JWT header & weak algorithm risk analyzer',
                  autoDispatchAi: true,
                })
              }
              className="rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-1.5 text-[11px] font-medium text-zinc-200 hover:text-white cursor-pointer"
            >
              Test AI Auto-Repair + Module Build
            </button>
          </div>

          <div className="grid grid-cols-2 gap-2.5">
            <input
              type="text"
              value={faultSubsystem}
              onChange={(e) => setFaultSubsystem(e.target.value)}
              placeholder="Subsystem (e.g. tls_scanner)"
              className="rounded-lg border border-zinc-800 bg-[#090b10] px-3 py-2 text-xs text-white focus:outline-none"
            />
            <input
              type="text"
              value={faultType}
              onChange={(e) => setFaultType(e.target.value)}
              placeholder="Fault Type"
              className="rounded-lg border border-zinc-800 bg-[#090b10] px-3 py-2 text-xs text-white focus:outline-none"
            />
          </div>
          <textarea
            rows={3}
            value={faultMessage}
            onChange={(e) => setFaultMessage(e.target.value)}
            placeholder="Describe what broke, failed, or needs automatic backend repair..."
            className="w-full rounded-lg border border-zinc-800 bg-[#090b10] px-3 py-2 text-xs text-white focus:outline-none"
          />
          <button
            type="submit"
            disabled={!faultMessage.trim() || busyAction !== null}
            className={`inline-flex items-center gap-1.5 rounded-lg px-4 py-2 text-xs font-semibold cursor-pointer disabled:opacity-50 ${accentBtn}`}
          >
            <ShieldCheck className="w-3.5 h-3.5" />
            <span>{busyAction === 'fault-report' ? 'Diagnosing & Healing...' : 'Capture & Auto-Heal'}</span>
          </button>
        </form>

        {/* AI Autonomous Python Capability Developer */}
        <form onSubmit={handleDevelopSubmit} className="rounded-xl border border-zinc-800 bg-[#0d1017] p-5 space-y-3">
          <div className="flex items-center gap-2">
            <Sparkles className={`w-4 h-4 ${accentText}`} />
            <h3 className="font-display text-sm font-bold text-white">
              AI Python Capability Developer (AST-Sandboxed)
            </h3>
          </div>
          <p className="text-xs text-zinc-400">
            Ask the active AI API to engineer a brand-new offline Python diagnostic or cybersecurity module. Every generated module passes strict AST allowlist verification &amp; isolated sandbox execution before activation.
          </p>

          <input
            type="text"
            value={devModName}
            onChange={(e) => setDevModName(e.target.value)}
            placeholder="Optional module name (e.g. cidr_risk_classifier)"
            className="w-full rounded-lg border border-zinc-800 bg-[#090b10] px-3 py-2 text-xs text-white focus:outline-none"
          />
          <textarea
            rows={4}
            value={devRequirement}
            onChange={(e) => setDevRequirement(e.target.value)}
            placeholder="Describe the new Python capability to build (e.g. Build an IPv4 CIDR subnet & private/reserved IP anomaly analyzer, or a password hash entropy & algorithm auditor)..."
            className="w-full rounded-lg border border-zinc-800 bg-[#090b10] px-3 py-2 text-xs text-white focus:outline-none"
          />
          <button
            type="submit"
            disabled={!devRequirement.trim() || !isOnline || busyAction !== null}
            className={`inline-flex items-center gap-1.5 rounded-lg px-4 py-2 text-xs font-semibold cursor-pointer disabled:opacity-50 ${accentBtn}`}
          >
            <Bot className="w-3.5 h-3.5" />
            <span>
              {busyAction === 'ai-develop'
                ? 'Synthesizing & Sandbox-Testing...'
                : !isOnline
                  ? 'Connect Online AI API to Generate Modules'
                  : 'Synthesize & Register Python Module'}
            </span>
          </button>
        </form>
      </div>

      {/* Sandboxed Dynamic Python Modules Library */}
      <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-5 space-y-3">
        <div className="flex items-center justify-between">
          <div>
            <h3 className="font-display text-sm font-bold text-white flex items-center gap-2">
              <Code2 className={`w-4 h-4 ${accentText}`} />
              <span>AST-Verified Dynamic Python Modules ({dynamicModules.length})</span>
            </h3>
            <p className="text-xs text-zinc-400">
              AI-built and operator-registered Python modules persisted in SQLite and executable offline inside isolated `python3 -I` sandboxes.
            </p>
          </div>
        </div>

        {dynamicModules.length === 0 ? (
          <div className="rounded-lg border border-dashed border-zinc-800 p-6 text-center text-xs text-zinc-400">
            No dynamic Python modules created yet. Describe a new analyzer above or run{' '}
            <code className="font-mono text-zinc-200">bt heal develop "..."</code> in the terminal.
          </div>
        ) : (
          <div className="space-y-3">
            {dynamicModules.map((mod) => {
              const targetVal = moduleTargetInput[mod.id] ?? 'example.com';
              const runOut = moduleRunOutputs[mod.id] ?? mod.lastResult;
              const isExpanded = expandedModuleId === mod.id;
              return (
                <div key={mod.id} className="rounded-xl border border-zinc-800 bg-[#090b10] p-4 space-y-3">
                  <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2 text-xs">
                        <span className="font-mono text-zinc-400">{mod.id}</span>
                        <span className="font-semibold text-white">{mod.title}</span>
                        <span className="font-mono text-[11px] text-emerald-400">{mod.verificationStatus}</span>
                      </div>
                      <p className="text-xs text-zinc-400">{mod.description}</p>
                      <div className="text-[11px] font-mono text-zinc-500">
                        name={mod.name} · creator={mod.createdBy} · runs={mod.runCount} · sha256={mod.sha256Hash.slice(0, 16)}...
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center gap-2 shrink-0">
                      <input
                        type="text"
                        value={targetVal}
                        onChange={(e) => setModuleTargetInput((p) => ({ ...p, [mod.id]: e.target.value }))}
                        placeholder="target / sample"
                        className="w-36 rounded-lg border border-zinc-800 bg-[#0d1017] px-2.5 py-1.5 text-xs font-mono text-zinc-200 focus:outline-none"
                      />
                      <button
                        type="button"
                        disabled={busyAction !== null}
                        onClick={async () => {
                          const out = await onRunDynamicModule(mod.id, targetVal);
                          if (out) {
                            setModuleRunOutputs((p) => ({ ...p, [mod.id]: out.result ?? out }));
                          }
                        }}
                        className={`inline-flex items-center gap-1 rounded-lg px-3 py-1.5 text-xs font-semibold cursor-pointer ${accentBtn}`}
                      >
                        <Play className="w-3.5 h-3.5" />
                        <span>Run Offline</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => setExpandedModuleId(isExpanded ? null : mod.id)}
                        className="rounded-lg border border-zinc-700 bg-zinc-900 px-2.5 py-1.5 text-xs text-zinc-200 hover:text-white cursor-pointer"
                      >
                        {isExpanded ? 'Hide Code' : 'View Code'}
                      </button>
                      {role === 'admin' && (
                        <button
                          type="button"
                          onClick={() => void onDeleteDynamicModule(mod.id)}
                          className="rounded-lg border border-zinc-800 bg-zinc-900 p-1.5 text-zinc-400 hover:text-red-400 cursor-pointer"
                          title="Delete module"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      )}
                    </div>
                  </div>

                  {isExpanded && (
                    <pre className="rounded-lg border border-zinc-800 bg-[#06080c] p-3 font-mono text-[11px] text-zinc-300 overflow-x-auto max-h-60">
                      {mod.sourceCode}
                    </pre>
                  )}

                  {runOut && Object.keys(runOut as Record<string, unknown>).length > 0 && (
                    <div className="rounded-lg border border-zinc-800/80 bg-[#07090d] p-2.5">
                      <div className="text-[10px] font-mono uppercase text-zinc-400 mb-1">
                        Latest Isolated Sandbox Output
                      </div>
                      <pre className="font-mono text-[11px] text-emerald-300 overflow-x-auto max-h-40">
                        {JSON.stringify(runOut, null, 2)}
                      </pre>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Incident History & Self-Healing Log */}
      <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-5 space-y-3">
        <h3 className="font-display text-sm font-bold text-white flex items-center gap-2">
          <Cpu className={`w-4 h-4 ${accentText}`} />
          <span>Self-Healing Incident Log ({incidents.length})</span>
        </h3>

        {incidents.length === 0 ? (
          <p className="text-xs text-zinc-400">
            Zero incidents recorded. Watchdog probes confirm all subsystems healthy.
          </p>
        ) : (
          <div className="space-y-2.5 max-h-96 overflow-y-auto pr-1">
            {incidents.map((inc) => (
              <div
                key={inc.id}
                className="rounded-lg border border-zinc-800 bg-[#090b10] p-3.5 flex flex-col lg:flex-row lg:items-center justify-between gap-3 text-xs"
              >
                <div className="space-y-1 min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2 font-mono text-[11px]">
                    <span className="text-zinc-400">{inc.id}</span>
                    <span className="text-white font-semibold">{inc.subsystem}</span>
                    <span className="text-zinc-500">· {inc.errorType}</span>
                    {inc.autoHealed ? (
                      <span className="inline-flex items-center gap-1 text-emerald-400">
                        <CheckCircle2 className="w-3 h-3" /> {inc.status.toUpperCase()}
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 text-amber-300">
                        <ShieldAlert className="w-3 h-3" /> {inc.status.toUpperCase()}
                      </span>
                    )}
                  </div>
                  <div className="text-zinc-200">{inc.errorMessage}</div>
                  <div className="text-zinc-400">{inc.resolutionSummary}</div>
                  {inc.aiDiagnosis?.repairSteps && inc.aiDiagnosis.repairSteps.length > 0 && (
                    <div className="text-[11px] text-emerald-300 font-mono">
                      Steps: {inc.aiDiagnosis.repairSteps.join(' -> ')}
                    </div>
                  )}
                </div>

                {!inc.autoHealed && (
                  <button
                    type="button"
                    disabled={!isOnline || busyAction !== null}
                    onClick={() => void onAiRepairIncident(inc.id)}
                    className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold cursor-pointer shrink-0 disabled:opacity-50 ${accentBtn}`}
                  >
                    <Bot className="w-3.5 h-3.5" />
                    <span>{isOnline ? 'Repair with AI API' : 'Offline'}</span>
                  </button>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
