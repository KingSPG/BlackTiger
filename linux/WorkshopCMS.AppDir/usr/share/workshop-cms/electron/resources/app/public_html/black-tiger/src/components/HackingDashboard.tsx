import React from 'react';
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  Binary,
  CheckCircle2,
  Cpu,
  FileText,
  FlaskConical,
  Plug,
  Shield,
  ShieldAlert,
  Wrench,
  Zap,
} from 'lucide-react';
import { BtclTerminal, type TerminalTab } from './BtclTerminal';
import { AiAssistantPanel } from './AiAssistantPanel';
import { appUrl } from '../utils/appBase';
import type {
  AiMessageRecord,
  AiProviderRecord,
  AssetRecord,
  DeviceRecord,
  FindingRecord,
  JobRecord,
  ScopeRecord,
  SystemHealthSnapshot,
} from '../types/blacktiger';

interface HackingDashboardProps {
  devices: DeviceRecord[];
  assets: AssetRecord[];
  findings: FindingRecord[];
  scopes: ScopeRecord[];
  jobs: JobRecord[];
  latestHealth: SystemHealthSnapshot | null;
  terminalTabs: TerminalTab[];
  activeTabId: string;
  onSelectTab: (id: string) => void;
  onAddTab: () => void;
  onCloseTab: (id: string) => void;
  onClearTab: (id: string) => void;
  onRunCommand: (tabId: string, command: string) => Promise<void>;
  autocompleteCommands: string[];
  terminalRunning: boolean;
  aiMessages: AiMessageRecord[];
  selectedModel: string;
  onSelectModel: (model: string) => void;
  activeAiProvider?: AiProviderRecord | null;
  aiProviders?: AiProviderRecord[];
  onActivateProvider?: (providerId: string) => Promise<void>;
  onSendAiPrompt: (prompt: string) => Promise<void>;
  onApprovePlan?: (planId: string) => Promise<void>;
  aiSending: boolean;
  aiError: string | null;
  onExecuteTool: (toolId: string, target?: string, scopeId?: string | null) => Promise<void>;
  onOpenSection: (sectionId: string) => void;
  busyAction: string | null;
}

