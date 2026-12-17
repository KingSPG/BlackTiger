import React from 'react';
import { appUrl } from '../utils/appBase';
import {
  Activity,
  Binary,
  BookOpen,
  Bot,
  Box,
  Bug,
  CheckSquare,
  Cloud,
  Code2,
  Cpu,
  Database,
  Download,
  FileCode2,
  FileSearch,
  FileText,
  Fingerprint,
  FlaskConical,
  Globe,
  HardDrive,
  HeartPulse,
  Info,
  KeyRound,
  Layers,
  LayoutDashboard,
  Lock,
  MailWarning,
  Network,
  Plug,
  Radio,
  RefreshCw,
  ScanSearch,
  Settings,
  ShieldAlert,
  ShieldCheck,
  Smartphone,
  Terminal,
  Wrench,
  X,
} from 'lucide-react';
import type { OperationalMode } from '../types/blacktiger';

export interface NavItem {
  id: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}

export interface NavGroup {
  title: string;
  items: NavItem[];
}

export const SECURITY_NAV_GROUPS: NavGroup[] = [
  {
    title: '',
    items: [
      { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
      { id: 'ai-copilot', label: 'AI Security Copilot', icon: Bot },
      { id: 'system-health', label: 'AI System Health', icon: HeartPulse },
      { id: 'terminal', label: 'Terminal', icon: Terminal },
      { id: 'terminal-docs', label: 'Terminal Docs & Guide', icon: BookOpen },
    ],
  },
  {
    title: 'DEFENSE & POSTURE',
    items: [
      { id: 'assets', label: 'Asset Management', icon: Database },
      { id: 'web-security', label: 'Web Security', icon: Globe },
      { id: 'network-security', label: 'Network Security', icon: Network },
      { id: 'system-audit', label: 'System Audit', icon: CheckSquare },
      { id: 'cloud-security', label: 'Cloud Security', icon: Cloud },
      { id: 'api-security', label: 'API Security', icon: Layers },
      { id: 'app-security', label: 'Application Security', icon: Box },
      { id: 'vulnerabilities', label: 'Vulnerability Center', icon: ShieldAlert },
      { id: 'malware-analysis', label: 'Malware Analysis', icon: Bug },
      { id: 'reverse-engineering', label: 'Reverse Engineering', icon: Cpu },
      { id: 'language-lab', label: 'Low-Level & C/C++/ASM', icon: Code2 },
      { id: 'forensics', label: 'Digital Forensics', icon: Fingerprint },
      { id: 'patch-management', label: 'Patch Management', icon: Wrench },
      { id: 'monitoring', label: 'Security Monitoring', icon: Activity },
    ],
  },
  {
    title: 'MANAGEMENT',
    items: [
      { id: 'reports', label: 'Reports & Logs', icon: FileText },
      { id: 'plugins', label: 'Plugins', icon: Plug },
      { id: 'device-management', label: 'Device Management', icon: HardDrive },
      { id: 'self-healing', label: 'Self-Heal & Offline', icon: RefreshCw },
      { id: 'releases', label: 'OS Apps & Downloads', icon: Download },
      { id: 'settings', label: 'Settings', icon: Settings },
      { id: 'about', label: 'About & Licensing', icon: Info },
    ],
  },
];

export const HACKING_NAV_GROUPS: NavGroup[] = [
  {
    title: '',
    items: [
      { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
      { id: 'ai-copilot', label: 'AI Hacking Assistant', icon: Bot },
      { id: 'terminal', label: 'BLACK TIGER Terminal', icon: Terminal },
      { id: 'terminal-docs', label: 'Terminal Docs & Guide', icon: BookOpen },
    ],
  },
  {
    title: 'HACKING OPERATIONS',
    items: [
      { id: 'web-security', label: 'Web Hacking', icon: Globe },
      { id: 'network-security', label: 'Network Hacking', icon: Network },
      { id: 'system-audit', label: 'System Hacking', icon: ShieldCheck },
      { id: 'api-security', label: 'API Hacking', icon: Layers },
      { id: 'wireless-security', label: 'Wireless Hacking', icon: Radio },
      { id: 'social-engineering', label: 'Social Engineering', icon: MailWarning },
      { id: 'password-audit', label: 'Password Security', icon: KeyRound },
      { id: 'mobile-security', label: 'Mobile Security', icon: Smartphone },
      { id: 'cloud-security', label: 'Cloud Security', icon: Cloud },
      { id: 'payload-lab', label: 'Payload & Detection Lab', icon: FileCode2 },
      { id: 'exploit-lab', label: 'Exploit & CVE Lab', icon: FlaskConical },
    ],
  },
  {
    title: 'SECURITY TOOLS',
    items: [
      { id: 'vulnerabilities', label: 'Vulnerability Scanner', icon: ScanSearch },
      { id: 'reverse-engineering', label: 'Reverse Engineering', icon: Cpu },
      { id: 'binary-analysis', label: 'Binary Analysis', icon: Binary },
      { id: 'language-lab', label: 'Low-Level & C/C++/ASM', icon: Code2 },
      { id: 'malware-analysis', label: 'Malware Analysis', icon: Bug },
      { id: 'forensics', label: 'Forensics', icon: Fingerprint },
      { id: 'protocol-analysis', label: 'Protocol Analysis', icon: FileSearch },
      { id: 'crypto-analysis', label: 'Crypto Analysis', icon: Lock },
    ],
  },
  {
    title: 'MANAGEMENT',
    items: [
      { id: 'reports', label: 'Reports & Logs', icon: FileText },
      { id: 'plugins', label: 'Plugins', icon: Plug },
      { id: 'self-healing', label: 'Self-Heal & Offline', icon: RefreshCw },
      { id: 'releases', label: 'OS Apps & Downloads', icon: Download },
      { id: 'settings', label: 'Settings', icon: Settings },
      { id: 'about', label: 'About & Licensing', icon: Info },
    ],
  },
];

interface SidebarProps {
  mode: OperationalMode;
  activeSection: string;
  onSelectSection: (sectionId: string) => void;
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

export const Sidebar: React.FC<SidebarProps> = ({
  mode,
  activeSection,
  onSelectSection,
  mobileOpen,
  onCloseMobile,
}) => {
  const isSecurity = mode === 'security';
  const groups = isSecurity ? SECURITY_NAV_GROUPS : HACKING_NAV_GROUPS;

  const content = (
    <aside
      className={`flex h-full w-60 flex-col border-r bg-[#090a0e] transition-colors duration-300 ${
        isSecurity ? 'border-zinc-800/80' : 'border-red-500/20'
      }`}
    >
      <div className="flex items-center justify-between px-4 py-3 border-b border-zinc-800/70 lg:hidden">
        <span className="font-display text-sm font-bold text-white">
          {isSecurity ? 'Security Mode' : 'Hacking Mode'}
        </span>
        <button
          type="button"
          onClick={onCloseMobile}
          className="rounded-lg p-1.5 text-zinc-400 hover:text-white cursor-pointer"
          aria-label="Close navigation"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      <div className="flex-1 overflow-y-auto px-2.5 py-3 space-y-4">
        {groups.map((group, gIdx) => (
          <div key={group.title || `grp-${gIdx}`}>
            {group.title && (
              <div
                className={`px-2.5 pb-1.5 text-[10px] font-mono font-semibold uppercase tracking-wider ${
                  isSecurity ? 'text-zinc-500' : 'text-red-400/80'
                }`}
              >
                {group.title}
              </div>
            )}
            <nav className="space-y-0.5">
              {group.items.map((item) => {
                const Icon = item.icon;
                const active = activeSection === item.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => {
                      onSelectSection(item.id);
                      onCloseMobile();
                    }}
                    className={`w-full flex items-center gap-2.5 rounded-md border-l-2 px-2.5 py-1.5 text-xs font-medium transition-colors cursor-pointer text-left ${
                      active
                        ? isSecurity
                          ? 'border-orange-500 bg-orange-500/10 text-white'
                          : 'border-red-500 bg-red-500/10 text-white'
                        : 'border-transparent text-zinc-400 hover:bg-zinc-900/70 hover:text-zinc-100'
                    }`}
                  >
                    <Icon
                      className={`w-4 h-4 shrink-0 ${
                        active
                          ? isSecurity
                            ? 'text-orange-400'
                            : 'text-red-400'
                          : 'text-zinc-500'
                      }`}
                    />
                    <span className="truncate">{item.label}</span>
                  </button>
                );
              })}
            </nav>
          </div>
        ))}
      </div>

      {/* Compact Platform Footer */}
      <div className="border-t border-zinc-800/80 bg-[#08090d] px-3.5 py-3">
        <div className="flex items-center justify-between">
          <span className={`font-display text-xs font-bold tracking-wide ${isSecurity ? 'text-orange-400' : 'text-red-400'}`}>
            BLACK TIGER
          </span>
          <span className="font-mono text-[10px] text-zinc-500">v4.0.0</span>
        </div>
        <div className="mt-1 text-[11px] font-mono text-zinc-400">Python + Native C Core</div>
      </div>
    </aside>
  );

  return (
    <>
      <div className="hidden lg:block h-[calc(100vh-4rem)] sticky top-16 shrink-0">{content}</div>
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-black/70 backdrop-blur-sm" onClick={onCloseMobile} />
          <div className="relative z-10 h-full">{content}</div>
        </div>
      )}
    </>
  );
};
