"""GET /api/v1/companies and GET /api/v1/companies/{org_nr}."""

from __future__ import annotations

from typing import Literal, Optional

from fastapi import APIRouter, HTTPException, Path, Query

from app.api.v1.schemas import (
    CompaniesListResponse,
    CompanyDetailResponse,
    EmployerMode,
    RegionId,
    TrustBadgeId,
)
from app.config import load_app_config
from app.core.org_nr import ORG_NR_RE, luhn_check
from app.db.repository import get_company_detail, query_companies
from app.db.session import get_connection
from app.enrichment.schemas import CompanyModel, SeniorityProfile, Vertical

router = APIRouter()

SortOption = Literal[
    "active_roles_desc",
    "jobs_desc",
    "english_ratio_desc",
    "english_desc",
    "name_asc",
]


@router.get("/companies", response_model=CompaniesListResponse, operation_id="listCompanies")
def list_companies(
    region: RegionId = Query(default="gothenburg"),
    mode: EmployerMode = Query(default="consultancies"),
    q: Optional[str] = Query(default=None, max_length=120),
    model: list[CompanyModel] = Query(default=[]),
    min_en: Optional[float] = Query(default=None, ge=0.0, le=100.0),
    active: bool = Query(default=False),
    source: Optional[Literal["platsbanken", "curated_flagship"]] = Query(default=None),
    org_nr: list[str] = Query(default=[]),
    vertical: list[Vertical] = Query(default=[]),
    seniority: list[SeniorityProfile] = Query(default=[]),
    trust: list[TrustBadgeId] = Query(default=[]),
    sort: SortOption = Query(default="active_roles_desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=24, ge=1, le=100),
) -> CompaniesListResponse:
    """Search, filter, and sort eligible firms with live disjunctive facet counts scoped by hub."""
    cfg = load_app_config()
    conn = get_connection()
    try:
        result = query_companies(
            conn,
            region=region,
            mode=mode,
            q=q,
            models=model,
            min_en=min_en,
            active_only=active,
            source=source,
            org_nrs=org_nr,
            verticals=vertical,
            seniorities=seniority,
            trust_badges=trust,
            sort=sort,
            page=page,
            page_size=page_size,
            canonical_models=[m.id for m in cfg.taxonomy.companyModels],
            canonical_verticals=list(cfg.taxonomy.verticals),
            canonical_seniorities=list(cfg.taxonomy.seniorityProfiles),
            canonical_trust_badges=[t.id for t in cfg.taxonomy.trustBadges],
        )
    finally:
        conn.close()

    return CompaniesListResponse.model_validate(result)


@router.get(
    "/companies/{org_nr}",
    response_model=CompanyDetailResponse,
    operation_id="getCompanyDetail",
)
def get_company(
    org_nr: str = Path(..., description="Canonical 10-digit Swedish organisationsnummer"),
    region: RegionId = Query(default="gothenburg"),
) -> CompanyDetailResponse:
    """Retrieve complete company profile, provenance, evidence quotes, and hub-scoped postings."""
    if not ORG_NR_RE.fullmatch(org_nr) or int(org_nr[2]) < 2 or not luhn_check(org_nr):
        raise HTTPException(
            status_code=422,
            detail=f"Invalid org_nr format; expected 10-digit Luhn-valid Swedish org_nr, got {org_nr!r}",
        )

    conn = get_connection()
    try:
        detail = get_company_detail(conn, org_nr, region=region)
    finally:
        conn.close()

    if detail is None:
        raise HTTPException(status_code=404, detail=f"Company {org_nr} not found")

    return CompanyDetailResponse.model_validate(detail)