export const HackingDashboard: React.FC<HackingDashboardProps> = ({
  devices,
  assets,
  findings,
  scopes,
  jobs,
  latestHealth,
  terminalTabs,
  activeTabId,
  onSelectTab,
  onAddTab,
  onCloseTab,
  onClearTab,
  onRunCommand,
  autocompleteCommands,
  terminalRunning,
  aiMessages,
  selectedModel,
  onSelectModel,
  activeAiProvider,
  aiProviders,
  onActivateProvider,
  onSendAiPrompt,
  onApprovePlan,
  aiSending,
  aiError,
  onExecuteTool,
  onOpenSection,
  busyAction,
}) => {
  const openFindings = findings.filter((f) => f.status !== 'resolved');
  const criticalCount = openFindings.filter((f) => f.severity === 'critical').length;
  const highCount = openFindings.filter((f) => f.severity === 'high').length;
  const mediumCount = openFindings.filter((f) => f.severity === 'medium').length;
  const lowCount = openFindings.filter((f) => f.severity === 'low').length;
  const riskScore = Math.min(
    100,
    criticalCount * 24 + highCount * 12 + mediumCount * 5 + lowCount * 2
  );
  const activeScopes = scopes.filter((s) => s.status === 'active');
  const defaultScopeId = activeScopes[0]?.id || null;

  const gaugeRadius = 42;
  const gaugeCirc = 2 * Math.PI * gaugeRadius;
  const gaugeDash = (riskScore / 100) * gaugeCirc;

  return (
    <div className="space-y-3.5">
      {/* Top Hero Workstation Banner */}
      <section className="relative overflow-hidden rounded-xl border border-red-500/25 bg-[#0d1017]">
        <div className="relative flex flex-col lg:flex-row items-stretch justify-between min-h-[164px]">
          {/* Left Hooded Cyber Operator Artwork */}
          <div className="hidden md:block w-64 xl:w-72 shrink-0 relative overflow-hidden">
            <img
              src={appUrl('/assets/extracted/hack_hero_hoodie.png')}
              alt="Cyber Operator"
              referrerPolicy="no-referrer"
              className="h-full w-full object-cover"
            />
            <div className="absolute inset-0 bg-gradient-to-r from-transparent via-transparent to-[#0d1017]" />
          </div>

          {/* Center Title + Inline Pillars */}
          <div className="relative z-10 flex-1 flex flex-col justify-center px-5 py-4">
            <h1 className="font-display text-3xl sm:text-4xl font-extrabold italic tracking-tight">
              <span className="text-white">BLACK </span>
              <span className="text-red-500">TIGER</span>
            </h1>
            <p className="text-xs sm:text-sm text-zinc-300 mt-0.5">
              AI-Powered Hacking &amp; Cybersecurity Platform
            </p>
            <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1.5 text-xs font-medium text-zinc-200">
              {[
                'Ethical Hacking',
                'Penetration Testing',
                'Vulnerability Analysis',
                'Security Hardening',
              ].map((pillar) => (
                <span key={pillar} className="inline-flex items-center gap-1.5 whitespace-nowrap">
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 shrink-0" />
                  <span>{pillar}</span>
                </span>
              ))}
            </div>
          </div>

          {/* Right Tiger Artwork + Advanced AI Engine Card */}
          <div className="relative flex items-center justify-end px-4 py-3 lg:w-[380px] shrink-0">
            <img
              src={appUrl('/assets/extracted/hack_hero_tiger.png')}
              alt="Black Tiger"
              referrerPolicy="no-referrer"
              className="absolute inset-0 h-full w-full object-cover opacity-70 pointer-events-none"
            />
            <div className="absolute inset-0 bg-gradient-to-r from-[#0d1017] via-[#0d1017]/40 to-black/75 pointer-events-none" />

            <div className="relative z-10 rounded-lg border border-red-500/35 bg-[#12080a]/90 px-4 py-3 text-center">
              <img
                src={appUrl('/assets/extracted/hack_ai_brain.png')}
                alt="Advanced AI Engine"
                referrerPolicy="no-referrer"
                className="mx-auto h-11 w-14 object-contain"
              />
              <div className="mt-1 font-display text-xs font-bold text-red-400">
                Advanced AI Engine
              </div>
              <div className="text-[11px] text-amber-300 font-medium">
                Ready for Operation
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Middle Row: BLACK TIGER Terminal + AI Assistant */}
      <section className="grid grid-cols-1 xl:grid-cols-12 gap-3.5">
        <div className="xl:col-span-7">
          <BtclTerminal
            mode="hacking"
            tabs={terminalTabs}
            activeTabId={activeTabId}
            onSelectTab={onSelectTab}
            onAddTab={onAddTab}
            onCloseTab={onCloseTab}
            onClearTab={onClearTab}
            onRunCommand={onRunCommand}
            autocompleteCommands={autocompleteCommands}
            running={terminalRunning}
            compact
          />
        </div>

        <div className="xl:col-span-5">
          <AiAssistantPanel
            mode="hacking"
            messages={aiMessages}
            selectedModel={selectedModel}
            onSelectModel={onSelectModel}
            activeAiProvider={activeAiProvider}
            aiProviders={aiProviders}
            onActivateProvider={onActivateProvider}
            onSendPrompt={onSendAiPrompt}
            onApprovePlan={onApprovePlan}
            busyAction={busyAction}
            sending={aiSending}
            error={aiError}
            onOpenSection={onOpenSection}
            compact
          />
        </div>
      </section>

      {/* Bottom Row: Security Operations Center + Vulnerability Overview + Quick Actions */}
      <section className="grid grid-cols-1 lg:grid-cols-12 gap-3.5 items-stretch">
        {/* Security Operations Center */}
        <div className="lg:col-span-5 h-full rounded-xl border border-zinc-800/80 bg-[#0d1017] p-4 flex flex-col justify-between gap-2.5">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Shield className="w-4 h-4 text-red-500" />
              <h3 className="font-display text-sm font-semibold text-white">
                Security Operations Center
              </h3>
            </div>
            <span className="inline-flex items-center gap-1.5 font-mono text-[11px] text-red-400 tabular-nums">
              <span className="h-2 w-2 rounded-full bg-red-500" />
              Active Alerts: {openFindings.length}
            </span>
          </div>

          <div className="h-32 rounded-lg overflow-hidden border border-zinc-800/80 bg-[#05070b]">
            <img
              src={appUrl('/assets/extracted/hack_world_map.png')}
              alt="Security Operations Global Map"
              referrerPolicy="no-referrer"
              className="h-full w-full object-cover"
            />
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
            {[
              {
                label: 'Findings Resolved',
                val: findings.filter((f) => f.status === 'resolved').length,
                icon: Shield,
                color: 'text-red-400',
              },
              {
                label: 'Enrolled Hosts',
                val: devices.length,
                icon: CheckCircle2,
                color: 'text-emerald-400',
              },
              {
                label: 'Monitored Assets',
                val: assets.length,
                icon: Activity,
                color: 'text-sky-400',
              },
              {
                label: 'Jobs Run',
                val: jobs.length,
                icon: Zap,
                color: 'text-violet-400',
              },
            ].map((item) => {
              const Icon = item.icon;
              return (
                <div
                  key={item.label}
                  className="rounded-lg border border-zinc-800/80 bg-[#090b10] px-2.5 py-2 flex items-center gap-2"
                >
                  <Icon className={`w-4 h-4 shrink-0 ${item.color}`} />
                  <div className="min-w-0">
                    <div className="text-[10px] text-zinc-400 truncate">{item.label}</div>
                    <div className="font-display text-sm font-bold text-white tabular-nums">
                      {item.val}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Vulnerability Overview */}
        <div className="lg:col-span-4 h-full rounded-xl border border-zinc-800/80 bg-[#0d1017] p-4 flex flex-col justify-between">
          <div className="flex items-center gap-2">
            <ShieldAlert className="w-4 h-4 text-red-500" />
            <h3 className="font-display text-sm font-semibold text-white">
              Vulnerability Overview
            </h3>
          </div>

          <div className="flex items-center justify-around gap-4 my-2">
            <div className="relative w-28 h-28 shrink-0">
              <svg viewBox="0 0 110 110" className="w-full h-full -rotate-90">
                <circle cx="55" cy="55" r={gaugeRadius} fill="none" stroke="#18181b" strokeWidth="10" />
                <circle
                  cx="55"
                  cy="55"
                  r={gaugeRadius}
                  fill="none"
                  stroke="#ef4444"
                  strokeWidth="10"
                  strokeLinecap="round"
                  strokeDasharray={`${gaugeDash} ${gaugeCirc - gaugeDash}`}
                />
              </svg>
              <div className="absolute inset-0 flex flex-col items-center justify-center">
                <span className="font-display text-2xl font-bold text-white tabular-nums">
                  {riskScore}
                </span>
                <span className="text-[10px] text-zinc-400">Risk Score</span>
              </div>
            </div>

            <div className="space-y-1.5 text-xs">
              <div className="flex items-center justify-between gap-5">
                <span className="flex items-center gap-2 text-zinc-300">
                  <span className="w-2.5 h-2.5 rounded-full bg-red-500" /> Critical
                </span>
                <span className="font-mono text-white tabular-nums">{criticalCount}</span>
              </div>
              <div className="flex items-center justify-between gap-5">
                <span className="flex items-center gap-2 text-zinc-300">
                  <span className="w-2.5 h-2.5 rounded-full bg-orange-500" /> High
                </span>
                <span className="font-mono text-white tabular-nums">{highCount}</span>
              </div>
              <div className="flex items-center justify-between gap-5">
                <span className="flex items-center gap-2 text-zinc-300">
                  <span className="w-2.5 h-2.5 rounded-full bg-yellow-400" /> Medium
                </span>
                <span className="font-mono text-white tabular-nums">{mediumCount}</span>
              </div>
              <div className="flex items-center justify-between gap-5">
                <span className="flex items-center gap-2 text-zinc-300">
                  <span className="w-2.5 h-2.5 rounded-full bg-blue-500" /> Low
                </span>
                <span className="font-mono text-white tabular-nums">{lowCount}</span>
              </div>
            </div>
          </div>

          <div className="space-y-2">
            <div className="flex items-center gap-2 rounded-lg border border-red-500/35 bg-red-950/30 px-3 py-1.5 text-xs text-red-300">
              <AlertTriangle className="w-3.5 h-3.5 text-red-400 shrink-0" />
              <span>
                {criticalCount} Critical Issue{criticalCount === 1 ? '' : 's'} Require Attention
              </span>
            </div>

            <button
              type="button"
              onClick={() => onOpenSection('vulnerabilities')}
              className="w-full flex items-center justify-center gap-1.5 rounded-lg border border-zinc-700 bg-[#0d1018] py-1.5 text-xs font-medium text-zinc-200 hover:border-red-500/45 hover:text-white transition-colors cursor-pointer"
            >
              <span>View Details</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>

        {/* Quick Actions 2x3 Grid */}
        <div className="lg:col-span-3 h-full rounded-xl border border-zinc-800/80 bg-[#0d1017] p-4 flex flex-col justify-between">
          <div className="flex items-center gap-2 mb-2.5">
            <Wrench className="w-4 h-4 text-amber-400" />
            <h3 className="font-display text-sm font-semibold text-white">Quick Actions</h3>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-2 xl:grid-cols-3 gap-2 flex-1">
            {[
              {
                label: 'Start Scan',
                icon: Shield,
                color: 'text-sky-400',
                onClick: () =>
                  onExecuteTool('web.passive_headers', 'https://example.com', defaultScopeId),
              },
              {
                label: 'API Audit',
                icon: Cpu,
                color: 'text-zinc-200',
                onClick: () => onExecuteTool('api.spec_audit', 'api://sandbox-auth-v2'),
              },
              {
                label: 'Fix Issues',
                icon: Wrench,
                color: 'text-sky-300',
                onClick: () => onOpenSection('patch-management'),
              },
              {
                label: 'Generate Report',
                icon: FileText,
                color: 'text-sky-400',
                onClick: () => onExecuteTool('report.generate'),
              },
              {
                label: 'Sandbox Analysis',
                icon: FlaskConical,
                color: 'text-red-400',
                onClick: () => onExecuteTool('malware.sandbox_lab', 'sample-beacon-sim.elf'),
              },
              {
                label: 'Plugins',
                icon: Plug,
                color: 'text-zinc-300',
                onClick: () => onOpenSection('plugins'),
              },
            ].map((act) => {
              const Icon = act.icon;
              return (
                <button
                  key={act.label}
                  type="button"
                  disabled={busyAction !== null}
                  onClick={act.onClick}
                  className="flex flex-col items-center justify-center gap-1.5 rounded-lg border border-zinc-800 bg-[#0d1018] p-2.5 text-center text-[11px] font-medium text-zinc-200 hover:border-red-500/45 hover:text-white transition-colors cursor-pointer disabled:opacity-50"
                >
                  <Icon className={`w-5 h-5 ${act.color}`} />
                  <span className="leading-tight">{act.label}</span>
                </button>
              );
            })}
          </div>
        </div>
      </section>

      {/* Live Host Telemetry Footer Bar matching Reference Image 1 */}
      <footer className="rounded-xl border border-zinc-800/90 bg-[#080a0f] px-4 py-2 flex flex-wrap items-center justify-between gap-3 text-[11px] font-mono text-zinc-300">
        <div className="flex flex-wrap items-center gap-4">
          <span className="flex items-center gap-1.5 text-emerald-400">
            <CheckCircle2 className="w-3.5 h-3.5" /> System Ready
          </span>
          <span>OS: {latestHealth?.platform || 'Linux'}</span>
          <span>CPU: {latestHealth?.cpuCores || 2} Cores</span>
          <span>
            RAM: {latestHealth ? `${(latestHealth.memoryTotalBytes / 1024 ** 3).toFixed(1)} GB` : '8.0 GB'}
          </span>
          <span>
            Disk:{' '}
            {latestHealth?.diskTotalBytes
              ? `${(latestHealth.diskTotalBytes / 1024 ** 3).toFixed(0)} GB`
              : '128 GB'}
          </span>
          <span className="flex items-center gap-1 text-emerald-400">
            <Binary className="w-3.5 h-3.5" /> {latestHealth?.nodeVersion || 'Python 3.11'}
          </span>
        </div>
        <span className="text-red-400 font-sans font-medium">
          BLACK TIGER — Secure Your Digital World
        </span>
      </footer>
    </div>
  );
};
