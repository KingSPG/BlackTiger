export type OperationalMode = 'security' | 'hacking';

export type OperatorRole = 'admin' | 'analyst' | 'researcher' | 'auditor';

export type Severity = 'critical' | 'high' | 'medium' | 'low';

export type ConfidenceLevel = 'confirmed' | 'suspected' | 'hypothesis';

export type FindingStatus = 'open' | 'investigating' | 'fix_pending' | 'resolved';

export type RiskClassification =
  | 'read_only'
  | 'passive_check'
  | 'active_authorized'
  | 'state_changing';

export type PlanStatus =
  | 'pending_approval'
  | 'approved'
  | 'applied'
  | 'rolled_back'
  | 'rejected';

export type JobStatus =
  | 'queued'
  | 'running'
  | 'completed'
  | 'failed'
  | 'cancelled'
  | 'awaiting_approval';

export interface OperatorSession {
  token: string;
  username: string;
  displayName: string;
  role: OperatorRole;
  mfaVerified: boolean;
  expiresAt: string;
}

export interface DeviceRecord {
  id: string;
  hostname: string;
  osName: string;
  osRelease: string;
  arch: string;
  cpuModel: string;
  cpuCores: number;
  memoryTotalGb: number;
  memoryUsedGb: number;
  agentVersion: string;
  enrollmentStatus: 'enrolled' | 'pending' | 'revoked';
  lastHeartbeat: string;
  isLocalHost: boolean;
}

export interface AssetRecord {
  id: string;
  name: string;
  type: 'host' | 'web' | 'api' | 'network' | 'cloud' | 'binary' | 'container';
  target: string;
  environment: 'production' | 'staging' | 'lab';
  owner: string;
  riskScore: number;
  status: 'monitored' | 'at_risk' | 'isolated' | 'archived';
  lastScannedAt: string | null;
  tags: string[];
}

export interface ScopeRecord {
  id: string;
  name: string;
  targets: string[];
  permittedMethods: string[];
  intensityLimit: 'passive' | 'standard_read' | 'authorized_active';
  rateLimitRpm: number;
  validFrom: string;
  validUntil: string;
  ownerApproval: string;
  status: 'active' | 'expired' | 'revoked';
  readOnlyDefault: boolean;
}

export interface EvidenceItem {
  source: string;
  observedAt: string;
  summary: string;
  rawSnippet?: string;
}

export interface FindingRecord {
  id: string;
  title: string;
  severity: Severity;
  confidence: ConfidenceLevel;
  category: string;
  assetId: string;
  assetTarget: string;
  sourceMode: OperationalMode;
  status: FindingStatus;
  description: string;
  whyItMatters: string;
  evidence: EvidenceItem[];
  recommendedFix: string;
  detectedAt: string;
  updatedAt: string;
}

export interface RemediationStep {
  order: number;
  title: string;
  detail: string;
  commandPreview?: string;
}

export interface RemediationPlanRecord {
  id: string;
  findingId: string;
  title: string;
  impactSummary: string;
  rebootRequired: boolean;
  backupStrategy: string;
  rollbackSteps: string[];
  steps: RemediationStep[];
  verificationCheck: string;
  status: PlanStatus;
  requestedBy: string;
  approvedBy: string | null;
  createdAt: string;
  appliedAt: string | null;
  verificationResult: string | null;
}

export interface JobRecord {
  id: string;
  command: string;
  toolId: string;
  mode: OperationalMode;
  target: string;
  scopeId: string | null;
  status: JobStatus;
  progress: number;
  summary: string;
  resultData: Record<string, unknown> | null;
  createdAt: string;
  completedAt: string | null;
}

export interface AuditEventRecord {
  id: string;
  timestamp: string;
  actor: string;
  role: OperatorRole;
  mode: OperationalMode;
  action: string;
  resourceType: string;
  resourceId: string;
  outcome: 'success' | 'blocked' | 'failed' | 'pending';
  details: string;
}

export interface ToolDefinition {
  id: string;
  name: string;
  description: string;
  modes: Array<OperationalMode>;
  platforms: string[];
  requiredPermissions: OperatorRole[];
  requiresAuthorizationScope: boolean;
  riskClassification: RiskClassification;
  requiresApproval: boolean;
  timeoutMs: number;
  auditRequired: boolean;
  btclExamples: string[];
}

export interface PluginRecord {
  id: string;
  name: string;
  category: string;
  version: string;
  description: string;
  platforms: string[];
  enabled: boolean;
  btclCommands: string[];
  verificationStatus: 'verified' | 'sandboxed' | 'experimental';
}

