"""Centralized application & environment configuration loader.

All brand strings, regional scope codes, and canonical taxonomy definitions
are loaded exclusively from `config/appConfig.json` so rebranding requires
editing only `brand.name` in that single file.
"""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_APP_CONFIG_PATH = REPO_ROOT / "config" / "appConfig.json"
DEFAULT_REGIONS_CONFIG_PATH = REPO_ROOT / "config" / "regions.json"
DEFAULT_ENV_PATH = REPO_ROOT / ".env"


class BrandConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    tagline: str
    subtitle: str
    metaTitleTemplate: str
    metaDescriptionTemplate: str
    userAgentTemplate: str

    @property
    def meta_title(self) -> str:
        return self.metaTitleTemplate.format(brandName=self.name)

    @property
    def meta_description(self) -> str:
        return self.metaDescriptionTemplate.format(brandName=self.name)

    @property
    def user_agent(self) -> str:
        return self.userAgentTemplate.format(brandName=self.name)


class AreaCode(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str
    name: str


class ScopeConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    regionDisplayName: str
    countryCode: str
    county: AreaCode
    primaryMunicipality: AreaCode
    metroMunicipalities: list[AreaCode] = Field(default_factory=list)
    lookbackDaysDefault: int = Field(..., ge=1, le=365)


class CompanyModelDef(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    labelSv: str
    labelEn: str
    shortLabel: str
    description: str


class TrustBadgeDef(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    label: str
    shortLabel: str
    description: str


class TaxonomyConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    companyModels: list[CompanyModelDef]
    verticals: list[str]
    seniorityProfiles: list[str]
    trustBadges: list[TrustBadgeDef]


class AppConfig(BaseModel):
    model_config = ConfigDict(extra="ignore")

    brand: BrandConfig
    scope: ScopeConfig
    taxonomy: TaxonomyConfig


class RuntimeSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    database_url: str
    data_cache_dir: Path
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    llm_model: str = "gemini-3.5-flash-lite"
    gemini_api_key: str = ""
    openai_api_key: str = ""

    @property
    def sqlite_db_path(self) -> Path:
        if not self.database_url.startswith("sqlite:///"):
            raise ValueError(f"Expected sqlite:/// DATABASE_URL, got {self.database_url!r}")
        raw_path = self.database_url.removeprefix("sqlite:///")
        path = Path(raw_path)
        if not path.is_absolute():
            path = (REPO_ROOT / path).resolve()
        return path


def load_app_config(config_path: Path = DEFAULT_APP_CONFIG_PATH) -> AppConfig:
    """Load and validate `config/appConfig.json`."""
    with config_path.open("r", encoding="utf-8") as fh:
        raw: dict[str, Any] = json.load(fh)
    return AppConfig.model_validate(raw)


def load_runtime_settings(env_path: Path = DEFAULT_ENV_PATH) -> RuntimeSettings:
    """Load runtime environment settings from `.env` + process environment."""
    if env_path.exists():
        load_dotenv(env_path, override=False)

    raw_cache = os.getenv("DATA_CACHE_DIR", "data/cache")
    cache_path = Path(raw_cache)
    if not cache_path.is_absolute():
        cache_path = (REPO_ROOT / cache_path).resolve()

    return RuntimeSettings(
        database_url=os.getenv("DATABASE_URL", "sqlite:///data/local/konsultapp.db"),
        data_cache_dir=cache_path,
        api_host=os.getenv("API_HOST", "0.0.0.0"),
        api_port=int(os.getenv("API_PORT", "8000")),
        llm_model=os.getenv("LLM_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite",
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
    )


class RegionConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    displayName: str
    shortName: str
    isDefault: bool = False
    queryMode: Literal["municipalities", "county"]
    county: AreaCode
    primaryMunicipality: AreaCode
    municipalities: list[AreaCode] = Field(default_factory=list)
    linkedInLabel: str
    linkedInQuery: str


class AllRegionOption(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: Literal["all"] = "all"
    displayName: str
    shortName: str
    linkedInLabel: str
    linkedInQuery: str


class RegionsConfig(BaseModel):
    model_config = ConfigDict(extra="ignore")

    defaultRegionId: str
    allOption: AllRegionOption
    regions: list[RegionConfig]

    def region_map(self) -> dict[str, RegionConfig]:
        return {r.id: r for r in self.regions}

    def get_region(self, region_id: str) -> RegionConfig:
        mapping = self.region_map()
        if region_id not in mapping:
            raise KeyError(f"Unknown region_id: {region_id!r}")
        return mapping[region_id]


@lru_cache(maxsize=1)
def get_app_config() -> AppConfig:
    return load_app_config()


def load_regions_config(config_path: Path = DEFAULT_REGIONS_CONFIG_PATH) -> RegionsConfig:
    """Load and validate `config/regions.json`."""
    with config_path.open("r", encoding="utf-8") as fh:
        raw: dict[str, Any] = json.load(fh)
    return RegionsConfig.model_validate(raw)


@lru_cache(maxsize=1)
def get_regions_config() -> RegionsConfig:
    return load_regions_config()


def resolve_region(
    region_id: str | None,
    regions_cfg: RegionsConfig | None = None,
) -> tuple[str, RegionConfig | None]:
    """Resolve `region_id` (defaulting to config default) into `(canonical_id, RegionConfig | None)`."""
    cfg = regions_cfg or get_regions_config()
    target = (region_id or cfg.defaultRegionId).strip().lower()
    if target == cfg.allOption.id:
        return "all", None
    return target, cfg.get_region(target)


@lru_cache(maxsize=1)
def get_runtime_settings() -> RuntimeSettings:
    return load_runtime_settings()
