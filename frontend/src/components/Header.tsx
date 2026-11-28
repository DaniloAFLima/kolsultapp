import { Search, SlidersHorizontal, X } from 'lucide-react';
import { appConfig } from '../config/appConfig';

interface HeaderProps {
  brandName: string;
  tagline: string;
  regionDisplayName: string;
  searchInput: string;
  onSearchChange: (value: string) => void;
  activeFilterCount: number;
  onOpenMobileFilters: () => void;
}

export function Header({
  brandName,
  tagline,
  regionDisplayName,
  searchInput,
  onSearchChange,
  activeFilterCount,
  onOpenMobileFilters,
}: HeaderProps) {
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

        <div className="mt-3.5 relative">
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
      </div>
    </header>
  );
}
