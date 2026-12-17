import type { WorkspaceOverview } from '../types/blacktiger';

const WORKSPACE_CACHE_KEY = 'blacktiger_offline_workspace_v1';
const OFFLINE_QUEUE_KEY = 'blacktiger_offline_action_queue_v1';

export interface OfflineQueuedAction {
  id: string;
  endpoint: string;
  method: 'POST' | 'PATCH';
  body: Record<string, unknown>;
  label: string;
  queuedAt: string;
}

export function saveOfflineWorkspaceCache(workspace: WorkspaceOverview): void {
  try {
    const payload = {
      cachedAt: new Date().toISOString(),
      workspace,
    };
    localStorage.setItem(WORKSPACE_CACHE_KEY, JSON.stringify(payload));
  } catch {
    // Ignore storage quota errors gracefully
  }
}

export function loadOfflineWorkspaceCache(): { cachedAt: string; workspace: WorkspaceOverview } | null {
  try {
    const raw = localStorage.getItem(WORKSPACE_CACHE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as { cachedAt?: string; workspace?: WorkspaceOverview };
    if (!parsed?.workspace) return null;
    return {
      cachedAt: parsed.cachedAt || new Date().toISOString(),
      workspace: parsed.workspace,
    };
  } catch {
    return null;
  }
}

export function getOfflineQueue(): OfflineQueuedAction[] {
  try {
    const raw = localStorage.getItem(OFFLINE_QUEUE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? (parsed as OfflineQueuedAction[]) : [];
  } catch {
    return [];
  }
}

export function enqueueOfflineAction(action: Omit<OfflineQueuedAction, 'id' | 'queuedAt'>): OfflineQueuedAction[] {
  const existing = getOfflineQueue();
  const next: OfflineQueuedAction[] = [
    ...existing,
    {
      ...action,
      id: `OFFQ-${Date.now().toString(36).toUpperCase()}`,
      queuedAt: new Date().toISOString(),
    },
  ].slice(-40);
  try {
    localStorage.setItem(OFFLINE_QUEUE_KEY, JSON.stringify(next));
  } catch {
    // Ignore storage errors
  }
  return next;
}

export function clearOfflineQueue(): void {
  try {
    localStorage.removeItem(OFFLINE_QUEUE_KEY);
  } catch {
    // Ignore storage errors
  }
}

export function setOfflineQueue(items: OfflineQueuedAction[]): void {
  try {
    localStorage.setItem(OFFLINE_QUEUE_KEY, JSON.stringify(items));
  } catch {
    // Ignore storage errors
  }
}
