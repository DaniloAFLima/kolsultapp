import { AlertTriangle, RefreshCw } from 'lucide-react';

interface ApiErrorStateProps {
  message: string;
  onRetry: () => void;
}

export function ApiErrorState({ message, onRetry }: ApiErrorStateProps) {
  return (
    <div
      data-testid="api-error-state"
      role="alert"
      className="rounded-[10px] border border-red-200 bg-[#FFFFFF] p-6"
    >
      <div className="flex items-start gap-3">
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-red-50">
          <AlertTriangle className="h-5 w-5 text-red-700" aria-hidden="true" />
        </div>
        <div className="min-w-0 flex-1">
          <h2 className="font-heading text-base font-semibold text-[#0F172A]">
            Backend API unavailable
          </h2>
          <p className="mt-1 text-sm text-[#334155]">{message}</p>
          <p className="mt-2 text-xs text-[#475569]">
            This directory displays 100% live SQLite records from FastAPI with zero mock fallback data.
          </p>
          <button
            type="button"
            onClick={onRetry}
            data-testid="api-retry-button"
            className="mt-4 inline-flex min-h-[38px] items-center gap-2 rounded-lg bg-[#0F766E] px-4 text-xs font-semibold text-white hover:bg-[#115E59]"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Retry loading directory</span>
          </button>
        </div>
      </div>
    </div>
  );
}
