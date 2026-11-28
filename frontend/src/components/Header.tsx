import { Bookmark, Download, Info, Search, SlidersHorizontal, X } from 'lucide-react';
import type { CompanyModel, DirectoryFiltersState, DiscoverySource, MetaResponse } from '../api/types';
import { appConfig } from '../config/appConfig';

interface HeaderProps {
  brandName: string;
  tagline: string;
  regionDisplayName: string;
  datasetStats: MetaResponse['datasetStats'] | null;
  searchInput: string;
  onSearchChange: (value: string) => void;
  activeFilterCount: number;
  filters: DirectoryFiltersState;
  shortlistCount: number;
  canExportCsv: boolean;
  onOpenMobileFilters: () => void;
  onOpenMethodology: () => void;
  onToggleQuickModel: (model: CompanyModel) => void;
  onToggleQuickMinEn: (val: number) => void;
  onToggleQuickSource: (src: DiscoverySource) => void;
  onToggleShortlistFilter: () => void;
  onExportCsv: () => void;
}

export function Header({
  brandName,
  tagline,
  regionDisplayName,
  datasetStats,
  searchInput,
  onSearchChange,
  activeFilterCount,
  filters,
  shortlistCount,
  canExportCsv,
  onOpenMobileFilters,
  onOpenMethodology,
  onToggleQuickModel,
  onToggleQuickMinEn,
  onToggleQuickSource,
  onToggleShortlistFilter,
  onExportCsv,
}: HeaderProps) {
  const isEn50 = filters.min_en === 50;
  const isConsultanciesOnly = filters.model.length === 1 && filters.model[0] === 'Konsultbolag';
  const isBrokersOnly = filters.model.length === 1 && filters.model[0] === 'Konsultmäklare';
  const isCuratedOnly = filters.source === 'curated_flagship';
  const isShortlistActive = filters.shortlist;

  const chipClass = (active: boolean) =>
    `inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium transition-colors ${
      active
        ? 'border-[#0F766E] bg-[#F0FDFA] text-[#0F766E]'
        : 'border-[#CBD5E1] bg-[#FFFFFF] text-[#334155] hover:bg-[#F1F5F9]'
    }`;

  return (
    <header className="border-b border-[#E2E8F0] bg-[#FFFFFF]">
      <div className="mx-auto max-w-[1280px] px-4 py-4 sm:px-6">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2.5">
              <h1 className="font-heading text-2xl font-bold tracking-[-0.02em] text-[#0F172A]">
                {brandName}
              </h1>
              <span className="inline-flex items-center rounded-full border border-[#CBD5E1] bg-[#F8FAFC] px-2.5 py-0.5 text-xs font-medium text-[#334155]">
                {regionDisplayName || appConfig.scope.regionDisplayName}
              </span>
            </div>
            <p className="mt-1 max-w-[68ch] text-sm text-[#475569]">{tagline}</p>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={onOpenMethodology}
              data-testid="methodology-trigger"
              className="inline-flex min-h-[36px] items-center gap-1.5 rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] px-3 text-xs font-medium text-[#334155] transition-colors hover:border-[#CBD5E1] hover:bg-[#F1F5F9]"
            >
              <Info className="h-3.5 w-3.5 text-[#0F766E]" aria-hidden="true" />
              <span>Methodology</span>
            </button>

            <button
              type="button"
              onClick={onOpenMobileFilters}
              data-testid="mobile-filters-trigger"
              className="inline-flex min-h-[44px] shrink-0 items-center justify-center gap-2 rounded-lg border border-[#CBD5E1] bg-[#FFFFFF] px-4 text-sm font-medium text-[#0F172A] transition-colors hover:bg-[#F1F5F9] lg:hidden"
            >
              <SlidersHorizontal className="h-4 w-4 text-[#0F766E]" />
              <span>Filters</span>
              {activeFilterCount > 0 && (
                <span className="tabular-nums rounded-full bg-[#0F766E] px-2 py-0.5 text-xs font-semibold text-white">
                  {activeFilterCount}
                </span>
              )}
            </button>
          </div>
        </div>

        {/* Search Input */}
        <div className="mt-3 relative">
          <Search
            className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[#475569]"
            aria-hidden="true"
          />
          <input
            type="search"
            value={searchInput}
            onChange={(e) => onSearchChange(e.target.value)}
            data-testid="search-input"
            aria-label="Search consulting, staffing, or broker firms"
            placeholder="Search company, org.nr, tech stack, or industry (e.g. Embedded, Sweco, Ework, Automotive)..."
            className="h-11 w-full rounded-lg border border-[#CBD5E1] bg-[#FFFFFF] pl-10 pr-10 text-sm text-[#0F172A] placeholder:text-[#475569] focus:border-[#0F766E] focus:outline-none"
          />
          {searchInput && (
            <button
              type="button"
              onClick={() => onSearchChange('')}
              aria-label="Clear search query"
              className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded p-1 text-[#475569] hover:bg-[#F1F5F9] hover:text-[#0F172A]"
            >
              <X className="h-4 w-4" />
            </button>
          )}
        </div>

        {/* Quick Filter Chips + Shortlist Export */}
        <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-1.5" aria-label="Quick filters">
            <button
              type="button"
              onClick={() => onToggleQuickMinEn(50)}
              data-testid="quick-chip-en50"
              className={chipClass(isEn50)}
            >
              English 50%+
            </button>
            <button
              type="button"
              onClick={() => onToggleQuickModel('Konsultbolag')}
              data-testid="quick-chip-consultancies"
              className={chipClass(isConsultanciesOnly)}
            >
              Consultancies only
            </button>
            <button
              type="button"
              onClick={() => onToggleQuickModel('Konsultmäklare')}
              data-testid="quick-chip-brokers"
              className={chipClass(isBrokersOnly)}
            >
              Brokers (Mäklare)
            </button>
            <button
              type="button"
              onClick={() => onToggleQuickSource('curated_flagship')}
              data-testid="quick-chip-curated"
              className={chipClass(isCuratedOnly)}
            >
              Career-site / Curated
            </button>
            <button
              type="button"
              onClick={onToggleShortlistFilter}
              data-testid="quick-chip-shortlist"
              className={chipClass(isShortlistActive)}
            >
              <Bookmark className="h-3.5 w-3.5" aria-hidden="true" />
              <span className="tabular-nums">My Shortlist ({shortlistCount})</span>
            </button>
          </div>

          {isShortlistActive && canExportCsv && (
            <button
              type="button"
              onClick={onExportCsv}
              data-testid="export-shortlist-csv"
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#CBD5E1] bg-[#FFFFFF] px-3 py-1 text-xs font-medium text-[#0F172A] transition-colors hover:bg-[#F1F5F9]"
            >
              <Download className="h-3.5 w-3.5 text-[#0F766E]" aria-hidden="true" />
              <span>Export CSV</span>
            </button>
          )}
        </div>

        {/* Live Market Pulse Strip (strictly from /api/v1/meta) */}
        {datasetStats && (
          <div
            data-testid="market-pulse-strip"
            className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 border-t border-[#F1F5F9] pt-2.5 text-xs text-[#475569]"
          >
            <span className="tabular-nums">
              <strong className="font-semibold text-[#0F172A]">
                {datasetStats.totalEligibleCompanies}
              </strong>{' '}
              verified firms
            </span>
            <span aria-hidden="true" className="text-[#CBD5E1]">·</span>
            <span className="tabular-nums">
              <strong className="font-semibold text-[#0F172A]">
                {datasetStats.totalActiveVgrRoles}
              </strong>{' '}
              live Platsbanken roles
            </span>
            <span aria-hidden="true" className="text-[#CBD5E1]">·</span>
            <span className="tabular-nums">
              <strong className="font-semibold text-[#0F172A]">
                {datasetStats.englishFriendly50PlusCompanies}
              </strong>{' '}
              firms ≥50% EN hiring
            </span>
            {datasetStats.lastUpdatedAt && (
              <>
                <span aria-hidden="true" className="text-[#CBD5E1]">·</span>
                <span className="tabular-nums">
                  Last synced {datasetStats.lastUpdatedAt.slice(0, 10)}
                </span>
              </>
            )}
          </div>
        )}
      </div>
    </header>
  );
}
