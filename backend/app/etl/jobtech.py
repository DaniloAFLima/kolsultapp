"""JobTech Platsbanken inverted discovery client (Greater Gothenburg active + 90-day historical)."""

from __future__ import annotations

import datetime as dt
import time
from typing import Any
from urllib.parse import urlencode

import httpx

from app.config import AppConfig, RuntimeSettings, get_app_config, get_runtime_settings
from app.core.cache import DiskCache

JOBSEARCH_BASE = "https://jobsearch.api.jobtechdev.se/search"
HISTORICAL_BASE = "https://historical.api.jobtechdev.se/search"

# JobTech Search API hard ceiling: offset + limit <= 2000
JOBTECH_MAX_WINDOW = 2000
PAGE_LIMIT = 100
POLITE_DELAY_SEC = 0.10


def _http_get_json(
    client: httpx.Client,
    url: str,
    *,
    retries: int = 4,
) -> dict[str, Any]:
    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            resp = client.get(url, timeout=30.0)
            if resp.status_code in (429, 500, 502, 503, 504) and attempt < retries - 1:
                time.sleep(1.5 * (2**attempt))
                continue
            resp.raise_for_status()
            return resp.json()
        except (httpx.HTTPError, ValueError) as exc:
            last_err = exc
            if attempt < retries - 1:
                time.sleep(1.5 * (2**attempt))
                continue
            raise
    raise RuntimeError(f"JobTech GET failed for {url}: {last_err}")


def _fetch_jobtech_slice(
    client: httpx.Client,
    base_url: str,
    params: dict[str, str],
    *,
    start_dt: dt.datetime | None = None,
    end_dt: dt.datetime | None = None,
    from_param: str = "published-after",
    to_param: str = "published-before",
    depth: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    """Fetch all ads for a JobTech query, recursively splitting when total > 2000."""
    q = dict(params)
    if start_dt is not None:
        q[from_param] = start_dt.strftime("%Y-%m-%dT%H:%M:%S")
    if end_dt is not None:
        q[to_param] = end_dt.strftime("%Y-%m-%dT%H:%M:%S")

    probe_url = f"{base_url}?{urlencode(dict(q, limit='1', offset='0'))}"
    probe_data = _http_get_json(client, probe_url)
    total = int(probe_data.get("total", {}).get("value", 0))
    time.sleep(POLITE_DELAY_SEC)

    if total == 0:
        return [], 0

    if total > JOBTECH_MAX_WINDOW and depth < 7:
        now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None, microsecond=0)
        if start_dt is None and end_dt is None:
            pivot = (now - dt.timedelta(days=14)).replace(microsecond=0)
            left, _ = _fetch_jobtech_slice(
                client,
                base_url,
                params,
                start_dt=None,
                end_dt=pivot,
                from_param=from_param,
                to_param=to_param,
                depth=depth + 1,
            )
            right, _ = _fetch_jobtech_slice(
                client,
                base_url,
                params,
                start_dt=pivot,
                end_dt=now + dt.timedelta(days=1),
                from_param=from_param,
                to_param=to_param,
                depth=depth + 1,
            )
            return left + right, total
        if start_dt is None and end_dt is not None:
            pivot = (end_dt - dt.timedelta(days=30)).replace(microsecond=0)
            left, _ = _fetch_jobtech_slice(
                client,
                base_url,
                params,
                start_dt=None,
                end_dt=pivot,
                from_param=from_param,
                to_param=to_param,
                depth=depth + 1,
            )
            right, _ = _fetch_jobtech_slice(
                client,
                base_url,
                params,
                start_dt=pivot,
                end_dt=end_dt,
                from_param=from_param,
                to_param=to_param,
                depth=depth + 1,
            )
            return left + right, total
        if start_dt is not None and end_dt is not None:
            mid = (start_dt + (end_dt - start_dt) / 2).replace(microsecond=0)
            if start_dt < mid < end_dt:
                left, _ = _fetch_jobtech_slice(
                    client,
                    base_url,
                    params,
                    start_dt=start_dt,
                    end_dt=mid,
                    from_param=from_param,
                    to_param=to_param,
                    depth=depth + 1,
                )
                right, _ = _fetch_jobtech_slice(
                    client,
                    base_url,
                    params,
                    start_dt=mid,
                    end_dt=end_dt,
                    from_param=from_param,
                    to_param=to_param,
                    depth=depth + 1,
                )
                return left + right, total

    hits: list[dict[str, Any]] = []
    cap = min(total, JOBTECH_MAX_WINDOW)
    for offset in range(0, cap, PAGE_LIMIT):
        page_url = f"{base_url}?{urlencode(dict(q, limit=str(PAGE_LIMIT), offset=str(offset)))}"
        page_data = _http_get_json(client, page_url)
        batch = page_data.get("hits", [])
        hits.extend(batch)
        time.sleep(POLITE_DELAY_SEC)
        if len(batch) < PAGE_LIMIT:
            break

    return hits, total


