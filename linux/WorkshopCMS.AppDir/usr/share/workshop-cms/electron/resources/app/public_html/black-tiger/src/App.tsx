import React, { useCallback, useEffect, useState } from 'react';
import {
  CheckCircle2,
  FolderOpen,
  Maximize2,
  Minimize2,
  Minus,
  Search,
  ShieldAlert,
  TerminalSquare,
  X,
} from 'lucide-react';
import { TopNav } from './components/TopNav';
import { Sidebar } from './components/Sidebar';
import { SecurityDashboard } from './components/SecurityDashboard';
import { HackingDashboard } from './components/HackingDashboard';
import { BtclTerminal, type TerminalTab } from './components/BtclTerminal';
import { AiAssistantPanel } from './components/AiAssistantPanel';
import { Workspaces } from './components/Workspaces';
import { TerminalDocs } from './components/TerminalDocs';
import { OfflineIndicator } from './components/OfflineIndicator';
import { useOnlineStatus } from './hooks/useOnlineStatus';
import {
  enqueueOfflineAction,
  getOfflineQueue,
  loadOfflineWorkspaceCache,
  saveOfflineWorkspaceCache,
  setOfflineQueue,
  type OfflineQueuedAction,
} from './utils/offlineCache';
import { appUrl } from './utils/appBase';
import type {
  DistributionCatalog,
  FindingRecord,
  OperationalMode,
  OperatorRole,
  OperatorSession,
  PlatformSettings,
  ProvenanceReport,
  ReleaseFileContent,
  SecurityShieldReport,
  ToolchainInstallPlan,
  ToolchainRecommendationResult,
  UpdateStatusResponse,
  WorkspaceOverview,
} from './types/blacktiger';

const INITIAL_TAB: TerminalTab = {
  id: 'tab-1',
  title: 'BTCL Session 1',
  lines: [
    {
      id: 'init-1',
      kind: 'info',
      text: 'BLACK TIGER Command Language (BTCL v4.0) initialized. Python + Native C Core · Enterprise DLP & Compliance active.',
    },
    {
      id: 'init-2',
      kind: 'output',
      text: "Type 'blacktiger --help', run 'bt auto defend' / 'bt auto enterprise' / 'bt auto recon', or enter natural language.",
    },
  ],
  history: [],
};

