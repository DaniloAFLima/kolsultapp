import {
  Bookmark,
  Briefcase,
  Building2,
  Calendar,
  ChevronDown,
  Download,
  Globe,
  Info,
  MapPin,
  Search,
  SlidersHorizontal,
  X,
} from 'lucide-react';
import type {
  CompanyModel,
  DirectoryFiltersState,
  DiscoverySource,
  EmployerMode,
  MetaResponse,
  RegionId,
  RegionOption,
} from '../api/types';
import { ALL_REGION_OPTIONS } from '../config/regions';

interface HeaderProps {
  brandName: string;
  tagline: string;
  availableRegions: RegionOption[];
  selectedRegion: RegionId;
  selectedMode: EmployerMode;
  onSelectRegion: (region: RegionId) => void;
  onSelectMode: (mode: EmployerMode) => void;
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
  availableRegions,
  selectedRegion,
  selectedMode,
  onSelectRegion,
  onSelectMode,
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
  const regionOptions = availableRegions.length > 0 ? availableRegions : ALL_REGION_OPTIONS;
  const isDirectMode = selectedMode === 'direct';
  const isEn50 = filters.min_en === 50;
  const isConsultanciesOnly = filters.model.length === 1 && filters.model[0] === 'Konsultbolag';
  const isBrokersOnly = filters.model.length === 1 && filters.model[0] === 'Konsultmäklare';
  const isCuratedOnly = filters.source === 'curated_flagship';
  const isShortlistActive = filters.shortlist;

  const chipClass = (active: boolean) =>
    `inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium transition-colors ${
      active
        ? 'border-[#0F766E] bg-[#F0FDFA] text-[#0F766E]'
        : 'border-slate-300/80 bg-white text-slate-700 hover:bg-slate-100'
    }`;

  return (
    <header className="mx-auto max-w-[1280px] px-4 pt-5 sm:px-6">
      <div className="overflow-hidden rounded-2xl border border-slate-200/90 border-t-4 border-t-teal-700 bg-white shadow-sm">
        {/* Top Brand Band */}
        <div className="flex flex-col gap-3 border-b border-slate-200/80 bg-slate-50/70 px-5 py-4 sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2.5">
              <h1 className="font-heading text-2xl font-bold tracking-[-0.02em] text-slate-900">
                {brandName}
              </h1>
              <div className="relative inline-flex items-center">
                <MapPin
                  className="pointer-events-none absolute left-2.5 h-3.5 w-3.5 text-[#0F766E]"
                  aria-hidden="true"
                />
                <select
                  aria-label="Select Swedish hub"
                  data-testid="region-selector"
                  value={selectedRegion}
                  onChange={(e) => onSelectRegion(e.target.value as RegionId)}
                  className="h-7 cursor-pointer appearance-none rounded-full border border-slate-300/80 bg-white pl-7 pr-7 text-xs font-medium text-slate-800 shadow-xs transition-colors hover:border-teal-600/60 focus:border-[#0F766E] focus:outline-none"
                >
                  {regionOptions.map((opt) => (
                    <option key={opt.id} value={opt.id}>
                      {opt.displayName}
                    </option>
                  ))}
                </select>
                <ChevronDown
                  className="pointer-events-none absolute right-2 h-3.5 w-3.5 text-slate-500"
                  aria-hidden="true"
                />
              </div>
            </div>
            <p className="mt-1 max-w-[68ch] text-sm text-slate-600">{tagline}</p>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={onOpenMethodology}
              data-testid="methodology-trigger"
              className="inline-flex min-h-[36px] items-center gap-1.5 rounded-lg border border-slate-300/80 bg-white px-3 text-xs font-medium text-slate-700 transition-colors hover:border-slate-300 hover:bg-slate-100"
            >
              <Info className="h-3.5 w-3.5 text-[#0F766E]" aria-hidden="true" />
              <span>Methodology</span>
            </button>

            <button
              type="button"
              onClick={onOpenMobileFilters}
              data-testid="mobile-filters-trigger"
              className="inline-flex min-h-[44px] shrink-0 items-center justify-center gap-2 rounded-lg border border-slate-300/80 bg-white px-4 text-sm font-medium text-slate-900 transition-colors hover:bg-slate-100 lg:hidden"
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

        {/* Two-Tab Employer Mode Switcher */}
        <div className="border-b border-slate-200/80 bg-white px-5 py-2.5 sm:px-6">
          <div
            role="tablist"
            aria-label="Employer directory mode"
            className="inline-flex w-full rounded-xl border border-slate-200/90 bg-slate-100/80 p-1 sm:w-auto"
          >
            <button
              type="button"
              role="tab"
              aria-selected={!isDirectMode}
              data-testid="mode-tab-consultancies"
              onClick={() => onSelectMode('consultancies')}
              className={`inline-flex flex-1 items-center justify-center gap-2 rounded-lg px-3.5 py-1.5 text-xs font-semibold transition-all sm:flex-initial ${
                !isDirectMode
                  ? 'bg-white text-[#0F766E] shadow-xs ring-1 ring-slate-200/80'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <span>Consultancies &amp; Staffing</span>
              {datasetStats && (
                <span
                  className={`tabular-nums rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                    !isDirectMode
                      ? 'bg-[#F0FDFA] text-[#0F766E]'
                      : 'bg-slate-200/80 text-slate-600'
                  }`}
                >
                  {datasetStats.consultancyCount}
                </span>
              )}
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={isDirectMode}
              data-testid="mode-tab-direct"
              onClick={() => onSelectMode('direct')}
              className={`inline-flex flex-1 items-center justify-center gap-2 rounded-lg px-3.5 py-1.5 text-xs font-semibold transition-all sm:flex-initial ${
                isDirectMode
                  ? 'bg-white text-[#0F766E] shadow-xs ring-1 ring-slate-200/80'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <span>Direct Employers</span>
              {datasetStats && (
                <span
                  className={`tabular-nums rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                    isDirectMode
                      ? 'bg-[#F0FDFA] text-[#0F766E]'
                      : 'bg-slate-200/80 text-slate-600'
                  }`}
                >
                  {datasetStats.directEmployerCount}
                </span>
              )}
            </button>
          </div>
        </div>

        {/* Search, Quick Chips & Market Pulse KPIs */}
        <div className="px-5 py-4 sm:px-6">
          {/* Search Input */}
          <div className="relative">
            <Search
              className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500"
              aria-hidden="true"
            />
            <input
              type="search"
              value={searchInput}
              onChange={(e) => onSearchChange(e.target.value)}
              data-testid="search-input"
              aria-label={
                isDirectMode
                  ? 'Search direct-hiring private companies'
                  : 'Search consulting, staffing, or broker firms'
              }
              placeholder={
                isDirectMode
                  ? 'Search direct employer, org.nr, tech stack, or industry (e.g. Volvo, Ericsson, Spotify, Automotive)...'
                  : 'Search company, org.nr, tech stack, or industry (e.g. Embedded, Sweco, Ework, Automotive)...'
              }
              className="h-11 w-full rounded-lg border border-slate-300/80 bg-white pl-10 pr-10 text-sm text-slate-900 placeholder:text-slate-500 focus:border-[#0F766E] focus:outline-none"
            />
            {searchInput && (
              <button
                type="button"
                onClick={() => onSearchChange('')}
                aria-label="Clear search query"
                className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded p-1 text-slate-500 hover:bg-slate-100 hover:text-slate-900"
              >
                <X className="h-4 w-4" />
              </button>
            )}
          </div>

          {/* Quick Filter Chips + Shortlist Export */}
          <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-1.5" aria-label="Quick filters">
              <button
                type="button"
                onClick={() => onToggleQuickMinEn(50)}
                data-testid="quick-chip-en50"
                className={chipClass(isEn50)}
              >
                English 50%+
              </button>
              {!isDirectMode && (
                <>
                  <button
                    type="button"
                    onClick={() => onToggleQuickModel('Konsultbolag')}
                    data-testid="quick-chip-consultancies"
                    className={chipClass(isConsultanciesOnly)}
                  >
                    Consulting Firms only
                  </button>
                  <button
                    type="button"
                    onClick={() => onToggleQuickModel('Konsultmäklare')}
                    data-testid="quick-chip-brokers"
                    className={chipClass(isBrokersOnly)}
                  >
                    Consultant Brokers
                  </button>
                  <button
                    type="button"
                    onClick={() => onToggleQuickSource('curated_flagship')}
                    data-testid="quick-chip-curated"
                    className={chipClass(isCuratedOnly)}
                  >
                    Career-site / Curated
                  </button>
                </>
              )}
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
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300/80 bg-white px-3 py-1 text-xs font-medium text-slate-900 transition-colors hover:bg-slate-100"
              >
                <Download className="h-3.5 w-3.5 text-[#0F766E]" aria-hidden="true" />
                <span>Export CSV</span>
              </button>
            )}
          </div>

