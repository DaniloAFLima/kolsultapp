"""GET /api/v1/meta — brand, regional scope, canonical taxonomy, and dataset stats."""

from __future__ import annotations

from fastapi import APIRouter, Query

from app.api.v1.schemas import (
    AreaMeta,
    BrandMeta,
    CompanyModelMeta,
    DatasetStats,
    EmployerMode,
    MetaResponse,
    RegionId,
    RegionOptionMeta,
    ScopeMeta,
    TaxonomyMeta,
    TrustBadgeMeta,
)
from app.config import load_app_config, load_regions_config, resolve_region
from app.db.repository import get_meta_stats
from app.db.session import get_connection

router = APIRouter()


@router.get("/meta", response_model=MetaResponse, operation_id="getDirectoryMeta")
def get_directory_meta(
    region: RegionId = Query(default="gothenburg"),
    mode: EmployerMode = Query(default="consultancies"),
) -> MetaResponse:
    """Return dynamic brand copy, multi-hub region scope, canonical taxonomy, and live SQLite stats."""
    cfg = load_app_config()
    regions_cfg = load_regions_config()
    canonical_region, selected_region = resolve_region(region, regions_cfg)

    conn = get_connection()
    try:
        stats = get_meta_stats(conn, region=canonical_region, mode=mode)
    finally:
        conn.close()

    available_regions: list[RegionOptionMeta] = [
        RegionOptionMeta(
            id=r.id,  # type: ignore[arg-type]
            displayName=r.displayName,
            shortName=r.shortName,
            countyCode=r.county.code,
            countyName=r.county.name,
            linkedInLabel=r.linkedInLabel,
            linkedInQuery=r.linkedInQuery,
            isDefault=r.isDefault,
        )
        for r in regions_cfg.regions
    ]
    available_regions.append(
        RegionOptionMeta(
            id="all",
            displayName=regions_cfg.allOption.displayName,
            shortName=regions_cfg.allOption.shortName,
            countyCode=None,
            countyName="Sweden (4 Tech & Engineering Hubs)",
            linkedInLabel=regions_cfg.allOption.linkedInLabel,
            linkedInQuery=regions_cfg.allOption.linkedInQuery,
            isDefault=False,
        )
    )

    if selected_region is not None:
        scope_meta = ScopeMeta(
            regionId=selected_region.id,  # type: ignore[arg-type]
            regionDisplayName=selected_region.displayName,
            countryCode=cfg.scope.countryCode,
            county=AreaMeta(code=selected_region.county.code, name=selected_region.county.name),
            primaryMunicipality=AreaMeta(
                code=selected_region.primaryMunicipality.code,
                name=selected_region.primaryMunicipality.name,
            ),
            metroMunicipalities=[
                AreaMeta(code=m.code, name=m.name) for m in selected_region.municipalities
            ],
            lookbackDaysDefault=cfg.scope.lookbackDaysDefault,
            linkedInLabel=selected_region.linkedInLabel,
            linkedInQuery=selected_region.linkedInQuery,
            availableRegions=available_regions,
        )
    else:
        scope_meta = ScopeMeta(
            regionId="all",
            regionDisplayName=regions_cfg.allOption.displayName,
            countryCode=cfg.scope.countryCode,
            county=AreaMeta(code="SE", name="Sweden (4 Hubs)"),
            primaryMunicipality=AreaMeta(code="SE", name="Sweden"),
            metroMunicipalities=[],
            lookbackDaysDefault=cfg.scope.lookbackDaysDefault,
            linkedInLabel=regions_cfg.allOption.linkedInLabel,
            linkedInQuery=regions_cfg.allOption.linkedInQuery,
            availableRegions=available_regions,
        )

    return MetaResponse(
        brand=BrandMeta(
            name=cfg.brand.name,
            tagline=cfg.brand.tagline,
            subtitle=cfg.brand.subtitle,
            metaTitle=cfg.brand.meta_title,
            metaDescription=cfg.brand.meta_description,
        ),
        scope=scope_meta,
        taxonomy=TaxonomyMeta(
            companyModels=[
                CompanyModelMeta(
                    id=m.id,  # type: ignore[arg-type]
                    labelSv=m.labelSv,
                    labelEn=m.labelEn,
                    shortLabel=m.shortLabel,
                    description=m.description,
                )
                for m in cfg.taxonomy.companyModels
            ],
            verticals=cfg.taxonomy.verticals,  # type: ignore[arg-type]
            seniorityProfiles=cfg.taxonomy.seniorityProfiles,  # type: ignore[arg-type]
            trustBadges=[
                TrustBadgeMeta(
                    id=t.id,  # type: ignore[arg-type]
                    label=t.label,
                    shortLabel=t.shortLabel,
                    description=t.description,
                )
                for t in cfg.taxonomy.trustBadges
            ],
        ),
        datasetStats=DatasetStats(**stats),
    )
