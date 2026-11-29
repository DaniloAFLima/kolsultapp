import { SearchX } from 'lucide-react';
import type { DirectoryFiltersState } from '../api/types';

interface EmptyStateProps {
  regionDisplayName: string;
  activeFilterCount: number;
  filters: DirectoryFiltersState;
  onRemoveFilter: (type: string, value?: string) => void;
  onClearAll: () => void;
}

export function EmptyState({
  regionDisplayName,
  activeFilterCount,
  filters,
  onRemoveFilter,
  onClearAll,
}: EmptyStateProps) {
  const relaxActions: { label: string; onClick: () => void }[] = [];
  if (filters.min_en !== null) {
    relaxActions.push({
      label: `Remove ${filters.min_en}%+ English requirement`,
      onClick: () => onRemoveFilter('min_en'),
    });
  }
  if (filters.active) {
    relaxActions.push({
      label: 'Include career-site & broker-portal firms',
      onClick: () => onRemoveFilter('active'),
    });
  }
  if (filters.vertical.length > 0) {
    const v = filters.vertical[0];
    relaxActions.push({
      label: `Clear '${v}' vertical`,
      onClick: () => onRemoveFilter('vertical', v),
    });
  }
  if (filters.q.trim()) {
    relaxActions.push({
      label: `Clear search "${filters.q.trim()}"`,
      onClick: () => onRemoveFilter('q'),
    });
  }

  return (
    <div
      data-testid="empty-state"
      className="rounded-2xl border border-slate-200/90 bg-white px-6 py-12 text-center shadow-xs"
    >
      <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-full bg-[#F1F5F9]">
        <SearchX className="h-5 w-5 text-[#475569]" aria-hidden="true" />
      </div>
      <h2 className="mt-4 font-heading text-lg font-semibold text-[#0F172A]">
        No {regionDisplayName} firms match all {activeFilterCount} active filters
      </h2>
      <p className="mt-1 text-sm text-[#475569]">
        Try relaxing one of your constraints or reset all filters to inspect the full radar.
      </p>

      <div className="mt-5 flex flex-wrap items-center justify-center gap-2">
        {relaxActions.slice(0, 3).map((act) => (
          <button
            key={act.label}
            type="button"
            onClick={act.onClick}
            className="rounded-lg border border-[#CBD5E1] bg-[#FFFFFF] px-3.5 py-2 text-xs font-medium text-[#334155] hover:bg-[#F1F5F9]"
          >
            {act.label}
          </button>
        ))}
        <button
          type="button"
          data-testid="empty-state-reset"
          onClick={onClearAll}
          className="rounded-lg bg-[#0F766E] px-4 py-2 text-xs font-semibold text-white hover:bg-[#115E59]"
        >
          Reset all filters
        </button>
      </div>
    </div>
  );
}