export interface ReportRecord {
  id: string;
  title: string;
  mode: OperationalMode;
  format: 'html' | 'markdown' | 'json';
  createdBy: string;
  createdAt: string;
  findingsCount: number;
  criticalCount: number;
  content: string;
}

export interface AiMessageRecord {
  id: string;
  mode: OperationalMode;
  role: 'user' | 'assistant' | 'system';
  content: string;
  model: string;
  toolCalls?: Array<{
    toolId: string;
    status: 'executed' | 'blocked' | 'awaiting_approval';
    summary: string;
  }>;
  structuredCard?: {
    title: string;
    counts?: { critical: number; high: number; medium: number; low: number };
    confidenceNote?: string;
    reportId?: string;
    planId?: string;
  };
  createdAt: string;
}

export interface SystemHealthSnapshot {
  capturedAt: string;
  hostname: string;
  platform: string;
  osRelease: string;
  kernelVersion: string;
  arch: string;
  uptimeSeconds: number;
  cpuModel: string;
  cpuCores: number;
  loadAverage: number[];
  memoryTotalBytes: number;
  memoryFreeBytes: number;
  memoryUsedBytes: number;
  memoryUsagePct: number;
  diskTotalBytes?: number;
  diskFreeBytes?: number;
  diskUsedBytes?: number;
  networkInterfaces: Array<{
    name: string;
    family: string;
    address: string;
    internal: boolean;
  }>;
  nodeVersion: string;
  envHardeningChecks: Array<{
    check: string;
    status: 'pass' | 'warn' | 'fail';
    detail: string;
  }>;
  workspaceChecks: Array<{
    check: string;
    status: 'pass' | 'warn' | 'fail';
    detail: string;
  }>;
}

export interface ToolchainEnvironment {
  os: string;
  osFamily: 'linux' | 'windows' | 'macos' | string;
  arch: string;
  pythonVersion: string;
  preferredInstaller: string;
  packageManagersFound: string[];
}

export interface ToolchainCatalogItem {
  id: string;
  name: string;
  binary: string;
  versionFlag: string;
  category: string;
  license: string;
  repoUrl: string;
  tasks: string[];
  modes: OperationalMode[];
  purpose: string;
  pythonBridgeTool: string;
  installCommands: Record<string, string>;
  installed: boolean;
  binaryPath: string | null;
  detectedVersion: string | null;
  recommendedInstallCommand: string;
  adapterStatus: 'connected' | 'install_ready';
}

export interface ToolchainInventory {
  environment: ToolchainEnvironment;
  installedCount: number;
  totalCatalogCount: number;
  tools: ToolchainCatalogItem[];
}

export interface ToolchainRecommendationItem {
  id: string;
  name: string;
  binary: string;
  category: string;
  license: string;
  repoUrl: string;
  purpose: string;
  pythonBridgeTool: string;
  installed: boolean;
  detectedVersion: string | null;
  installCommand: string;
  allInstallCommands: Record<string, string>;
}

export interface ToolchainRecommendationResult {
  taskQuery: string;
  targetOsKey: string;
  environment: ToolchainEnvironment;
  recommendations: ToolchainRecommendationItem[];
}

export interface ToolchainInstallPlan {
  planId: string;
  toolId: string;
  name: string;
  binary: string;
  installedLocally: boolean;
  detectedVersion: string | null;
  targetOsKey: string;
  recommendedCommand: string;
  allInstallCommands: Record<string, string>;
  pythonBridgeTool: string;
  requiresHumanApproval: boolean;
  repoUrl: string;
  license: string;
  integrationNote: string;
}

export interface AttachedToolRecord {
  id: string;
  name: string;
  sourceType: string;
  sourceUrl: string;
  binaryOrEntry: string;
  localPath: string;
  category: string;
  installStatus: string;
  defaultArgs: string;
  description: string;
  metadata: Record<string, unknown>;
  createdAt: string;
  lastRunAt: string | null;
}

export interface AiProviderPreset {
  providerType: string;
  company: string;
  defaultBaseUrl: string;
  defaultModel: string;
  suggestedModels: string[];
  requiresUserCredential: boolean;
  notes: string;
}

export interface AiProviderRecord {
  id: string;
  name: string;
  providerType: string;
  baseUrl: string;
  modelName: string;
  hasCredential: boolean;
  maskedKey: string;
  isActive: boolean;
  createdAt: string;
  lastVerifiedAt: string | null;
}

export interface LanguageBinaryStatus {
  binary: string;
  installed: boolean;
  path: string | null;
  version: string | null;
}

