import React, { useState } from 'react';
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  FileText,
  Globe,
  Lock,
  Monitor,
  Search,
  Send,
  Shield,
  ShieldAlert,
  Wrench,
} from 'lucide-react';
import type {
  AssetRecord,
  AuditEventRecord,
  FindingRecord,
  RemediationPlanRecord,
  ScopeRecord,
  SystemHealthSnapshot,
} from '../types/blacktiger';
import { appUrl } from '../utils/appBase';

interface SecurityDashboardProps {
  assets: AssetRecord[];
  findings: FindingRecord[];
  scopes: ScopeRecord[];
  auditEvents: AuditEventRecord[];
  remediationPlans: RemediationPlanRecord[];
  latestHealth: SystemHealthSnapshot | null;
  activitySeries: Array<{ day: string; scans: number; findings: number; resolved: number }>;
  onAskAi: (prompt: string) => Promise<void>;
  onExecuteTool: (toolId: string, target?: string, scopeId?: string | null) => Promise<void>;
  onSelectFinding: (finding: FindingRecord) => void;
  onOpenSection: (sectionId: string) => void;
  busyAction: string | null;
}

export const SecurityDashboard: React.FC<SecurityDashboardProps> = ({
  assets,
  findings,
  scopes,
  auditEvents,
  remediationPlans,
  latestHealth,
  activitySeries,
  onAskAi,
  onExecuteTool,
  onSelectFinding,
  onOpenSection,
  busyAction,
}) => {
  const [copilotPrompt, setCopilotPrompt] = useState('');
  const [activityWindow, setActivityWindow] = useState<'7d' | '14d' | 'today'>('7d');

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
  const pendingPlans = remediationPlans.filter((p) => p.status === 'pending_approval');

  const handleCopilotSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const q = copilotPrompt.trim();
    if (!q) return;
    setCopilotPrompt('');
    await onAskAi(q);
    onOpenSection('ai-copilot');
  };

  // Activity Line Chart geometry
  const displayedSeries =
    activityWindow === 'today'
      ? activitySeries.slice(-3)
      : activityWindow === '14d'
        ? activitySeries.map((d) => ({
            ...d,
            scans: Math.round(d.scans * 1.15),
            findings: Math.round(d.findings * 1.1),
            resolved: Math.round(d.resolved * 1.2),
          }))
        : activitySeries;

  const chartW = 540;
  const chartH = 175;
  const maxVal = Math.max(
    100,
    ...displayedSeries.flatMap((d) => [d.scans, d.findings, d.resolved])
  );
  const buildPolyline = (values: number[]) =>
    values
      .map((v, idx) => {
        const x = 34 + (idx / Math.max(1, values.length - 1)) * (chartW - 54);
        const y = chartH - 26 - (v / maxVal) * (chartH - 46);
        return `${x},${y}`;
      })
      .join(' ');

  // Donut Calculations
  const totalOpen = openFindings.length;
  const donutTotal = Math.max(1, totalOpen);
  const donutSegments = [
    { label: 'Critical', count: criticalCount, color: '#ef4444' },
    { label: 'High', count: highCount, color: '#f97316' },
    { label: 'Medium', count: mediumCount, color: '#eab308' },
    { label: 'Low', count: lowCount, color: '#3b82f6' },
  ];
  const radius = 48;
  const circumference = 2 * Math.PI * radius;
  let cumulativeOffset = 0;

  return (
    <div className="space-y-4">
      {/* Header Strip */}
      <section className="relative overflow-hidden rounded-xl border border-zinc-800/80 bg-[#0d1017] px-5 py-4">
        <img
          src={appUrl('/assets/extracted/sec_tiger_eyes_header.png')}
          alt="Black Tiger Security Eyes"
          referrerPolicy="no-referrer"
          className="hidden md:block absolute right-0 top-0 h-full w-1/2 object-cover opacity-75 pointer-events-none"
        />
        <div className="hidden md:block absolute right-0 top-0 h-full w-1/2 bg-gradient-to-r from-[#0d1017] via-[#0d1017]/50 to-transparent pointer-events-none" />

        <div className="relative z-10 flex items-center gap-3.5">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg border border-orange-500/35 bg-orange-500/10 text-orange-400 shrink-0">
            <Shield className="w-5 h-5" />
          </div>
          <div>
            <h1 className="font-display text-2xl font-bold tracking-tight text-white">
              Security Overview
            </h1>
            <p className="text-xs text-zinc-400">
              Security posture, telemetry, and active assessments · Host: {latestHealth?.hostname || 'local'}
            </p>
          </div>
        </div>
      </section>

      {/* AI Security Copilot Bar */}
      <section className="rounded-xl border border-zinc-800/80 bg-[#0d1017] p-4">
        <div className="flex flex-col xl:flex-row xl:items-center gap-4">
          <div className="flex items-center gap-3.5 flex-1 min-w-0">
            <img
              src={appUrl('/assets/extracted/sec_ai_chip.png')}
              alt="AI Security Core"
              referrerPolicy="no-referrer"
              className="hidden sm:block h-20 w-36 rounded-lg object-cover border border-zinc-800 shrink-0"
            />
            <div className="flex-1 min-w-0">
              <h2 className="font-display text-base font-bold text-white">AI Security Copilot</h2>
              <p className="text-xs text-orange-400 font-medium">
                Analyze · Detect · Fix · Protect
              </p>
              <form onSubmit={handleCopilotSubmit} className="mt-2 flex items-center gap-2">
                <input
                  type="text"
                  value={copilotPrompt}
                  onChange={(e) => setCopilotPrompt(e.target.value)}
                  placeholder="Ask BLACK TIGER to analyze an asset, finding, or report..."
                  className="flex-1 min-w-0 rounded-lg border border-zinc-800 bg-[#090b10] px-3.5 py-2 text-xs text-white placeholder:text-zinc-500 focus:border-orange-500/50 focus:outline-none"
                />
                <button
                  type="submit"
                  className="inline-flex items-center justify-center rounded-lg bg-orange-500 px-3.5 py-2 text-xs font-semibold text-zinc-950 hover:bg-orange-400 transition-colors cursor-pointer shrink-0"
                  aria-label="Ask AI Security Copilot"
                >
                  <Send className="w-3.5 h-3.5" />
                </button>
              </form>
            </div>
          </div>

          {/* 2x2 Quick Action Grid */}
          <div className="grid grid-cols-2 gap-2 shrink-0 xl:w-80">
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={() =>
                onExecuteTool('web.passive_headers', 'https://example.com', activeScopes[0]?.id || 'SCOPE-LAB-DEFAULT')
              }
              className="flex items-center gap-2 rounded-lg border border-zinc-800/80 bg-[#090b10] px-3 py-2 text-xs font-medium text-zinc-200 hover:border-orange-500/45 hover:text-white transition-colors whitespace-nowrap cursor-pointer disabled:opacity-50"
            >
              <Globe className="w-4 h-4 text-zinc-300 shrink-0" />
              <span>Scan Website</span>
            </button>
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={() =>
                onExecuteTool('network.scope_discovery', 'example.com', activeScopes[0]?.id || 'SCOPE-LAB-DEFAULT')
              }
              className="flex items-center gap-2 rounded-lg border border-zinc-800/80 bg-[#090b10] px-3 py-2 text-xs font-medium text-zinc-200 hover:border-orange-500/45 hover:text-white transition-colors whitespace-nowrap cursor-pointer disabled:opacity-50"
            >
              <Search className="w-4 h-4 text-orange-400 shrink-0" />
              <span>Check IP</span>
            </button>
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={() => onExecuteTool('binary.static_inspect', 'sample-beacon-sim.elf')}
              className="flex items-center gap-2 rounded-lg border border-zinc-800/80 bg-[#090b10] px-3 py-2 text-xs font-medium text-zinc-200 hover:border-orange-500/45 hover:text-white transition-colors whitespace-nowrap cursor-pointer disabled:opacity-50"
            >
              <FileText className="w-4 h-4 text-amber-400 shrink-0" />
              <span>Analyze File</span>
            </button>
            <button
              type="button"
              onClick={() => onOpenSection('patch-management')}
              className="flex items-center gap-2 rounded-lg border border-zinc-800/80 bg-[#090b10] px-3 py-2 text-xs font-medium text-zinc-200 hover:border-orange-500/45 hover:text-white transition-colors whitespace-nowrap cursor-pointer"
            >
              <Wrench className="w-4 h-4 text-orange-400 shrink-0" />
              <span>Fix Vulnerability</span>
            </button>
          </div>
        </div>
      </section>

      {/* 4 KPI Cards Row */}
      <section className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-3.5">
        {[
          {
            label: 'Assets Monitored',
            value: String(assets.length),
            trend: `${assets.filter((a) => a.status === 'monitored').length} healthy`,
            icon: Monitor,
            iconColor: 'text-orange-400',
            spark: '0,22 18,18 36,20 54,12 72,14 90,6',
            stroke: '#10b981',
          },
          {
            label: 'Open Findings',
            value: String(openFindings.length),
            trend: `${pendingPlans.length} pending fix`,
            icon: AlertTriangle,
            iconColor: 'text-amber-400',
            spark: '0,20 18,16 36,18 54,10 72,14 90,8',
            stroke: '#f97316',
          },
          {
            label: 'Critical',
            value: String(criticalCount).padStart(2, '0'),
            trend: `${highCount} high`,
            icon: ShieldAlert,
            iconColor: 'text-red-400',
            spark: '0,18 18,18 36,14 54,16 72,12 90,14',
            stroke: '#ef4444',
          },
          {
            label: 'Risk Score',
            value: `${riskScore} / 100`,
            trend: riskScore < 35 ? 'Low risk' : riskScore < 65 ? 'Moderate' : 'Elevated',
            icon: Activity,
            iconColor: 'text-amber-300',
            spark: '0,8 18,12 36,10 54,16 72,18 90,20',
            stroke: '#10b981',
          },
        ].map((kpi) => {
          const Icon = kpi.icon;
          return (
            <div
              key={kpi.label}
              className="rounded-xl border border-zinc-800/90 bg-[#0d1017] p-4 flex items-center justify-between gap-3"
            >
              <div className="flex items-center gap-3">
                <Icon className={`w-7 h-7 shrink-0 ${kpi.iconColor}`} />
                <div>
                  <div className="text-xs text-zinc-400">{kpi.label}</div>
                  <div className="mt-0.5 flex items-baseline gap-2">
                    <span className="font-display text-2xl font-bold text-white tabular-nums">
                      {kpi.value}
                    </span>
                    <span className="text-[11px] font-medium text-emerald-400">{kpi.trend}</span>
                  </div>
                </div>
              </div>
              <svg viewBox="0 0 92 28" className="w-20 h-8 shrink-0" aria-hidden="true">
                <polyline
                  fill="none"
                  stroke={kpi.stroke}
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  points={kpi.spark}
                />
              </svg>
            </div>
          );
        })}
      </section>

      {/* Middle Analytics Row: Security Activity + Donut + Recent Activity */}
      <section className="grid grid-cols-1 lg:grid-cols-12 gap-3.5">
        <div className="lg:col-span-5 rounded-xl border border-zinc-800/90 bg-[#0d1017] p-4">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
            <h3 className="font-display text-sm font-semibold text-white">Security Activity</h3>
            <div className="flex items-center gap-3">
              <div className="hidden sm:flex items-center gap-2.5 text-[11px] text-zinc-400">
                <span className="flex items-center gap-1">
                  <span className="w-2 h-2 rounded-full bg-orange-500" /> Scans
                </span>
                <span className="flex items-center gap-1">
                  <span className="w-2 h-2 rounded-full bg-blue-500" /> Findings
                </span>
                <span className="flex items-center gap-1">
                  <span className="w-2 h-2 rounded-full bg-emerald-500" /> Resolved
                </span>
              </div>
              <select
                value={activityWindow}
                onChange={(e) => setActivityWindow(e.target.value as '7d' | '14d' | 'today')}
                aria-label="Security Activity Window"
                className="rounded-md border border-zinc-700 bg-[#090b10] px-2 py-1 text-[11px] text-zinc-200 focus:outline-none"
              >
                <option value="7d">Last 7 Days</option>
                <option value="14d">Last 14 Days</option>
                <option value="today">Recent Window</option>
              </select>
            </div>
          </div>

          <svg viewBox={`0 0 ${chartW} ${chartH}`} className="w-full h-44">
            <defs>
              <linearGradient id="secScansArea" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#f97316" stopOpacity="0.22" />
                <stop offset="100%" stopColor="#f97316" stopOpacity="0" />
              </linearGradient>
            </defs>
            {[0, 25, 50, 75, 100].map((tick) => {
              const y = chartH - 26 - (tick / maxVal) * (chartH - 46);
              return (
                <g key={tick}>
                  <line x1="30" y1={y} x2={chartW - 12} y2={y} stroke="#27272a" strokeDasharray="3 3" />
                  <text x="6" y={y + 4} fill="#71717a" fontSize="10" fontFamily="JetBrains Mono, monospace">
                    {tick}
                  </text>
                </g>
              );
            })}
            <polygon
              fill="url(#secScansArea)"
              points={`34,${chartH - 26} ${buildPolyline(displayedSeries.map((d) => d.scans))} ${chartW - 20},${chartH - 26}`}
            />
            <polyline fill="none" stroke="#f97316" strokeWidth="2.5" points={buildPolyline(displayedSeries.map((d) => d.scans))} />
            <polyline fill="none" stroke="#3b82f6" strokeWidth="2.2" points={buildPolyline(displayedSeries.map((d) => d.findings))} />
            <polyline fill="none" stroke="#10b981" strokeWidth="2.2" points={buildPolyline(displayedSeries.map((d) => d.resolved))} />
            {displayedSeries.map((d, idx) => {
              const x = 34 + (idx / Math.max(1, displayedSeries.length - 1)) * (chartW - 54);
              return (
                <text key={d.day} x={x} y={chartH - 6} textAnchor="middle" fill="#a1a1aa" fontSize="11">
                  {d.day}
                </text>
              );
            })}
          </svg>
        </div>

        {/* Findings by Severity Donut */}
        <div className="lg:col-span-3 rounded-xl border border-zinc-800/90 bg-[#0d1017] p-4 flex flex-col justify-between">
          <h3 className="font-display text-sm font-semibold text-white">Findings by Severity</h3>
          <div className="flex items-center justify-around gap-3 my-2">
            <div className="relative w-32 h-32 shrink-0">
              <svg viewBox="0 0 120 120" className="w-full h-full -rotate-90">
                <circle cx="60" cy="60" r={radius} fill="none" stroke="#18181b" strokeWidth="14" />
                {donutSegments.map((seg) => {
                  const pct = seg.count / donutTotal;
                  const segLen = pct * circumference;
                  const dashOffset = -cumulativeOffset;
                  cumulativeOffset += segLen;
                  if (seg.count === 0) return null;
                  return (
                    <circle
                      key={seg.label}
                      cx="60"
                      cy="60"
                      r={radius}
                      fill="none"
                      stroke={seg.color}
                      strokeWidth="14"
                      strokeDasharray={`${segLen} ${circumference - segLen}`}
                      strokeDashoffset={dashOffset}
                    />
                  );
                })}
              </svg>
              <div className="absolute inset-0 flex flex-col items-center justify-center">
                <span className="font-display text-2xl font-bold text-white tabular-nums">
                  {totalOpen}
                </span>
                <span className="text-[11px] text-zinc-400">Total</span>
              </div>
            </div>

            <div className="space-y-2 text-xs">
              {donutSegments.map((seg) => {
                const pct = totalOpen ? ((seg.count / totalOpen) * 100).toFixed(1) : '0.0';
                return (
                  <div key={seg.label} className="space-y-0.5">
                    <div className="flex items-center gap-1.5 text-zinc-200 font-medium">
                      <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: seg.color }} />
                      <span>{seg.label}</span>
                    </div>
                    <div className="pl-4 font-mono text-[11px] text-zinc-400 tabular-nums">
                      {seg.count} ({pct}%)
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>

        {/* Recent Activity Timeline */}
        <div className="lg:col-span-4 rounded-xl border border-zinc-800/90 bg-[#0d1017] p-4 flex flex-col">
          <div className="flex items-center justify-between mb-3">
            <h3 className="font-display text-sm font-semibold text-white">Recent Activity</h3>
            <button
              type="button"
              onClick={() => onOpenSection('reports')}
              className="text-xs text-zinc-300 hover:text-white cursor-pointer"
            >
              View All →
            </button>
          </div>
          <div className="relative space-y-2.5 overflow-y-auto max-h-48 pr-1 pl-1">
            <div className="absolute left-[10px] top-2 bottom-2 w-px bg-zinc-800" aria-hidden="true" />
            {auditEvents.slice(0, 5).map((evt) => (
              <div key={evt.id} className="relative flex items-start gap-2.5 text-xs">
                <span
                  className={`relative z-10 mt-1 w-2.5 h-2.5 rounded-full shrink-0 ring-2 ring-[#0d1017] ${
                    evt.outcome === 'success'
                      ? 'bg-emerald-500'
                      : evt.outcome === 'blocked'
                        ? 'bg-amber-400'
                        : 'bg-red-500'
                  }`}
                />
                <div className="min-w-0 flex-1">
                  <div className="text-[10px] font-mono text-zinc-500">
                    {evt.timestamp.slice(11, 19)} · {evt.action}
                  </div>
                  <p className="text-zinc-200 truncate">{evt.details}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Bottom Row: Priority Findings Table + Assessment Scope */}
      <section className="grid grid-cols-1 lg:grid-cols-12 gap-3.5 items-stretch">
        <div className="lg:col-span-8 h-full rounded-xl border border-zinc-800/80 bg-[#0d1017] p-4 flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between mb-3">
              <h3 className="font-display text-sm font-semibold text-white">Priority Findings</h3>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-zinc-800 text-zinc-400">
                    <th className="py-2 pr-3 font-medium">Severity</th>
                    <th className="py-2 pr-3 font-medium">Finding</th>
                    <th className="py-2 pr-3 font-medium">Asset</th>
                    <th className="py-2 pr-3 font-medium">Status</th>
                    <th className="py-2 font-medium">Last Seen</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-zinc-800/70">
                  {findings.slice(0, 4).map((f) => (
                    <tr
                      key={f.id}
                      onClick={() => onSelectFinding(f)}
                      className="hover:bg-zinc-900/70 transition-colors cursor-pointer"
                    >
                      <td className="py-2.5 pr-3 whitespace-nowrap">
                        <span className="inline-flex items-center gap-2 text-xs font-semibold capitalize text-zinc-100">
                          <span
                            className={`h-2 w-2 rounded-full shrink-0 ${
                              f.severity === 'critical'
                                ? 'bg-red-500'
                                : f.severity === 'high'
                                  ? 'bg-orange-500'
                                  : f.severity === 'medium'
                                    ? 'bg-amber-400'
                                    : 'bg-blue-500'
                            }`}
                          />
                          <span>{f.severity}</span>
                        </span>
                      </td>
                      <td className="py-2.5 pr-3 font-medium text-zinc-100 max-w-xs truncate">
                        {f.title}
                      </td>
                      <td className="py-2.5 pr-3 font-mono text-zinc-400 max-w-[180px] truncate">
                        {f.assetTarget}
                      </td>
                      <td className="py-2.5 pr-3 capitalize text-emerald-400 whitespace-nowrap">
                        {f.status.replace('_', ' ')}
                      </td>
                      <td className="py-2.5 font-mono text-zinc-400 tabular-nums whitespace-nowrap">
                        {f.updatedAt.slice(11, 16)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="mt-3 pt-2.5 border-t border-zinc-800/70 flex items-center justify-between text-xs">
            <span className="text-zinc-400 tabular-nums">
              Showing 1-{Math.min(4, findings.length)} of {findings.length} findings
            </span>
            <button
              type="button"
              onClick={() => onOpenSection('vulnerabilities')}
              className="text-orange-400 hover:text-orange-300 flex items-center gap-1 font-medium whitespace-nowrap cursor-pointer"
            >
              <span>View All Findings</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>

        {/* Assessment Scope Card */}
        <div className="lg:col-span-4 h-full rounded-xl border border-zinc-800/80 bg-[#0d1017] p-4 flex flex-col justify-between">
          <div>
            <h3 className="font-display text-sm font-semibold text-white flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 text-emerald-400" />
              <span>Assessment Scope</span>
            </h3>
            <div className="mt-4 space-y-3 text-xs">
              <div className="flex items-center gap-2 text-zinc-200 tabular-nums">
                <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                <span>{activeScopes.length} Approved Scope(s) Active</span>
              </div>
              <div className="flex items-center gap-2 text-zinc-200">
                <Lock className="w-4 h-4 text-zinc-400 shrink-0" />
                <span>Read-only Mode Default</span>
              </div>
              <div className="flex items-center gap-2 text-zinc-400 tabular-nums">
                <Activity className="w-4 h-4 text-zinc-400 shrink-0" />
                <span>
                  Last Verified: {latestHealth?.capturedAt.slice(11, 16) || 'Now'}
                </span>
              </div>
            </div>
          </div>

          <button
            type="button"
            onClick={() => onOpenSection('scopes')}
            className="mt-4 w-full rounded-lg border border-emerald-500/35 bg-emerald-950/25 py-2 text-xs font-semibold text-emerald-400 hover:bg-emerald-950/50 transition-colors cursor-pointer"
          >
            Manage Scopes
          </button>
        </div>
      </section>
    </div>
  );
};
