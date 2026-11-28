"""GET /api/v1/meta — brand, regional scope, canonical taxonomy, and dataset stats."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.schemas import (
    AreaMeta,
    BrandMeta,
    CompanyModelMeta,
    DatasetStats,
    MetaResponse,
    ScopeMeta,
    TaxonomyMeta,
    TrustBadgeMeta,
)
from app.config import load_app_config
from app.db.repository import get_meta_stats
from app.db.session import get_connection

router = APIRouter()


@router.get("/meta", response_model=MetaResponse, operation_id="getDirectoryMeta")
def get_directory_meta() -> MetaResponse:
    """Return dynamic brand copy from config/appConfig.json, taxonomy, and live SQLite stats."""
    cfg = load_app_config()
    conn = get_connection()
    try:
        stats = get_meta_stats(conn)
    finally:
        conn.close()

    return MetaResponse(
        brand=BrandMeta(
            name=cfg.brand.name,
            tagline=cfg.brand.tagline,
            subtitle=cfg.brand.subtitle,
            metaTitle=cfg.brand.meta_title,
            metaDescription=cfg.brand.meta_description,
        ),
        scope=ScopeMeta(
            regionDisplayName=cfg.scope.regionDisplayName,
            countryCode=cfg.scope.countryCode,
            county=AreaMeta(code=cfg.scope.county.code, name=cfg.scope.county.name),
            primaryMunicipality=AreaMeta(
                code=cfg.scope.primaryMunicipality.code,
                name=cfg.scope.primaryMunicipality.name,
            ),
            metroMunicipalities=[
                AreaMeta(code=m.code, name=m.name) for m in cfg.scope.metroMunicipalities
            ],
            lookbackDaysDefault=cfg.scope.lookbackDaysDefault,
        ),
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