export default function App() {
  const [mode, setMode] = useState<OperationalMode>('security');
  const [activeSection, setActiveSection] = useState<string>('dashboard');
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const [session, setSession] = useState<OperatorSession | null>(null);
  const sessionTokenRef = React.useRef<string | null>(null);
  const [workspace, setWorkspace] = useState<WorkspaceOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [bootError, setBootError] = useState<string | null>(null);
  const [bannerNotice, setBannerNotice] = useState<{ kind: 'ok' | 'warn'; text: string } | null>(null);
  const [busyAction, setBusyAction] = useState<string | null>(null);

  // Shared Terminal & AI Context preserved across mode switches
  const [terminalTabs, setTerminalTabs] = useState<TerminalTab[]>([INITIAL_TAB]);
  const [activeTabId, setActiveTabId] = useState<string>('tab-1');
  const [terminalRunning, setTerminalRunning] = useState(false);

  const [selectedModel, setSelectedModel] = useState('gemini-4-hydrogen');
  const [aiSending, setAiSending] = useState(false);
  const [aiError, setAiError] = useState<string | null>(null);

  const [selectedFinding, setSelectedFinding] = useState<FindingRecord | null>(null);
  const [searchOpen, setSearchOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');

  const isOnline = useOnlineStatus();
  const [offlineCached, setOfflineCached] = useState(false);
  const [cachedAt, setCachedAt] = useState<string | null>(null);
  const [offlineQueue, setOfflineQueueState] = useState<OfflineQueuedAction[]>(() => getOfflineQueue());
  const desktopBridge = typeof window !== 'undefined' ? window.blackTigerDesktop : undefined;
  const isElectronApp = Boolean(desktopBridge?.isElectron);
  const [isWinMax, setIsWinMax] = useState(false);

  useEffect(() => {
    if (!desktopBridge?.isElectron || !desktopBridge.onMaxChange) return;
    return desktopBridge.onMaxChange((maximized) => setIsWinMax(Boolean(maximized)));
  }, [desktopBridge]);

  const apiFetch = useCallback(
    async (url: string, options: RequestInit = {}, tokenOverride?: string) => {
      const token = tokenOverride || sessionTokenRef.current;
      const headers = new Headers(options.headers);
      headers.set('Content-Type', 'application/json');
      if (token) {
        headers.set('Authorization', `Bearer ${token}`);
      }
      const res = await fetch(appUrl(url), { ...options, headers });
      const data = await res.json().catch(() => ({}));
      return { ok: res.ok, status: res.status, data };
    },
    []
  );

  const refreshWorkspace = useCallback(
    async (tokenOverride?: string) => {
      const { ok, data } = await apiFetch('/api/workspace', { method: 'GET' }, tokenOverride);
      if (!ok) {
        throw new Error((data as { error?: string })?.error || 'Failed to load BLACK TIGER workspace.');
      }
      const ws = data as WorkspaceOverview;
      setWorkspace(ws);
      setOfflineCached(false);
      setCachedAt(new Date().toISOString());
      if (ws.settings?.offlineSyncEnabled !== false) {
        saveOfflineWorkspaceCache(ws);
      }
    },
    [apiFetch]
  );

  const bootWorkspace = useCallback(async () => {
    setLoading(true);
    setBootError(null);
    try {
      const res = await fetch(appUrl('/api/auth/bootstrap'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ role: 'admin' }),
      });
      if (!res.ok) {
        throw new Error(`Authentication bootstrap returned HTTP ${res.status}`);
      }
      const json = await res.json();
      const sess = json.session as OperatorSession;
      sessionTokenRef.current = sess.token;
      setSession(sess);
      await refreshWorkspace(sess.token);
    } catch (err) {
      const cached = loadOfflineWorkspaceCache();
      if (cached?.workspace) {
        setWorkspace(cached.workspace);
        setOfflineCached(true);
        setCachedAt(cached.cachedAt);
        setBootError(null);
        setBannerNotice({
          kind: 'warn',
          text: 'Offline Mode active — loaded cached BLACK TIGER workspace. Queued mutations will sync automatically when online.',
        });
      } else {
        const msg = err instanceof Error ? err.message : 'Failed to initialize BLACK TIGER backend.';
        console.error('Failed to bootstrap BLACK TIGER workspace:', err);
        setBootError(msg);
      }
    } finally {
      setLoading(false);
    }
  }, [refreshWorkspace]);

  useEffect(() => {
    void bootWorkspace();
  }, [bootWorkspace]);

  const syncOfflineQueue = useCallback(async () => {
    const queue = getOfflineQueue();
    if (queue.length === 0 || !navigator.onLine) return;
    setBusyAction('sync-offline');
    const remaining: OfflineQueuedAction[] = [];
    let syncedCount = 0;
    try {
      for (const item of queue) {
        try {
          const res = await apiFetch(item.endpoint, {
            method: item.method,
            body: JSON.stringify(item.body),
          });
          if (res.ok) {
            syncedCount += 1;
          } else {
            remaining.push(item);
          }
        } catch {
          remaining.push(item);
        }
      }
      setOfflineQueue(remaining);
      setOfflineQueueState(remaining);
      if (syncedCount > 0) {
        await refreshWorkspace();
        setBannerNotice({
          kind: 'ok',
          text: `Offline sync completed: replayed ${syncedCount} queued action(s) to BLACK TIGER backend.`,
        });
      }
    } finally {
      setBusyAction(null);
    }
  }, [apiFetch, refreshWorkspace]);

  useEffect(() => {
    if (isOnline && offlineQueue.length > 0 && workspace?.settings?.offlineSyncEnabled !== false) {
      void syncOfflineQueue();
    }
  }, [isOnline, offlineQueue.length, workspace?.settings?.offlineSyncEnabled, syncOfflineQueue]);

  // Global keyboard shortcuts (Ctrl+K search, Alt+M mode switch)
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setSearchOpen((v) => !v);
      } else if (e.altKey && e.key.toLowerCase() === 'm') {
        e.preventDefault();
        setMode((prev) => (prev === 'security' ? 'hacking' : 'security'));
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  const handleToggleMode = (nextMode: OperationalMode) => {
    if (nextMode === mode) return;
    setMode(nextMode);
    setBannerNotice({
      kind: 'ok',
      text:
        nextMode === 'security'
          ? 'Switched to Security Mode — Defensive monitoring, system health, and approval-gated remediation active. Context preserved.'
          : 'Switched to Hacking Mode — Authorized assessment workstation, BTCL terminal, and isolated research labs active. Scope rules remain enforced.',
    });
  };

  const handleChangeRole = async (nextRole: OperatorRole) => {
    const { ok, data } = await apiFetch('/api/auth/role', {
      method: 'POST',
      body: JSON.stringify({ role: nextRole, mode }),
    });
    if (ok && data.session) {
      setSession(data.session as OperatorSession);
      await refreshWorkspace();
      setBannerNotice({ kind: 'ok', text: `Active RBAC operator role updated to '${nextRole}'.` });
    }
  };

  const appendTabLines = (
    tabId: string,
    newLines: Array<{ kind: 'command' | 'output' | 'error' | 'info'; text: string }>,
    commandToPush?: string
  ) => {
    setTerminalTabs((prev) =>
      prev.map((tab) => {
        if (tab.id !== tabId) return tab;
        const stamped = newLines.map((l, idx) => ({
          id: `${Date.now()}-${idx}-${Math.random().toString(36).slice(2, 6)}`,
          ...l,
        }));
        return {
          ...tab,
          lines: [...tab.lines, ...stamped],
          history: commandToPush ? [...tab.history, commandToPush] : tab.history,
        };
      })
    );
  };

  const handleRunBtcl = async (tabId: string, command: string) => {
    setTerminalRunning(true);
    appendTabLines(tabId, [{ kind: 'command', text: `blacktiger@${mode}:~$ ${command}` }], command);
    const trimmed = command.trim().toLowerCase();
    try {
      const { ok, data } = await apiFetch('/api/btcl/execute', {
        method: 'POST',
        body: JSON.stringify({ command, mode, model: selectedModel }),
      });

      if (data.kind === 'clear') {
        setTerminalTabs((prev) =>
          prev.map((t) => (t.id === tabId ? { ...t, lines: [] } : t))
        );
        return;
      }

      const lines = Array.isArray(data.lines) ? (data.lines as string[]) : [data.error || 'Command failed'];
      appendTabLines(
        tabId,
        lines.map((line) => ({
          kind: ok && data.ok !== false ? 'output' : 'error',
          text: line,
        }))
      );
      await refreshWorkspace();
    } catch {
      if (trimmed === 'clear') {
        setTerminalTabs((prev) => prev.map((t) => (t.id === tabId ? { ...t, lines: [] } : t)));
        return;
      }
      if (trimmed.startsWith('bt findings')) {
        const list = workspace?.findings || [];
        appendTabLines(
          tabId,
          [`[OFFLINE CACHE] Cached Findings (${list.length}):`, ...list.map((f) => `  ${f.id} [${f.severity.toUpperCase()}] ${f.title}`)].map((text) => ({
            kind: 'output' as const,
            text,
          }))
        );
      } else if (trimmed.startsWith('bt scope')) {
        const sc = workspace?.scopes || [];
        appendTabLines(
          tabId,
          [`[OFFLINE CACHE] Cached Scopes (${sc.length}):`, ...sc.map((s) => `  ${s.id} | ${s.status.toUpperCase()} | ${s.name}`)].map((text) => ({
            kind: 'output' as const,
            text,
          }))
        );
      } else if (trimmed.startsWith('bt heal status')) {
        const sh = workspace?.selfHealing;
        appendTabLines(
          tabId,
          [
            `[OFFLINE CACHE] Watchdog=${sh?.watchdogStatus || 'CACHED'} | Health=${sh?.overallHealthScore ?? 100}/100 | Dynamic Modules=${sh?.dynamicModules?.length ?? 0}`,
          ].map((text) => ({ kind: 'output' as const, text }))
        );
      } else {
        const nextQ = enqueueOfflineAction({
          endpoint: '/api/btcl/execute',
          method: 'POST',
          body: { command, mode, model: selectedModel },
          label: `BTCL: ${command}`,
        });
        setOfflineQueueState(nextQ);
        appendTabLines(tabId, [
          {
            kind: 'info',
            text: `[OFFLINE QUEUED #${nextQ.length}] Network unavailable — command queued to replay automatically when reconnected.`,
          },
        ]);
      }
    } finally {
      setTerminalRunning(false);
    }
  };

  const handleSendAiPrompt = async (prompt: string) => {
    setAiSending(true);
    setAiError(null);
    try {
      const { ok, data } = await apiFetch('/api/ai/chat', {
        method: 'POST',
        body: JSON.stringify({ prompt, mode, model: selectedModel }),
      });
      if (!ok) {
        setAiError(data.error || 'BLACK TIGER AI Engine request failed.');
      }
      await refreshWorkspace();
    } catch (err) {
      setAiError(err instanceof Error ? err.message : 'Network error contacting AI Engine.');
    } finally {
      setAiSending(false);
    }
  };

  const handleExecuteTool = async (
    toolId: string,
    target?: string,
    scopeId?: string | null,
    params?: Record<string, unknown>
  ) => {
    setBusyAction(toolId);
    try {
      const { ok, data } = await apiFetch('/api/tools/execute', {
        method: 'POST',
        body: JSON.stringify({ toolId, target, scopeId, mode, params }),
      });
      setBannerNotice({
        kind: ok ? 'ok' : 'warn',
        text: data.summary || (ok ? `${toolId} completed.` : `${toolId} blocked by policy.`),
      });
      await refreshWorkspace();
      return data as Record<string, unknown>;
    } finally {
      setBusyAction(null);
    }
  };

  const handleSelectFinding = (finding: FindingRecord) => {
    setSelectedFinding(finding);
    setActiveSection('vulnerabilities');
  };

  const handleActivateAiProvider = async (providerId: string, modelName?: string) => {
    const { ok, data } = await apiFetch(`/api/ai/providers/${providerId}/activate`, {
      method: 'PATCH',
      body: JSON.stringify({ modelName, mode }),
    });
    setBannerNotice({
      kind: ok ? 'ok' : 'warn',
      text: ok
        ? `Active AI engine switched to ${data.activeProvider?.name || providerId} (${data.activeProvider?.modelName || ''}).`
        : data.error || 'Failed to switch active AI provider.',
    });
    await refreshWorkspace();
  };

  const handleApprovePlan = async (planId: string) => {
    setBusyAction(`approve-${planId}`);
    try {
      const { ok, data } = await apiFetch(`/api/remediations/${planId}/approve`, {
        method: 'POST',
        body: JSON.stringify({ mode }),
      });
      setBannerNotice({
        kind: ok ? 'ok' : 'warn',
        text: data.summary || data.error || 'Approval action processed.',
      });
      await refreshWorkspace();
    } finally {
      setBusyAction(null);
    }
  };

  if (bootError) {
    return (
      <div className="min-h-screen bg-[#07080b] flex flex-col items-center justify-center gap-4 px-4 text-center text-zinc-200">
        <ShieldAlert className="w-10 h-10 text-red-400" />
        <div className="space-y-1 max-w-md">
          <h1 className="font-display text-lg font-bold text-white">
            BLACK TIGER Initialization Failed
          </h1>
          <p className="font-mono text-xs text-rose-300">{bootError}</p>
        </div>
        <button
          type="button"
          onClick={() => void bootWorkspace()}
          className="rounded-lg bg-orange-500 px-4 py-2 text-xs font-semibold text-zinc-950 hover:bg-orange-400 transition-colors cursor-pointer"
        >
          Retry Initialization
        </button>
      </div>
    );
  }

  if (loading || !workspace) {
    return (
      <div className="min-h-screen bg-[#07080b] flex flex-col items-center justify-center gap-3 text-zinc-300">
        <div className="h-8 w-8 rounded-full border-2 border-orange-500 border-t-transparent animate-spin" />
        <p className="font-mono text-xs text-zinc-400">Initializing BLACK TIGER Security Platform...</p>
      </div>
    );
  }

  const pendingApprovalsCount = workspace.remediationPlans.filter(
    (p) => p.status === 'pending_approval'
  ).length;
  const autocompleteCommands = (workspace as WorkspaceOverview & { btclAutocomplete?: string[] })
    .btclAutocomplete || [];

  const isSecurity = mode === 'security';

  const searchMatches = searchQuery.trim()
    ? [
        ...workspace.findings
          .filter((f) => f.title.toLowerCase().includes(searchQuery.toLowerCase()))
          .map((f) => ({ label: `${f.id}: ${f.title}`, section: 'vulnerabilities' })),
        ...workspace.assets
          .filter((a) => a.name.toLowerCase().includes(searchQuery.toLowerCase()) || a.target.toLowerCase().includes(searchQuery.toLowerCase()))
          .map((a) => ({ label: `Asset ${a.id}: ${a.target}`, section: 'assets' })),
        ...workspace.tools
          .filter((t) => t.id.toLowerCase().includes(searchQuery.toLowerCase()) || t.name.toLowerCase().includes(searchQuery.toLowerCase()))
          .map((t) => ({ label: `Tool ${t.id}: ${t.name}`, section: 'plugins' })),
      ].slice(0, 8)
    : [];

  return (
    <div
      className={`min-h-screen bg-[#07080b] text-zinc-100 bt-circuit-grid transition-colors duration-300 ${
        isSecurity ? 'selection:bg-orange-500/30' : 'selection:bg-red-500/30'
      }`}
    >
      {isElectronApp && (
        <div className="bt-drag sticky top-0 z-50 h-9 flex items-center justify-between border-b border-zinc-800/90 bg-[#050609] px-3 text-xs select-none">
          <div className="flex items-center gap-2.5 min-w-0">
            <img
              src={appUrl('/pwa-192x192.png')}
              alt=""
              className="w-4 h-4 rounded-sm shrink-0"
            />
            <span className="font-display font-bold tracking-wide text-white truncate">
              BLACK TIGER <span className={isSecurity ? 'text-orange-400' : 'text-red-500'}>Desktop</span>
            </span>
            <span className="hidden sm:inline font-mono text-[10px] text-zinc-500">
              v{desktopBridge?.version || '4.0.0'} · Isolated Native Frame
            </span>
          </div>

          <div className="bt-no-drag flex items-center gap-1 shrink-0">
            <button
              type="button"
              onClick={() => desktopBridge?.openDataDir?.()}
              title="Open Isolated Vault Data Folder"
              className="inline-flex items-center gap-1 rounded px-2 py-1 text-[11px] text-zinc-400 hover:bg-zinc-800/80 hover:text-zinc-100 cursor-pointer transition-colors"
            >
              <FolderOpen className="w-3.5 h-3.5" />
              <span className="hidden md:inline">Vault</span>
            </button>
            <button
              type="button"
              onClick={() => desktopBridge?.toggleDevTools?.()}
              title="Toggle Electron Inspector"
              className="inline-flex items-center gap-1 rounded px-2 py-1 text-[11px] text-zinc-400 hover:bg-zinc-800/80 hover:text-zinc-100 cursor-pointer transition-colors"
            >
              <TerminalSquare className="w-3.5 h-3.5" />
              <span className="hidden md:inline">Inspector</span>
            </button>
            <span className="mx-1 h-4 w-px bg-zinc-800" />
            <button
              type="button"
              onClick={() => desktopBridge?.minimize?.()}
              aria-label="Minimize window"
              className="inline-flex h-7 w-8 items-center justify-center rounded text-zinc-400 hover:bg-zinc-800 hover:text-white cursor-pointer"
            >
              <Minus className="w-3.5 h-3.5" />
            </button>
            <button
              type="button"
              onClick={() => desktopBridge?.maximize?.()}
              aria-label={isWinMax ? 'Restore window' : 'Maximize window'}
              className="inline-flex h-7 w-8 items-center justify-center rounded text-zinc-400 hover:bg-zinc-800 hover:text-white cursor-pointer"
            >
              {isWinMax ? <Minimize2 className="w-3.5 h-3.5" /> : <Maximize2 className="w-3.5 h-3.5" />}
            </button>
            <button
              type="button"
              onClick={() => desktopBridge?.close?.()}
              aria-label="Close application"
              className="inline-flex h-7 w-8 items-center justify-center rounded text-zinc-400 hover:bg-red-600 hover:text-white cursor-pointer"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      )}

      <TopNav
        mode={mode}
        onToggleMode={handleToggleMode}
        session={session}
        onChangeRole={handleChangeRole}
        scopes={workspace.scopes}
        pendingApprovalsCount={pendingApprovalsCount}
        onOpenSection={(sec) => setActiveSection(sec)}
        onOpenSearch={() => setSearchOpen(true)}
        onToggleMobileMenu={() => setMobileMenuOpen((v) => !v)}
        hasDesktopTitlebar={isElectronApp}
      />

      <div className="flex">
        <Sidebar
          mode={mode}
          activeSection={activeSection}
          onSelectSection={(sec) => setActiveSection(sec)}
          mobileOpen={mobileMenuOpen}
          onCloseMobile={() => setMobileMenuOpen(false)}
        />

        <main className="flex-1 min-w-0 p-4 lg:p-6 space-y-4">
          {workspace.shield?.lockedDown && (
            <div className="flex items-center justify-between gap-3 rounded-xl border border-red-500/50 bg-red-950/35 px-4 py-3 text-xs text-red-200">
              <div className="flex items-center gap-2.5">
                <ShieldAlert className="w-4 h-4 text-red-400 shrink-0" />
                <span>
                  <strong>SHIELD AUTO-LOCKDOWN ACTIVE:</strong> Core integrity or canonical origin verification flagged
                  tampering ({workspace.shield.tamperedModules?.join(', ') || 'origin mismatch'}). Tool, BTCL, and AI
                  API calls are blocked until resealed under About &amp; Security Shield.
                </span>
              </div>
              <button
                type="button"
                onClick={() => setActiveSection('about')}
                className="rounded-lg border border-red-400/40 bg-red-500/20 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-red-500/30 shrink-0 cursor-pointer"
              >
                Inspect Shield
              </button>
            </div>
          )}

          {bannerNotice && (
            <div
              className={`flex items-center justify-between gap-3 rounded-xl border px-4 py-2.5 text-xs ${
                bannerNotice.kind === 'ok'
                  ? 'border-emerald-500/30 bg-emerald-950/25 text-emerald-200'
                  : 'border-amber-500/35 bg-amber-950/30 text-amber-200'
              }`}
            >
              <div className="flex items-center gap-2">
                {bannerNotice.kind === 'ok' ? (
                  <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                ) : (
                  <ShieldAlert className="w-4 h-4 text-amber-400 shrink-0" />
                )}
                <span>{bannerNotice.text}</span>
              </div>
              <button
                type="button"
                onClick={() => setBannerNotice(null)}
                className="text-zinc-400 hover:text-white cursor-pointer"
                aria-label="Dismiss notice"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            </div>
          )}

          {activeSection === 'dashboard' ? (
            isSecurity ? (
              <SecurityDashboard
                assets={workspace.assets}
                findings={workspace.findings}
                scopes={workspace.scopes}
                auditEvents={workspace.auditEvents}
                remediationPlans={workspace.remediationPlans}
                latestHealth={workspace.latestHealth}
                activitySeries={workspace.activitySeries}
                onAskAi={handleSendAiPrompt}
                onExecuteTool={async (t, tgt, sc) => {
                  await handleExecuteTool(t, tgt, sc);
                }}
                onSelectFinding={handleSelectFinding}
                onOpenSection={setActiveSection}
                busyAction={busyAction}
              />
            ) : (
              <HackingDashboard
                devices={workspace.devices}
                assets={workspace.assets}
                findings={workspace.findings}
                scopes={workspace.scopes}
                jobs={workspace.jobs}
                latestHealth={workspace.latestHealth}
                terminalTabs={terminalTabs}
                activeTabId={activeTabId}
                onSelectTab={setActiveTabId}
                onAddTab={() => {
                  const id = `tab-${Date.now()}`;
                  setTerminalTabs((prev) => [
                    ...prev,
                    { id, title: `BTCL Session ${prev.length + 1}`, lines: [], history: [] },
                  ]);
                  setActiveTabId(id);
                }}
                onCloseTab={(id) => {
                  setTerminalTabs((prev) => {
                    const next = prev.filter((t) => t.id !== id);
                    if (activeTabId === id && next[0]) setActiveTabId(next[0].id);
                    return next;
                  });
                }}
                onClearTab={(id) =>
                  setTerminalTabs((prev) => prev.map((t) => (t.id === id ? { ...t, lines: [] } : t)))
                }
                onRunCommand={handleRunBtcl}
                autocompleteCommands={autocompleteCommands}
                terminalRunning={terminalRunning}
                aiMessages={workspace.aiMessages}
                selectedModel={selectedModel}
                onSelectModel={setSelectedModel}
                activeAiProvider={workspace.activeAiProvider || null}
                aiProviders={workspace.aiProviders || []}
                onActivateProvider={handleActivateAiProvider}
                onSendAiPrompt={handleSendAiPrompt}
                onApprovePlan={handleApprovePlan}
                aiSending={aiSending}
                aiError={aiError}
                onExecuteTool={async (t, tgt, sc) => {
                  await handleExecuteTool(t, tgt, sc);
                }}
                onOpenSection={setActiveSection}
                busyAction={busyAction}
              />
            )
          ) : activeSection === 'terminal' ? (
            <div className="space-y-4">
              <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4">
                <h2 className="font-display text-lg font-bold text-white">
                  BLACK TIGER Multi-Tab BTCL Terminal
                </h2>
                <p className="text-xs text-zinc-400">
                  Terminal sessions and history persist seamlessly across Security Mode and Hacking Mode.
                </p>
              </div>
              <BtclTerminal
                mode={mode}
                tabs={terminalTabs}
                activeTabId={activeTabId}
                onSelectTab={setActiveTabId}
                onAddTab={() => {
                  const id = `tab-${Date.now()}`;
                  setTerminalTabs((prev) => [
                    ...prev,
                    { id, title: `BTCL Session ${prev.length + 1}`, lines: [], history: [] },
                  ]);
                  setActiveTabId(id);
                }}
                onCloseTab={(id) => {
                  setTerminalTabs((prev) => {
                    const next = prev.filter((t) => t.id !== id);
                    if (activeTabId === id && next[0]) setActiveTabId(next[0].id);
                    return next;
                  });
                }}
                onClearTab={(id) =>
                  setTerminalTabs((prev) => prev.map((t) => (t.id === id ? { ...t, lines: [] } : t)))
                }
                onRunCommand={handleRunBtcl}
                autocompleteCommands={autocompleteCommands}
                running={terminalRunning}
              />
            </div>
          ) : activeSection === 'terminal-docs' ? (
            <TerminalDocs
              mode={mode}
              onRunInTerminal={async (cmd) => {
                setActiveSection('terminal');
                await handleRunBtcl(activeTabId, cmd);
              }}
              onOpenSection={setActiveSection}
            />
          ) : activeSection === 'ai-copilot' ? (
            <div className="space-y-4">
              <div className="rounded-xl border border-zinc-800 bg-[#0d1017] p-4">
                <h2 className="font-display text-lg font-bold text-white">
                  {isSecurity ? 'AI Security Copilot' : 'AI Hacking Assistant'}
                </h2>
                <p className="text-xs text-zinc-400">
                  Unified Gemini orchestration engine bound to registered, policy-validated backend tools.
                </p>
              </div>
              <AiAssistantPanel
                mode={mode}
                messages={workspace.aiMessages}
                selectedModel={selectedModel}
                onSelectModel={setSelectedModel}
                activeAiProvider={workspace.activeAiProvider || null}
                aiProviders={workspace.aiProviders || []}
                onActivateProvider={handleActivateAiProvider}
                onSendPrompt={handleSendAiPrompt}
                onApprovePlan={handleApprovePlan}
                busyAction={busyAction}
                sending={aiSending}
                error={aiError}
                onOpenSection={setActiveSection}
              />
            </div>
          ) : (
            <Workspaces
              section={activeSection}
              mode={mode}
              role={session?.role || 'admin'}
              devices={workspace.devices}
              assets={workspace.assets}
              scopes={workspace.scopes}
              findings={workspace.findings}
              remediationPlans={workspace.remediationPlans}
              jobs={workspace.jobs}
              auditEvents={workspace.auditEvents}
              plugins={workspace.plugins}
              reports={workspace.reports}
              tools={workspace.tools}
              latestHealth={workspace.latestHealth}
              toolchain={workspace.toolchain || null}
              attachedTools={workspace.attachedTools || []}
              aiProviders={workspace.aiProviders || []}
              activeAiProvider={workspace.activeAiProvider || null}
              aiProviderPresets={workspace.aiProviderPresets || []}
              languageMatrix={workspace.languageMatrix || null}
              languageSamples={workspace.languageSamples || {}}
              settings={workspace.settings || null}
              provenance={workspace.provenance || null}
              licenseStatus={workspace.licenseStatus || null}
              updateStatus={workspace.updateStatus || null}
              shield={workspace.shield || null}
              selfHealing={workspace.selfHealing || null}
              distributionCatalog={workspace.distributionCatalog || null}
              offlineMeta={{
                isOnline,
                offlineCached,
                cachedAt,
                queuedCount: offlineQueue.length,
              }}
              selectedFinding={selectedFinding}
              onSelectFinding={setSelectedFinding}
              onExecuteTool={handleExecuteTool}
              onUpdateSettings={async (patch) => {
                if (!navigator.onLine) {
                  const nextQ = enqueueOfflineAction({
                    endpoint: '/api/settings',
                    method: 'PATCH',
                    body: { ...patch, mode },
                    label: 'Update governance settings',
                  });
                  setOfflineQueueState(nextQ);
                  setBannerNotice({
                    kind: 'warn',
                    text: 'Offline Mode — governance settings update queued for sync upon reconnection.',
                  });
                  return null;
                }
                const { ok, data } = await apiFetch('/api/settings', {
                  method: 'PATCH',
                  body: JSON.stringify({ ...patch, mode }),
                });
                setBannerNotice({
                  kind: ok ? 'ok' : 'warn',
                  text: ok
                    ? 'Enterprise platform settings persisted to SQLite.'
                    : data.error || 'Failed to update settings.',
                });
                await refreshWorkspace();
                return ok ? (data.settings as PlatformSettings) : null;
              }}
              onRefreshProvenance={async () => {
                const { ok, data } = await apiFetch('/api/provenance/verify', { method: 'GET' });
                setBannerNotice({
                  kind: ok && data.brandIntact ? 'ok' : 'warn',
                  text: ok
                    ? `Origin provenance check: ${data.status} (${data.verifiedFileCount} files verified).`
                    : data.error || 'Provenance verification failed.',
                });
                await refreshWorkspace();
                return ok ? (data as ProvenanceReport) : null;
              }}
              onDownloadClaimCertificate={async () => {
                const { ok, data } = await apiFetch('/api/provenance/claim-proof', { method: 'GET' });
                setBannerNotice({
                  kind: ok ? 'ok' : 'warn',
                  text: ok
                    ? 'Generated HMAC-SHA256 Origin Ownership Claim Certificate.'
                    : data.error || 'Failed to generate certificate.',
                });
                return ok ? (data as Record<string, unknown>) : null;
              }}
              onActivateFreeLicense={async (payload) => {
                const { ok, data } = await apiFetch('/api/license/activate', {
                  method: 'POST',
                  body: JSON.stringify({ ...payload, mode }),
                });
                setBannerNotice({
                  kind: ok ? 'ok' : 'warn',
                  text: ok
                    ? `Free license activated: ${data.license?.licenseKey}`
                    : data.error || 'License activation failed.',
                });
                await refreshWorkspace();
                return ok ? (data as Record<string, unknown>) : null;
              }}
              onVerifyLicenseKey={async (licenseKey) => {
                const { ok, data } = await apiFetch('/api/license/verify', {
                  method: 'POST',
                  body: JSON.stringify({ licenseKey }),
                });
                return ok ? (data as Record<string, unknown>) : null;
              }}
              onCheckGithubUpdates={async (manifestOverride) => {
                const { ok, data } = await apiFetch('/api/updates/check', {
                  method: 'POST',
                  body: JSON.stringify({ mode, manifestOverride }),
                });
                setBannerNotice({
                  kind: ok ? 'ok' : 'warn',
                  text: data.checkNotes || (ok ? 'GitHub update check finished.' : 'Update check failed.'),
                });
                await refreshWorkspace();
                return ok ? (data as UpdateStatusResponse) : null;
              }}
              onRespondGithubUpdate={async (updateId, decision, userNote) => {
                const { ok, data } = await apiFetch('/api/updates/respond', {
                  method: 'POST',
                  body: JSON.stringify({ updateId, decision, userNote, mode }),
                });
                setBannerNotice({
                  kind: ok ? 'ok' : 'warn',
                  text: ok
                    ? `Update ${updateId} marked '${decision === 'accept' ? 'accepted' : 'deferred'}' by operator consent.`
                    : data.error || 'Failed to update consent decision.',
                });
                await refreshWorkspace();
                return ok ? (data as Record<string, unknown>) : null;
              }}
              onSaveUpdatePreferences={async (patch) => {
                const { ok, data } = await apiFetch('/api/updates/preferences', {
                  method: 'PATCH',
                  body: JSON.stringify({ ...patch, mode }),
                });
                setBannerNotice({
                  kind: ok ? 'ok' : 'warn',
                  text: ok
                    ? 'GitHub update requirement profile saved.'
                    : data.error || 'Failed to save update preferences.',
                });
                await refreshWorkspace();
                return ok ? (data.updateStatus as UpdateStatusResponse) : null;
              }}
              onVerifyShield={async () => {
                const { ok, data } = await apiFetch('/api/shield/verify', {
                  method: 'POST',
                  body: JSON.stringify({ mode }),
                });
                setBannerNotice({
                  kind: ok && !data.lockedDown ? 'ok' : 'warn',
                  text: ok
                    ? `Security Shield: ${data.shieldStatus} (${data.verifiedModulesCount}/${data.encryptedModulesCount} modules sealed).`
                    : data.error || 'Security Shield verification failed.',
                });
                await refreshWorkspace();
                return ok ? (data as SecurityShieldReport) : null;
              }}
              onResealShield={async () => {
                const { ok, data } = await apiFetch('/api/shield/reseal', {
                  method: 'POST',
                  body: JSON.stringify({ mode }),
                });
                setBannerNotice({
                  kind: ok ? 'ok' : 'warn',
                  text: ok
                    ? `Vault baseline resealed cleanly (${data.shield?.verifiedModulesCount || 16} modules).`
                    : data.error || 'Failed to reseal security vault.',
                });
                await refreshWorkspace();
                return ok && data.shield ? (data.shield as SecurityShieldReport) : null;
              }}
              onExportVaultBundle={async (passphrase) => {
                const { ok, data } = await apiFetch('/api/shield/vault/export', {
                  method: 'POST',
                  body: JSON.stringify({ passphrase, mode }),
                });
                setBannerNotice({
                  kind: ok ? 'ok' : 'warn',
                  text: ok
                    ? `Exported encrypted .btvault archive (${data.fileCount} modules sealed with PBKDF2-HMAC-SHA256).`
                    : data.error || 'Failed to export encrypted vault bundle.',
                });
                await refreshWorkspace();
                return ok ? (data as Record<string, unknown>) : null;
              }}
              onRunWatchdog={async () => {
                setBusyAction('watchdog');
                try {
                  const { ok, data } = await apiFetch('/api/self-heal/watchdog', { method: 'POST', body: JSON.stringify({ mode }) });
                  setBannerNotice({
                    kind: ok ? 'ok' : 'warn',
                    text: ok
                      ? `Watchdog probe completed: ${data.watchdogStatus} (${data.overallHealthScore}/100 health score).`
                      : data.error || 'Watchdog probe failed.',
                  });
                  await refreshWorkspace();
                } finally {
                  setBusyAction(null);
                }
              }}
              onReportAndHealFault={async (payload) => {
                setBusyAction('fault-report');
                try {
                  if (!navigator.onLine) {
                    const nextQ = enqueueOfflineAction({
                      endpoint: '/api/self-heal/report',
                      method: 'POST',
                      body: { ...payload, mode },
                      label: `Self-Heal Report: ${payload.subsystem}`,
                    });
                    setOfflineQueueState(nextQ);
                    setBannerNotice({
                      kind: 'warn',
                      text: 'Offline Mode — incident saved in sync queue for AI auto-repair on reconnect.',
                    });
                    return;
                  }
                  const { ok, data } = await apiFetch('/api/self-heal/report', {
                    method: 'POST',
                    body: JSON.stringify({ ...payload, mode }),
                  });
                  const incId = data.incident?.id as string | undefined;
                  if (
                    ok &&
                    payload.autoDispatchAi &&
                    data.requiresAiRepair &&
                    data.aiConnectionAvailable &&
                    incId
                  ) {
                    const aiRep = await apiFetch('/api/self-heal/ai-repair', {
                      method: 'POST',
                      body: JSON.stringify({ incidentId: incId, prompt: payload.errorMessage, mode }),
                    });
                    setBannerNotice({
                      kind: aiRep.ok ? 'ok' : 'warn',
                      text: aiRep.ok
                        ? `Autonomous AI Self-Repair finished for ${incId}: ${aiRep.data.incident?.resolutionSummary || 'Resolved.'}`
                        : aiRep.data.error || 'Captured fault locally; AI auto-repair encountered an error.',
                    });
                  } else {
                    setBannerNotice({
                      kind: ok ? 'ok' : 'warn',
                      text: ok
                        ? `Incident ${incId || ''} -> ${data.incident?.status}: ${data.incident?.resolutionSummary || 'Handled.'}`
                        : data.error || 'Failed to capture incident.',
                    });
                  }
                  await refreshWorkspace();
                } finally {
                  setBusyAction(null);
                }
              }}
              onAiRepairIncident={async (incidentId, prompt) => {
                setBusyAction(`repair-${incidentId || 'auto'}`);
                try {
                  const { ok, data } = await apiFetch('/api/self-heal/ai-repair', {
                    method: 'POST',
                    body: JSON.stringify({ incidentId, prompt, mode }),
                  });
                  setBannerNotice({
                    kind: ok ? 'ok' : 'warn',
                    text: ok
                      ? `AI Self-Repair applied via ${data.aiProvider || 'AI Engine'}: ${data.incident?.resolutionSummary || 'Resolved.'}`
                      : data.error || 'AI self-repair failed.',
                  });
                  await refreshWorkspace();
                } finally {
                  setBusyAction(null);
                }
              }}
              onAiDevelopCapability={async (requirement, moduleName) => {
                setBusyAction('ai-develop');
                try {
                  const { ok, data } = await apiFetch('/api/self-heal/ai-develop', {
                    method: 'POST',
                    body: JSON.stringify({ requirement, moduleName, mode }),
                  });
                  setBannerNotice({
                    kind: ok ? 'ok' : 'warn',
                    text: ok
                      ? `AI developed & sandbox-verified Python module '${data.module?.name}' (${data.module?.id}).`
                      : data.error || 'AI capability generation failed.',
                  });
                  await refreshWorkspace();
                  return ok ? (data as Record<string, unknown>) : null;
                } finally {
                  setBusyAction(null);
                }
              }}
              onRunDynamicModule={async (moduleId, targetInput) => {
                setBusyAction(`run-mod-${moduleId}`);
                try {
                  const { ok, data } = await apiFetch(`/api/self-heal/modules/${moduleId}/run`, {
                    method: 'POST',
                    body: JSON.stringify({ payload: { target: targetInput, sample: targetInput }, mode }),
                  });
                  setBannerNotice({
                    kind: ok ? 'ok' : 'warn',
                    text: ok
                      ? `Executed sandboxed module '${data.moduleName}' cleanly.`
                      : data.error || 'Dynamic module execution failed.',
                  });
                  await refreshWorkspace();
                  return ok ? (data as Record<string, unknown>) : null;
                } finally {
                  setBusyAction(null);
                }
              }}
              onDeleteDynamicModule={async (moduleId) => {
                setBusyAction(`del-mod-${moduleId}`);
                try {
                  const { ok, data } = await apiFetch(`/api/self-heal/modules/${moduleId}/delete`, {
                    method: 'POST',
                    body: JSON.stringify({ mode }),
                  });
                  setBannerNotice({
                    kind: ok ? 'ok' : 'warn',
                    text: ok ? `Removed dynamic module ${moduleId}.` : data.error || 'Failed to delete module.',
                  });
                  await refreshWorkspace();
                } finally {
                  setBusyAction(null);
                }
              }}
              onSyncOfflineQueue={syncOfflineQueue}
              onInstallToolchainTool={async (toolId, targetOs, executePip = true) => {
                const { ok, data } = await apiFetch('/api/toolchain/install', {
                  method: 'POST',
                  body: JSON.stringify({ toolId, targetOs, executePip, mode }),
                });
                setBannerNotice({
                  kind: ok ? 'ok' : 'warn',
                  text: data.message || data.error || `Toolchain installer processed ${toolId}.`,
                });
                await refreshWorkspace();
                return data as Record<string, unknown>;
              }}
              onCreateAsset={async (payload) => {
                const { ok, data } = await apiFetch('/api/assets', {
                  method: 'POST',
                  body: JSON.stringify({ ...payload, mode }),
                });
                setBannerNotice({
                  kind: ok ? 'ok' : 'warn',
                  text: ok ? 'Asset registered in inventory.' : data.error || 'Failed to register asset.',
                });
                await refreshWorkspace();
              }}
              onCreateScope={async (payload) => {
                const { ok, data } = await apiFetch('/api/scopes', {
                  method: 'POST',
                  body: JSON.stringify({ ...payload, mode }),
                });
                setBannerNotice({
                  kind: ok ? 'ok' : 'warn',
                  text: ok ? `Scope ${data.id} authorized.` : data.error || 'Failed to create scope.',
                });
                await refreshWorkspace();
              }}
              onToggleScopeStatus={async (scopeId, status) => {
                const { ok, data } = await apiFetch(`/api/scopes/${scopeId}/status`, {
                  method: 'PATCH',
                  body: JSON.stringify({ status, mode }),
                });
                setBannerNotice({
                  kind: ok ? 'ok' : 'warn',
                  text: ok ? `Scope ${scopeId} updated to ${status}.` : data.error || 'Scope update blocked.',
                });
                await refreshWorkspace();
              }}
              onGeneratePlan={async (findingId) => {
                const { ok, data } = await apiFetch('/api/remediations/plan', {
                  method: 'POST',
                  body: JSON.stringify({ findingId, mode }),
                });
                setBannerNotice({
                  kind: ok ? 'ok' : 'warn',
                  text: data.summary || (ok ? 'Remediation plan prepared.' : 'Failed to create plan.'),
                });
                await refreshWorkspace();
              }}
              onApprovePlan={handleApprovePlan}
              onRejectPlan={async (planId) => {
                await apiFetch(`/api/remediations/${planId}/reject`, {
                  method: 'POST',
                  body: JSON.stringify({ mode }),
                });
                setBannerNotice({ kind: 'warn', text: `Plan ${planId} rejected.` });
                await refreshWorkspace();
              }}
              onRollbackPlan={async (planId) => {
                const { ok, data } = await apiFetch(`/api/remediations/${planId}/rollback`, {
                  method: 'POST',
                  body: JSON.stringify({ mode }),
                });
                setBannerNotice({
                  kind: ok ? 'ok' : 'warn',
                  text: data.message || data.error || 'Rollback executed.',
                });
                await refreshWorkspace();
              }}
              onTogglePlugin={async (pluginId, enabled) => {
                const { ok, data } = await apiFetch(`/api/plugins/${pluginId}`, {
                  method: 'PATCH',
                  body: JSON.stringify({ enabled, mode }),
                });
                if (!ok) {
                  setBannerNotice({ kind: 'warn', text: data.error || 'Permission denied.' });
                }
                await refreshWorkspace();
              }}
              onEnrollDevice={async (payload) => {
                const { ok, data } = await apiFetch('/api/devices/enroll', {
                  method: 'POST',
                  body: JSON.stringify({ ...payload, mode }),
                });
                setBannerNotice({
                  kind: ok ? 'ok' : 'warn',
                  text: ok ? `Device ${data.id} enrolled.` : data.error || 'Device enrollment failed.',
                });
                await refreshWorkspace();
              }}
              onGenerateReport={async (format) => {
                const { ok, data } = await apiFetch('/api/reports/generate', {
                  method: 'POST',
                  body: JSON.stringify({ format, mode }),
                });
                setBannerNotice({
                  kind: ok ? 'ok' : 'warn',
                  text: data.summary || 'Report generation completed.',
                });
                await refreshWorkspace();
              }}
              onAskAi={handleSendAiPrompt}
              onOpenSection={setActiveSection}
              onRecommendToolchain={async (task, targetOs) => {
                const { ok, data } = await apiFetch('/api/toolchain/recommend', {
                  method: 'POST',
                  body: JSON.stringify({ task, targetOs }),
                });
                if (!ok) {
                  setBannerNotice({ kind: 'warn', text: data.error || 'Failed to recommend tools.' });
                  return null;
                }
                return data as ToolchainRecommendationResult;
              }}
              onPrepareToolchainPlan={async (toolId, targetOs) => {
                const { ok, data } = await apiFetch('/api/toolchain/plan', {
                  method: 'POST',
                  body: JSON.stringify({ toolId, targetOs, mode }),
                });
                if (!ok) {
                  setBannerNotice({ kind: 'warn', text: data.error || 'Failed to prepare install plan.' });
                  return null;
                }
                setBannerNotice({
                  kind: 'ok',
                  text: `Prepared cross-OS install plan ${data.planId} for ${data.name} (review command before running on desktop).`,
                });
                await refreshWorkspace();
                return data as ToolchainInstallPlan;
              }}
              onDownloadToolchainScript={async (toolIds, targetOs) => {
                const { ok, data } = await apiFetch('/api/toolchain/script', {
                  method: 'POST',
                  body: JSON.stringify({ toolIds, targetOs }),
                });
                if (!ok) {
                  setBannerNotice({ kind: 'warn', text: data.error || 'Failed to build setup script.' });
                  return null;
                }
                return data as { filename: string; os: string; script: string; toolCount: number };
              }}
              onAttachGithubRepo={async (payload) => {
                const { ok, data } = await apiFetch('/api/attached-tools/github', {
                  method: 'POST',
                  body: JSON.stringify({ ...payload, mode }),
                });
                setBannerNotice({
                  kind: ok ? 'ok' : 'warn',
                  text: ok
                    ? `GitHub repository '${data.name}' attached (${data.installStatus}).`
                    : data.error || 'Failed to attach GitHub repository.',
                });
                await refreshWorkspace();
                return ok ? (data as Record<string, unknown>) : null;
              }}
              onAttachSoftware={async (payload) => {
                const { ok, data } = await apiFetch('/api/attached-tools/attach', {
                  method: 'POST',
                  body: JSON.stringify({ ...payload, mode }),
                });
                setBannerNotice({
                  kind: ok ? 'ok' : 'warn',
                  text: ok
                    ? `Software '${data.name}' connected (${data.installStatus}).`
                    : data.error || 'Failed to connect external software.',
                });
                await refreshWorkspace();
                return ok ? (data as Record<string, unknown>) : null;
              }}
              onRunAttachedTool={async (identifier, args) => {
                const { ok, data } = await apiFetch('/api/attached-tools/run', {
                  method: 'POST',
                  body: JSON.stringify({ identifier, args, mode }),
                });
                setBannerNotice({
                  kind: ok && !data.notInstalledLocally ? 'ok' : 'warn',
                  text: data.summary || data.error || 'Attached tool execution finished.',
                });
                await refreshWorkspace();
                return data as Record<string, unknown>;
              }}
              onDetachAttachedTool={async (toolId) => {
                const { ok, data } = await apiFetch(`/api/attached-tools/${toolId}/detach`, {
                  method: 'POST',
                  body: JSON.stringify({ mode }),
                });
                setBannerNotice({
                  kind: ok ? 'ok' : 'warn',
                  text: ok ? `Detached external tool ${toolId}.` : data.error || 'Failed to detach tool.',
                });
                await refreshWorkspace();
              }}
              onSaveAiProvider={async (payload) => {
                const { ok, data } = await apiFetch('/api/ai/providers', {
                  method: 'POST',
                  body: JSON.stringify({ ...payload, mode }),
                });
                setBannerNotice({
                  kind: ok ? 'ok' : 'warn',
                  text: ok
                    ? `Saved AI provider '${data.provider?.name || payload.name}' (${data.provider?.maskedKey || 'configured'}).`
                    : data.error || 'Failed to save AI provider.',
                });
                await refreshWorkspace();
                return ok;
              }}
              onActivateAiProvider={handleActivateAiProvider}
              onTestAiProvider={async (providerId) => {
                const { ok, data } = await apiFetch(`/api/ai/providers/${providerId}/test`, {
                  method: 'POST',
                  body: JSON.stringify({ mode }),
                });
                setBannerNotice({
                  kind: ok && data.ok ? 'ok' : 'warn',
                  text: data.message || (data.ok ? 'Connection verified.' : 'Connection check failed.'),
                });
                await refreshWorkspace();
                return data as { ok: boolean; message: string };
              }}
              onDeleteAiProvider={async (providerId) => {
                const { ok, data } = await apiFetch(`/api/ai/providers/${providerId}/delete`, {
                  method: 'POST',
                  body: JSON.stringify({ mode }),
                });
                setBannerNotice({
                  kind: ok ? 'ok' : 'warn',
                  text: ok ? 'Removed custom AI provider.' : data.error || 'Failed to remove AI provider.',
                });
                await refreshWorkspace();
              }}
              onCompileInspectLanguage={async (language, sourceCode) => {
                const { ok, data } = await apiFetch('/api/languages/compile', {
                  method: 'POST',
                  body: JSON.stringify({ language, sourceCode, mode }),
                });
                setBannerNotice({
                  kind: ok && data.compiled ? 'ok' : 'warn',
                  text: data.summary || data.error || 'Low-level compile & inspect finished.',
                });
                await refreshWorkspace();
                return data as Record<string, unknown>;
              }}
              onAuditLanguageSource={async (language, sourceCode) => {
                const { ok, data } = await apiFetch('/api/languages/audit', {
                  method: 'POST',
                  body: JSON.stringify({ language, sourceCode, mode }),
                });
                setBannerNotice({
                  kind: ok ? 'ok' : 'warn',
                  text: ok
                    ? `Memory-safety audit completed (${data.issuesCount} issue(s) across ${data.linesAnalyzed} lines).`
                    : data.error || 'Source audit blocked.',
                });
                await refreshWorkspace();
                return data as Record<string, unknown>;
              }}
              onFetchReleaseFile={async (relPath) => {
                const { ok, data } = await apiFetch(
                  `/api/releases/file?path=${encodeURIComponent(relPath)}`,
                  { method: 'GET' }
                );
                if (!ok) {
                  setBannerNotice({
                    kind: 'warn',
                    text: data.error || `Failed to load ${relPath}.`,
                  });
                  return null;
                }
                return data as ReleaseFileContent;
              }}
              onFetchUserManual={async () => {
                const { ok, data } = await apiFetch('/api/releases/manual', { method: 'GET' });
                if (!ok) {
                  setBannerNotice({
                    kind: 'warn',
                    text: data.error || 'Failed to load BLACK TIGER User Manual.',
                  });
                  return null;
                }
                return data as ReleaseFileContent;
              }}
              onRebuildBinaries={async () => {
                const { ok, data } = await apiFetch('/api/releases/rebuild', {
                  method: 'POST',
                  body: JSON.stringify({ mode }),
                });
                const catalog = data.catalog as DistributionCatalog | undefined;
                const message = ok
                  ? `Rebuilt ${data.build?.artifactsCount || 6} distribution packages cleanly.`
                  : data.error || 'Package rebuild failed.';
                setBannerNotice({ kind: ok ? 'ok' : 'warn', text: message });
                await refreshWorkspace();
                return { ok, catalog, message };
              }}
              busyAction={busyAction}
            />
          )}
        </main>
      </div>

      {/* Global Search / Command Modal (Ctrl+K) */}
      {searchOpen && (
        <div className="fixed inset-0 z-50 flex items-start justify-center bg-black/75 pt-24 px-4 backdrop-blur-sm">
          <div className="w-full max-w-lg rounded-xl border border-zinc-700 bg-[#0d1017] p-4 shadow-2xl space-y-3">
            <div className="flex items-center gap-2 border-b border-zinc-800 pb-2.5">
              <Search className="w-4 h-4 text-zinc-400" />
              <input
                type="text"
                autoFocus
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search findings, assets, tools, or jump to a module..."
                className="flex-1 bg-transparent text-sm text-white placeholder:text-zinc-500 focus:outline-none"
              />
              <button
                type="button"
                onClick={() => setSearchOpen(false)}
                className="text-zinc-400 hover:text-white cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="space-y-1 max-h-64 overflow-y-auto">
              {searchMatches.length > 0 ? (
                searchMatches.map((m, idx) => (
                  <button
                    key={idx}
                    type="button"
                    onClick={() => {
                      setActiveSection(m.section);
                      setSearchOpen(false);
                      setSearchQuery('');
                    }}
                    className="w-full text-left rounded-lg px-3 py-2 text-xs text-zinc-200 hover:bg-zinc-800/80 cursor-pointer"
                  >
                    {m.label}
                  </button>
                ))
              ) : (
                <div className="grid grid-cols-2 gap-2 text-xs">
                  {[
                    { label: 'Go to AI System Health', sec: 'system-health' },
                    { label: 'Go to BTCL Terminal', sec: 'terminal' },
                    { label: 'Go to Terminal Docs & Guide', sec: 'terminal-docs' },
                    { label: 'Go to Low-Level C/C++/ASM Lab', sec: 'language-lab' },
                    { label: 'Go to Approval Gate', sec: 'patch-management' },
                    { label: 'Go to Authorization Scopes', sec: 'scopes' },
                    { label: 'Go to Malware Sandbox Lab', sec: 'malware-analysis' },
                    { label: 'Go to Reports & Audit Logs', sec: 'reports' },
                    { label: 'Go to Self-Heal & Offline Engine', sec: 'self-healing' },
                    { label: 'Go to OS Apps & Downloads', sec: 'releases' },
                    { label: 'Go to About, License & Updates', sec: 'about' },
                  ].map((q) => (
                    <button
                      key={q.sec}
                      type="button"
                      onClick={() => {
                        setActiveSection(q.sec);
                        setSearchOpen(false);
                      }}
                      className="rounded-lg border border-zinc-800 bg-[#090b10] px-3 py-2 text-left text-zinc-300 hover:text-white cursor-pointer"
                    >
                      {q.label}
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      <OfflineIndicator offlineCached={offlineCached} queuedCount={offlineQueue.length} />
    </div>
  );
}
