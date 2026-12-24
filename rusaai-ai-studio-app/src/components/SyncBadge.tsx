import React from 'react';
import {AlertCircle, Check, Clock, Loader2, RefreshCw} from 'lucide-react';
import type {SyncItemState} from '../types/rusa';

interface SyncBadgeProps {
  state?: SyncItemState;
  errorText?: string;
  onRetry?: () => void;
}

export const SyncBadge: React.FC<SyncBadgeProps> = ({
  state,
  errorText,
  onRetry,
}) => {
  if (!state || state === 'local') {
    return (
      <span className="inline-flex items-center gap-1.5 text-[12px] text-rusa-text-2">
        <Clock className="h-3.5 w-3.5 shrink-0" strokeWidth={1.75} />
        <span>Lokal sementara</span>
      </span>
    );
  }

  if (state === 'saved') {
    return (
      <span className="inline-flex items-center gap-1.5 text-[12px] text-rusa-accent">
        <Check className="h-3.5 w-3.5 shrink-0" strokeWidth={1.75} />
        <span>Tersimpan</span>
      </span>
    );
  }

  if (state === 'syncing') {
    return (
      <span className="inline-flex items-center gap-1.5 text-[12px] text-rusa-text-2">
        <Loader2
          className="h-3.5 w-3.5 shrink-0 animate-spin motion-reduce:animate-none"
          strokeWidth={1.75}
        />
        <span>Menyinkronkan…</span>
      </span>
    );
  }

  if (state === 'pending') {
    return (
      <span className="inline-flex items-center gap-1.5 text-[12px] text-rusa-text-2">
        <Clock className="h-3.5 w-3.5 shrink-0" strokeWidth={1.75} />
        <span>Menunggu online</span>
      </span>
    );
  }

  return (
    <span className="inline-flex flex-wrap items-center gap-2 text-[12px] text-rusa-accent">
      <span className="inline-flex items-center gap-1.5 break-words">
        <AlertCircle className="h-3.5 w-3.5 shrink-0" strokeWidth={1.75} />
        <span>{errorText || 'Gagal sinkronisasi'}</span>
      </span>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="inline-flex min-h-[48px] md:min-h-[44px] items-center gap-1.5 rounded-[12px] border border-rusa-accent bg-rusa-bg px-3 text-[12px] font-medium text-rusa-accent hover:opacity-90 rusa-press rusa-transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-rusa-accent"
        >
          <RefreshCw className="h-3.5 w-3.5 shrink-0" strokeWidth={1.75} />
          <span>Coba Lagi</span>
        </button>
      )}
    </span>
  );
};
