import React from 'react';
import { WifiOff } from 'lucide-react';
import { useOnlineStatus } from '../hooks/useOnlineStatus';

interface OfflineIndicatorProps {
  offlineCached?: boolean;
  queuedCount?: number;
}

export const OfflineIndicator: React.FC<OfflineIndicatorProps> = ({
  offlineCached = false,
  queuedCount = 0,
}) => {
  const isOnline = useOnlineStatus();

  if (isOnline && !offlineCached) return null;

  return (
    <div className="fixed bottom-4 left-4 z-50 flex items-center gap-2 rounded-lg border border-amber-500/40 bg-amber-950/95 px-3 py-1.5 text-xs font-medium text-amber-200 shadow-lg backdrop-blur-sm">
      <WifiOff className="w-3.5 h-3.5 text-amber-400 shrink-0" />
      <span>
        Offline Mode — Cached workspace &amp; local tools active
        {queuedCount > 0 ? ` · ${queuedCount} queued for sync` : ''}
      </span>
    </div>
  );
};
