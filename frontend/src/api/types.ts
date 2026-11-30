export type CompanyModel = 'Konsultbolag' | 'Bemanning' | 'Konsultmäklare' | 'Hybrid';
export type TrustBadgeId = 'almega_kompetensforetagen' | 'innovationsforetagen' | 'kollektivavtal';
export type DiscoverySource = 'platsbanken' | 'curated_flagship';
export type HiringSignalMode = 'platsbanken_tracked' | 'career_site_only' | 'broker_portal';
export type HiringTrend = 'surging' | 'steady' | 'cooling' | 'inactive';
export type DetectedLanguage = 'en' | 'sv' | 'other';
export type SortOption = 'active_roles_desc' | 'english_ratio_desc' | 'name_asc';
export type EmployerMode = 'consultancies' | 'direct';
export type EmployerType = 'consultancy' | 'direct_employer';
export type RegionId =
  | 'gothenburg'
  | 'stockholm'
  | 'malmo_skane'
  | 'linkoping_ostergotland'
  | 'all';

export interface RegionOption {
  id: RegionId;
  displayName: string;
  shortName: string;
  countyCode: string | null;
  countyName: string | null;
  linkedInLabel: string;
  linkedInQuery: string;
  isDefault: boolean;
}

export interface MetaResponse {
  brand: {
    name: string;
    tagline: string;
    subtitle: string;
    metaTitle: string;
    metaDescription: string;
  };
  scope: {
    regionId: RegionId;
    regionDisplayName: string;
    countryCode: string;
    county: { code: string; name: string };
    primaryMunicipality: { code: string; name: string };
    metroMunicipalities: { code: string; name: string }[];
    lookbackDaysDefault: number;
    linkedInLabel: string;
    linkedInQuery: string;
    availableRegions: RegionOption[];
  };
  taxonomy: {
    companyModels: {
      id: CompanyModel;
      labelSv: string;
      labelEn: string;
      shortLabel: string;
      description: string;
    }[];
    verticals: string[];
    seniorityProfiles: string[];
    trustBadges: {
      id: TrustBadgeId;
      label: string;
      shortLabel: string;
      description: string;
    }[];
  };
  datasetStats: {
    totalEligibleCompanies: number;
    activelyHiringCompanies: number;
    totalActiveVgrRoles: number;
    englishFriendly50PlusCompanies: number;
    consultancyCount: number;
    directEmployerCount: number;
    lastUpdatedAt: string | null;
  };
}

export interface FacetCount {
  value: string;
  count: number;
}

export interface DirectoryFacets {
  models: FacetCount[];
  verticals: FacetCount[];
  seniorities: FacetCount[];
  trust_badges: FacetCount[];
}

export interface CompanyCardItem {
  org_nr: string;
  legal_name: string;
  display_name: string;
  discovery_source: DiscoverySource;
  hiring_signal_mode: HiringSignalMode;
  employer_type: EmployerType;
  company_model: CompanyModel | null;
  summary_en: string | null;
  hq_municipality: string | null;
  has_gothenburg_office: boolean;
  website_url: string | null;
  careers_url: string | null;
  logo_url: string | null;
  website_domain: string | null;
  top_municipalities: string[];
  active_regions: string[];
  trust_badges: TrustBadgeId[];
  verticals: string[];
  seniority_profiles: string[];
  sampled_ads_count: number;
  en_sample_size: number;
  english_ads_count: number;
  swedish_ads_count: number;
  other_lang_ads_count: number;
  english_ratio_pct: number | null;
  active_vgr_roles_count: number;
  active_gbg_roles_count: number;
  roles_posted_90d_count: number;
  hiring_trend_90d: HiringTrend;
}

export interface CompaniesListResponse {
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  items: CompanyCardItem[];
  facets: DirectoryFacets;
}

export interface EvidenceQuote {
  quote: string;
  source_url: string | null;
  language?: DetectedLanguage;
}

export interface JobPostingSummary {
  ad_id: string;
  headline: string;
  detected_language: DetectedLanguage;
  municipality_name: string | null;
  occupation_label: string | null;
  published_at: string;
  application_deadline_at: string | null;
  application_url: string | null;
  source_url: string;
  is_active: boolean;
}

export interface LabelCount {
  label: string;
  count: number;
}

export interface CompanyDetailResponse extends CompanyCardItem {
  sni_primary_code: string | null;
  sni_primary_label: string | null;
  almega_verified_at: string | null;
  trust_source_url: string | null;
  model_rationale_en: string | null;
  classification_confidence: number;
  evidence_quotes: EvidenceQuote[];
  kollektivavtal_evidence: string | null;
  has_website_evidence: boolean;
  municipality_breakdown: LabelCount[];
  top_role_areas: LabelCount[];
  active_postings: JobPostingSummary[];
}

export interface DirectoryFiltersState {
  region: RegionId;
  mode: EmployerMode;
  q: string;
  model: CompanyModel[];
  min_en: number | null;
  active: boolean;
  source: DiscoverySource | null;
  shortlist: boolean;
  vertical: string[];
  seniority: string[];
  trust: TrustBadgeId[];
  sort: SortOption;
  page: number;
  company: string | null;
}
