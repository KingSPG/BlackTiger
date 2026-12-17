import React, { useEffect, useState } from 'react';
import {
  BookOpen,
  Box,
  Check,
  CheckCircle2,
  Copy,
  Cpu,
  Download,
  ExternalLink,
  FileCode2,
  GitBranch,
  HardDrive,
  Laptop,
  Monitor,
  RefreshCw,
  ShieldCheck,
  Smartphone,
  Terminal,
  X,
} from 'lucide-react';
import type {
  DistributionCatalog,
  OperationalMode,
  OsReleaseTarget,
  ReleaseFileContent,
} from '../types/blacktiger';
import { appUrl } from '../utils/appBase';

interface DesktopReleasesHubProps {
  mode: OperationalMode;
  catalog: DistributionCatalog | null;
  onFetchReleaseFile: (relPath: string) => Promise<ReleaseFileContent | null>;
  onFetchUserManual: () => Promise<ReleaseFileContent | null>;
  onRebuildBinaries?: () => Promise<{ ok: boolean; catalog?: DistributionCatalog; message?: string }>;
}

const OS_ICON_MAP: Record<string, React.ComponentType<{ className?: string }>> = {
  windows: Monitor,
  macos: Laptop,
  linux: Terminal,
  android: Smartphone,
  ios: Smartphone,
  portable: Box,
};

