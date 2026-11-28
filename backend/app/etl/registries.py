"""Almega Kompetensföretagen & Innovationsföretagen registry fetchers and org_nr matchers."""

from __future__ import annotations

import base64
import datetime as dt
import json
import re
import zlib
from dataclasses import dataclass
from typing import Any

import httpx

from app.config import AppConfig, RuntimeSettings, get_app_config, get_runtime_settings
from app.core.cache import DiskCache
from app.core.org_nr import normalize_org_nr

KF_AUTHORIZED_API = "https://www.kompetensforetagen.se/api/wp/v2/pages/18692"
KF_AUTHORIZED_PUBLIC_URL = "https://www.kompetensforetagen.se/auktoriserade-foretag/"
KF_MEMBERS_API = "https://www.kompetensforetagen.se/api/wp/v2/pages/1990"
KF_MEMBERS_PUBLIC_URL = "https://www.kompetensforetagen.se/medlemsforetag/"
IF_MEMBERS_API = "https://www.innovationsforetagen.se/api/wp/v2/pages/7288"
IF_MEMBERS_PUBLIC_URL = "https://www.innovationsforetagen.se/medlemsforetag/"


@dataclass
class RegistryMatch:
    """Authoritative Swedish industry association signals keyed by canonical 10-digit org_nr."""

    org_nr: str
    has_almega_kompetensforetagen: bool = False
    is_kf_member: bool = False
    has_innovationsforetagen: bool = False
    has_kollektivavtal: bool = False
    website_url: str | None = None
    hq_municipality: str | None = None
    trust_source_url: str | None = None
    verified_at: str | None = None


def _clean_url(raw: Any) -> str | None:
    if not raw:
        return None
    text = str(raw).strip()
    if not text:
        return None
    if not (text.startswith("http://") or text.startswith("https://")):
        text = f"https://{text}"
    return text


def _fetch_wp_members(
    client: httpx.Client,
    api_url: str,
    cache: DiskCache,
    cache_key: str,
    *,
    refresh: bool = False,
) -> list[dict[str, Any]]:
    if not refresh:
        cached = cache.get(cache_key)
        if isinstance(cached, list):
            return cached

    resp = client.get(api_url, timeout=30.0)
    resp.raise_for_status()
    page = resp.json()
    html = (page.get("content") or {}).get("rendered") or ""
    match = re.search(r'data-members="([^"]+)"', html)
    if not match:
        return []
    raw_bytes = base64.b64decode(match.group(1))
    records = json.loads(zlib.decompress(raw_bytes, -zlib.MAX_WBITS).decode("utf-8"))
    if isinstance(records, list):
        cache.set(cache_key, records)
        return records
    return []


def _extract_record_org_nr(rec: dict[str, Any]) -> str | None:
    for key in ("orgNumber", "org_nr", "organizationNumber", "orgnr", "corporateIdentityNumber"):
        if key in rec and rec[key]:
            norm = normalize_org_nr(rec[key], require_legal_entity=True)
            if norm:
                return norm
    return None


def _extract_record_website(rec: dict[str, Any]) -> str | None:
    for key in ("website", "web", "url", "homepage", "websiteUrl"):
        val = rec.get(key)
        if val and isinstance(val, str) and val.strip():
            return _clean_url(val)
    return None


def _extract_record_city(rec: dict[str, Any]) -> str | None:
    for key in ("city", "municipality", "ort", "postOrt"):
        val = rec.get(key)
        if val and isinstance(val, str) and val.strip():
            return val.strip()
    return None


def load_almega_registries(
    *,
    app_config: AppConfig | None = None,
    settings: RuntimeSettings | None = None,
    refresh: bool = False,
) -> dict[str, RegistryMatch]:
    """Load Almega Kompetensföretagen & Innovationsföretagen registries keyed by 10-digit org_nr."""
    cfg = app_config or get_app_config()
    rt = settings or get_runtime_settings()
    cache = DiskCache(rt.data_cache_dir, "registries")
    now_iso = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")

    with httpx.Client(
        headers={"User-Agent": cfg.brand.user_agent, "Accept": "application/json"}
    ) as client:
        kf_auth = _fetch_wp_members(client, KF_AUTHORIZED_API, cache, "almega_kf_authorized", refresh=refresh)
        kf_all = _fetch_wp_members(client, KF_MEMBERS_API, cache, "almega_kf_members", refresh=refresh)
        if_all = _fetch_wp_members(client, IF_MEMBERS_API, cache, "almega_if_members", refresh=refresh)

    matches: dict[str, RegistryMatch] = {}

    def get_or_create(org_nr: str) -> RegistryMatch:
        if org_nr not in matches:
            matches[org_nr] = RegistryMatch(org_nr=org_nr, verified_at=now_iso)
        return matches[org_nr]

    # Almega Kompetensföretagen Authorized (requires Kollektivavtal by authorization charter)
    for rec in kf_auth:
        org_nr = _extract_record_org_nr(rec)
        if not org_nr:
            continue
        m = get_or_create(org_nr)
        m.has_almega_kompetensforetagen = True
        m.is_kf_member = True
        m.has_kollektivavtal = True
        m.trust_source_url = m.trust_source_url or KF_AUTHORIZED_PUBLIC_URL
        m.website_url = m.website_url or _extract_record_website(rec)
        m.hq_municipality = m.hq_municipality or _extract_record_city(rec)

    # Almega Kompetensföretagen Members (membership includes Almega employer association / kollektivavtal)
    for rec in kf_all:
        org_nr = _extract_record_org_nr(rec)
        if not org_nr:
            continue
        m = get_or_create(org_nr)
        m.is_kf_member = True
        m.has_kollektivavtal = True
        m.trust_source_url = m.trust_source_url or KF_MEMBERS_PUBLIC_URL
        m.website_url = m.website_url or _extract_record_website(rec)
        m.hq_municipality = m.hq_municipality or _extract_record_city(rec)

    # Almega Innovationsföretagen Members (engineering/tech/architecture consultancies)
    for rec in if_all:
        org_nr = _extract_record_org_nr(rec)
        if not org_nr:
            continue
        m = get_or_create(org_nr)
        m.has_innovationsforetagen = True
        m.has_kollektivavtal = True
        m.trust_source_url = m.trust_source_url or IF_MEMBERS_PUBLIC_URL
        m.website_url = m.website_url or _extract_record_website(rec)
        m.hq_municipality = m.hq_municipality or _extract_record_city(rec)

    return matches
