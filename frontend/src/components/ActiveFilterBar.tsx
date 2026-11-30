import { X } from 'lucide-react';
import type { DirectoryFiltersState, MetaResponse, SortOption } from '../api/types';
import { MODEL_DISPLAY_LABELS } from './modelBadgeStyles';

interface ActiveFilterBarProps {
  totalMatching: number;
  totalEligible: number;
  regionDisplayName: string;
  filters: DirectoryFiltersState;
  taxonomy: MetaResponse['taxonomy'];
  onRemoveFilter: (type: string, value?: string) => void;
  onClearAll: () => void;
  onChangeSort: (sort: SortOption) => void;
  activeFilterCount: number;
}

export function ActiveFilterBar({
  totalMatching,
  totalEligible,
  regionDisplayName,
  filters,
  taxonomy,
  onRemoveFilter,
  onClearAll,
  onChangeSort,
  activeFilterCount,
}: ActiveFilterBarProps) {
  const trustLabelMap = new Map(taxonomy.trustBadges.map((t) => [t.id, t.shortLabel]));

  const chips: { key: string; type: string; value?: string; label: string }[] = [];
  if (filters.q.trim()) {
    chips.push({ key: `q:${filters.q}`, type: 'q', label: `Search: "${filters.q.trim()}"` });
  }
  for (const m of filters.model) {
    chips.push({
      key: `model:${m}`,
      type: 'model',
      value: m,
      label: MODEL_DISPLAY_LABELS[m] ?? m,
    });
  }
  if (filters.min_en !== null) {
    chips.push({ key: `min_en:${filters.min_en}`, type: 'min_en', label: `${filters.min_en}%+ English` });
  }
  if (filters.active) {
    chips.push({ key: 'active', type: 'active', label: 'Live on Platsbanken' });
  }
  if (filters.source === 'curated_flagship') {
    chips.push({ key: 'source:curated_flagship', type: 'source', label: 'Career-site / Curated' });
  }
  if (filters.shortlist) {
    chips.push({ key: 'shortlist', type: 'shortlist', label: 'My Shortlist' });
  }
  for (const v of filters.vertical) {
    chips.push({ key: `vertical:${v}`, type: 'vertical', value: v, label: v });
  }
  for (const s of filters.seniority) {
    chips.push({ key: `seniority:${s}`, type: 'seniority', value: s, label: s });
  }
  for (const t of filters.trust) {
    chips.push({
      key: `trust:${t}`,
      type: 'trust',
      value: t,
      label: trustLabelMap.get(t) ?? t,
    });
  }

  return (
    <div className="mb-4 space-y-3">
      <div className="flex flex-col gap-2 rounded-xl border border-slate-200/90 bg-white px-4 py-3 shadow-xs sm:flex-row sm:items-center sm:justify-between">
        <p aria-live="polite" className="tabular-nums text-sm text-slate-700">
          Showing <span className="font-semibold text-slate-900">{totalMatching}</span> of{' '}
          <span className="font-semibold text-slate-900">{totalEligible}</span> verified firms in{' '}
          {regionDisplayName}
        </p>

        <div className="flex items-center gap-2">
          <label htmlFor="sort-select" className="text-xs font-medium text-slate-600">
            Sort by
          </label>
          <select
            id="sort-select"
            data-testid="sort-select"
            value={filters.sort}
            onChange={(e) => onChangeSort(e.target.value as SortOption)}
            className="h-9 rounded-lg border border-slate-300/80 bg-white px-3 text-sm text-slate-900 focus:border-[#0F766E] focus:outline-none"
          >
            <option value="active_roles_desc">Most active Platsbanken signal</option>
            <option value="english_ratio_desc">Highest English-friendly %</option>
            <option value="name_asc">Alphabetical A–Z</option>
          </select>
        </div>
      </div>

      {chips.length > 0 && (
        <div className="flex flex-wrap items-center gap-2">
          {chips.map((chip) => (
            <button
              key={chip.key}
              type="button"
              data-testid={`active-filter-chip-${chip.type}`}
              aria-label={`Remove filter: ${chip.label}`}
              onClick={() => onRemoveFilter(chip.type, chip.value)}
              className="inline-flex items-center gap-1.5 rounded-full border border-[#0F766E]/30 bg-[#F0FDFA] px-3 py-1 text-xs font-medium text-[#0F766E] transition-colors hover:bg-[#CCFBF1]"
            >
              <span>{chip.label}</span>
              <X className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          ))}
          {activeFilterCount >= 1 && (
            <button
              type="button"
              data-testid="clear-all-filters"
              onClick={onClearAll}
              className="px-2 py-1 text-xs font-medium text-[#475569] hover:text-[#0F172A] hover:underline"
            >
              Clear all filters
            </button>
          )}
        </div>
      )}
    </div>
  );
}