export const DesktopReleasesHub: React.FC<DesktopReleasesHubProps> = ({
  mode,
  catalog: initialCatalog,
  onFetchReleaseFile,
  onFetchUserManual,
  onRebuildBinaries,
}) => {
  const isSecurity = mode === 'security';
  const accentBtn = isSecurity
    ? 'bg-orange-500 text-zinc-950 hover:bg-orange-400'
    : 'bg-red-600 text-white hover:bg-red-500';
  const accentText = isSecurity ? 'text-orange-400' : 'text-red-400';

  const [catalog, setCatalog] = useState<DistributionCatalog | null>(initialCatalog);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [busyPath, setBusyPath] = useState<string | null>(null);
  const [isRebuilding, setIsRebuilding] = useState(false);
  const [rebuildNotice, setRebuildNotice] = useState<{ ok: boolean; text: string } | null>(null);
  const [inspectedFile, setInspectedFile] = useState<ReleaseFileContent | null>(null);
  const [manualDoc, setManualDoc] = useState<ReleaseFileContent | null>(null);
  const [manualOpen, setManualOpen] = useState(false);

  useEffect(() => {
    if (initialCatalog) {
      setCatalog(initialCatalog);
    }
  }, [initialCatalog]);

  const copyText = async (id: string, text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedId(id);
      setTimeout(() => setCopiedId(null), 1800);
    } catch {
      // Clipboard write unavailable in restricted contexts
    }
  };

  const handleDownloadBinary = (relPath: string, filename?: string) => {
    const downloadUrl = appUrl(`/api/releases/download?path=${encodeURIComponent(relPath)}`);
    const a = document.createElement('a');
    a.href = downloadUrl;
    if (filename) a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
  };

  const triggerTextDownload = (filename: string, content: string) => {
    const blob = new Blob([content], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  const handleInspectFile = async (relPath: string) => {
    setBusyPath(relPath);
    try {
      const res = await onFetchReleaseFile(relPath);
      if (res) {
        setInspectedFile(res);
      }
    } finally {
      setBusyPath(null);
    }
  };

  const handleOpenManual = async (downloadImmediately: boolean) => {
    setBusyPath('manual');
    try {
      const res = manualDoc || (await onFetchUserManual());
      if (res) {
        setManualDoc(res);
        setManualOpen(true);
        if (downloadImmediately) {
          triggerTextDownload('BLACK-TIGER-USER-MANUAL.md', res.content);
        }
      }
    } finally {
      setBusyPath(null);
    }
  };

  const handleRebuild = async () => {
    if (!onRebuildBinaries) return;
    setIsRebuilding(true);
    setRebuildNotice({
      ok: true,
      text: 'Building packages for Windows, macOS, Linux, Android, and Portable archives...',
    });
    try {
      const res = await onRebuildBinaries();
      if (res.catalog) {
        setCatalog(res.catalog);
      }
      setRebuildNotice({
        ok: res.ok,
        text: res.message || (res.ok ? 'All OS distribution packages rebuilt cleanly.' : 'Package rebuild failed.'),
      });
    } finally {
      setIsRebuilding(false);
    }
  };

  const publicUrl = catalog?.publicRepoUrl || 'https://github.com/biswakosh/BlackTiger';
  const releasesUrl = catalog?.releasesUrl || 'https://github.com/biswakosh/BlackTiger/releases';
  const cloneCmd = catalog?.cloneCommand || 'git clone https://github.com/biswakosh/BlackTiger.git';
  const platforms: OsReleaseTarget[] = catalog?.platforms || [];

  const getPrimaryActionLabel = (osId: string) => {
    switch (osId) {
      case 'windows':
        return 'Download Setup (.exe)';
      case 'android':
        return 'Download Package (.apk)';
      case 'linux':
        return 'Download AppImage';
      case 'macos':
        return 'Download Disk Image (.dmg)';
      case 'ios':
        return 'Download iOS Script (.sh)';
      default:
        return 'Download Portable (.zip)';
    }
  };

  return (
    <div className="space-y-6 min-w-0">
      {/* Header & Summary */}
      <section className="rounded-xl border border-zinc-800/80 bg-[#0d1017] p-5 space-y-5">
        <div className="flex flex-col xl:flex-row xl:items-center justify-between gap-4">
          <div className="space-y-1.5 min-w-0 flex-1 max-w-2xl">
            <div className="flex items-center gap-2 text-xs font-mono text-zinc-400">
              <span className={`font-semibold ${accentText}`}>BLACK TIGER v{catalog?.version || '4.0.0'}</span>
              <span>·</span>
              <span>Distribution &amp; Packaging Hub</span>
            </div>
            <h2 className="font-display text-xl font-bold text-white tracking-tight">
              OS Apps, Standalone Packages &amp; CLI Launchers
            </h2>
            <p className="text-xs text-zinc-400 leading-relaxed">
              Download prebuilt distribution packages, native setup scripts, and terminal shells for Windows, macOS,
              Linux, Android, iOS, and Docker deployments.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2 shrink-0">
            {onRebuildBinaries && (
              <button
                type="button"
                disabled={isRebuilding}
                onClick={() => void handleRebuild()}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold whitespace-nowrap shrink-0 cursor-pointer disabled:opacity-50 transition-colors ${accentBtn}`}
              >
                <RefreshCw className={`w-3.5 h-3.5 ${isRebuilding ? 'animate-spin' : ''}`} />
                <span>{isRebuilding ? 'Building Packages...' : 'Rebuild All Packages'}</span>
              </button>
            )}

            <button
              type="button"
              disabled={busyPath !== null}
              onClick={() => void handleOpenManual(true)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-800 bg-[#090b10] px-3 py-2 text-xs font-medium text-zinc-200 hover:border-zinc-700 hover:text-white whitespace-nowrap shrink-0 cursor-pointer"
            >
              <BookOpen className="w-3.5 h-3.5 text-zinc-400" />
              <span>User Manual</span>
            </button>

            <a
              href={releasesUrl}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-800 bg-[#090b10] px-3 py-2 text-xs font-medium text-zinc-200 hover:border-zinc-700 hover:text-white whitespace-nowrap shrink-0"
            >
              <GitBranch className="w-3.5 h-3.5 text-zinc-400" />
              <span>GitHub Releases</span>
              <ExternalLink className="w-3 h-3 text-zinc-500" />
            </a>
          </div>
        </div>

        {rebuildNotice && (
          <div
            className={`flex items-center justify-between gap-3 rounded-lg border px-3.5 py-2.5 text-xs ${
              rebuildNotice.ok
                ? 'border-emerald-500/30 bg-emerald-950/20 text-emerald-300'
                : 'border-amber-500/30 bg-amber-950/20 text-amber-300'
            }`}
          >
            <div className="flex items-center gap-2 min-w-0">
              <CheckCircle2 className="w-4 h-4 shrink-0" />
              <span className="truncate">{rebuildNotice.text}</span>
            </div>
            <button
              type="button"
              onClick={() => setRebuildNotice(null)}
              className="text-zinc-400 hover:text-white cursor-pointer shrink-0"
              aria-label="Dismiss status"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
        )}

        {/* Highlights Strip */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 pt-4 border-t border-zinc-800/70 text-xs">
          <div className="flex items-start gap-2.5">
            <ShieldCheck className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
            <div>
              <div className="font-semibold text-white">Verified SHA-256 Artifacts</div>
              <div className="text-[11px] text-zinc-400 mt-0.5 tabular-nums">
                {catalog?.readyBinariesCount ?? platforms.length} of {catalog?.platformCount ?? 6} targets packaged cleanly
              </div>
            </div>
          </div>

          <div className="flex items-start gap-2.5">
            <Cpu className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
            <div>
              <div className="font-semibold text-white">Automated Toolchain Setup</div>
              <div className="text-[11px] text-zinc-400 mt-0.5">
                Provisioning scripts configure Python 3.12, Node.js 20, and scanners
              </div>
            </div>
          </div>

          <div className="flex items-start gap-2.5">
            <HardDrive className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
            <div>
              <div className="font-semibold text-white">Offline Local Runtime</div>
              <div className="text-[11px] text-zinc-400 mt-0.5">
                Self-contained SQLite persistence, CLI shells, and Electron desktop config
              </div>
            </div>
          </div>
        </div>

        {/* Source Clone & Manual Links */}
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3 pt-3 border-t border-zinc-800/70 text-xs">
          <div className="flex items-center justify-between gap-3 rounded-lg border border-zinc-800 bg-[#090b10] px-3 py-2 font-mono flex-1 min-w-0">
            <span className="text-zinc-300 truncate">{cloneCmd}</span>
            <button
              type="button"
              onClick={() => void copyText('clone', cloneCmd)}
              className="inline-flex items-center gap-1 text-[11px] text-zinc-400 hover:text-white cursor-pointer whitespace-nowrap shrink-0"
            >
              {copiedId === 'clone' ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
              <span>{copiedId === 'clone' ? 'Copied' : 'Copy'}</span>
            </button>
          </div>

          <div className="flex items-center gap-4 text-[11px] text-zinc-400 shrink-0">
            <a href={publicUrl} target="_blank" rel="noreferrer" className="hover:text-white inline-flex items-center gap-1">
              <span>Repository</span>
              <ExternalLink className="w-3 h-3" />
            </a>
            <button
              type="button"
              onClick={() => void handleOpenManual(false)}
              className={`font-medium cursor-pointer hover:underline ${accentText}`}
            >
              {manualOpen ? 'Hide Manual' : 'Read User Manual'}
            </button>
          </div>
        </div>
      </section>

      {/* Primary OS Installers Grid */}
      <section className="space-y-3">
        <div className="flex items-center justify-between gap-3">
          <div>
            <h3 className="font-display text-base font-bold text-white">Target Operating Systems</h3>
            <p className="text-xs text-zinc-400">
              Select your platform to download the standalone bundle, inspect installer scripts, or copy setup commands.
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
          {platforms.map((os) => {
            const Icon = OS_ICON_MAP[os.id] || Monitor;
            const primaryBinMeta = os.primaryBinaryMeta;
            const primaryBinPath = os.primaryBinaryPath || os.installerScriptPath;
            const isBinReady = primaryBinMeta?.exists ?? false;
            const binSize = primaryBinMeta?.formattedSize || 'Ready';
            const binSha = primaryBinMeta?.sha256 ? primaryBinMeta.sha256.slice(0, 16) : '';

            return (
              <article
                key={os.id}
                className="rounded-xl border border-zinc-800/80 bg-[#0d1017] p-5 flex flex-col justify-between gap-4 hover:border-zinc-700/80 transition-colors"
              >
                <div className="space-y-4">
                  {/* Card Header */}
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex items-center gap-3 min-w-0">
                      <div className="w-10 h-10 rounded-lg border border-zinc-800 bg-[#090b10] flex items-center justify-center shrink-0">
                        <Icon className={`w-5 h-5 ${accentText}`} />
                      </div>
                      <div className="min-w-0">
                        <h4 className="font-display text-sm font-bold text-white truncate">{os.name}</h4>
                        <p className="text-[11px] font-mono text-zinc-400 truncate">{os.targets}</p>
                      </div>
                    </div>

                    <div className="flex items-center gap-1.5 text-[11px] font-mono shrink-0 tabular-nums">
                      <span
                        className={`w-1.5 h-1.5 rounded-full ${isBinReady ? 'bg-emerald-400' : 'bg-amber-400'}`}
                      />
                      <span className={isBinReady ? 'text-emerald-400' : 'text-amber-300'}>
                        {isBinReady ? `${binSize} · Ready` : 'Script Ready'}
                      </span>
                    </div>
                  </div>

                  {/* Description */}
                  <p className="text-xs text-zinc-300 leading-relaxed">{os.notes}</p>

                  {/* Metadata & Checksum Block (hairline rows, no nested boxes) */}
                  <div className="border-y border-zinc-800/70 py-3 space-y-2 text-xs">
                    <div className="flex items-center justify-between gap-3 font-mono text-[11px]">
                      <span className="text-zinc-500 shrink-0">Artifact</span>
                      <span className="text-zinc-200 truncate">{os.releaseArtifactName}</span>
                    </div>

                    {binSha && (
                      <div className="flex items-center justify-between gap-3 font-mono text-[11px]">
                        <span className="text-zinc-500 shrink-0">SHA-256</span>
                        <div className="flex items-center gap-1.5 min-w-0">
                          <span className="text-zinc-400 truncate tabular-nums">{binSha}…</span>
                          <button
                            type="button"
                            onClick={() => void copyText(`sha-${os.id}`, primaryBinMeta?.sha256 || '')}
                            className="text-zinc-400 hover:text-white cursor-pointer shrink-0"
                            title="Copy full SHA-256 checksum"
                          >
                            {copiedId === `sha-${os.id}` ? (
                              <Check className="w-3 h-3 text-emerald-400" />
                            ) : (
                              <Copy className="w-3 h-3" />
                            )}
                          </button>
                        </div>
                      </div>
                    )}

                    <div className="flex items-center justify-between gap-3 font-mono text-[11px] pt-1">
                      <span className="text-zinc-500 shrink-0">Setup</span>
                      <div className="flex items-center gap-2 min-w-0">
                        <span className="text-emerald-300 truncate">{os.quickCommand}</span>
                        <button
                          type="button"
                          onClick={() => void copyText(`cmd-${os.id}`, os.quickCommand)}
                          className="text-zinc-400 hover:text-white cursor-pointer shrink-0"
                          title="Copy setup command"
                        >
                          {copiedId === `cmd-${os.id}` ? (
                            <Check className="w-3 h-3 text-emerald-400" />
                          ) : (
                            <Copy className="w-3 h-3" />
                          )}
                        </button>
                      </div>
                    </div>
                  </div>

                  {/* Included Capabilities */}
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-1.5 text-[11px] text-zinc-400">
                    {os.bundledDependencies.slice(0, 4).map((dep) => (
                      <div key={dep} className="flex items-center gap-1.5 min-w-0">
                        <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500/80 shrink-0" />
                        <span className="truncate">{dep}</span>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Files & Action Row */}
                <div className="space-y-3 pt-2 border-t border-zinc-800/70">
                  <div className="flex flex-wrap gap-1.5">
                    {os.files.map((f) => {
                      const isBinaryChip = /\.(exe|dmg|appimage|deb|apk|zip|ico)$/i.test(f.filename);
                      return (
                        <button
                          key={f.path}
                          type="button"
                          disabled={busyPath !== null || !f.exists}
                          onClick={() =>
                            isBinaryChip
                              ? handleDownloadBinary(f.path, f.filename)
                              : void handleInspectFile(f.path)
                          }
                          className="inline-flex items-center gap-1 rounded border border-zinc-800 bg-[#090b10] px-2 py-1 font-mono text-[10px] text-zinc-300 hover:border-zinc-700 hover:text-white cursor-pointer disabled:opacity-40"
                          title={isBinaryChip ? `Download ${f.filename}` : `Inspect ${f.filename}`}
                        >
                          {isBinaryChip ? (
                            <Download className="w-3 h-3 text-emerald-400" />
                          ) : (
                            <FileCode2 className="w-3 h-3 text-zinc-500" />
                          )}
                          <span>{f.filename}</span>
                        </button>
                      );
                    })}
                  </div>

                  <div className="flex flex-wrap sm:flex-nowrap items-center gap-2">
                    <button
                      type="button"
                      disabled={!isBinReady}
                      onClick={() => handleDownloadBinary(primaryBinPath, os.releaseArtifactName)}
                      className={`flex-1 inline-flex items-center justify-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold whitespace-nowrap cursor-pointer disabled:opacity-45 transition-colors ${accentBtn}`}
                    >
                      <Download className="w-3.5 h-3.5 shrink-0" />
                      <span>{getPrimaryActionLabel(os.id)}</span>
                    </button>

                    {os.secondaryBinaryPath && os.secondaryBinaryMeta?.exists && (
                      <button
                        type="button"
                        onClick={() =>
                          handleDownloadBinary(
                            os.secondaryBinaryPath || '',
                            os.secondaryBinaryMeta?.filename || undefined
                          )
                        }
                        className="inline-flex items-center justify-center gap-1 rounded-lg border border-zinc-800 bg-[#090b10] px-3 py-2 text-xs font-medium text-zinc-200 hover:border-zinc-700 hover:text-white whitespace-nowrap shrink-0 cursor-pointer"
                      >
                        <Download className="w-3.5 h-3.5" />
                        <span>
                          {os.id === 'windows'
                            ? 'Portable (.exe)'
                            : os.id === 'linux'
                              ? 'Debian (.deb)'
                              : 'Setup (.py)'}
                        </span>
                      </button>
                    )}

                    <button
                      type="button"
                      disabled={busyPath !== null || !os.fileMeta.exists}
                      onClick={() => handleDownloadBinary(os.installerScriptPath, os.fileMeta.filename)}
                      className="inline-flex items-center justify-center gap-1 rounded-lg border border-zinc-800 bg-[#090b10] px-3 py-2 text-xs font-medium text-zinc-200 hover:border-zinc-700 hover:text-white whitespace-nowrap shrink-0 cursor-pointer disabled:opacity-40"
                    >
                      <Download className="w-3.5 h-3.5" />
                      <span>Script</span>
                    </button>

                    <button
                      type="button"
                      disabled={busyPath !== null || !os.fileMeta.exists}
                      onClick={() => void handleInspectFile(os.installerScriptPath)}
                      className="inline-flex items-center justify-center rounded-lg border border-zinc-800 bg-[#090b10] px-3 py-2 text-xs font-medium text-zinc-300 hover:border-zinc-700 hover:text-white whitespace-nowrap shrink-0 cursor-pointer disabled:opacity-40"
                    >
                      Inspect
                    </button>
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      </section>

      {/* Command Shells */}
      <section className="rounded-xl border border-zinc-800/80 bg-[#0d1017] p-5 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h3 className="font-display text-base font-bold text-white">Native CLI Launchers</h3>
            <p className="text-xs text-zinc-400">
              Direct interactive command-line wrappers for PowerShell, Bash, macOS Terminal, Android Termux, and Python 3.
            </p>
          </div>
          <button
            type="button"
            onClick={() =>
              handleDownloadBinary('release-artifacts/portable/blacktiger_shell.py', 'blacktiger_shell.py')
            }
            className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-800 bg-[#090b10] px-3 py-2 text-xs font-medium text-zinc-200 hover:border-zinc-700 hover:text-white whitespace-nowrap shrink-0 cursor-pointer"
          >
            <Download className="w-3.5 h-3.5" />
            <span>Universal Python Shell</span>
          </button>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3.5">
          {(catalog?.commandShells || []).map((sh) => (
            <div
              key={`${sh.os}-${sh.filename}-${sh.title}`}
              className="rounded-lg border border-zinc-800/80 bg-[#090b10] p-3.5 flex flex-col justify-between gap-3"
            >
              <div className="space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <div className="min-w-0">
                    <div className="text-[10px] font-mono uppercase text-zinc-500 font-semibold">{sh.os}</div>
                    <div className="font-semibold text-white text-xs truncate">{sh.title}</div>
                  </div>
                  <span className="text-[10px] font-mono text-emerald-400 tabular-nums shrink-0">
                    {sh.meta?.formattedSize || 'Ready'}
                  </span>
                </div>

                <div className="flex items-center justify-between gap-2 border-t border-zinc-800/70 pt-2 font-mono text-[10px]">
                  <span className="text-emerald-300 truncate">{sh.launchCommand}</span>
                  <button
                    type="button"
                    onClick={() => void copyText(`sh-${sh.os}-${sh.filename}`, sh.launchCommand)}
                    className="text-zinc-400 hover:text-white cursor-pointer shrink-0"
                    title="Copy command"
                  >
                    {copiedId === `sh-${sh.os}-${sh.filename}` ? (
                      <Check className="w-3 h-3 text-emerald-400" />
                    ) : (
                      <Copy className="w-3 h-3" />
                    )}
                  </button>
                </div>
              </div>

              <div className="flex items-center gap-2 pt-1 border-t border-zinc-800/70">
                <button
                  type="button"
                  disabled={!sh.meta?.exists}
                  onClick={() => handleDownloadBinary(sh.path, sh.filename)}
                  className="flex-1 inline-flex items-center justify-center gap-1 rounded border border-zinc-800 bg-[#0d1017] px-2.5 py-1.5 text-[11px] font-medium text-zinc-200 hover:border-zinc-700 hover:text-white cursor-pointer disabled:opacity-40"
                >
                  <Download className="w-3 h-3" />
                  <span>Download</span>
                </button>
                <button
                  type="button"
                  disabled={busyPath !== null || !sh.meta?.exists}
                  onClick={() => void handleInspectFile(sh.path)}
                  className="inline-flex items-center justify-center gap-1 rounded border border-zinc-800 bg-[#0d1017] px-2.5 py-1.5 text-[11px] text-zinc-300 hover:border-zinc-700 hover:text-white cursor-pointer disabled:opacity-40"
                >
                  <FileCode2 className="w-3 h-3 text-zinc-400" />
                  <span>Inspect</span>
                </button>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Electron Desktop Templates */}
      {catalog?.electronFiles && catalog.electronFiles.length > 0 && (
        <section className="rounded-xl border border-zinc-800/80 bg-[#0d1017] p-5 space-y-3">
          <div>
            <h3 className="font-display text-base font-bold text-white">Electron Desktop Wrapper</h3>
            <p className="text-xs text-zinc-400">
              Cross-platform native desktop shell configuration files for Windows, macOS, and Linux builds.
            </p>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
            {catalog.electronFiles.map((ef) => (
              <div
                key={ef.path}
                className="rounded-lg border border-zinc-800/80 bg-[#090b10] p-3 flex items-center justify-between gap-2"
              >
                <div className="min-w-0">
                  <div className="font-mono font-semibold text-white truncate">{ef.filename}</div>
                  <div className="font-mono text-[10px] text-zinc-400 truncate tabular-nums">
                    {ef.formattedSize || `${ef.bytes} B`} · {ef.sha256 ? ef.sha256.slice(0, 8) : ''}
                  </div>
                </div>
                <div className="flex items-center gap-1.5 shrink-0">
                  <button
                    type="button"
                    disabled={!ef.exists}
                    onClick={() => void handleInspectFile(ef.path)}
                    className="rounded border border-zinc-800 bg-[#0d1017] px-2 py-1 text-[10px] text-zinc-200 hover:border-zinc-700 hover:text-white cursor-pointer disabled:opacity-40"
                  >
                    View
                  </button>
                  <button
                    type="button"
                    disabled={!ef.exists}
                    onClick={() => handleDownloadBinary(ef.path, ef.filename)}
                    className="rounded border border-zinc-800 bg-[#0d1017] p-1 text-zinc-200 hover:border-zinc-700 hover:text-white cursor-pointer disabled:opacity-40"
                    title={`Download ${ef.filename}`}
                  >
                    <Download className="w-3 h-3" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* File Inspector Panel */}
      {inspectedFile && (
        <section className="rounded-xl border border-zinc-700 bg-[#090b10] p-5 space-y-3">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div className="min-w-0">
              <div className="font-mono text-xs font-bold text-white truncate">{inspectedFile.path}</div>
              <div className="font-mono text-[11px] text-zinc-400 tabular-nums truncate">
                {inspectedFile.bytes} bytes · SHA-256: {inspectedFile.sha256}
              </div>
            </div>
            <div className="flex flex-wrap gap-2 shrink-0">
              <button
                type="button"
                onClick={() => void copyText('inspected', inspectedFile.content)}
                className="inline-flex items-center gap-1 rounded-lg border border-zinc-800 bg-[#0d1017] px-3 py-1.5 text-xs text-zinc-200 hover:text-white cursor-pointer"
              >
                <Copy className="w-3.5 h-3.5" />
                <span>{copiedId === 'inspected' ? 'Copied' : 'Copy Source'}</span>
              </button>
              <button
                type="button"
                onClick={() => triggerTextDownload(inspectedFile.filename, inspectedFile.content)}
                className={`inline-flex items-center gap-1 rounded-lg px-3 py-1.5 text-xs font-semibold cursor-pointer ${accentBtn}`}
              >
                <Download className="w-3.5 h-3.5" />
                <span>Download</span>
              </button>
              <button
                type="button"
                onClick={() => setInspectedFile(null)}
                className="rounded-lg border border-zinc-800 bg-[#0d1017] px-3 py-1.5 text-xs text-zinc-400 hover:text-white cursor-pointer"
              >
                Close
              </button>
            </div>
          </div>
          <pre className="rounded-lg border border-zinc-800 bg-[#05060a] p-4 font-mono text-[11px] text-zinc-200 overflow-x-auto max-h-96 whitespace-pre">
            {inspectedFile.content}
          </pre>
        </section>
      )}

      {/* User Manual Reader */}
      <section className="rounded-xl border border-zinc-800/80 bg-[#0d1017] p-5 space-y-3">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <BookOpen className={`w-5 h-5 shrink-0 ${accentText}`} />
            <div>
              <h3 className="font-display text-base font-bold text-white">Deployment &amp; User Manual</h3>
              <p className="text-xs text-zinc-400">
                Complete installation walkthrough, CLI reference, and offline PWA setup guide.
              </p>
            </div>
          </div>
          <div className="flex flex-wrap gap-2 shrink-0">
            <button
              type="button"
              onClick={() => {
                if (manualOpen) {
                  setManualOpen(false);
                } else {
                  void handleOpenManual(false);
                }
              }}
              className="rounded-lg border border-zinc-800 bg-[#090b10] px-3 py-1.5 text-xs font-medium text-zinc-200 hover:border-zinc-700 hover:text-white whitespace-nowrap cursor-pointer"
            >
              {manualOpen ? 'Collapse Manual' : 'Read Online'}
            </button>
            <button
              type="button"
              onClick={() => void handleOpenManual(true)}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold whitespace-nowrap cursor-pointer ${accentBtn}`}
            >
              <Download className="w-3.5 h-3.5" />
              <span>Download (.md)</span>
            </button>
          </div>
        </div>

        {manualOpen && manualDoc && (
          <pre className="rounded-lg border border-zinc-800 bg-[#06080d] p-4 font-mono text-[11px] text-zinc-200 overflow-x-auto max-h-[28rem] whitespace-pre-wrap leading-relaxed">
            {manualDoc.content}
          </pre>
        )}
      </section>
    </div>
  );
};