def _metro_municipality_codes(cfg: AppConfig) -> list[str]:
    if cfg.scope.metroMunicipalities:
        return [m.code for m in cfg.scope.metroMunicipalities]
    return [cfg.scope.primaryMunicipality.code]


def fetch_active_gothenburg_ads(
    *,
    app_config: AppConfig | None = None,
    settings: RuntimeSettings | None = None,
    refresh: bool = False,
) -> list[dict[str, Any]]:
    """Fetch (or read cached) deduplicated active JobTech ads across Greater Gothenburg (`Storgöteborg`)."""
    cfg = app_config or get_app_config()
    rt = settings or get_runtime_settings()
    cache = DiskCache(rt.data_cache_dir, "jobtech")
    muni_codes = _metro_municipality_codes(cfg)

    deduped: dict[str, dict[str, Any]] = {}
    with httpx.Client(
        headers={"User-Agent": cfg.brand.user_agent, "Accept": "application/json"}
    ) as client:
        for muni_code in muni_codes:
            cache_key = f"active_muni_{muni_code}"
            hits_list: list[dict[str, Any]] | None = None
            if not refresh:
                cached = cache.get(cache_key)
                if isinstance(cached, dict) and isinstance(cached.get("hits"), list):
                    hits_list = cached["hits"]

            if hits_list is None:
                raw_hits, reported_total = _fetch_jobtech_slice(
                    client,
                    JOBSEARCH_BASE,
                    {"municipality": muni_code},
                )
                local_dedup: dict[str, dict[str, Any]] = {}
                for ad in raw_hits:
                    ad_id = str(ad.get("id") or "").strip()
                    if ad_id:
                        local_dedup[ad_id] = ad
                hits_list = list(local_dedup.values())
                cache.set(
                    cache_key,
                    {
                        "municipality_code": muni_code,
                        "reported_total": reported_total,
                        "fetched_unique": len(hits_list),
                        "fetched_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
                        "hits": hits_list,
                    },
                )

            for ad in hits_list:
                ad_id = str(ad.get("id") or "").strip()
                if ad_id:
                    deduped[ad_id] = ad

    return list(deduped.values())


def fetch_historical_metro_ads(
    *,
    app_config: AppConfig | None = None,
    settings: RuntimeSettings | None = None,
    refresh: bool = False,
) -> list[dict[str, Any]]:
    """Fetch (or read cached) 90-day Historical JobTech ads across Greater Gothenburg for recall recovery."""
    cfg = app_config or get_app_config()
    rt = settings or get_runtime_settings()
    cache = DiskCache(rt.data_cache_dir, "jobtech")
    muni_codes = _metro_municipality_codes(cfg)
    lookback_days = cfg.scope.lookbackDaysDefault

    end_dt = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None, microsecond=0)
    start_dt = (end_dt - dt.timedelta(days=lookback_days)).replace(microsecond=0)

    deduped: dict[str, dict[str, Any]] = {}
    with httpx.Client(
        headers={"User-Agent": cfg.brand.user_agent, "Accept": "application/json"}
    ) as client:
        for muni_code in muni_codes:
            cache_key = f"historical_{lookback_days}d_muni_{muni_code}"
            hits_list: list[dict[str, Any]] | None = None
            if not refresh:
                cached = cache.get(cache_key)
                if isinstance(cached, dict) and isinstance(cached.get("hits"), list):
                    hits_list = cached["hits"]

            if hits_list is None:
                raw_hits, reported_total = _fetch_jobtech_slice(
                    client,
                    HISTORICAL_BASE,
                    {"municipality": muni_code},
                    start_dt=start_dt,
                    end_dt=end_dt,
                    from_param="historical-from",
                    to_param="historical-to",
                )
                local_dedup: dict[str, dict[str, Any]] = {}
                for ad in raw_hits:
                    ad_id = str(ad.get("id") or "").strip()
                    if ad_id:
                        local_dedup[ad_id] = ad
                hits_list = list(local_dedup.values())
                cache.set(
                    cache_key,
                    {
                        "municipality_code": muni_code,
                        "lookback_days": lookback_days,
                        "reported_total": reported_total,
                        "fetched_unique": len(hits_list),
                        "fetched_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
                        "hits": hits_list,
                    },
                )

            for ad in hits_list:
                ad_id = str(ad.get("id") or "").strip()
                if ad_id:
                    deduped[ad_id] = ad

    return list(deduped.values())