export interface LanguageToolchainEntry {
  id: string;
  name: string;
  tier: string;
  binaries: LanguageBinaryStatus[];
  ready: boolean;
  activeBinary: string;
  detectedVersion: string | null;
  supportsCompileInspect: boolean;
  notes: string;
  installCommands: Record<string, string>;
}

export interface LanguageMatrix {
  hostOs: string;
  arch: string;
  readyCount: number;
  totalCount: number;
  languages: LanguageToolchainEntry[];
}

export interface PlatformSettings {
  readOnlyDefault: boolean;
  strictScopeEnforcement: boolean;
  ssrfGuardEnabled: boolean;
  autoPlanOnCritical: boolean;
  dlpAutoRedact: boolean;
  autoHealWithAi?: boolean;
  offlineSyncEnabled?: boolean;
  defaultRateLimitRpm: number;
  autonomousMaxSteps: number;
  auditRetentionDays: number;
  enterpriseOrgName: string;
  complianceFrameworks: string[];
  cinematicTelemetry: boolean;
  founderName?: string;
  founderTitle?: string;
  founderEmail?: string;
  founderGithub?: string;
  founderBio?: string;
}

export interface ProvenanceReport {
  status: 'VERIFIED_ORIGINAL' | 'MODIFIED_OR_REBRAND_ALERT' | string;
  brandIntact: boolean;
  tamperFlags: string[];
  canonicalBrand: string;
  canonicalVersion: string;
  canonicalRepo: string;
  canonicalRepoUrl: string;
  instanceId: string;
  founder: {
    name: string;
    title: string;
    email: string;
    github: string;
    bio: string;
  };
  copyrightNotice: string;
  sourceMerkleRoot: string;
  verifiedFileCount: number;
  fileChecksums: Array<{ file: string; sha256: string; bytes: number }>;
  attestationSignature: string;
  authorityApiUrl: string;
  apiEndpoints: Record<string, string>;
  verifiedAt: string;
}

export interface LicenseRecord {
  id: string;
  licenseKey: string;
  holderName: string;
  holderEmail: string;
  organization: string;
  tier: string;
  instanceId: string;
  originRepo: string;
  attributionAccepted: boolean;
  signature: string;
  status: string;
  activatedAt: string;
  expiresAt: string;
}

export interface LicenseStatusResponse {
  activated: boolean;
  activeLicense: LicenseRecord | null;
  licenses: LicenseRecord[];
  instanceId: string;
  provenanceStatus: string;
  canonicalRepo: string;
}

export interface UpdatePreferences {
  upstreamRepo: string;
  branch: string;
  requirementMode:
    | 'all_updates'
    | 'security_patches_only'
    | 'stable_releases_only'
    | 'manual_consent_only'
    | string;
  requireChangelogReview: boolean;
  preserveLocalConfig: boolean;
  autoCheckOnBoot: boolean;
  authorityApiUrl: string;
  updatedAt: string;
}

export interface GithubUpdateRecord {
  id: string;
  tagOrSha: string;
  title: string;
  summary: string;
  author: string;
  category: string;
  sourceType: string;
  htmlUrl: string;
  publishedAt: string;
  consentStatus: 'pending_consent' | 'accepted' | 'deferred' | string;
  requirementMatch: string;
  userNote: string;
  respondedAt: string | null;
}

export interface UpdateStatusResponse {
  currentVersion: string;
  upstreamRepo: string;
  branch: string;
  preferences: UpdatePreferences;
  pendingCount: number;
  updates: GithubUpdateRecord[];
  checkNotes?: string;
  fetchedCount?: number;
}

export interface SecurityShieldProtectedModule {
  file: string;
  sha256: string;
  bytes: number;
  encryptedVaultMac: string;
  sealedAt: string;
}

export interface SecurityShieldReport {
  shieldStatus: 'SHIELD_ACTIVE_AND_SEALED' | 'AUTO_LOCKDOWN_TRIGGERED' | string;
  lockedDown: boolean;
  lockReasons: string[];
  tamperedModules: string[];
  canonicalIdentityHash: string;
  founderLocked: boolean;
  founderCopyProtected: boolean;
  encryptedModulesCount: number;
  verifiedModulesCount: number;
  protectedModules: SecurityShieldProtectedModule[];
  encryptionCipher: string;
  aiOriginAttestationToken: string;
  checkedAt: string;
}

export interface SelfHealingSubsystemStatus {
  id: string;
  name: string;
  status: 'healthy' | 'offline_standby' | 'degraded' | 'locked' | string;
  detail: string;
  offlineReady: boolean;
}

