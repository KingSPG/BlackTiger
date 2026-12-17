import React, { useState, useRef, useEffect } from 'react';
import { AlertTriangle, Bot, CheckCircle2, FileText, KeyRound, Send, ShieldAlert, Wrench } from 'lucide-react';
import type { AiMessageRecord, AiProviderRecord, OperationalMode } from '../types/blacktiger';
import { appUrl } from '../utils/appBase';

interface AiAssistantPanelProps {
  mode: OperationalMode;
  messages: AiMessageRecord[];
  selectedModel: string;
  onSelectModel: (model: string) => void;
  activeAiProvider?: AiProviderRecord | null;
  aiProviders?: AiProviderRecord[];
  onActivateProvider?: (providerId: string) => Promise<void>;
  onSendPrompt: (prompt: string) => Promise<void>;
  onApprovePlan?: (planId: string) => Promise<void>;
  busyAction?: string | null;
  sending: boolean;
  error: string | null;
  onOpenSection: (sectionId: string) => void;
  compact?: boolean;
}

export const AiAssistantPanel: React.FC<AiAssistantPanelProps> = ({
  mode,
  messages,
  selectedModel,
  onSelectModel,
  activeAiProvider,
  aiProviders = [],
  onActivateProvider,
  onSendPrompt,
  onApprovePlan,
  busyAction = null,
  sending,
  error,
  onOpenSection,
  compact = false,
}) => {
  const [input, setInput] = useState('');
  const [approvingPlanId, setApprovingPlanId] = useState<string | null>(null);
  const listRef = useRef<HTMLDivElement | null>(null);
  const isSecurity = mode === 'security';

  useEffect(() => {
    if (listRef.current) {
      listRef.current.scrollTop = listRef.current.scrollHeight;
    }
  }, [messages.length, sending]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = input.trim();
    if (!trimmed || sending) return;
    setInput('');
    await onSendPrompt(trimmed);
  };

  const quickPrompts = isSecurity
    ? [
        'Run an autonomous host health & process audit, inspect open findings, and prepare an approval-gated fix plan for FINDING-001',
        'Prepare a remediation plan for FINDING-001 and pause for permission',
        'Generate a markdown security posture report across all active assets',
      ]
    : [
        'Run a multi-step authorized recon on https://example.com under SCOPE-LAB-DEFAULT (headers, TLS, DNS) and compile C ELF mitigations',
        'Analyze sample-beacon-sim.elf in the isolated malware sandbox and check ports',
        'Audit api://sandbox-auth-v2 for authentication gaps and generate report',
      ];

  return (
    <div
      className={`flex flex-col rounded-xl border bg-[#0b0d13] overflow-hidden ${
        isSecurity ? 'border-orange-500/25' : 'border-red-500/30'
      }`}
    >
      {/* Header */}
      <div className="flex items-center justify-between gap-2 border-b border-zinc-800/90 bg-[#0e1118] px-4 py-2.5">
        <div className="flex items-center gap-2 min-w-0">
          <Bot className={`w-4 h-4 shrink-0 ${isSecurity ? 'text-orange-400' : 'text-red-400'}`} />
          <span className="font-display text-sm font-semibold text-white truncate">
            {isSecurity ? 'Autonomous AI Security Copilot' : 'Autonomous AI Tactical Engine'}
          </span>
        </div>
        <div className="flex items-center gap-1.5 shrink-0">
          {aiProviders.length > 1 && onActivateProvider ? (
            <select
              value={activeAiProvider?.id || 'PRV-BUILTIN-GEMINI'}
              onChange={(e) => void onActivateProvider(e.target.value)}
              aria-label="Select Active AI Provider"
              className="rounded-lg border border-zinc-700 bg-[#090b10] px-2 py-1 text-xs font-mono text-zinc-200 focus:outline-none max-w-[170px] truncate"
            >
              {aiProviders.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({p.modelName})
                </option>
              ))}
            </select>
          ) : (
            <select
              value={selectedModel}
              onChange={(e) => onSelectModel(e.target.value)}
              aria-label="Select AI Model"
              className="rounded-lg border border-zinc-700 bg-[#090b10] px-2.5 py-1 text-xs font-mono text-zinc-200 focus:outline-none focus:border-zinc-500"
            >
              <option value="gemini-4-hydrogen">Gemini 4 Hydrogen</option>
              <option value="gemini-3.1-flash-lite">Gemini 3.1 Flash Lite</option>
            </select>
          )}
          <button
            type="button"
            onClick={() => onOpenSection('settings')}
            title="Configure Custom AI Company APIs"
            className="inline-flex items-center gap-1 rounded-lg border border-zinc-700 bg-zinc-900 px-2 py-1 text-[11px] text-zinc-200 hover:text-white cursor-pointer whitespace-nowrap"
          >
            <KeyRound className="w-3 h-3" />
            <span>AI APIs</span>
          </button>
        </div>
      </div>

      {/* Suggested Prompts */}
      <div className="flex items-center gap-1.5 overflow-x-auto border-b border-zinc-800/60 bg-[#0a0c11] px-3 py-1.5">
        {quickPrompts.map((qp) => (
          <button
            key={qp}
            type="button"
            disabled={sending}
            onClick={() => onSendPrompt(qp)}
            className="rounded-md border border-zinc-800 bg-zinc-900/70 px-2.5 py-1 text-[11px] text-zinc-300 hover:border-zinc-600 hover:text-white whitespace-nowrap shrink-0 cursor-pointer disabled:opacity-50"
          >
            {qp}
          </button>
        ))}
      </div>

      {/* Chat Stream */}
      <div
        ref={listRef}
        className={`flex-1 overflow-y-auto p-3.5 space-y-3 bg-[#080a0f] ${
          compact ? 'h-64' : 'h-96'
        }`}
      >
        {messages.map((msg) => {
          const isUser = msg.role === 'user';
          return (
            <div key={msg.id} className={`flex gap-2.5 ${isUser ? 'justify-end' : 'justify-start'}`}>
              {!isUser && (
                <img
                  src={appUrl(isSecurity ? '/assets/extracted/sec_logo.png' : '/assets/extracted/hack_logo.png')}
                  alt="BLACK TIGER AI"
                  referrerPolicy="no-referrer"
                  className="w-7 h-7 rounded-full object-cover border border-zinc-700 shrink-0 mt-0.5"
                />
              )}
              <div
                className={`max-w-[88%] rounded-xl px-3.5 py-2.5 text-xs leading-relaxed border ${
                  isUser
                    ? isSecurity
                      ? 'bg-orange-500/15 border-orange-500/30 text-orange-50'
                      : 'bg-red-500/15 border-red-500/30 text-red-50'
                    : 'bg-[#10131c] border-zinc-800 text-zinc-200'
                }`}
              >
                <div className="flex items-center justify-between gap-3 mb-1 text-[10px] text-zinc-400 font-mono">
                  <span>{isUser ? 'Operator' : 'BLACK TIGER AI'}</span>
                  <span>{msg.mode.toUpperCase()}</span>
                </div>
                <div className="whitespace-pre-wrap break-words">{msg.content}</div>

                {/* Tool Execution Trace */}
                {msg.toolCalls && msg.toolCalls.length > 0 && (
                  <div className="mt-2.5 space-y-1 border-t border-zinc-800 pt-2">
                    <div className="text-[10px] font-semibold text-zinc-400">
                      Autonomous Tool Chain ({msg.toolCalls.length} Step{msg.toolCalls.length === 1 ? '' : 's'})
                    </div>
                    {msg.toolCalls.map((tc, idx) => (
                      <div
                        key={`${tc.toolId}-${idx}`}
                        className="flex items-start gap-1.5 text-[11px] font-mono text-zinc-300"
                      >
                        {tc.status === 'executed' ? (
                          <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 shrink-0 mt-0.5" />
                        ) : (
                          <ShieldAlert className="w-3.5 h-3.5 text-amber-400 shrink-0 mt-0.5" />
                        )}
                        <span>
                          <span className="text-white">{tc.toolId}</span> · {tc.summary}
                        </span>
                      </div>
                    ))}
                  </div>
                )}

                {/* Structured Assessment Card & Permission Gate */}
                {msg.structuredCard && (
                  <div className="mt-2.5 rounded-lg border border-zinc-700/70 bg-[#0a0c12] p-2.5">
                    <div className="text-xs font-semibold text-white">{msg.structuredCard.title}</div>
                    {msg.structuredCard.counts && (
                      <div className="mt-1.5 flex flex-wrap items-center gap-3 text-[11px] font-mono tabular-nums">
                        <span className="text-red-400">Critical: {msg.structuredCard.counts.critical}</span>
                        <span className="text-orange-400">High: {msg.structuredCard.counts.high}</span>
                        <span className="text-amber-300">Medium: {msg.structuredCard.counts.medium}</span>
                        <span className="text-sky-400">Low: {msg.structuredCard.counts.low}</span>
                      </div>
                    )}
                    <div className="mt-2 flex flex-wrap gap-2">
                      {msg.structuredCard.reportId && (
                        <button
                          type="button"
                          onClick={() => onOpenSection('reports')}
                          className="inline-flex items-center gap-1 rounded-md bg-blue-600 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-blue-500 transition-colors cursor-pointer"
                        >
                          <FileText className="w-3 h-3" />
                          <span>View Full Report →</span>
                        </button>
                      )}
                      {msg.structuredCard.planId && onApprovePlan && (
                        <button
                          type="button"
                          disabled={busyAction !== null || approvingPlanId === msg.structuredCard.planId}
                          onClick={async () => {
                            const pid = msg.structuredCard?.planId;
                            if (!pid) return;
                            setApprovingPlanId(pid);
                            try {
                              await onApprovePlan(pid);
                            } finally {
                              setApprovingPlanId(null);
                            }
                          }}
                          className="inline-flex items-center gap-1 rounded-md bg-emerald-600 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-emerald-500 transition-colors cursor-pointer disabled:opacity-50"
                        >
                          <CheckCircle2 className="w-3 h-3" />
                          <span>
                            {approvingPlanId === msg.structuredCard.planId
                              ? 'Applying Approved Plan...'
                              : 'Grant Permission & Apply Fix'}
                          </span>
                        </button>
                      )}
                      {msg.structuredCard.planId && (
                        <button
                          type="button"
                          onClick={() => onOpenSection('patch-management')}
                          className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 text-[11px] font-medium cursor-pointer ${
                            isSecurity
                              ? 'bg-orange-500 text-zinc-950 hover:bg-orange-400'
                              : 'bg-red-600 text-white hover:bg-red-500'
                          }`}
                        >
                          <Wrench className="w-3 h-3" />
                          <span>Review Plan ({msg.structuredCard.planId})</span>
                        </button>
                      )}
                    </div>
                  </div>
                )}
              </div>
            </div>
          );
        })}

        {sending && (
          <div
            className={`rounded-xl border p-3 space-y-2 font-mono text-[11px] ${
              isSecurity
                ? 'border-orange-500/35 bg-orange-950/20 text-orange-200'
                : 'border-red-500/35 bg-red-950/20 text-red-200'
            }`}
          >
            <div className="flex items-center gap-2.5">
              <img
                src={appUrl(isSecurity ? '/assets/extracted/sec_logo.png' : '/assets/extracted/hack_logo.png')}
                alt="BLACK TIGER AI processing"
                referrerPolicy="no-referrer"
                className="w-6 h-6 rounded-full object-cover animate-pulse"
              />
              <span className="font-semibold">
                {isSecurity
                  ? 'SOC AUTONOMOUS CASCADE ACTIVE · EXECUTING DEFENSIVE TOOL CHAIN...'
                  : 'TACTICAL AGENT LOOP ACTIVE · RECONNAISSANCE & BINARY AUDIT...'}
              </span>
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-1.5 text-[10px]">
              {[
                '01 INTENT PARSE',
                '02 POLICY/SCOPE',
                '03 MULTI-STEP TOOLS',
                '04 PERMISSION GATE',
              ].map((stage) => (
                <div
                  key={stage}
                  className={`rounded border px-2 py-1 text-center animate-pulse ${
                    isSecurity
                      ? 'border-orange-500/30 bg-black/40 text-orange-300'
                      : 'border-red-500/30 bg-black/40 text-red-300'
                  }`}
                >
                  {stage}
                </div>
              ))}
            </div>
          </div>
        )}

        {error && (
          <div className="flex items-start gap-2 rounded-lg border border-rose-500/40 bg-rose-950/30 p-2.5 text-xs text-rose-200">
            <AlertTriangle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}
      </div>

      {/* Input Form */}
      <form
        onSubmit={handleSubmit}
        className="flex items-center gap-2 border-t border-zinc-800/90 bg-[#0d1017] px-3 py-2"
      >
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Type your command or ask anything..."
          className="flex-1 bg-transparent text-xs text-white placeholder:text-zinc-500 focus:outline-none"
        />
        <button
          type="submit"
          disabled={sending || !input.trim()}
          className={`inline-flex items-center justify-center rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors cursor-pointer disabled:opacity-40 ${
            isSecurity
              ? 'bg-orange-500 text-zinc-950 hover:bg-orange-400'
              : 'bg-blue-600 text-white hover:bg-blue-500'
          }`}
          aria-label="Send message to AI Engine"
        >
          <Send className="w-3.5 h-3.5" />
        </button>
      </form>
    </div>
  );
};
