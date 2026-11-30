"""Pydantic v2 OpenAPI v1 response schemas."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.core.org_nr import OrgNr
from app.enrichment.schemas import CompanyModel, EvidenceQuote, SeniorityProfile, Vertical

TrustBadgeId = Literal["almega_kompetensforetagen", "innovationsforetagen", "kollektivavtal"]
DiscoverySource = Literal["platsbanken", "curated_flagship"]
HiringSignalMode = Literal["platsbanken_tracked", "career_site_only", "broker_portal"]
HiringTrend = Literal["surging", "steady", "cooling", "inactive"]
DetectedLanguage = Literal["en", "sv", "other"]
RegionId = Literal["gothenburg", "stockholm", "malmo_skane", "linkoping_ostergotland", "all"]
EmployerMode = Literal["consultancies", "direct"]
EmployerType = Literal["consultancy", "direct_employer"]


class BrandMeta(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    tagline: str
    subtitle: str
    metaTitle: str
    metaDescription: str


class AreaMeta(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str
    name: str


class RegionOptionMeta(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: RegionId
    displayName: str
    shortName: str
    countyCode: Optional[str] = None
    countyName: Optional[str] = None
    linkedInLabel: str
    linkedInQuery: str
    isDefault: bool = False


class ScopeMeta(BaseModel):
    model_config = ConfigDict(extra="forbid")

    regionId: RegionId = "gothenburg"
    regionDisplayName: str
    countryCode: str
    county: AreaMeta
    primaryMunicipality: AreaMeta
    metroMunicipalities: list[AreaMeta] = Field(default_factory=list)
    lookbackDaysDefault: int
    linkedInLabel: str = "Gothenburg"
    linkedInQuery: str = "Göteborg"
    availableRegions: list[RegionOptionMeta] = Field(default_factory=list)


class CompanyModelMeta(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: CompanyModel
    labelSv: str
    labelEn: str
    shortLabel: str
    description: str


class TrustBadgeMeta(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: TrustBadgeId
    label: str
    shortLabel: str
    description: str


class TaxonomyMeta(BaseModel):
    model_config = ConfigDict(extra="forbid")

    companyModels: list[CompanyModelMeta]
    verticals: list[Vertical]
    seniorityProfiles: list[SeniorityProfile]
    trustBadges: list[TrustBadgeMeta]


class DatasetStats(BaseModel):
    model_config = ConfigDict(extra="forbid")

    totalEligibleCompanies: int = Field(..., ge=0)
    activelyHiringCompanies: int = Field(..., ge=0)
    totalActiveVgrRoles: int = Field(..., ge=0)
    englishFriendly50PlusCompanies: int = Field(..., ge=0)
    consultancyCount: int = Field(default=0, ge=0)
    directEmployerCount: int = Field(default=0, ge=0)
    lastUpdatedAt: Optional[str] = None


class MetaResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    brand: BrandMeta
    scope: ScopeMeta
    taxonomy: TaxonomyMeta
    datasetStats: DatasetStats


class FacetCount(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: str
    count: int = Field(..., ge=0)


class DirectoryFacets(BaseModel):
    model_config = ConfigDict(extra="forbid")

    models: list[FacetCount]
    verticals: list[FacetCount]
    seniorities: list[FacetCount]
    trust_badges: list[FacetCount]


class CompanyCardItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    org_nr: OrgNr
    legal_name: str
    display_name: str
    discovery_source: DiscoverySource
    hiring_signal_mode: HiringSignalMode
    employer_type: EmployerType = "consultancy"
    company_model: Optional[CompanyModel] = None
    summary_en: Optional[str] = None
    hq_municipality: Optional[str] = None
    has_gothenburg_office: bool
    website_url: Optional[str] = None
    careers_url: Optional[str] = None
    logo_url: Optional[str] = None
    website_domain: Optional[str] = None
    top_municipalities: list[str] = Field(default_factory=list)
    active_regions: list[str] = Field(default_factory=list)
    trust_badges: list[TrustBadgeId]
    verticals: list[Vertical]
    seniority_profiles: list[SeniorityProfile]
    sampled_ads_count: int = Field(..., ge=0)
    en_sample_size: int = Field(..., ge=0)
    english_ads_count: int = Field(..., ge=0)
    swedish_ads_count: int = Field(..., ge=0)
    other_lang_ads_count: int = Field(..., ge=0)
    english_ratio_pct: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    active_vgr_roles_count: int = Field(..., ge=0)
    active_gbg_roles_count: int = Field(..., ge=0)
    roles_posted_90d_count: int = Field(..., ge=0)
    hiring_trend_90d: HiringTrend


class CompaniesListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    total: int = Field(..., ge=0)
    page: int = Field(..., ge=1)
    page_size: int = Field(..., ge=1)
    total_pages: int = Field(..., ge=0)
    items: list[CompanyCardItem]
    facets: DirectoryFacets


class JobPostingSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ad_id: str
    headline: str
    detected_language: DetectedLanguage
    municipality_name: Optional[str] = None
    occupation_label: Optional[str] = None
    published_at: str
    application_deadline_at: Optional[str] = None
    application_url: Optional[str] = None
    source_url: str
    is_active: bool = True


class LabelCount(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: str
    count: int = Field(..., ge=0)


class DetailEvidenceQuote(BaseModel):
    model_config = ConfigDict(extra="forbid")

    quote: str
    source_url: Optional[str] = None
    language: DetectedLanguage = "en"


class CompanyDetailResponse(CompanyCardItem):
    model_config = ConfigDict(extra="forbid")

    sni_primary_code: Optional[str] = None
    sni_primary_label: Optional[str] = None
    almega_verified_at: Optional[str] = None
    trust_source_url: Optional[str] = None
    model_rationale_en: Optional[str] = None
    classification_confidence: float = Field(..., ge=0.0, le=1.0)
    evidence_quotes: list[DetailEvidenceQuote]
    kollektivavtal_evidence: Optional[str] = None
    has_website_evidence: bool = False
    municipality_breakdown: list[LabelCount] = Field(default_factory=list)
    top_role_areas: list[LabelCount] = Field(default_factory=list)
    active_postings: list[JobPostingSummary]
