import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  ApiError,
  fetchCompanies,
  fetchCompanyDetail,
  fetchMeta,
} from './api/client';
import type {
  CompaniesListResponse,
  CompanyDetailResponse,
  CompanyModel,
  DiscoverySource,
  MetaResponse,
  TrustBadgeId,
} from './api/types';
import { ActiveFilterBar } from './components/ActiveFilterBar';
import { ApiErrorState } from './components/ApiErrorState';
import { CompanyCard } from './components/CompanyCard';
import { CompanyDetailDrawer } from './components/CompanyDetailDrawer';
import { EmptyState } from './components/EmptyState';
import { FilterSidebar } from './components/FilterSidebar';
import { Header } from './components/Header';
import { MethodologyModal } from './components/MethodologyModal';
import { MobileFilterDrawer } from './components/MobileFilterDrawer';
import { appConfig } from './config/appConfig';
import { ALL_REGION_OPTIONS, getRegionOption } from './config/regions';
import { useDirectoryUrlState } from './hooks/useDirectoryUrlState';
import { useShortlist } from './hooks/useShortlist';

const PAGE_SIZE = 24;

export function App() {
  const [meta, setMeta] = useState<MetaResponse | null>(null);
  const [metaError, setMetaError] = useState<string | null>(null);

  const [listData, setListData] = useState<CompaniesListResponse | null>(null);
  const [listError, setListError] = useState<string | null>(null);
  const [isInitialLoading, setIsInitialLoading] = useState(true);
  const [isRefetching, setIsRefetching] = useState(false);

  const [mobileFiltersOpen, setMobileFiltersOpen] = useState(false);
  const [methodologyOpen, setMethodologyOpen] = useState(false);
  const [retryCounter, setRetryCounter] = useState(0);

  const [detailData, setDetailData] = useState<CompanyDetailResponse | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);
  const lastTriggerRef = useRef<HTMLElement | null>(null);

  const brandName = meta?.brand.name ?? appConfig.brand.name;
  const tagline = meta?.brand.tagline ?? appConfig.brand.tagline;
  const taxonomy = meta?.taxonomy ?? appConfig.taxonomy;

  const {
    shortlist,
    shortlistOrgNrs,
    shortlistCount,
    isShortlisted,
    toggleShortlist,
    updateShortlistItem,
    exportShortlistCsv,
  } = useShortlist();

  const {
    filters,
    searchInput,
    activeFilterCount,
    updateSearchInput,
    toggleArrayFilter,
    setMinEn,
    setActiveOnly,
    setSource,
    setShortlistOnly,
    setSort,
    setPage,
    setRegion,
    setMode,
    openCompanyDrawer,
    closeCompanyDrawer,
    clearAllFilters,
    removeSingleFilter,
  } = useDirectoryUrlState(brandName, listData?.total ?? null);

  const regionFallback = getRegionOption(filters.region);
  const regionDisplayName =
    meta?.scope.regionId === filters.region
      ? meta.scope.regionDisplayName
      : regionFallback.displayName;
  const linkedInLabel =
    meta?.scope.regionId === filters.region
      ? meta.scope.linkedInLabel
      : regionFallback.linkedInLabel;
  const linkedInQuery =
    meta?.scope.regionId === filters.region
      ? meta.scope.linkedInQuery
      : regionFallback.linkedInQuery;
  const availableRegions = meta?.scope.availableRegions?.length
    ? meta.scope.availableRegions
    : ALL_REGION_OPTIONS;

  const trustLabels = useMemo(() => {
    const map = new Map<TrustBadgeId, string>();
    for (const tb of taxonomy.trustBadges) {
      map.set(tb.id as TrustBadgeId, tb.shortLabel);
    }
    return map;
  }, [taxonomy.trustBadges]);

  // Fetch /api/v1/meta whenever active hub or employer mode changes
  useEffect(() => {
    const controller = new AbortController();
    setMetaError(null);
    fetchMeta(filters.region, filters.mode, controller.signal)
      .then((res) => {
        setMeta(res);
      })
      .catch((err) => {
        if (err instanceof DOMException && err.name === 'AbortError') return;
        setMetaError(err instanceof ApiError ? err.message : 'Failed to load directory metadata.');
      });
    return () => controller.abort();
  }, [filters.region, filters.mode, retryCounter]);

  // Fetch /api/v1/companies whenever URL filters or shortlist selection change
  const shortlistKey = filters.shortlist ? shortlistOrgNrs.join(',') : '';
  useEffect(() => {
    const controller = new AbortController();
    let refetchTimer: number | null = null;
    setListError(null);

    if (filters.shortlist && shortlistOrgNrs.length === 0) {
      setListData((prev) => ({
        total: 0,
        page: 1,
        page_size: PAGE_SIZE,
        total_pages: 0,
        items: [],
        facets: prev?.facets ?? {
          models: [],
          verticals: [],
          seniorities: [],
          trust_badges: [],
        },
      }));
      setIsInitialLoading(false);
      setIsRefetching(false);
      return () => controller.abort();
    }

    if (listData === null) {
      setIsInitialLoading(true);
    } else {
      refetchTimer = window.setTimeout(() => setIsRefetching(true), 120);
    }

    fetchCompanies(filters, PAGE_SIZE, controller.signal, shortlistOrgNrs)
      .then((res) => {
        setListData(res);
        setIsInitialLoading(false);
        setIsRefetching(false);
      })
      .catch((err) => {
        if (err instanceof DOMException && err.name === 'AbortError') return;
        setListError(err instanceof ApiError ? err.message : 'Failed to load companies.');
        setIsInitialLoading(false);
        setIsRefetching(false);
      });

    return () => {
      controller.abort();
      if (refetchTimer !== null) window.clearTimeout(refetchTimer);
    };
  }, [filters, shortlistKey, retryCounter]);

  // Fetch /api/v1/companies/{org_nr} when ?company= or ?region= is set
  useEffect(() => {
    if (!filters.company) {
      setDetailData(null);
      setDetailError(null);
      return;
    }
    const controller = new AbortController();
    setDetailLoading(true);
    setDetailError(null);
    fetchCompanyDetail(filters.company, filters.region, controller.signal)
      .then((res) => {
        setDetailData(res);
        setDetailLoading(false);
      })
      .catch((err) => {
        if (err instanceof DOMException && err.name === 'AbortError') return;
        setDetailError(err instanceof ApiError ? err.message : 'Failed to load company profile.');
        setDetailLoading(false);
      });
    return () => controller.abort();
  }, [filters.company, filters.region, retryCounter]);

  const handleSelectCompany = useCallback(
    (orgNr: string, triggerEl: HTMLElement) => {
      lastTriggerRef.current = triggerEl;
      openCompanyDrawer(orgNr);
    },
    [openCompanyDrawer]
  );

  const handleCloseDrawer = useCallback(() => {
    closeCompanyDrawer();
    window.requestAnimationFrame(() => {
      lastTriggerRef.current?.focus();
    });
  }, [closeCompanyDrawer]);

  const handleRetryAll = useCallback(() => {
    setRetryCounter((c) => c + 1);
  }, []);

  const handleToggleQuickModel = useCallback(
    (model: CompanyModel) => {
      const isOnlyThis = filters.model.length === 1 && filters.model[0] === model;
      if (isOnlyThis) {
        toggleArrayFilter('model', model);
      } else {
        // Toggle off any others via clear + toggle, or toggle directly
        for (const existing of filters.model) {
          if (existing !== model) {
            removeSingleFilter('model', existing);
          }
        }
        if (!filters.model.includes(model)) {
          toggleArrayFilter('model', model);
        }
      }
    },
    [filters.model, toggleArrayFilter, removeSingleFilter]
  );

  const handleToggleQuickMinEn = useCallback(
    (val: number) => {
      setMinEn(filters.min_en === val ? null : val);
    },
    [filters.min_en, setMinEn]
  );

  const handleToggleQuickSource = useCallback(
    (src: DiscoverySource) => {
      setSource(filters.source === src ? null : src);
    },
    [filters.source, setSource]
  );

  const handleExportShortlistCsv = useCallback(() => {
    if (listData && listData.items.length > 0) {
      exportShortlistCsv(listData.items);
    }
  }, [listData, exportShortlistCsv]);

  const totalEligible = meta?.datasetStats.totalEligibleCompanies ?? listData?.total ?? 0;
  const activelyHiringCount = meta?.datasetStats.activelyHiringCompanies ?? 0;
  const combinedError = metaError || listError;

  const renderSidebarContent = (showHeader: boolean) => (
    <FilterSidebar
      taxonomy={taxonomy}
      filters={filters}
      facets={listData?.facets ?? null}
      activelyHiringCount={activelyHiringCount}
      onToggleArray={toggleArrayFilter}
      onSetMinEn={setMinEn}
      onSetActiveOnly={setActiveOnly}
      onClearAll={clearAllFilters}
      activeFilterCount={activeFilterCount}
      showHeader={showHeader}
    />
  );

  return (
    <div className="min-h-screen bg-slate-100/80 text-slate-900">
      {isRefetching && (
        <div
          className="fixed left-0 top-0 z-50 h-0.5 w-full animate-pulse bg-[#0F766E]"
          aria-hidden="true"
        />
      )}

      <Header
        brandName={brandName}
        tagline={tagline}
        availableRegions={availableRegions}
        selectedRegion={filters.region}
        selectedMode={filters.mode}
        onSelectRegion={setRegion}
        onSelectMode={setMode}
        datasetStats={meta?.datasetStats ?? null}
        searchInput={searchInput}
        onSearchChange={updateSearchInput}
        activeFilterCount={activeFilterCount}
        filters={filters}
        shortlistCount={shortlistCount}
        canExportCsv={Boolean(listData && listData.items.length > 0)}
        onOpenMobileFilters={() => setMobileFiltersOpen(true)}
        onOpenMethodology={() => setMethodologyOpen(true)}
        onToggleQuickModel={handleToggleQuickModel}
        onToggleQuickMinEn={handleToggleQuickMinEn}
        onToggleQuickSource={handleToggleQuickSource}
        onToggleShortlistFilter={() => setShortlistOnly(!filters.shortlist)}
        onExportCsv={handleExportShortlistCsv}
      />

      <main className="mx-auto max-w-[1280px] px-4 py-6 sm:px-6">
        <div className="flex flex-col gap-6 lg:flex-row lg:items-start">
          {/* Desktop Sticky Filter Rail */}
          <aside
            aria-label="Directory filters"
            className="hidden w-72 shrink-0 overflow-hidden rounded-2xl border border-slate-200/90 bg-white shadow-sm lg:sticky lg:top-4 lg:block lg:max-h-[calc(100vh-32px)] lg:overflow-y-auto"
          >
            {renderSidebarContent(true)}
          </aside>

          {/* Main Directory Stream */}
          <div className="min-w-0 flex-1">
            {combinedError ? (
              <ApiErrorState message={combinedError} onRetry={handleRetryAll} />
            ) : isInitialLoading ? (
              <div className="space-y-4" aria-label="Loading directory">
                {Array.from({ length: 6 }).map((_, idx) => (
                  <div
                    key={idx}
                    className="min-h-[168px] animate-pulse rounded-2xl border border-slate-200/90 bg-white p-5 shadow-xs"
                  >
                    <div className="h-5 w-1/3 rounded bg-[#F1F5F9]" />
                    <div className="mt-3 h-4 w-5/6 rounded bg-[#F1F5F9]" />
                    <div className="mt-2 h-4 w-2/3 rounded bg-[#F1F5F9]" />
                    <div className="mt-6 h-6 w-1/2 rounded bg-[#F1F5F9]" />
                  </div>
                ))}
              </div>
            ) : listData ? (
              <>
                <ActiveFilterBar
                  totalMatching={listData.total}
                  totalEligible={totalEligible}
                  regionDisplayName={regionDisplayName}
                  filters={filters}
                  taxonomy={taxonomy}
                  onRemoveFilter={removeSingleFilter}
                  onClearAll={clearAllFilters}
                  onChangeSort={setSort}
                  activeFilterCount={activeFilterCount}
                />

                {listData.items.length === 0 ? (
                  <EmptyState
                    regionDisplayName={regionDisplayName}
                    activeFilterCount={activeFilterCount}
                    filters={filters}
                    onRemoveFilter={removeSingleFilter}
                    onClearAll={clearAllFilters}
                  />
                ) : (
                  <div
                    className={`space-y-4 transition-opacity duration-150 ${
                      isRefetching ? 'opacity-60' : 'opacity-100'
                    }`}
                  >
                    {listData.items.map((company) => (
                      <CompanyCard
                        key={company.org_nr}
                        company={company}
                        regionDisplayName={regionDisplayName}
                        trustLabels={trustLabels}
                        isShortlisted={isShortlisted(company.org_nr)}
                        onToggleShortlist={toggleShortlist}
                        onSelectCompany={handleSelectCompany}
                      />
                    ))}
                  </div>
                )}

                {/* Pagination */}
                {listData.total_pages > 1 && (
                  <nav
                    aria-label="Pagination"
                    className="mt-6 flex items-center justify-between rounded-xl border border-slate-200/90 bg-white px-4 py-3 shadow-xs"
                  >
                    <span className="tabular-nums text-xs text-[#475569]">
                      Page {listData.page} of {listData.total_pages}
                    </span>
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        disabled={listData.page <= 1}
                        onClick={() => setPage(listData.page - 1)}
                        className="min-h-[36px] rounded-lg border border-[#CBD5E1] bg-[#FFFFFF] px-3.5 text-xs font-medium text-[#334155] hover:bg-[#F1F5F9] disabled:cursor-not-allowed disabled:opacity-50"
                      >
                        Previous
                      </button>
                      <button
                        type="button"
                        disabled={listData.page >= listData.total_pages}
                        onClick={() => setPage(listData.page + 1)}
                        className="min-h-[36px] rounded-lg border border-[#CBD5E1] bg-[#FFFFFF] px-3.5 text-xs font-medium text-[#334155] hover:bg-[#F1F5F9] disabled:cursor-not-allowed disabled:opacity-50"
                      >
                        Next
                      </button>
                    </div>
                  </nav>
                )}
              </>
            ) : null}
          </div>
        </div>
      </main>

      <MobileFilterDrawer
        isOpen={mobileFiltersOpen}
        totalMatching={listData?.total ?? 0}
        onClose={() => setMobileFiltersOpen(false)}
        onReset={clearAllFilters}
      >
        {renderSidebarContent(false)}
      </MobileFilterDrawer>

      <MethodologyModal
        isOpen={methodologyOpen}
        onClose={() => setMethodologyOpen(false)}
      />

      <CompanyDetailDrawer
        orgNr={filters.company}
        detail={detailData}
        loading={detailLoading}
        error={detailError}
        regionDisplayName={regionDisplayName}
        linkedInLabel={linkedInLabel}
        linkedInQuery={linkedInQuery}
        trustLabels={trustLabels}
        isShortlisted={filters.company ? isShortlisted(filters.company) : false}
        shortlistEntry={filters.company ? shortlist[filters.company] : undefined}
        onToggleShortlist={toggleShortlist}
        onUpdateShortlist={updateShortlistItem}
        onClose={handleCloseDrawer}
        onRetry={handleRetryAll}
      />
    </div>
  );
}

export default App;