          {/* Live Market Pulse KPIs (strictly from /api/v1/meta) */}
          {datasetStats && (
            <div
              data-testid="market-pulse-strip"
              className="mt-3.5 grid grid-cols-2 gap-2.5 lg:grid-cols-4"
            >
              <div className="flex items-center gap-2 rounded-xl border border-slate-200/90 bg-slate-50/60 px-3 py-2 text-xs text-slate-600">
                <span className="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-lg bg-teal-50 text-teal-700">
                  <Building2 className="h-3.5 w-3.5" aria-hidden="true" />
                </span>
                <span className="tabular-nums leading-snug">
                  <strong className="font-semibold text-slate-900">
                    {datasetStats.totalEligibleCompanies}
                  </strong>{' '}
                  verified firms
                </span>
              </div>

              <div className="flex items-center gap-2 rounded-xl border border-slate-200/90 bg-slate-50/60 px-3 py-2 text-xs text-slate-600">
                <span className="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-lg bg-sky-50 text-sky-700">
                  <Briefcase className="h-3.5 w-3.5" aria-hidden="true" />
                </span>
                <span className="tabular-nums leading-snug">
                  <strong className="font-semibold text-slate-900">
                    {datasetStats.totalActiveVgrRoles}
                  </strong>{' '}
                  live Platsbanken roles
                </span>
              </div>

              <div className="flex items-center gap-2 rounded-xl border border-slate-200/90 bg-slate-50/60 px-3 py-2 text-xs text-slate-600">
                <span className="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-lg bg-teal-50 text-teal-700">
                  <Globe className="h-3.5 w-3.5" aria-hidden="true" />
                </span>
                <span className="tabular-nums leading-snug">
                  <strong className="font-semibold text-slate-900">
                    {datasetStats.englishFriendly50PlusCompanies}
                  </strong>{' '}
                  firms ≥50% EN hiring
                </span>
              </div>

              {datasetStats.lastUpdatedAt && (
                <div className="flex items-center gap-2 rounded-xl border border-slate-200/90 bg-slate-50/60 px-3 py-2 text-xs text-slate-600">
                  <span className="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-lg bg-slate-200/70 text-slate-600">
                    <Calendar className="h-3.5 w-3.5" aria-hidden="true" />
                  </span>
                  <span className="tabular-nums leading-snug">
                    Last synced{' '}
                    <strong className="font-semibold text-slate-900">
                      {datasetStats.lastUpdatedAt.slice(0, 10)}
                    </strong>
                  </span>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
