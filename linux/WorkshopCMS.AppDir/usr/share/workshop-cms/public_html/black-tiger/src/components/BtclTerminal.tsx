import React, { useState, useRef, useEffect } from 'react';
import { Download, Play, Plus, Terminal as TerminalIcon, Trash2, X } from 'lucide-react';
import type { OperationalMode } from '../types/blacktiger';

export interface TerminalLine {
  id: string;
  kind: 'command' | 'output' | 'error' | 'info';
  text: string;
}

export interface TerminalTab {
  id: string;
  title: string;
  lines: TerminalLine[];
  history: string[];
}

interface BtclTerminalProps {
  mode: OperationalMode;
  tabs: TerminalTab[];
  activeTabId: string;
  onSelectTab: (id: string) => void;
  onAddTab: () => void;
  onCloseTab: (id: string) => void;
  onClearTab: (id: string) => void;
  onRunCommand: (tabId: string, command: string) => Promise<void>;
  autocompleteCommands: string[];
  running: boolean;
  compact?: boolean;
}

export const BtclTerminal: React.FC<BtclTerminalProps> = ({
  mode,
  tabs,
  activeTabId,
  onSelectTab,
  onAddTab,
  onCloseTab,
  onClearTab,
  onRunCommand,
  autocompleteCommands,
  running,
  compact = false,
}) => {
  const [input, setInput] = useState('');
  const [historyIndex, setHistoryIndex] = useState(-1);
  const scrollRef = useRef<HTMLDivElement | null>(null);
  const isSecurity = mode === 'security';

  const activeTab = tabs.find((t) => t.id === activeTabId) || tabs[0];

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [activeTab?.lines.length, running]);

  const suggestion =
    input.trim().length > 1
      ? autocompleteCommands.find(
          (cmd) => cmd.toLowerCase().startsWith(input.toLowerCase()) && cmd !== input
        )
      : undefined;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const cmd = input.trim();
    if (!cmd || !activeTab || running) return;
    setInput('');
    setHistoryIndex(-1);
    await onRunCommand(activeTab.id, cmd);
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Tab' && suggestion) {
      e.preventDefault();
      setInput(suggestion);
      return;
    }
    if (!activeTab) return;
    if (e.key === 'ArrowUp') {
      e.preventDefault();
      const nextIdx = Math.min(historyIndex + 1, activeTab.history.length - 1);
      if (nextIdx >= 0 && activeTab.history[activeTab.history.length - 1 - nextIdx]) {
        setHistoryIndex(nextIdx);
        setInput(activeTab.history[activeTab.history.length - 1 - nextIdx]);
      }
    } else if (e.key === 'ArrowDown') {
      e.preventDefault();
      const nextIdx = historyIndex - 1;
      if (nextIdx < 0) {
        setHistoryIndex(-1);
        setInput('');
      } else {
        setHistoryIndex(nextIdx);
        setInput(activeTab.history[activeTab.history.length - 1 - nextIdx] || '');
      }
    }
  };

  const exportLog = () => {
    if (!activeTab) return;
    const text = activeTab.lines.map((l) => l.text).join('\n');
    const blob = new Blob([text], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `blacktiger-${activeTab.title.toLowerCase().replace(/\s+/g, '-')}.log`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const presets = isSecurity
    ? [
        'bt auto defend',
        'bt system health scan',
        'bt system processes',
        'bt findings list',
        'bt lang checksec c',
        'bt fix suggest --finding FINDING-001',
      ]
    : [
        'bt auto recon --target https://example.com --scope SCOPE-LAB-DEFAULT',
        'bt web assess --target https://example.com --scope SCOPE-LAB-DEFAULT',
        'bt malware analyze --sandbox sample-beacon-sim.elf',
        'bt lang checksec c',
        'bt toolchain bundle --os linux --profile all',
        'bt system processes',
      ];

  const resolveLineClass = (line: TerminalLine) => {
    if (line.kind === 'command') return 'text-emerald-400 font-semibold pt-1.5';
    if (line.kind === 'error') return 'text-rose-400';
    if (line.kind === 'info') return 'text-emerald-300';
    const t = line.text.trimStart();
    if (t.startsWith('[MISSION') || t.startsWith('[PHASE')) {
      return isSecurity ? 'text-orange-300 font-semibold' : 'text-red-300 font-semibold';
    }
    if (t.startsWith('[GATE]') || t.startsWith('[APPROVAL')) {
      return 'text-amber-300 font-semibold';
    }
    if (t.startsWith('[OK]') || t.startsWith('[+]')) {
      return 'text-emerald-400';
    }
    if (t.startsWith('[WARN]') || t.startsWith('[!]')) {
      return 'text-amber-400';
    }
    if (
      t.startsWith('[ELF') ||
      t.startsWith('[SYM') ||
      t.startsWith('[DISASM') ||
      t.startsWith('[CHECKSEC') ||
      t.startsWith('[JOB-') ||
      t.startsWith('[BUNDLE')
    ) {
      return 'text-sky-300';
    }
    return 'text-zinc-300';
  };

  return (
    <div
      className={`flex flex-col rounded-xl border bg-[#090b10] overflow-hidden ${
        isSecurity ? 'border-orange-500/25' : 'border-red-500/30'
      }`}
    >
      {/* Tab Header matching Reference Image 1 */}
      <div className="flex items-center justify-between gap-2 border-b border-zinc-800/90 bg-[#0d1017] px-3 py-2">
        <div className="flex items-center gap-1.5 overflow-x-auto">
          <TerminalIcon
            className={`w-4 h-4 shrink-0 mr-1 ${isSecurity ? 'text-orange-400' : 'text-red-400'}`}
          />
          {tabs.map((tab) => {
            const isActive = tab.id === activeTab?.id;
            return (
              <div
                key={tab.id}
                className={`flex items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium transition-colors whitespace-nowrap shrink-0 ${
                  isActive
                    ? isSecurity
                      ? 'bg-orange-500/15 text-orange-300 border border-orange-500/30'
                      : 'bg-red-500/20 text-white border border-red-500/40'
                    : 'text-zinc-400 hover:bg-zinc-800/70 hover:text-zinc-200 border border-transparent'
                }`}
              >
                <button
                  type="button"
                  onClick={() => onSelectTab(tab.id)}
                  className="cursor-pointer focus:outline-none"
                >
                  {tab.title}
                </button>
                {tabs.length > 1 && (
                  <button
                    type="button"
                    onClick={() => onCloseTab(tab.id)}
                    className="text-zinc-500 hover:text-white cursor-pointer"
                    aria-label={`Close ${tab.title}`}
                  >
                    <X className="w-3 h-3" />
                  </button>
                )}
              </div>
            );
          })}
          <button
            type="button"
            onClick={onAddTab}
            className="inline-flex items-center justify-center rounded-md border border-zinc-800 bg-zinc-900/70 p-1 text-zinc-400 hover:text-white cursor-pointer shrink-0"
            title="New Terminal Tab"
          >
            <Plus className="w-3.5 h-3.5" />
          </button>
        </div>

        <div className="flex items-center gap-1.5 shrink-0">
          <button
            type="button"
            disabled={running}
            onClick={() => activeTab && onRunCommand(activeTab.id, isSecurity ? 'bt auto defend' : 'bt system health scan')}
            className={`rounded-md border border-zinc-800 bg-zinc-900/60 p-1.5 cursor-pointer disabled:opacity-40 ${
              isSecurity ? 'text-orange-400 hover:text-orange-300' : 'text-red-400 hover:text-red-300'
            }`}
            title={isSecurity ? 'Run Autonomous Defense Sweep' : 'Run System Health Scan'}
          >
            <Play className="w-3.5 h-3.5 fill-current" />
          </button>
          <button
            type="button"
            onClick={() => activeTab && onClearTab(activeTab.id)}
            className="rounded-md border border-zinc-800 bg-zinc-900/60 p-1.5 text-zinc-400 hover:text-white cursor-pointer"
            title="Clear Terminal"
          >
            <Trash2 className="w-3.5 h-3.5" />
          </button>
          <button
            type="button"
            onClick={exportLog}
            className="rounded-md border border-zinc-800 bg-zinc-900/60 p-1.5 text-zinc-400 hover:text-white cursor-pointer"
            title="Export Session Log"
          >
            <Download className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {/* Quick BTCL Presets */}
      <div className="flex items-center gap-1.5 overflow-x-auto border-b border-zinc-800/60 bg-[#0b0d13] px-3 py-1.5">
        <span className="text-[10px] font-mono text-zinc-500 shrink-0">BTCL:</span>
        {presets.map((cmd) => (
          <button
            key={cmd}
            type="button"
            disabled={running}
            onClick={() => activeTab && onRunCommand(activeTab.id, cmd)}
            className="rounded border border-zinc-800 bg-zinc-900/80 px-2 py-0.5 font-mono text-[11px] text-zinc-300 hover:border-zinc-600 hover:text-white whitespace-nowrap shrink-0 cursor-pointer disabled:opacity-50"
          >
            {cmd}
          </button>
        ))}
      </div>

      {/* Output Area */}
      <div
        ref={scrollRef}
        className={`overflow-y-auto p-3.5 font-mono text-xs leading-relaxed space-y-1 bg-[#06070b] ${
          compact ? 'h-64' : 'h-96'
        }`}
      >
        {activeTab?.lines.map((line) => (
          <div
            key={line.id}
            className={`whitespace-pre-wrap break-words ${resolveLineClass(line)}`}
          >
            {line.text}
          </div>
        ))}
        {running && (
          <div
            className={`mt-2 rounded-lg border p-2.5 space-y-1.5 ${
              isSecurity
                ? 'border-orange-500/35 bg-orange-950/20'
                : 'border-red-500/35 bg-red-950/20'
            }`}
          >
            <div className={`flex items-center justify-between text-[11px] ${isSecurity ? 'text-orange-300' : 'text-red-300'}`}>
              <span>
                {isSecurity
                  ? '[*] SOC AUTONOMOUS DEFENSE ENGINE · EXECUTING TELEMETRY CASCADE...'
                  : '[*] TACTICAL OPERATIONS ENGINE · RUNNING MULTI-STEP PIPELINE...'}
              </span>
              <span className="font-mono text-[10px] opacity-80">PYTHON CORE</span>
            </div>
            <div className="grid grid-cols-4 gap-1 h-1.5">
              {[0, 1, 2, 3].map((step) => (
                <div
                  key={step}
                  className={`rounded-full animate-pulse ${
                    isSecurity ? 'bg-orange-500/80' : 'bg-red-500/80'
                  }`}
                />
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Prompt Input */}
      <form
        onSubmit={handleSubmit}
        className="flex items-center gap-2 border-t border-zinc-800/90 bg-[#0b0d13] px-3 py-2"
      >
        <span className="font-mono text-xs font-semibold text-emerald-400 shrink-0">
          blacktiger@{mode}:~$
        </span>
        <div className="relative flex-1 min-w-0">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Enter BTCL command (e.g. bt system health scan) or natural language..."
            className="w-full bg-transparent font-mono text-xs text-white placeholder:text-zinc-500 focus:outline-none"
          />
          {suggestion && (
            <div className="mt-0.5 font-mono text-[10px] text-zinc-500 truncate">
              Tab to complete: {suggestion}
            </div>
          )}
        </div>
        <button
          type="submit"
          disabled={running || !input.trim()}
          className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors cursor-pointer disabled:opacity-40 whitespace-nowrap shrink-0 ${
            isSecurity
              ? 'bg-orange-500 text-zinc-950 hover:bg-orange-400'
              : 'bg-red-600 text-white hover:bg-red-500'
          }`}
        >
          <Play className="w-3 h-3" />
          <span>Run</span>
        </button>
      </form>
    </div>
  );
};
