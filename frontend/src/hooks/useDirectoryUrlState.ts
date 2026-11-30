import { useCallback, useEffect, useRef, useState } from 'react';
import type {
  CompanyModel,
  DirectoryFiltersState,
  DiscoverySource,
  EmployerMode,
  RegionId,
  SortOption,
  TrustBadgeId,
} from '../api/types';
import { appConfig, formatBrandTemplate } from '../config/appConfig';
import { DEFAULT_REGION_ID, VALID_REGION_IDS } from '../config/regions';

const VALID_MODELS = new Set<string>(appConfig.taxonomy.companyModels.map((m) => m.id));
const VALID_VERTICALS = new Set<string>(appConfig.taxonomy.verticals);
const VALID_SENIORITIES = new Set<string>(appConfig.taxonomy.seniorityProfiles);
const VALID_TRUST = new Set<string>(appConfig.taxonomy.trustBadges.map((t) => t.id));

function parseCsvList(raw: string | null, allowed: Set<string>): string[] {
  if (!raw) return [];
  const items = raw
    .split(',')
    .map((s) => s.trim())
    .filter((s) => s.length > 0 && allowed.has(s));
  return Array.from(new Set(items));
}

function parseSort(raw: string | null): SortOption {
  if (raw === 'english_desc' || raw === 'english_ratio_desc') return 'english_ratio_desc';
  if (raw === 'name_asc') return 'name_asc';
  return 'active_roles_desc';
}

function parseMinEn(raw: string | null): number | null {
  if (!raw) return null;
  const num = Number(raw);
  if (num === 25 || num === 50 || num === 80) return num;
  return null;
}

function parseRegion(raw: string | null): RegionId {
  const cleaned = raw?.trim().toLowerCase();
  if (cleaned && VALID_REGION_IDS.has(cleaned)) {
    return cleaned as RegionId;
  }
  return DEFAULT_REGION_ID;
}

function parseMode(raw: string | null): EmployerMode {
  return raw?.trim().toLowerCase() === 'direct' ? 'direct' : 'consultancies';
}

export function parseUrlState(search: string): DirectoryFiltersState {
  const params = new URLSearchParams(search);
  const pageNum = Number(params.get('page') || '1');
  const companyRaw = params.get('company');
  const company = companyRaw && /^[0-9]{10}$/.test(companyRaw.trim()) ? companyRaw.trim() : null;
  const sourceRaw = params.get('source');
  const source: DiscoverySource | null =
    sourceRaw === 'curated_flagship' || sourceRaw === 'platsbanken' ? sourceRaw : null;

  return {
    region: parseRegion(params.get('region')),
    mode: parseMode(params.get('mode')),
    q: params.get('q') || '',
    model: parseCsvList(params.get('model'), VALID_MODELS) as CompanyModel[],
    min_en: parseMinEn(params.get('min_en')),
    active: params.get('active') === '1' || params.get('active') === 'true',
    source,
    shortlist: params.get('shortlist') === '1' || params.get('shortlist') === 'true',
    vertical: parseCsvList(params.get('vertical'), VALID_VERTICALS),
    seniority: parseCsvList(params.get('seniority'), VALID_SENIORITIES),
    trust: parseCsvList(params.get('trust'), VALID_TRUST) as TrustBadgeId[],
    sort: parseSort(params.get('sort')),
    page: Number.isInteger(pageNum) && pageNum >= 1 ? pageNum : 1,
    company,
  };
}

function buildSearchString(state: DirectoryFiltersState): string {
  const params = new URLSearchParams();
  if (state.region !== DEFAULT_REGION_ID) params.set('region', state.region);
  if (state.mode !== 'consultancies') params.set('mode', state.mode);
  if (state.q.trim()) params.set('q', state.q.trim());
  if (state.model.length > 0) params.set('model', state.model.join(','));
  if (state.min_en !== null) params.set('min_en', String(state.min_en));
  if (state.active) params.set('active', '1');
  if (state.source) params.set('source', state.source);
  if (state.shortlist) params.set('shortlist', '1');
  if (state.vertical.length > 0) params.set('vertical', state.vertical.join(','));
  if (state.seniority.length > 0) params.set('seniority', state.seniority.join(','));
  if (state.trust.length > 0) params.set('trust', state.trust.join(','));
  if (state.sort !== 'active_roles_desc') params.set('sort', state.sort);
  if (state.page > 1) params.set('page', String(state.page));
  if (state.company) params.set('company', state.company);
  const qs = params.toString();
  return qs ? `?${qs}` : '';
}