export interface SelfHealingIncident {
  id: string;
  subsystem: string;
  errorType: string;
  errorMessage: string;
  tracebackText: string;
  severity: Severity | string;
  status:
    | 'auto_healed_locally'
    | 'ai_repaired'
    | 'awaiting_ai_repair'
    | 'pending_offline_repair'
    | string;
  healingStrategy: string;
  resolutionSummary: string;
  aiDiagnosis: {
    diagnosis?: string;
    repairSteps?: string[];
    appliedActions?: string[];
    moduleId?: string | null;
    moduleName?: string | null;
    actionsTaken?: string[];
  };
  aiRequested: boolean;
  autoHealed: boolean;
  detectedAt: string;
  resolvedAt: string | null;
}

export interface DynamicPythonModule {
  id: string;
  name: string;
  title: string;
  category: string;
  description: string;
  sourceCode: string;
  sha256Hash: string;
  createdBy: string;
  originIncidentId: string;
  verificationStatus: string;
  enabled: boolean;
  runCount: number;
  lastResult: Record<string, unknown>;
  createdAt: string;
  updatedAt: string;
}

export interface SelfHealingWatchdogReport {
  watchdogStatus: 'HEALTHY' | 'AUTO_HEAL_STANDBY' | 'LOCKED_BY_SHIELD' | string;
  overallHealthScore: number;
  aiConnectionAvailable: boolean;
  activeAiProviderName: string;
  autoHealWithAi: boolean;
  offlineSyncEnabled: boolean;
  offlineCapable: boolean;
  openIncidentsCount: number;
  healedIncidentsCount: number;
  subsystems: SelfHealingSubsystemStatus[];
  incidents: SelfHealingIncident[];
  dynamicModules: DynamicPythonModule[];
  checkedAt: string;
}

export interface ReleaseFileMeta {
  path: string;
  filename: string;
  exists: boolean;
  bytes: number;
  formattedSize?: string;
  sha256: string;
}

export interface OsReleaseTarget {
  id: 'windows' | 'macos' | 'linux' | 'android' | 'ios' | 'portable' | string;
  name: string;
  targets: string;
  releaseArtifactName: string;
  primaryBinaryPath?: string;
  primaryBinaryMeta?: ReleaseFileMeta;
  secondaryBinaryPath?: string;
  secondaryBinaryMeta?: ReleaseFileMeta | null;
  downloadUrl?: string;
  scriptDownloadUrl?: string;
  installerScriptPath: string;
  additionalFiles: string[];
  quickCommand: string;
  buildBinaryCommand: string;
  bundledDependencies: string[];
  notes: string;
  notesBn?: string;
  fileMeta: ReleaseFileMeta;
  files: ReleaseFileMeta[];
  githubReleasesUrl: string;
}

export interface CommandShellMeta {
  os: string;
  title: string;
  filename: string;
  path: string;
  launchCommand: string;
  downloadUrl?: string;
  meta: ReleaseFileMeta;
}

export interface DistributionCatalog {
  version: string;
  publicRepo: string;
  publicRepoUrl: string;
  releasesUrl: string;
  cloneCommand: string;
  platformCount: number;
  readyBinariesCount?: number;
  allBinariesReady?: boolean;
  platforms: OsReleaseTarget[];
  commandShells?: CommandShellMeta[];
  electronFiles: ReleaseFileMeta[];
  ciWorkflow: ReleaseFileMeta;
  userManual: ReleaseFileMeta;
}

export interface ReleaseFileContent extends ReleaseFileMeta {
  content: string;
}

export interface WorkspaceOverview {
  devices: DeviceRecord[];
  assets: AssetRecord[];
  scopes: ScopeRecord[];
  findings: FindingRecord[];
  remediationPlans: RemediationPlanRecord[];
  jobs: JobRecord[];
  auditEvents: AuditEventRecord[];
  plugins: PluginRecord[];
  reports: ReportRecord[];
  tools: ToolDefinition[];
  aiMessages: AiMessageRecord[];
  latestHealth: SystemHealthSnapshot | null;
  toolchain?: ToolchainInventory;
  attachedTools?: AttachedToolRecord[];
  aiProviders?: AiProviderRecord[];
  activeAiProvider?: AiProviderRecord;
  aiProviderPresets?: AiProviderPreset[];
  languageMatrix?: LanguageMatrix;
  languageSamples?: Record<string, string>;
  settings?: PlatformSettings;
  provenance?: ProvenanceReport;
  licenseStatus?: LicenseStatusResponse;
  updateStatus?: UpdateStatusResponse;
  shield?: SecurityShieldReport;
  selfHealing?: SelfHealingWatchdogReport;
  distributionCatalog?: DistributionCatalog;
  activitySeries: Array<{
    day: string;
    scans: number;
    findings: number;
    resolved: number;
  }>;
}
