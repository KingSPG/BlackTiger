import React, { useState } from 'react';
import {
  Bell,
  ChevronDown,
  Lock,
  Menu,
  Search,
  Shield,
  ShieldCheck,
  UserCheck,
  Zap,
} from 'lucide-react';
import type { OperationalMode, OperatorRole, OperatorSession, ScopeRecord } from '../types/blacktiger';
import { PWAInstallButton } from './PWAInstallButton';
import { appUrl } from '../utils/appBase';

interface TopNavProps {
  mode: OperationalMode;
  onToggleMode: (nextMode: OperationalMode) => void;
  session: OperatorSession | null;
  onChangeRole: (role: OperatorRole) => void;
  scopes: ScopeRecord[];
  pendingApprovalsCount: number;
  onOpenSection: (sectionId: string) => void;
  onOpenSearch: () => void;
  onToggleMobileMenu: () => void;
  hasDesktopTitlebar?: boolean;
}

export const TopNav: React.FC<TopNavProps> = ({
  mode,
  onToggleMode,
  session,
  onChangeRole,
  scopes,
  pendingApprovalsCount,
  onOpenSection,
  onOpenSearch,
  onToggleMobileMenu,
  hasDesktopTitlebar = false,
}) => {
  const [roleMenuOpen, setRoleMenuOpen] = useState(false);
  const activeScopesCount = scopes.filter((s) => s.status === 'active').length;
  const isSecurity = mode === 'security';

  return (
    <header
      className={`sticky ${hasDesktopTitlebar ? 'top-9' : 'top-0'} z-40 h-16 border-b bg-[#08090d]/95 backdrop-blur-md transition-colors duration-300 ${
        isSecurity ? 'border-zinc-800/80' : 'border-red-500/25'
      }`}
    >
      <div className="flex h-full items-center justify-between gap-3 px-4 lg:px-5">
        {/* Left: Brand Lockup */}
        <div className="flex items-center gap-3 shrink-0">
          <button
            type="button"
            onClick={onToggleMobileMenu}
            className="lg:hidden inline-flex items-center justify-center rounded-lg border border-zinc-800 bg-zinc-900/80 p-2 text-zinc-300 hover:text-white cursor-pointer"
            aria-label="Toggle navigation menu"
          >
            <Menu className="w-5 h-5" />
          </button>

          <button
            type="button"
            onClick={() => onOpenSection('dashboard')}
            className="flex items-center gap-2.5 text-left focus:outline-none rounded-lg cursor-pointer shrink-0"
          >
            <img
              src={appUrl(isSecurity ? '/assets/extracted/sec_logo.png' : '/assets/extracted/hack_logo.png')}
              alt="BLACK TIGER Emblem"
              referrerPolicy="no-referrer"
              className="h-9 w-10 rounded-md object-contain shrink-0"
            />
            <div className="leading-tight">
              <div className="font-display text-lg font-extrabold tracking-wide whitespace-nowrap">
                {isSecurity ? (
                  <span className="text-orange-400">BLACK TIGER</span>
                ) : (
                  <>
                    <span className="text-white">BLACK </span>
                    <span className="text-red-500">TIGER</span>
                  </>
                )}
              </div>
              <p className="hidden sm:block text-[11px] text-zinc-400 whitespace-nowrap">
                {isSecurity
                  ? 'AI Cybersecurity Platform'
                  : 'AI Hacking & Cybersecurity Platform'}
              </p>
            </div>
          </button>
        </div>

        {/* Center-Left: Search or Operational Motto */}
        {isSecurity ? (
          <button
            type="button"
            onClick={onOpenSearch}
            className="hidden xl:flex items-center justify-between gap-4 w-72 rounded-lg border border-zinc-800/80 bg-[#0d1017] px-3 py-2 text-xs text-zinc-400 hover:border-zinc-700 hover:text-zinc-200 transition-colors cursor-pointer"
          >
            <span className="flex items-center gap-2 truncate">
              <Search className="w-3.5 h-3.5 shrink-0" />
              <span className="truncate">Search assets, findings, or tools...</span>
            </span>
            <kbd className="rounded border border-zinc-700 bg-zinc-900 px-1.5 py-0.5 font-mono text-[10px] text-zinc-400 shrink-0">
              Ctrl + K
            </kbd>
          </button>
        ) : (
          <div className="hidden xl:flex items-center gap-2 rounded-lg border border-zinc-800/80 bg-[#0d1017] px-3.5 py-1.5 text-xs">
            <span className="text-zinc-300 font-medium whitespace-nowrap">Think Like an Attacker.</span>
            <span className="text-red-400 font-semibold whitespace-nowrap">Defend Like an Expert.</span>
          </div>
        )}

        {/* Center: Clean Segmented Mode Switcher */}
        <div
          role="group"
          aria-label="Operational Mode Switcher"
          className="flex items-center gap-1 rounded-lg border border-zinc-800/90 bg-[#0c0d13] p-1 shrink-0"
        >
          <button
            type="button"
            onClick={() => onToggleMode('security')}
            aria-pressed={isSecurity}
            className={`flex items-center gap-1.5 rounded-md px-2 sm:px-3 py-1.5 text-xs font-semibold transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
              isSecurity
                ? 'bg-orange-500 text-zinc-950'
                : 'text-zinc-400 hover:text-zinc-200'
            }`}
          >
            <Shield className="w-3.5 h-3.5 shrink-0" />
            <span>
              Security<span className="hidden sm:inline"> Mode</span>
            </span>
          </button>

          <button
            type="button"
            onClick={() => onToggleMode('hacking')}
            aria-pressed={!isSecurity}
            className={`flex items-center gap-1.5 rounded-md px-2 sm:px-3 py-1.5 text-xs font-semibold transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
              !isSecurity
                ? 'bg-red-600 text-white'
                : 'text-zinc-400 hover:text-zinc-200'
            }`}
          >
            <Zap className="w-3.5 h-3.5 shrink-0" />
            <span>
              Hacking<span className="hidden sm:inline"> Mode</span>
            </span>
          </button>
        </div>

        {/* Right: Scope Status, Install, Notifications, Role Menu */}
        <div className="flex items-center gap-2.5 shrink-0">
          <button
            type="button"
            onClick={() => onOpenSection('scopes')}
            className="hidden md:inline-flex items-center gap-2 rounded-lg border border-zinc-800 bg-[#0d1017] px-3 py-1.5 text-xs font-medium text-zinc-200 hover:border-emerald-500/40 hover:text-white transition-colors whitespace-nowrap tabular-nums cursor-pointer"
          >
            <ShieldCheck className="w-3.5 h-3.5 text-emerald-400 shrink-0" />
            <span>Active Scopes ({activeScopesCount})</span>
          </button>

          {!hasDesktopTitlebar && (
            <div className="hidden xl:block">
              <PWAInstallButton />
            </div>
          )}

          <button
            type="button"
            onClick={() => onOpenSection('patch-management')}
            className="relative inline-flex items-center justify-center rounded-lg border border-zinc-800 bg-[#0e1017] p-2 text-zinc-300 hover:border-zinc-700 hover:text-white transition-colors cursor-pointer"
            title="Pending Approvals & Notifications"
            aria-label="Pending Approvals"
          >
            <Bell className="w-4 h-4" />
            {pendingApprovalsCount > 0 && (
              <span
                className={`absolute -top-1 -right-1 flex h-4 min-w-4 items-center justify-center rounded-full px-1 text-[10px] font-bold text-white tabular-nums ${
                  isSecurity ? 'bg-orange-500' : 'bg-red-600'
                }`}
              >
                {pendingApprovalsCount}
              </span>
            )}
          </button>

          {/* Operator Profile / Role Switcher */}
          <div className="relative">
            <button
              type="button"
              onClick={() => setRoleMenuOpen((v) => !v)}
              className="flex items-center gap-2 rounded-lg border border-zinc-800 bg-[#0e1017] px-2 py-1 text-xs text-zinc-200 hover:border-zinc-700 transition-colors cursor-pointer whitespace-nowrap"
            >
              {isSecurity ? (
                <span className="flex h-7 w-7 items-center justify-center rounded-full border border-zinc-700 bg-zinc-900 font-display text-xs font-bold text-zinc-200">
                  BT
                </span>
              ) : (
                <img
                  src={appUrl('/assets/extracted/hack_avatar.png')}
                  alt="Operator avatar"
                  referrerPolicy="no-referrer"
                  className="h-7 w-7 rounded-full object-cover border border-red-500/40"
                />
              )}
              <span className="hidden sm:inline font-medium">{session?.username || 'root'}</span>
              <ChevronDown className="w-3.5 h-3.5 text-zinc-400" />
            </button>

            {roleMenuOpen && (
              <div className="absolute right-0 mt-2 w-60 rounded-xl border border-zinc-800 bg-[#0d0f15] p-2 shadow-2xl z-50">
                <div className="px-2.5 py-2 border-b border-zinc-800/80 mb-1">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-semibold text-white">{session?.displayName || 'Security Lead'}</span>
                    <span className="flex items-center gap-1 text-emerald-400 text-[11px]">
                      <Lock className="w-3 h-3" /> MFA
                    </span>
                  </div>
                  <p className="text-[11px] text-zinc-500 mt-0.5">RBAC Role ({session?.role || 'admin'})</p>
                </div>
                {(['admin', 'analyst', 'researcher', 'auditor'] as OperatorRole[]).map((r) => (
                  <button
                    key={r}
                    type="button"
                    onClick={() => {
                      onChangeRole(r);
                      setRoleMenuOpen(false);
                    }}
                    className={`w-full flex items-center justify-between rounded-lg px-2.5 py-1.5 text-xs text-left transition-colors cursor-pointer ${
                      session?.role === r
                        ? isSecurity
                          ? 'bg-orange-500/15 text-orange-300 font-semibold'
                          : 'bg-red-500/15 text-red-300 font-semibold'
                        : 'text-zinc-300 hover:bg-zinc-800/70'
                    }`}
                  >
                    <span className="capitalize">{r}</span>
                    {session?.role === r && <UserCheck className="w-3.5 h-3.5" />}
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </header>
  );
};
