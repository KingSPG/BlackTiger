import React, { useEffect, useState } from 'react';
import {
  Award,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Code2,
  Copy,
  Download,
  ExternalLink,
  FileCheck2,
  GitBranch,
  Globe,
  KeyRound,
  Lock,
  Mail,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  UserCheck,
} from 'lucide-react';
import type {
  LicenseStatusResponse,
  OperationalMode,
  OperatorRole,
  PlatformSettings,
  ProvenanceReport,
  SecurityShieldReport,
  ToolchainInventory,
  ToolDefinition,
  UpdatePreferences,
  UpdateStatusResponse,
} from '../types/blacktiger';

interface AboutLicenseHubProps {
  mode: OperationalMode;
  role: OperatorRole;
  tools: ToolDefinition[];
  toolchain: ToolchainInventory | null;
  settings: PlatformSettings | null;
  provenance: ProvenanceReport | null;
  licenseStatus: LicenseStatusResponse | null;
  updateStatus: UpdateStatusResponse | null;
  shield: SecurityShieldReport | null;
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
  onOpenReleases?: () => void;
}

type HubTab = 'licensing' | 'shield' | 'updates';

export const AboutLicenseHub: React.FC<AboutLicenseHubProps> = ({
  mode,
  role,
  tools,
  toolchain,
  settings,
  provenance,
  licenseStatus,
  updateStatus,
  shield,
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
  onOpenReleases,
}) => {
  const isSecurity = mode === 'security';
  const accentBtn = isSecurity
    ? 'bg-orange-500 text-zinc-950 hover:bg-orange-400'
    : 'bg-red-600 text-white hover:bg-red-500';
  const accentText = isSecurity ? 'text-orange-400' : 'text-red-400';
  const accentTabActive = isSecurity
    ? 'border-orange-500 text-white bg-orange-500/10'
    : 'border-red-500 text-white bg-red-500/10';

  const founder = provenance?.founder || {
    name: settings?.founderName || 'Delowar Hossen Pathan',
    title: settings?.founderTitle || 'Founder, Principal Security Architect & Lead Software Engineer',
    email: settings?.founderEmail || 'delowarhossenpathan@gmail.com',
    github: settings?.founderGithub || 'biswakosh/BLACK-TIGER',
    bio:
      settings?.founderBio ||
      'Cybersecurity architect and software engineer designing unified defensive security operations, low-level systems diagnostics, and ethical hacking toolchains.',
  };

  const [activeTab, setActiveTab] = useState<HubTab>('licensing');
  const [registrationOpen, setRegistrationOpen] = useState(false);

  // License state synced with backend props
  const [licName, setLicName] = useState(licenseStatus?.activeLicense?.holderName || '');
  const [licEmail, setLicEmail] = useState(licenseStatus?.activeLicense?.holderEmail || '');
  const [licOrg, setLicOrg] = useState(
    licenseStatus?.activeLicense?.organization || 'Independent Security Team'
  );
  const [licTier, setLicTier] = useState<'community_free' | 'enterprise_evaluation' | 'academic_lab'>(
    (licenseStatus?.activeLicense?.tier as 'community_free' | 'enterprise_evaluation' | 'academic_lab') ||
      'community_free'
  );
  const [licAttrib, setLicAttrib] = useState(true);
  const [licVerifyInput, setLicVerifyInput] = useState(licenseStatus?.activeLicense?.licenseKey || '');
  const [licVerifyResult, setLicVerifyResult] = useState<Record<string, unknown> | null>(null);

  // Encrypted Vault Export passphrase
  const [vaultPassphrase, setVaultPassphrase] = useState('');

  // GitHub update preferences synced with backend props
  const prefs = updateStatus?.preferences;
  const [reqMode, setReqMode] = useState(prefs?.requirementMode || 'manual_consent_only');
  const [upRepo, setUpRepo] = useState(prefs?.upstreamRepo || 'biswakosh/BLACK-TIGER');
  const [upBranch, setUpBranch] = useState(prefs?.branch || 'main');
  const [authApiUrl, setAuthApiUrl] = useState(prefs?.authorityApiUrl || '');
  const [reqChangelog, setReqChangelog] = useState(prefs?.requireChangelogReview ?? true);
  const [preserveCfg, setPreserveCfg] = useState(prefs?.preserveLocalConfig ?? true);
  const [updateNotesMap, setUpdateNotesMap] = useState<Record<string, string>>({});
  const [busyTag, setBusyTag] = useState<string | null>(null);
  const [copiedKey, setCopiedKey] = useState(false);

  useEffect(() => {
    const active = licenseStatus?.activeLicense;
    if (active) {
      setLicVerifyInput(active.licenseKey || '');
      if (active.holderName) setLicName(active.holderName);
      if (active.holderEmail) setLicEmail(active.holderEmail);
      if (active.organization) setLicOrg(active.organization);
      if (
        active.tier === 'community_free' ||
        active.tier === 'enterprise_evaluation' ||
        active.tier === 'academic_lab'
      ) {
        setLicTier(active.tier);
      }
    }
  }, [licenseStatus?.activeLicense]);

  useEffect(() => {
    if (!prefs) return;
    setReqMode(prefs.requirementMode || 'manual_consent_only');
    setUpRepo(prefs.upstreamRepo || 'biswakosh/BLACK-TIGER');
    setUpBranch(prefs.branch || 'main');
    setAuthApiUrl(prefs.authorityApiUrl || '');
    setReqChangelog(prefs.requireChangelogReview ?? true);
    setPreserveCfg(prefs.preserveLocalConfig ?? true);
  }, [prefs]);

  const brandIntact = provenance?.brandIntact !== false;
  const shieldLockedDown = Boolean(shield?.lockedDown);
  const activeLicense = licenseStatus?.activeLicense || null;

  const downloadJson = (obj: Record<string, unknown>, filename: string) => {
    const blob = new Blob([JSON.stringify(obj, null, 2)], { type: 'application/json;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6 min-w-0">
      {/* Header & Top Action Bar */}
      <section className="rounded-xl border border-zinc-800/80 bg-[#0d1017] p-5 space-y-5">
        <div className="flex flex-col xl:flex-row xl:items-center justify-between gap-4">
          <div className="space-y-1.5 min-w-0 flex-1 max-w-2xl">
            <div className="flex flex-wrap items-center gap-2 text-xs font-mono text-zinc-400">
              <span className={`font-semibold ${accentText}`}>
                BLACK TIGER v{provenance?.canonicalVersion || '4.0.0'}
              </span>
              <span aria-hidden="true">·</span>
              <span className={brandIntact && !shieldLockedDown ? 'text-emerald-400' : 'text-red-400'}>
                {shieldLockedDown
                  ? 'Vault Lockdown Active'
                  : brandIntact
                    ? 'Integrity Verified'
                    : 'Origin Alert'}
              </span>
              {activeLicense && (
                <>
                  <span aria-hidden="true">·</span>
                  <span className="text-emerald-400">Perpetual Free License Active</span>
                </>
              )}
            </div>
            <h2 className="font-display text-xl font-bold text-white tracking-tight">
              About Us, Licensing &amp; Platform Integrity
            </h2>
            <p className="text-xs text-zinc-400 leading-relaxed">
              Dual-mode cybersecurity operations platform powered by Python 3.11 and Native C core modules, perpetual
              community licensing, cryptographic provenance verification, and explicit-consent upstream updates.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <button
              type="button"
              disabled={busyTag !== null}
              onClick={async () => {
                setBusyTag('prov');
                try {
                  await onRefreshProvenance();
                  await onVerifyShield();
                } finally {
                  setBusyTag(null);
                }
              }}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold whitespace-nowrap cursor-pointer disabled:opacity-50 ${accentBtn}`}
            >
              <RefreshCw className={`w-3.5 h-3.5 ${busyTag === 'prov' ? 'animate-spin' : ''}`} />
              <span>Verify Integrity</span>
            </button>

            <button
              type="button"
              disabled={busyTag !== null}
              onClick={async () => {
                setBusyTag('cert');
                try {
                  const cert = await onDownloadClaimCertificate();
                  if (cert) {
                    downloadJson(cert, `blacktiger-ownership-claim-${provenance?.instanceId || 'cert'}.json`);
                  }
                } finally {
                  setBusyTag(null);
                }
              }}
              className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-700 bg-[#090b10] px-3 py-2 text-xs font-medium text-zinc-200 hover:border-zinc-500 hover:text-white whitespace-nowrap cursor-pointer disabled:opacity-50"
            >
              <Download className="w-3.5 h-3.5" />
              <span>Ownership Proof</span>
            </button>

            {onOpenReleases && (
              <button
                type="button"
                onClick={onOpenReleases}
                className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-700 bg-[#090b10] px-3 py-2 text-xs font-medium text-zinc-200 hover:border-zinc-500 hover:text-white whitespace-nowrap cursor-pointer"
              >
                <Download className="w-3.5 h-3.5" />
                <span>OS Downloads</span>
              </button>
            )}
          </div>
        </div>

        {/* Uniform 4-Column KPI Strip */}
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-3 pt-4 border-t border-zinc-800/80">
          <div className="rounded-lg border border-zinc-800/80 bg-[#090b10] px-4 py-3 min-w-0">
            <div className="text-[11px] font-mono uppercase tracking-wider text-zinc-500">Engine Stack</div>
            <div className="mt-1 text-sm font-semibold text-white truncate">Python 3.11 + Native C</div>
          </div>

          <div className="rounded-lg border border-zinc-800/80 bg-[#090b10] px-4 py-3 min-w-0">
            <div className="text-[11px] font-mono uppercase tracking-wider text-zinc-500">Security Modules</div>
            <div className="mt-1 text-sm font-semibold text-white tabular-nums truncate">
              {tools.length} Active · {toolchain?.totalCatalogCount || 22} Catalog
            </div>
          </div>

          <div className="rounded-lg border border-zinc-800/80 bg-[#090b10] px-4 py-3 min-w-0">
            <div className="text-[11px] font-mono uppercase tracking-wider text-zinc-500">Core Vault</div>
            <div className="mt-1 text-sm font-semibold text-white tabular-nums truncate">
              {shield?.verifiedModulesCount ?? 0} / {shield?.encryptedModulesCount ?? 0} Sealed
            </div>
          </div>

          <div className="rounded-lg border border-zinc-800/80 bg-[#090b10] px-4 py-3 min-w-0">
            <div className="text-[11px] font-mono uppercase tracking-wider text-zinc-500">License Status</div>
            <div
              className={`mt-1 text-sm font-mono font-semibold tabular-nums truncate ${
                activeLicense ? 'text-emerald-400' : 'text-amber-400'
              }`}
              title={activeLicense?.licenseKey || 'Provisioning default license'}
            >
              {activeLicense ? activeLicense.licenseKey : 'Community Free'}
            </div>
          </div>
        </div>
      </section>

      {/* Clean 3-Tab Switcher */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-zinc-800/80 pb-3 min-w-0">
        <div role="tablist" aria-label="About and Licensing Views" className="flex flex-wrap items-center gap-2 min-w-0">
          {(
            [
              { id: 'licensing', label: 'About & Licensing', icon: KeyRound },
              { id: 'shield', label: 'Security Shield & Vault', icon: Lock },
              { id: 'updates', label: 'Upstream Updates', icon: GitBranch },
            ] as const
          ).map((tab) => {
            const Icon = tab.icon;
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                role="tab"
                type="button"
                aria-selected={active}
                onClick={() => setActiveTab(tab.id)}
                className={`inline-flex items-center gap-2 rounded-lg border px-3.5 py-2 text-xs font-semibold whitespace-nowrap transition-colors cursor-pointer ${
                  active
                    ? accentTabActive
                    : 'border-zinc-800 bg-[#0d1017] text-zinc-400 hover:text-zinc-200 hover:border-zinc-700'
                }`}
              >
                <Icon className="w-3.5 h-3.5 shrink-0" />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </div>

        <div className="flex items-center gap-3 text-xs text-zinc-400">
          <a
            href={`https://github.com/${founder.github}`}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1 hover:text-white transition-colors whitespace-nowrap"
          >
            <GitBranch className="w-3.5 h-3.5" />
            <span>{founder.github}</span>
            <ExternalLink className="w-3 h-3" />
          </a>
          <span className="text-zinc-700">·</span>
          <a
            href="https://github.com/biswakosh/BlackTiger"
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1 hover:text-white transition-colors whitespace-nowrap"
          >
            <span>Releases</span>
            <ExternalLink className="w-3 h-3" />
          </a>
        </div>
      </div>

      {/* TAB 1: About & Licensing */}
      {activeTab === 'licensing' && (
        <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-start">
          {/* Left Column (7 cols): Perpetual Active License & Verifier */}
          <div className="xl:col-span-7 min-w-0 space-y-5">
            <section className="rounded-xl border border-zinc-800/80 bg-[#0d1017] p-5 space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="flex items-center gap-2.5 min-w-0">
                  <Award className="w-5 h-5 text-emerald-400 shrink-0" />
                  <div className="min-w-0">
                    <h3 className="font-display text-base font-bold text-white">
                      Perpetual Software License
                    </h3>
                    <p className="text-xs text-zinc-400">
                      Every installation receives a signed perpetual Community Free license automatically.
                    </p>
                  </div>
                </div>
                <span className="inline-flex items-center gap-1.5 text-xs font-mono font-semibold text-emerald-400 whitespace-nowrap shrink-0">
                  <CheckCircle2 className="w-3.5 h-3.5 shrink-0" />
                  <span>{activeLicense ? 'Active · Perpetual' : 'Provisioning'}</span>
                </span>
              </div>

              {activeLicense && (
                <div className="rounded-lg border border-emerald-500/30 bg-emerald-950/15 p-4 space-y-3">
                  <div className="flex items-center justify-between gap-3 rounded-lg border border-zinc-800 bg-[#090b10] px-3 py-2.5 min-w-0">
                    <span className="font-mono text-sm font-bold text-white tracking-wide truncate min-w-0">
                      {activeLicense.licenseKey}
                    </span>
                    <button
                      type="button"
                      onClick={() => {
                        navigator.clipboard?.writeText(activeLicense.licenseKey);
                        setCopiedKey(true);
                        setTimeout(() => setCopiedKey(false), 1800);
                      }}
                      className="inline-flex items-center gap-1.5 rounded-md border border-zinc-700 bg-zinc-900 px-2.5 py-1 text-xs text-zinc-200 hover:text-white whitespace-nowrap shrink-0 cursor-pointer"
                    >
                      {copiedKey ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
                      <span>{copiedKey ? 'Copied' : 'Copy Key'}</span>
                    </button>
                  </div>

                  <div className="divide-y divide-zinc-800/70 text-xs">
                    <div className="flex items-center justify-between gap-3 py-2">
                      <span className="text-zinc-400 shrink-0">Edition</span>
                      <span className="font-mono text-zinc-200 uppercase text-right truncate min-w-0">
                        {activeLicense.tier.replace(/_/g, ' ')}
                      </span>
                    </div>
                    <div className="flex items-center justify-between gap-3 py-2">
                      <span className="text-zinc-400 shrink-0">Registered Holder</span>
                      <span className="text-zinc-200 text-right truncate min-w-0">
                        {activeLicense.holderName} ({activeLicense.holderEmail})
                      </span>
                    </div>
                    <div className="flex items-center justify-between gap-3 py-2">
                      <span className="text-zinc-400 shrink-0">Organization</span>
                      <span className="text-zinc-200 text-right truncate min-w-0">{activeLicense.organization}</span>
                    </div>
                    <div className="flex items-center justify-between gap-3 py-2">
                      <span className="text-zinc-400 shrink-0">Expiration</span>
                      <span className="font-mono text-emerald-400 text-right whitespace-nowrap">Never (Perpetual)</span>
                    </div>
                  </div>
                </div>
              )}

              {/* Optional Licensee Registration Update Drawer */}
              <div className="border-t border-zinc-800/80 pt-3">
                <button
                  type="button"
                  onClick={() => setRegistrationOpen((v) => !v)}
                  className="flex w-full items-center justify-between text-xs font-semibold text-zinc-300 hover:text-white cursor-pointer"
                >
                  <span>Update Licensee Registration Details (Optional)</span>
                  {registrationOpen ? (
                    <ChevronUp className="w-4 h-4 text-zinc-400" />
                  ) : (
                    <ChevronDown className="w-4 h-4 text-zinc-400" />
                  )}
                </button>

                {registrationOpen && (
                  <form
                    onSubmit={async (e) => {
                      e.preventDefault();
                      setBusyTag('lic-act');
                      try {
                        const res = await onActivateFreeLicense({
                          holderName: licName,
                          holderEmail: licEmail,
                          organization: licOrg,
                          tier: licTier,
                          attributionAccepted: licAttrib,
                        });
                        const lic = res?.license as Record<string, unknown> | undefined;
                        if (lic?.licenseKey) {
                          setLicVerifyInput(String(lic.licenseKey));
                          setRegistrationOpen(false);
                        }
                      } finally {
                        setBusyTag(null);
                      }
                    }}
                    className="mt-3 space-y-3 text-xs"
                  >
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                      <input
                        type="text"
                        required
                        placeholder="Licensee Full Name"
                        value={licName}
                        onChange={(e) => setLicName(e.target.value)}
                        className="rounded-lg border border-zinc-800 bg-[#090b10] px-3 py-2 text-white focus:border-zinc-600 focus:outline-none"
                      />
                      <input
                        type="email"
                        required
                        placeholder="Email Address"
                        value={licEmail}
                        onChange={(e) => setLicEmail(e.target.value)}
                        className="rounded-lg border border-zinc-800 bg-[#090b10] px-3 py-2 text-white font-mono focus:border-zinc-600 focus:outline-none"
                      />
                    </div>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                      <input
                        type="text"
                        placeholder="Organization / Team"
                        value={licOrg}
                        onChange={(e) => setLicOrg(e.target.value)}
                        className="rounded-lg border border-zinc-800 bg-[#090b10] px-3 py-2 text-white focus:border-zinc-600 focus:outline-none"
                      />
                      <select
                        value={licTier}
                        onChange={(e) =>
                          setLicTier(
                            e.target.value as 'community_free' | 'enterprise_evaluation' | 'academic_lab'
                          )
                        }
                        className="rounded-lg border border-zinc-800 bg-[#090b10] px-3 py-2 text-white focus:border-zinc-600 focus:outline-none"
                      >
                        <option value="community_free">Community Free Edition (Perpetual)</option>
                        <option value="enterprise_evaluation">Enterprise Security Evaluation (Free)</option>
                        <option value="academic_lab">Academic &amp; Ethical Hacking Lab (Free)</option>
                      </select>
                    </div>
                    <label className="flex items-start gap-2.5 rounded-lg border border-zinc-800/80 bg-[#090b10] p-3 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={licAttrib}
                        onChange={(e) => setLicAttrib(e.target.checked)}
                        className="mt-0.5 accent-orange-500"
                      />
                      <span className="text-[11px] text-zinc-300 leading-relaxed">
                        Preserve original authorship attribution for{' '}
                        <strong className="text-white">{founder.name}</strong> ({founder.github}).
                      </span>
                    </label>
                    <button
                      type="submit"
                      disabled={busyTag !== null || !licAttrib}
                      className={`inline-flex items-center gap-1.5 rounded-lg px-4 py-2 text-xs font-semibold whitespace-nowrap cursor-pointer disabled:opacity-40 ${accentBtn}`}
                    >
                      <KeyRound className="w-3.5 h-3.5" />
                      <span>Issue Updated License Key</span>
                    </button>
                  </form>
                )}
              </div>
            </section>

            {/* License Signature Verifier & Optional External Authority */}
            <section className="rounded-xl border border-zinc-800/80 bg-[#0d1017] p-5 space-y-4">
              <div className="flex items-center gap-2.5">
                <FileCheck2 className={`w-5 h-5 ${accentText} shrink-0`} />
                <div>
                  <h3 className="font-display text-base font-bold text-white">License Signature Verifier</h3>
                  <p className="text-xs text-zinc-400">
                    Validate any license key HMAC signature against the platform backend.
                  </p>
                </div>
              </div>

              <div className="flex flex-col sm:flex-row gap-2">
                <input
                  type="text"
                  placeholder="BT-FREE-XXXX-XXXX-XXXX"
                  value={licVerifyInput}
                  onChange={(e) => setLicVerifyInput(e.target.value)}
                  className="flex-1 min-w-0 rounded-lg border border-zinc-800 bg-[#090b10] px-3 py-2 text-xs font-mono text-white focus:border-zinc-600 focus:outline-none"
                />
                <button
                  type="button"
                  disabled={busyTag !== null || !licVerifyInput.trim()}
                  onClick={async () => {
                    setBusyTag('lic-ver');
                    try {
                      const res = await onVerifyLicenseKey(licVerifyInput);
                      if (res) setLicVerifyResult(res);
                    } finally {
                      setBusyTag(null);
                    }
                  }}
                  className="rounded-lg border border-zinc-700 bg-zinc-900 px-4 py-2 text-xs font-semibold text-zinc-100 hover:text-white whitespace-nowrap cursor-pointer disabled:opacity-40"
                >
                  Verify Key
                </button>
              </div>

              {licVerifyResult && (
                <div
                  className={`rounded-lg border p-3 text-xs space-y-1 ${
                    licVerifyResult.valid
                      ? 'border-emerald-500/35 bg-emerald-950/20 text-emerald-200'
                      : 'border-amber-500/35 bg-amber-950/20 text-amber-200'
                  }`}
                >
                  <div className="font-semibold font-mono">
                    {licVerifyResult.valid ? 'VALID GENUINE LICENSE' : 'UNVERIFIED / NOT FOUND'}
                  </div>
                  <div>{String(licVerifyResult.reason || '')}</div>
                </div>
              )}

              <div className="pt-2 border-t border-zinc-800/80 space-y-2 text-xs">
                <div className="font-medium text-zinc-300 flex items-center gap-1.5">
                  <Globe className="w-3.5 h-3.5 text-zinc-400" />
                  <span>External Authority API URL (Optional)</span>
                </div>
                <div className="flex flex-col sm:flex-row gap-2">
                  <input
                    type="url"
                    placeholder="https://license.example.com/api/verify"
                    value={authApiUrl}
                    onChange={(e) => setAuthApiUrl(e.target.value)}
                    className="flex-1 min-w-0 rounded-lg border border-zinc-800 bg-[#090b10] px-3 py-1.5 font-mono text-xs text-white focus:border-zinc-600 focus:outline-none"
                  />
                  <button
                    type="button"
                    disabled={role !== 'admin' || busyTag !== null}
                    onClick={async () => {
                      setBusyTag('auth-url');
                      try {
                        await onSaveUpdatePreferences({ authorityApiUrl: authApiUrl });
                        await onRefreshProvenance();
                      } finally {
                        setBusyTag(null);
                      }
                    }}
                    className="rounded-lg border border-zinc-700 bg-zinc-900 px-3.5 py-1.5 text-xs font-medium text-zinc-200 hover:text-white whitespace-nowrap cursor-pointer disabled:opacity-40"
                  >
                    Save URL
                  </button>
                </div>
              </div>
            </section>
          </div>

          {/* Right Column (5 cols): About Us, Founder Attribution & Origin Provenance */}
          <div className="xl:col-span-5 min-w-0 space-y-5">
            <section className="rounded-xl border border-zinc-800/80 bg-[#0d1017] p-5 space-y-4">
              <div className="flex items-start gap-3">
                <div className="w-10 h-10 rounded-lg border border-zinc-800 bg-[#090b10] flex items-center justify-center shrink-0">
                  <UserCheck className={`w-5 h-5 ${accentText}`} />
                </div>
                <div className="min-w-0">
                  <div className="text-[11px] font-mono uppercase tracking-wider text-zinc-500">
                    About BLACK TIGER &amp; Founder
                  </div>
                  <h3 className="font-display text-base font-bold text-white truncate">{founder.name}</h3>
                  <p className="text-xs text-zinc-400">{founder.title}</p>
                </div>
              </div>

              <p className="text-xs text-zinc-300 leading-relaxed">{founder.bio}</p>

              <div className="divide-y divide-zinc-800/70 border-t border-zinc-800/80 text-xs">
                <div className="flex items-center justify-between gap-3 py-2.5">
                  <span className="inline-flex items-center gap-1.5 text-zinc-400 shrink-0">
                    <Mail className="w-3.5 h-3.5" />
                    <span>Contact</span>
                  </span>
                  <span className="font-mono text-zinc-200 text-right truncate min-w-0">{founder.email}</span>
                </div>
                <div className="flex items-center justify-between gap-3 py-2.5">
                  <span className="inline-flex items-center gap-1.5 text-zinc-400 shrink-0">
                    <Code2 className="w-3.5 h-3.5" />
                    <span>Repository</span>
                  </span>
                  <span className="font-mono text-zinc-200 text-right truncate min-w-0">github.com/{founder.github}</span>
                </div>
                <div className="flex items-center justify-between gap-3 py-2.5">
                  <span className="text-zinc-400 shrink-0">Release Channel</span>
                  <span className="font-mono text-zinc-200 text-right whitespace-nowrap">
                    v{provenance?.canonicalVersion || '4.0.0'} · Community &amp; Enterprise
                  </span>
                </div>
              </div>

              <p className="text-[11px] text-zinc-500 leading-relaxed">
                {provenance?.copyrightNotice ||
                  `Copyright (c) 2026 ${founder.name} (${founder.github}).`}
              </p>
            </section>

            <section className="rounded-xl border border-zinc-800/80 bg-[#0d1017] p-5 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2 min-w-0">
                  {brandIntact ? (
                    <ShieldCheck className="w-4 h-4 text-emerald-400 shrink-0" />
                  ) : (
                    <ShieldAlert className="w-4 h-4 text-red-400 shrink-0" />
                  )}
                  <h3 className="font-display text-sm font-bold text-white truncate">Origin Provenance</h3>
                </div>
                <span className="font-mono text-[11px] font-semibold text-emerald-400 shrink-0">
                  {provenance?.status || 'VERIFIED_ORIGINAL'}
                </span>
              </div>

              {provenance?.tamperFlags && provenance.tamperFlags.length > 0 && (
                <div className="rounded-lg border border-red-500/40 bg-red-950/30 p-3 text-xs text-red-200 space-y-1">
                  <div className="font-semibold">Tampering Alerts Detected:</div>
                  {provenance.tamperFlags.map((flg, i) => (
                    <div key={i}>• {flg}</div>
                  ))}
                </div>
              )}

              <div className="space-y-2.5 text-xs font-mono">
                <div className="flex items-center justify-between gap-3 py-1 border-b border-zinc-800/70">
                  <span className="text-zinc-500 shrink-0">Instance ID</span>
                  <span className="text-zinc-200 text-right truncate min-w-0">
                    {provenance?.instanceId || 'BT-INST-LOCAL'}
                  </span>
                </div>
                <div className="space-y-1">
                  <div className="text-zinc-500">
                    Source Merkle Root ({provenance?.verifiedFileCount || 12} modules)
                  </div>
                  <div className="rounded border border-zinc-800/80 bg-[#090b10] px-2.5 py-1.5 text-[11px] text-emerald-300 break-all">
                    {provenance?.sourceMerkleRoot || 'Pending computation'}
                  </div>
                </div>
                <div className="space-y-1">
                  <div className="text-zinc-500">HMAC-SHA256 Authorship Signature</div>
                  <div className="rounded border border-zinc-800/80 bg-[#090b10] px-2.5 py-1.5 text-[11px] text-zinc-300 break-all">
                    {provenance?.attestationSignature || 'Pending signature'}
                  </div>
                </div>
              </div>
            </section>
          </div>
        </div>
      )}

      {/* TAB 2: Security Shield & Encrypted Source Vault */}
      {activeTab === 'shield' && (
        <section
          className={`rounded-xl border p-5 space-y-5 ${
            shieldLockedDown ? 'border-red-500/60 bg-red-950/15' : 'border-zinc-800/80 bg-[#0d1017]'
          }`}
        >
          <div className="flex flex-col xl:flex-row xl:items-center justify-between gap-3">
            <div className="flex items-start gap-2.5 min-w-0">
              {shieldLockedDown ? (
                <ShieldAlert className="w-5 h-5 text-red-400 shrink-0 mt-0.5" />
              ) : (
                <Lock className="w-5 h-5 text-emerald-400 shrink-0 mt-0.5" />
              )}
              <div className="min-w-0">
                <h3 className="font-display text-base font-bold text-white">
                  Python Security Shield &amp; Sealed Core Vault
                </h3>
                <p className="text-xs text-zinc-400 mt-0.5">
                  Verifies {shield?.encryptedModulesCount || 18} core modules using{' '}
                  <code className="font-mono text-zinc-300">
                    {shield?.encryptionCipher || 'PBKDF2-HMAC-SHA256 + SHA256-CTR'}
                  </code>
                  .
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2 shrink-0">
              <span
                className={`text-xs font-mono font-semibold ${
                  shieldLockedDown ? 'text-red-400' : 'text-emerald-400'
                }`}
              >
                {shield?.shieldStatus || 'SHIELD_ACTIVE_AND_SEALED'}
              </span>
              <button
                type="button"
                disabled={busyTag !== null}
                onClick={async () => {
                  setBusyTag('sh-verify');
                  try {
                    await onVerifyShield();
                  } finally {
                    setBusyTag(null);
                  }
                }}
                className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-1.5 text-xs font-semibold text-zinc-200 hover:text-white whitespace-nowrap cursor-pointer"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${busyTag === 'sh-verify' ? 'animate-spin' : ''}`} />
                <span>Re-Verify Shield</span>
              </button>
              {role === 'admin' && (
                <button
                  type="button"
                  disabled={busyTag !== null}
                  onClick={async () => {
                    setBusyTag('sh-reseal');
                    try {
                      await onResealShield();
                    } finally {
                      setBusyTag(null);
                    }
                  }}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold whitespace-nowrap cursor-pointer ${accentBtn}`}
                >
                  <Lock className="w-3.5 h-3.5" />
                  <span>Reseal Vault (Admin)</span>
                </button>
              )}
            </div>
          </div>

          {shieldLockedDown && shield?.lockReasons && shield.lockReasons.length > 0 && (
            <div className="rounded-lg border border-red-500/50 bg-red-950/40 p-3 text-xs text-red-200 space-y-1">
              <div className="font-bold">AUTO-LOCKDOWN TRIGGERED:</div>
              {shield.lockReasons.map((reason, idx) => (
                <div key={idx} className="font-mono text-[11px]">
                  • {reason}
                </div>
              ))}
            </div>
          )}

          <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
            <div className="xl:col-span-7 min-w-0 space-y-3 text-xs font-mono">
              <div className="rounded-lg border border-zinc-800/80 bg-[#090b10] p-3 space-y-1">
                <div className="flex items-center justify-between">
                  <span className="text-zinc-500">Canonical Origin Identity Hash</span>
                  <span className="text-emerald-400 text-[11px]">
                    {shield?.founderLocked ? 'FOUNDER LOCKED' : 'CHECKING'}
                  </span>
                </div>
                <div className="text-[11px] text-zinc-200 break-all">
                  {shield?.canonicalIdentityHash || 'Pending shield evaluation'}
                </div>
              </div>

              <div className="rounded-lg border border-zinc-800/80 bg-[#090b10] p-3 space-y-1">
                <div className="text-zinc-500">AI API Origin Attestation Token</div>
                <div className="text-[11px] text-zinc-300 break-all">
                  {shield?.aiOriginAttestationToken || 'Pending token'}
                </div>
              </div>

              <div className="rounded-lg border border-zinc-800/80 bg-[#090b10] p-3">
                <div className="text-zinc-400 mb-2 tabular-nums">
                  Sealed Core Modules ({shield?.verifiedModulesCount || 0} / {shield?.encryptedModulesCount || 0})
                </div>
                <div className="max-h-48 overflow-y-auto divide-y divide-zinc-800/60 pr-1 text-[11px]">
                  {(shield?.protectedModules || []).map((mod) => (
                    <div key={mod.file} className="flex items-center justify-between gap-2 py-1.5 text-zinc-300">
                      <span className="truncate">{mod.file}</span>
                      <span className="text-emerald-400 shrink-0 tabular-nums">
                        {mod.sha256.slice(0, 12)}… · {mod.encryptedVaultMac}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            </div>

            <form
              onSubmit={async (e) => {
                e.preventDefault();
                setBusyTag('sh-export');
                try {
                  const bundle = await onExportVaultBundle(vaultPassphrase);
                  if (bundle && bundle.vaultType) {
                    downloadJson(bundle, `blacktiger-encrypted-vault-${provenance?.instanceId || 'core'}.btvault`);
                    setVaultPassphrase('');
                  }
                } finally {
                  setBusyTag(null);
                }
              }}
              className="xl:col-span-5 min-w-0 rounded-xl border border-zinc-800/80 bg-[#090b10] p-4 space-y-3 text-xs self-start"
            >
              <div className="font-semibold text-white flex items-center gap-1.5">
                <Lock className={`w-4 h-4 ${accentText}`} />
                <span>Export Encrypted .btvault Archive (Admin)</span>
              </div>
              <p className="text-zinc-400 leading-relaxed">
                Creates a standalone passphrase-encrypted backup sealed with 120,000-round PBKDF2-HMAC-SHA256 +
                SHA256-CTR.
              </p>
              <input
                type="password"
                required
                minLength={10}
                disabled={role !== 'admin'}
                placeholder="Vault passphrase (min 10 chars)"
                value={vaultPassphrase}
                onChange={(e) => setVaultPassphrase(e.target.value)}
                className="w-full rounded-lg border border-zinc-800 bg-[#0d1017] px-3 py-2 font-mono text-xs text-white disabled:opacity-50 focus:border-zinc-600 focus:outline-none"
              />
              <button
                type="submit"
                disabled={role !== 'admin' || busyTag !== null || vaultPassphrase.trim().length < 10}
                className={`w-full inline-flex items-center justify-center gap-1.5 rounded-lg py-2 font-semibold whitespace-nowrap cursor-pointer disabled:opacity-40 ${accentBtn}`}
              >
                <Download className="w-3.5 h-3.5" />
                <span>Encrypt &amp; Download .btvault Bundle</span>
              </button>
            </form>
          </div>
        </section>
      )}

      {/* TAB 3: Upstream Updates & Operator Consent Gate */}
      {activeTab === 'updates' && (
        <section className="rounded-xl border border-zinc-800/80 bg-[#0d1017] p-5 space-y-5">
          <div className="flex flex-col xl:flex-row xl:items-center justify-between gap-3">
            <div className="min-w-0">
              <h3 className="font-display text-base font-bold text-white flex items-center gap-2">
                <GitBranch className={`w-4 h-4 ${accentText} shrink-0`} />
                <span>Upstream Updates &amp; Consent Gate</span>
              </h3>
              <p className="text-xs text-zinc-400 mt-0.5">
                Review incoming releases from <code className="font-mono text-zinc-300">{upRepo}</code> and approve or
                defer changes explicitly.
              </p>
            </div>
            <div className="flex flex-wrap gap-2 shrink-0">
              <button
                type="button"
                disabled={busyTag !== null}
                onClick={async () => {
                  setBusyTag('upd-chk');
                  try {
                    await onCheckGithubUpdates();
                  } finally {
                    setBusyTag(null);
                  }
                }}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold whitespace-nowrap cursor-pointer ${accentBtn}`}
              >
                <RefreshCw className={`w-3.5 h-3.5 ${busyTag === 'upd-chk' ? 'animate-spin' : ''}`} />
                <span>Check GitHub Pushes</span>
              </button>
              <button
                type="button"
                disabled={busyTag !== null}
                onClick={async () => {
                  setBusyTag('upd-sim');
                  try {
                    await onCheckGithubUpdates({
                      version: 'v4.1.0-sec',
                      title: 'Enterprise Threat Correlation & Kernel Hardening Pack (v4.1.0)',
                      summary:
                        'Adds updated CloudTrail anomaly signatures, stricter SSRF IPv6 checks, and BTCL telemetry improvements.',
                      category: 'security_patch',
                    });
                  } finally {
                    setBusyTag(null);
                  }
                }}
                className="rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-2 text-xs font-medium text-zinc-200 hover:text-white whitespace-nowrap cursor-pointer"
              >
                Queue Release Preview
              </button>
            </div>
          </div>

          <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
            <div className="xl:col-span-5 min-w-0 rounded-xl border border-zinc-800/80 bg-[#090b10] p-4 space-y-3 text-xs self-start">
              <div className="font-semibold text-white">Update Acceptance Policy</div>
              <div className="space-y-1">
                <label className="text-[11px] text-zinc-400">Requirement Filter</label>
                <select
                  value={reqMode}
                  onChange={(e) => setReqMode(e.target.value)}
                  className="w-full rounded-lg border border-zinc-800 bg-[#0d1017] px-3 py-2 text-white focus:border-zinc-600 focus:outline-none"
                >
                  <option value="manual_consent_only">Manual Review &amp; Explicit Consent Only</option>
                  <option value="security_patches_only">Security &amp; Vulnerability Patches Only</option>
                  <option value="stable_releases_only">Tagged Stable Releases Only</option>
                  <option value="all_updates">All Upstream Commits &amp; Releases</option>
                </select>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                <div className="space-y-1">
                  <label className="text-[11px] text-zinc-400">Upstream Repo</label>
                  <input
                    type="text"
                    disabled={role !== 'admin'}
                    value={upRepo}
                    onChange={(e) => setUpRepo(e.target.value)}
                    className="w-full rounded-lg border border-zinc-800 bg-[#0d1017] px-2.5 py-1.5 font-mono text-white disabled:opacity-60"
                  />
                </div>
                <div className="space-y-1">
                  <label className="text-[11px] text-zinc-400">Branch</label>
                  <input
                    type="text"
                    value={upBranch}
                    onChange={(e) => setUpBranch(e.target.value)}
                    className="w-full rounded-lg border border-zinc-800 bg-[#0d1017] px-2.5 py-1.5 font-mono text-white"
                  />
                </div>
              </div>
              <label className="flex items-center gap-2 cursor-pointer text-zinc-300">
                <input
                  type="checkbox"
                  checked={reqChangelog}
                  onChange={(e) => setReqChangelog(e.target.checked)}
                  className="accent-orange-500"
                />
                <span>Require changelog review before accepting</span>
              </label>
              <label className="flex items-center gap-2 cursor-pointer text-zinc-300">
                <input
                  type="checkbox"
                  checked={preserveCfg}
                  onChange={(e) => setPreserveCfg(e.target.checked)}
                  className="accent-orange-500"
                />
                <span>Preserve local scopes &amp; governance settings</span>
              </label>
              <button
                type="button"
                disabled={busyTag !== null}
                onClick={async () => {
                  setBusyTag('upd-pref');
                  try {
                    await onSaveUpdatePreferences({
                      requirementMode: reqMode,
                      upstreamRepo: upRepo,
                      branch: upBranch,
                      requireChangelogReview: reqChangelog,
                      preserveLocalConfig: preserveCfg,
                    });
                  } finally {
                    setBusyTag(null);
                  }
                }}
                className="w-full rounded-lg border border-zinc-700 bg-zinc-900 py-2 font-semibold text-zinc-100 hover:text-white cursor-pointer"
              >
                Save Update Policy
              </button>
            </div>

            <div className="xl:col-span-7 min-w-0 space-y-2.5">
              <div className="flex items-center justify-between text-xs">
                <span className="font-semibold text-white tabular-nums">
                  Tracked Updates ({updateStatus?.updates?.length || 0}) · Pending:{' '}
                  <span className="text-amber-300">{updateStatus?.pendingCount || 0}</span>
                </span>
                {updateStatus?.checkNotes && (
                  <span className="text-[11px] font-mono text-zinc-400 truncate max-w-xs">
                    {updateStatus.checkNotes}
                  </span>
                )}
              </div>

              {!updateStatus?.updates?.length ? (
                <div className="rounded-xl border border-dashed border-zinc-800 p-8 text-center text-xs text-zinc-400">
                  No upstream updates queued. Click <strong className="text-zinc-200">Check GitHub Pushes</strong> to
                  query <code className="font-mono">github.com/{upRepo}</code>.
                </div>
              ) : (
                <div className="space-y-2.5 max-h-96 overflow-y-auto pr-1">
                  {updateStatus.updates.map((upd) => (
                    <div key={upd.id} className="rounded-xl border border-zinc-800/80 bg-[#090b10] p-3.5 text-xs space-y-2">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="font-mono text-[11px] text-zinc-400">
                          {upd.id} · <span className="text-white font-semibold">{upd.tagOrSha}</span> ·{' '}
                          <span className="uppercase">{upd.category.replace('_', ' ')}</span>
                        </div>
                        <span
                          className={`font-mono text-[11px] font-semibold uppercase ${
                            upd.consentStatus === 'accepted'
                              ? 'text-emerald-400'
                              : upd.consentStatus === 'deferred'
                                ? 'text-zinc-400'
                                : 'text-amber-400'
                          }`}
                        >
                          {upd.consentStatus.replace('_', ' ')}
                        </span>
                      </div>
                      <div className="font-semibold text-white">{upd.title}</div>
                      <p className="text-zinc-400 leading-relaxed">{upd.summary}</p>
                      <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-zinc-500 font-mono">
                        <span>
                          Author: {upd.author} · Match: {upd.requirementMatch.replace(/_/g, ' ')}
                        </span>
                        <a
                          href={upd.htmlUrl}
                          target="_blank"
                          rel="noreferrer"
                          className="text-zinc-300 hover:text-white inline-flex items-center gap-1"
                        >
                          <span>GitHub</span>
                          <ExternalLink className="w-3 h-3" />
                        </a>
                      </div>

                      {upd.consentStatus === 'pending_consent' ? (
                        <div className="pt-1 flex flex-col sm:flex-row gap-2">
                          <input
                            type="text"
                            placeholder="Optional acceptance note..."
                            value={updateNotesMap[upd.id] || ''}
                            onChange={(e) => setUpdateNotesMap({ ...updateNotesMap, [upd.id]: e.target.value })}
                            className="flex-1 rounded-lg border border-zinc-800 bg-[#0d1017] px-2.5 py-1.5 text-xs text-white"
                          />
                          <button
                            type="button"
                            disabled={busyTag !== null}
                            onClick={async () => {
                              setBusyTag(upd.id);
                              try {
                                await onRespondGithubUpdate(upd.id, 'accept', updateNotesMap[upd.id]);
                              } finally {
                                setBusyTag(null);
                              }
                            }}
                            className="inline-flex items-center justify-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-500 whitespace-nowrap cursor-pointer"
                          >
                            <CheckCircle2 className="w-3.5 h-3.5" />
                            <span>Accept</span>
                          </button>
                          <button
                            type="button"
                            disabled={busyTag !== null}
                            onClick={async () => {
                              setBusyTag(upd.id);
                              try {
                                await onRespondGithubUpdate(upd.id, 'defer', updateNotesMap[upd.id]);
                              } finally {
                                setBusyTag(null);
                              }
                            }}
                            className="rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-1.5 text-xs text-zinc-300 hover:text-white whitespace-nowrap cursor-pointer"
                          >
                            Defer
                          </button>
                        </div>
                      ) : (
                        upd.userNote && (
                          <div className="text-[11px] font-mono text-emerald-300">
                            Operator Note: {upd.userNote}
                          </div>
                        )
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </section>
      )}
    </div>
  );
};
