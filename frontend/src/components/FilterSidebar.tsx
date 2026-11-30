import { ShieldCheck } from 'lucide-react';
import type {
  CompanyModel,
  DirectoryFacets,
  DirectoryFiltersState,
  MetaResponse,
  TrustBadgeId,
} from '../api/types';

interface FilterSidebarProps {
  taxonomy: MetaResponse['taxonomy'];
  filters: DirectoryFiltersState;
  facets: DirectoryFacets | null;
  activelyHiringCount: number;
  onToggleArray: <K extends 'model' | 'vertical' | 'seniority' | 'trust'>(
    key: K,
    value: DirectoryFiltersState[K][number]
  ) => void;
  onSetMinEn: (val: number | null) => void;
  onSetActiveOnly: (val: boolean) => void;
  onClearAll: () => void;
  activeFilterCount: number;
  showHeader?: boolean;
}

const EN_THRESHOLDS: { label: string; value: number | null }[] = [
  { label: 'Any', value: null },
  { label: '25%+', value: 25 },
  { label: '50%+', value: 50 },
  { label: '80%+', value: 80 },
];

export function FilterSidebar({
  taxonomy,
  filters,
  facets,
  activelyHiringCount,
  onToggleArray,
  onSetMinEn,
  onSetActiveOnly,
  onClearAll,
  activeFilterCount,
  showHeader = true,
}: FilterSidebarProps) {
  const countMap = (list: { value: string; count: number }[] | undefined) => {
    const map = new Map<string, number>();
    for (const item of list ?? []) {
      map.set(item.value, item.count);
    }
    return map;
  };

  const modelCounts = countMap(facets?.models);
  const verticalCounts = countMap(facets?.verticals);
  const seniorityCounts = countMap(facets?.seniorities);
  const trustCounts = countMap(facets?.trust_badges);
  const isDirectMode = filters.mode === 'direct';

  return (
    <div>
      {showHeader && (
        <div className="flex items-center justify-between border-b border-slate-200/90 bg-slate-50/90 px-5 py-3.5">
          <h2 className="font-heading text-xs font-semibold uppercase tracking-wider text-slate-700">
            Filters
          </h2>
          {activeFilterCount > 0 && (
            <button
              type="button"
              onClick={onClearAll}
              className="text-xs font-medium text-[#0F766E] hover:text-[#115E59] hover:underline"
            >
              Reset all
            </button>
          )}
        </div>
      )}

      <div className="divide-y divide-slate-200/80 px-5 py-2">
        {/* 1. Firm Type (Consultancies & Staffing mode only) */}
        {!isDirectMode && (
          <section aria-labelledby="filter-heading-model" className="py-3.5 first:pt-2.5">
            <h3 id="filter-heading-model" className="text-sm font-semibold text-slate-900">
              Firm Type
            </h3>
            <div className="mt-2.5 space-y-2">
              {taxonomy.companyModels.map((m) => {
                const checked = filters.model.includes(m.id as CompanyModel);
                const count = modelCounts.get(m.id) ?? 0;
                const disabled = !checked && count === 0 && facets !== null;
                return (
                  <label
                    key={m.id}
                    title={m.description}
                    className={`flex items-center justify-between gap-2 rounded-md px-1.5 py-1 text-sm transition-colors ${
                      disabled
                        ? 'cursor-not-allowed opacity-50'
                        : 'cursor-pointer hover:bg-slate-100/80'
                    }`}
                  >
                    <span className="flex items-center gap-2.5 min-w-0">
                      <input
                        type="checkbox"
                        checked={checked}
                        disabled={disabled}
                        aria-disabled={disabled}
                        data-testid={`filter-model-${m.id}`}
                        onChange={() => onToggleArray('model', m.id as CompanyModel)}
                        className="h-4 w-4 rounded border-[#CBD5E1] text-[#0F766E] accent-[#0F766E]"
                      />
                      <span className="truncate font-medium text-slate-800">{m.labelEn}</span>
                    </span>
                    <span className="tabular-nums shrink-0 text-xs font-medium text-slate-500">
                      {count}
                    </span>
                  </label>
                );
              })}
            </div>
          </section>
        )}

        {/* 2. English-Friendly Ratio */}
        <section aria-labelledby="filter-heading-en" className="py-3.5">
          <h3 id="filter-heading-en" className="text-sm font-semibold text-slate-900">
            English-Friendly Hiring
          </h3>
          <p className="mt-0.5 text-xs text-slate-600">
            Share of 90d Platsbanken postings in English
          </p>
          <div className="mt-2.5 grid grid-cols-4 gap-1.5" role="radiogroup" aria-label="Minimum English ad ratio">
            {EN_THRESHOLDS.map((opt) => {
              const active = filters.min_en === opt.value;
              return (
                <button
                  key={opt.label}
                  type="button"
                  role="radio"
                  aria-checked={active}
                  data-testid={`filter-min-en-${opt.value ?? 'any'}`}
                  onClick={() => onSetMinEn(opt.value)}
                  className={`tabular-nums rounded-md border px-2 py-1.5 text-xs font-medium transition-colors ${
                    active
                      ? 'border-[#0F766E] bg-[#F0FDFA] text-[#0F766E]'
                      : 'border-slate-300/80 bg-white text-slate-700 hover:bg-slate-100'
                  }`}
                >
                  {opt.label}
                </button>
              );
            })}
          </div>
        </section>

        {/* 3. Platsbanken Live Hiring Signal */}
        <section aria-labelledby="filter-heading-active" className="py-3.5">
          <label className="flex cursor-pointer items-start justify-between gap-2 rounded-md px-1.5 py-1 hover:bg-slate-100/80">
            <span className="flex items-start gap-2.5">
              <input
                type="checkbox"
                checked={filters.active}
                data-testid="filter-active-only"
                onChange={(e) => onSetActiveOnly(e.target.checked)}
                className="mt-0.5 h-4 w-4 rounded border-[#CBD5E1] accent-[#0F766E]"
              />
              <span>
                <span id="filter-heading-active" className="block text-sm font-medium text-slate-900">
                  Live on Platsbanken now
                </span>
                <span className="block text-xs text-slate-600">
                  Excludes career-site &amp; broker-portal only firms
                </span>
              </span>
            </span>
            <span className="tabular-nums text-xs font-medium text-slate-500">
              {activelyHiringCount}
            </span>
          </label>
        </section>

        {/* 4. Industry Verticals */}
        <section aria-labelledby="filter-heading-verticals" className="py-3.5">
          <h3 id="filter-heading-verticals" className="text-sm font-semibold text-slate-900">
            Industry Verticals
          </h3>
          <div className="mt-2.5 space-y-1.5">
            {taxonomy.verticals.map((v) => {
              const checked = filters.vertical.includes(v);
              const count = verticalCounts.get(v) ?? 0;
              const disabled = !checked && count === 0 && facets !== null;
              return (
                <label
                  key={v}
                  className={`flex items-center justify-between gap-2 rounded-md px-1.5 py-1 text-sm ${
                    disabled
                      ? 'cursor-not-allowed opacity-50'
                      : 'cursor-pointer hover:bg-slate-100/80'
                  }`}
                >
                  <span className="flex items-center gap-2.5 min-w-0">
                    <input
                      type="checkbox"
                      checked={checked}
                      disabled={disabled}
                      aria-disabled={disabled}
                      data-testid={`filter-vertical-${v}`}
                      onChange={() => onToggleArray('vertical', v)}
                      className="h-4 w-4 rounded border-[#CBD5E1] accent-[#0F766E]"
                    />
                    <span className="truncate text-slate-700">{v}</span>
                  </span>
                  <span className="tabular-nums shrink-0 text-xs font-medium text-slate-500">
                    {count}
                  </span>
                </label>
              );
            })}
          </div>
        </section>

        {/* 5. Typical Seniority */}
        <section aria-labelledby="filter-heading-seniority" className="py-3.5">
          <h3 id="filter-heading-seniority" className="text-sm font-semibold text-slate-900">
            Typical Seniority
          </h3>
          <div className="mt-2.5 space-y-1.5">
            {taxonomy.seniorityProfiles.map((s) => {
              const checked = filters.seniority.includes(s);
              const count = seniorityCounts.get(s) ?? 0;
              const disabled = !checked && count === 0 && facets !== null;
              return (
                <label
                  key={s}
                  className={`flex items-center justify-between gap-2 rounded-md px-1.5 py-1 text-sm ${
                    disabled
                      ? 'cursor-not-allowed opacity-50'
                      : 'cursor-pointer hover:bg-slate-100/80'
                  }`}
                >
                  <span className="flex items-center gap-2.5 min-w-0">
                    <input
                      type="checkbox"
                      checked={checked}
                      disabled={disabled}
                      aria-disabled={disabled}
                      data-testid={`filter-seniority-${s}`}
                      onChange={() => onToggleArray('seniority', s)}
                      className="h-4 w-4 rounded border-[#CBD5E1] accent-[#0F766E]"
                    />
                    <span className="truncate text-slate-700">{s}</span>
                  </span>
                  <span className="tabular-nums shrink-0 text-xs font-medium text-slate-500">
                    {count}
                  </span>
                </label>
              );
            })}
          </div>
        </section>

        {/* 6. Verified Trust & Collective Agreements (Consultancies & Staffing mode only) */}
        {!isDirectMode && (
          <section aria-labelledby="filter-heading-trust" className="py-3.5 last:pb-3">
            <h3 id="filter-heading-trust" className="flex items-center gap-1.5 text-sm font-semibold text-slate-900">
              <ShieldCheck className="h-4 w-4 text-[#0F766E]" aria-hidden="true" />
              <span>Verified Registry Badges</span>
            </h3>
            <p className="mt-0.5 text-xs text-slate-600">
              Almega &amp; collective agreement records
            </p>
            <div className="mt-2.5 space-y-1.5">
              {taxonomy.trustBadges.map((t) => {
                const checked = filters.trust.includes(t.id as TrustBadgeId);
                const count = trustCounts.get(t.id) ?? 0;
                const disabled = !checked && count === 0 && facets !== null;
                return (
                  <label
                    key={t.id}
                    title={t.description}
                    className={`flex items-center justify-between gap-2 rounded-md px-1.5 py-1 text-sm ${
                      disabled
                        ? 'cursor-not-allowed opacity-50'
                        : 'cursor-pointer hover:bg-slate-100/80'
                    }`}
                  >
                    <span className="flex items-center gap-2.5 min-w-0">
                      <input
                        type="checkbox"
                        checked={checked}
                        disabled={disabled}
                        aria-disabled={disabled}
                        data-testid={`filter-trust-${t.id}`}
                        onChange={() => onToggleArray('trust', t.id as TrustBadgeId)}
                        className="h-4 w-4 rounded border-[#CBD5E1] accent-[#0F766E]"
                      />
                      <span className="truncate text-slate-700">{t.label}</span>
                    </span>
                    <span className="tabular-nums shrink-0 text-xs font-medium text-slate-500">
                      {count}
                    </span>
                  </label>
                );
              })}
            </div>
          </section>
        )}
      </div>
    </div>
  );
}