export function useDirectoryUrlState(brandName: string, totalMatches: number | null) {
  const [filters, setFilters] = useState<DirectoryFiltersState>(() =>
    parseUrlState(window.location.search)
  );
  const [searchInput, setSearchInput] = useState<string>(() => parseUrlState(window.location.search).q);
  const debounceRef = useRef<number | null>(null);

  const commitState = useCallback((next: DirectoryFiltersState, replace = false) => {
    setFilters(next);
    const nextUrl = `${window.location.pathname}${buildSearchString(next)}`;
    if (replace) {
      window.history.replaceState(null, '', nextUrl);
    } else {
      window.history.pushState(null, '', nextUrl);
    }
  }, []);

  useEffect(() => {
    const onPopState = () => {
      const parsed = parseUrlState(window.location.search);
      setFilters(parsed);
      setSearchInput(parsed.q);
    };
    window.addEventListener('popstate', onPopState);
    return () => window.removeEventListener('popstate', onPopState);
  }, []);

  useEffect(() => {
    const baseTitle = formatBrandTemplate(appConfig.brand.metaTitleTemplate, brandName);
    const modelLabelMap = new Map(appConfig.taxonomy.companyModels.map((m) => [m.id, m.labelEn]));
    const activeLabels: string[] = [
      ...(filters.mode === 'direct' ? ['Direct Employers'] : []),
      ...filters.model.map((m) => modelLabelMap.get(m) ?? m),
      ...filters.vertical,
      ...(filters.min_en ? [`${filters.min_en}%+ EN`] : []),
    ];
    if (totalMatches !== null && activeLabels.length > 0) {
      document.title = `${totalMatches} Firms (${activeLabels.slice(0, 2).join(', ')}) — ${brandName}`;
    } else {
      document.title = baseTitle;
    }
  }, [brandName, filters.mode, filters.model, filters.vertical, filters.min_en, totalMatches]);

  const updateSearchInput = useCallback(
    (value: string) => {
      setSearchInput(value);
      if (debounceRef.current !== null) {
        window.clearTimeout(debounceRef.current);
      }
      debounceRef.current = window.setTimeout(() => {
        setFilters((prev) => {
          const next = { ...prev, q: value, page: 1 };
          const nextUrl = `${window.location.pathname}${buildSearchString(next)}`;
          window.history.replaceState(null, '', nextUrl);
          return next;
        });
      }, 200);
    },
    []
  );

  const toggleArrayFilter = useCallback(
    <K extends 'model' | 'vertical' | 'seniority' | 'trust'>(
      key: K,
      value: DirectoryFiltersState[K][number]
    ) => {
      const current = filters[key] as string[];
      const exists = current.includes(value);
      const updated = exists ? current.filter((v) => v !== value) : [...current, value];
      commitState({ ...filters, [key]: updated, page: 1 } as DirectoryFiltersState);
    },
    [filters, commitState]
  );

  const setMinEn = useCallback(
    (minEn: number | null) => {
      commitState({ ...filters, min_en: minEn, page: 1 });
    },
    [filters, commitState]
  );

  const setActiveOnly = useCallback(
    (active: boolean) => {
      commitState({ ...filters, active, page: 1 });
    },
    [filters, commitState]
  );

  const setSource = useCallback(
    (source: DiscoverySource | null) => {
      commitState({ ...filters, source, page: 1 });
    },
    [filters, commitState]
  );

  const setShortlistOnly = useCallback(
    (shortlist: boolean) => {
      commitState({ ...filters, shortlist, page: 1 });
    },
    [filters, commitState]
  );

  const setSort = useCallback(
    (sort: SortOption) => {
      commitState({ ...filters, sort, page: 1 });
    },
    [filters, commitState]
  );

  const setPage = useCallback(
    (page: number) => {
      commitState({ ...filters, page });
      window.scrollTo({ top: 0, behavior: 'smooth' });
    },
    [filters, commitState]
  );

  const openCompanyDrawer = useCallback(
    (orgNr: string) => {
      commitState({ ...filters, company: orgNr });
    },
    [filters, commitState]
  );

  const closeCompanyDrawer = useCallback(() => {
    commitState({ ...filters, company: null });
  }, [filters, commitState]);

  const setRegion = useCallback(
    (region: RegionId) => {
      commitState({ ...filters, region, page: 1 });
    },
    [filters, commitState]
  );

  const setMode = useCallback(
    (mode: EmployerMode) => {
      commitState({
        ...filters,
        mode,
        model: mode === 'direct' ? [] : filters.model,
        source: mode === 'direct' ? null : filters.source,
        trust: mode === 'direct' ? [] : filters.trust,
        page: 1,
      });
    },
    [filters, commitState]
  );

  const clearAllFilters = useCallback(() => {
    if (debounceRef.current !== null) {
      window.clearTimeout(debounceRef.current);
    }
    setSearchInput('');
    commitState({
      region: filters.region,
      mode: filters.mode,
      q: '',
      model: [],
      min_en: null,
      active: false,
      source: null,
      shortlist: false,
      vertical: [],
      seniority: [],
      trust: [],
      sort: filters.sort,
      page: 1,
      company: filters.company,
    });
  }, [filters.region, filters.mode, filters.sort, filters.company, commitState]);

  const removeSingleFilter = useCallback(
    (type: string, value?: string) => {
      if (type === 'q') {
        setSearchInput('');
        commitState({ ...filters, q: '', page: 1 });
      } else if (type === 'min_en') {
        commitState({ ...filters, min_en: null, page: 1 });
      } else if (type === 'active') {
        commitState({ ...filters, active: false, page: 1 });
      } else if (type === 'source') {
        commitState({ ...filters, source: null, page: 1 });
      } else if (type === 'shortlist') {
        commitState({ ...filters, shortlist: false, page: 1 });
      } else if (
        (type === 'model' || type === 'vertical' || type === 'seniority' || type === 'trust') &&
        value
      ) {
        const list = filters[type] as string[];
        commitState({
          ...filters,
          [type]: list.filter((item) => item !== value),
          page: 1,
        } as DirectoryFiltersState);
      }
    },
    [filters, commitState]
  );

  const activeFilterCount =
    (filters.q.trim() ? 1 : 0) +
    filters.model.length +
    (filters.min_en !== null ? 1 : 0) +
    (filters.active ? 1 : 0) +
    (filters.source ? 1 : 0) +
    (filters.shortlist ? 1 : 0) +
    filters.vertical.length +
    filters.seniority.length +
    filters.trust.length;

  return {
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
  };
}
