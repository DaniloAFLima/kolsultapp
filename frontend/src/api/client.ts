import type {
  CompaniesListResponse,
  CompanyDetailResponse,
  DirectoryFiltersState,
  EmployerMode,
  MetaResponse,
  RegionId,
} from './types';

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) || '/api/v1';

export class ApiError extends Error {
  status: number | null;
  constructor(message: string, status: number | null = null) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

async function fetchJson<T>(url: string, signal?: AbortSignal): Promise<T> {
  let response: Response;
  try {
    response = await fetch(url, {
      method: 'GET',
      headers: { Accept: 'application/json' },
      signal,
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') {
      throw err;
    }
    throw new ApiError('Backend API is unreachable. Ensure the FastAPI server is running.', null);
  }

  if (!response.ok) {
    let detail = `API request failed with HTTP ${response.status}`;
    try {
      const body = (await response.json()) as { detail?: string };
      if (body?.detail) {
        detail = body.detail;
      }
    } catch {
      // ignore non-JSON error body
    }
    throw new ApiError(detail, response.status);
  }

  return (await response.json()) as T;
}

export function fetchMeta(
  region: RegionId = 'gothenburg',
  mode: EmployerMode = 'consultancies',
  signal?: AbortSignal
): Promise<MetaResponse> {
  const params = new URLSearchParams({ region, mode });
  return fetchJson<MetaResponse>(`${API_BASE}/meta?${params.toString()}`, signal);
}

export function fetchCompanies(
  filters: DirectoryFiltersState,
  pageSize = 24,
  signal?: AbortSignal,
  shortlistOrgNrs: string[] = []
): Promise<CompaniesListResponse> {
  const params = new URLSearchParams();
  params.set('region', filters.region);
  params.set('mode', filters.mode);
  if (filters.q.trim()) {
    params.set('q', filters.q.trim());
  }
  for (const m of filters.model) {
    params.append('model', m);
  }
  if (filters.min_en !== null && filters.min_en > 0) {
    params.set('min_en', String(filters.min_en));
  }
  if (filters.active) {
    params.set('active', 'true');
  }
  if (filters.source) {
    params.set('source', filters.source);
  }
  if (filters.shortlist) {
    for (const org of shortlistOrgNrs) {
      params.append('org_nr', org);
    }
  }
  for (const v of filters.vertical) {
    params.append('vertical', v);
  }
  for (const s of filters.seniority) {
    params.append('seniority', s);
  }
  for (const t of filters.trust) {
    params.append('trust', t);
  }
  params.set('sort', filters.sort);
  params.set('page', String(filters.page));
  params.set('page_size', String(pageSize));

  return fetchJson<CompaniesListResponse>(`${API_BASE}/companies?${params.toString()}`, signal);
}

export function fetchCompanyDetail(
  orgNr: string,
  region: RegionId = 'gothenburg',
  signal?: AbortSignal
): Promise<CompanyDetailResponse> {
  const params = new URLSearchParams({ region });
  return fetchJson<CompanyDetailResponse>(
    `${API_BASE}/companies/${encodeURIComponent(orgNr)}?${params.toString()}`,
    signal
  );
}
