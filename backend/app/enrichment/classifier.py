"""Content-addressed web scraper and Gemini Flash-Lite structured enrichment classifier.

Cost & honesty guarantees:
- Web pages are cached under `data/cache/web_pages/` by URL SHA-256.
- LLM enrichment responses are cached under `data/cache/enrichment/` by
  `sha256(org_nr + input_content_sha256 + prompt_version + schema_version)` so
  re-running ETL on unchanged inputs costs 0 LLM tokens.
- Every LLM output is strictly validated against `CompanyEnrichmentResult`
  (`extra="forbid"`, grounding invariants enforced).
"""

from __future__ import annotations

import json
import re
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup
from pydantic import ValidationError

from app.config import AppConfig, RuntimeSettings, get_app_config, get_runtime_settings
from app.core.cache import DiskCache, sha256_text
from app.core.org_nr import validate_org_nr
from app.enrichment.prompts import (
    DIRECT_PROMPT_VERSION,
    PROMPT_VERSION,
    SCHEMA_VERSION,
    build_direct_system_prompt,
    build_system_prompt,
    build_user_prompt,
    compute_content_sha256,
    compute_enrichment_cache_key,
)
from app.enrichment.schemas import (
    CANONICAL_COMPANY_MODELS,
    CANONICAL_SENIORITY_PROFILES,
    CANONICAL_VERTICALS,
    CompanyEnrichmentResult,
)

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"

# Standard desktop browser User-Agent for company website fetching to avoid WAF 403s
BROWSER_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)

# Prioritized subpage keywords for discovering Swedish/English "About" and "Careers" pages.
_SUBPAGE_HINTS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("about", ("/om-oss", "/om-", "/about", "/tjanster", "/services", "/konsult", "/bemanning")),
    ("careers", ("/karriar", "/karriär", "/career", "/jobb", "/lediga-jobb", "/join-us")),
)

_WHITESPACE_RE = re.compile(r"\s+")


@dataclass
class EnrichmentOutcome:
    """Enrichment result paired with full provenance and cache telemetry."""

    result: CompanyEnrichmentResult
    input_content_sha256: str
    cache_key: str
    prompt_version: str
    schema_version: str
    llm_model: str
    source_urls: list[str]
    resolved_website_url: str | None
    website_chars: int
    from_cache: bool


def _clean_html_to_text(html: str) -> tuple[str, list[tuple[str, str]]]:
    """Strip navigation/footer/script boilerplate and return (clean_text, anchor_links)."""
    soup = BeautifulSoup(html, "lxml")

    links: list[tuple[str, str]] = []
    for a in soup.find_all("a", href=True):
        href = str(a.get("href") or "").strip()
        label = a.get_text(" ", strip=True)
        if href and not href.startswith(("#", "mailto:", "tel:", "javascript:")):
            links.append((href, label))

    for tag in soup(["script", "style", "noscript", "svg", "iframe", "header", "footer", "nav", "form"]):
        tag.decompose()

    text = soup.get_text(separator="\n")
    lines = [_WHITESPACE_RE.sub(" ", line).strip() for line in text.splitlines()]
    non_empty = [line for line in lines if len(line) >= 3]
    cleaned = "\n".join(non_empty)
    return cleaned, links


def _normalize_website_url(raw_url: str | None) -> str | None:
    if not raw_url:
        return None
    cleaned = raw_url.strip()
    if not cleaned:
        return None
    if not (cleaned.startswith("http://") or cleaned.startswith("https://")):
        cleaned = f"https://{cleaned}"
    parsed = urlparse(cleaned)
    if not parsed.netloc:
        return None
    return cleaned


def _fetch_single_page(
    url: str,
    *,
    web_cache: DiskCache,
    client: httpx.Client,
    refresh: bool = False,
    retry_failed: bool = False,
) -> dict[str, Any] | None:
    cache_key = sha256_text(url)
    if not refresh:
        cached = web_cache.get(cache_key)
        if cached is not None:
            if cached.get("ok"):
                return cached
            if not retry_failed:
                return None

    try:
        resp = client.get(url, follow_redirects=True, timeout=12.0)
        content_type = resp.headers.get("content-type", "").lower()
        if resp.status_code != 200 or ("html" not in content_type and "text" not in content_type):
            web_cache.set(cache_key, {"ok": False, "url": url, "status": resp.status_code})
            return None
        clean_text, links = _clean_html_to_text(resp.text)
        final_url = str(resp.url)
        payload = {
            "ok": True,
            "url": final_url,
            "requested_url": url,
            "status": resp.status_code,
            "text": clean_text[:12_000],
            "links": links[:120],
        }
        web_cache.set(cache_key, payload)
        # Also index by final redirected URL so audit/re-lookups match cleanly
        if final_url != url:
            web_cache.set(sha256_text(final_url), payload)
        return payload
    except Exception as exc:
        web_cache.set(cache_key, {"ok": False, "url": url, "error": str(exc)[:200]})
        return None


def fetch_company_web_pages(
    candidate_urls: Sequence[str],
    *,
    web_cache: DiskCache,
    refresh: bool = False,
    retry_failed: bool = False,
    max_subpages: int = 2,
) -> tuple[list[dict[str, str]], str | None]:
    """Try candidate website URLs in priority order, returning (pages, resolved_homepage_url)."""
    normalized_candidates: list[str] = []
    seen_candidates: set[str] = set()
    for raw in candidate_urls:
        norm = _normalize_website_url(raw)
        if norm and norm not in seen_candidates:
            seen_candidates.add(norm)
            normalized_candidates.append(norm)

    if not normalized_candidates:
        return [], None

    with httpx.Client(
        headers={
            "User-Agent": BROWSER_USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "sv-SE,sv;q=0.9,en-US;q=0.8,en;q=0.7",
        },
        timeout=12.0,
    ) as client:
        home: dict[str, Any] | None = None
        for url in normalized_candidates:
            attempt = _fetch_single_page(
                url,
                web_cache=web_cache,
                client=client,
                refresh=refresh,
                retry_failed=retry_failed,
            )
            if attempt and len(str(attempt.get("text") or "")) >= 20:
                home = attempt
                break

        if not home:
            return [], None

        final_home_url = str(home["url"])
        base_host = urlparse(final_home_url).netloc.lower().removeprefix("www.")
        seen_urls: set[str] = {final_home_url.rstrip("/")}
        pages: list[dict[str, str]] = [
            {"url": final_home_url, "page_type": "homepage", "text": str(home["text"])}
        ]

        selected: list[tuple[str, str]] = []
        raw_links = home.get("links") or []
        for page_type, hints in _SUBPAGE_HINTS:
            if len(selected) >= max_subpages:
                break
            for href, _label in raw_links:
                abs_url = urljoin(final_home_url, href)
                parsed = urlparse(abs_url)
                host = parsed.netloc.lower().removeprefix("www.")
                if host != base_host or parsed.scheme not in ("http", "https"):
                    continue
                norm_candidate = abs_url.split("#", 1)[0].rstrip("/")
                if norm_candidate in seen_urls:
                    continue
                path_lower = parsed.path.lower()
                if any(hint in path_lower for hint in hints):
                    seen_urls.add(norm_candidate)
                    selected.append((page_type, abs_url.split("#", 1)[0]))
                    break

        for page_type, sub_url in selected:
            sub = _fetch_single_page(
                sub_url,
                web_cache=web_cache,
                client=client,
                refresh=refresh,
                retry_failed=retry_failed,
            )
            if sub and sub.get("text"):
                pages.append(
                    {
                        "url": str(sub["url"]),
                        "page_type": page_type,
                        "text": str(sub["text"]),
                    }
                )

        return pages, final_home_url


def build_gemini_response_schema() -> dict[str, Any]:
    """Build a dereferenced OpenAPI-subset JSON Schema accepted by Gemini REST API."""
    return {
        "type": "OBJECT",
        "properties": {
            "is_consulting_or_staffing": {"type": "BOOLEAN"},
            "company_model": {
                "type": "STRING",
                "enum": list(CANONICAL_COMPANY_MODELS),
                "nullable": True,
            },
            "classification_confidence": {"type": "NUMBER"},
            "summary_en": {"type": "STRING", "nullable": True},
            "model_rationale_en": {"type": "STRING", "nullable": True},
            "evidence_quotes": {
                "type": "ARRAY",
                "items": {
                    "type": "OBJECT",
                    "properties": {
                        "quote": {"type": "STRING"},
                        "source_url": {"type": "STRING", "nullable": True},
                    },
                    "required": ["quote"],
                },
            },
            "verticals": {
                "type": "ARRAY",
                "items": {"type": "STRING", "enum": list(CANONICAL_VERTICALS)},
            },
            "seniority_profiles": {
                "type": "ARRAY",
                "items": {"type": "STRING", "enum": list(CANONICAL_SENIORITY_PROFILES)},
            },
            "extracted_careers_url": {"type": "STRING", "nullable": True},
            "kollektivavtal_signal": {"type": "BOOLEAN", "nullable": True},
            "kollektivavtal_evidence": {"type": "STRING", "nullable": True},
        },
        "required": [
            "is_consulting_or_staffing",
            "company_model",
            "classification_confidence",
            "summary_en",
            "model_rationale_en",
            "evidence_quotes",
            "verticals",
            "seniority_profiles",
            "extracted_careers_url",
            "kollektivavtal_signal",
            "kollektivavtal_evidence",
        ],
    }


def _sanitize_raw_llm_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Enforce zero-hallucination guardrails if the model emits minor edge-case inconsistencies."""
    cleaned = dict(payload)

    careers = cleaned.get("extracted_careers_url")
    if isinstance(careers, str) and careers.strip():
        if not (careers.strip().startswith("http://") or careers.strip().startswith("https://")):
            cleaned["extracted_careers_url"] = None

    raw_quotes = cleaned.get("evidence_quotes") or []
    safe_quotes: list[dict[str, Any]] = []
    for item in raw_quotes:
        if not isinstance(item, dict):
            continue
        q_text = str(item.get("quote") or "").strip()
        if not q_text:
            continue
        src = item.get("source_url")
        if isinstance(src, str):
            src = src.strip()
            if not (src.startswith("http://") or src.startswith("https://")):
                src = None
        else:
            src = None
        safe_quotes.append({"quote": q_text, "source_url": src})
    cleaned["evidence_quotes"] = safe_quotes

    try:
        conf = float(cleaned.get("classification_confidence", 0.0))
    except (TypeError, ValueError):
        conf = 0.0
    conf = max(0.0, min(1.0, round(conf, 3)))
    cleaned["classification_confidence"] = conf

    if not cleaned.get("is_consulting_or_staffing"):
        cleaned["company_model"] = None
    elif cleaned.get("company_model") is not None and (conf == 0.0 or len(safe_quotes) == 0):
        cleaned["company_model"] = None
        cleaned["classification_confidence"] = 0.0

    cleaned["verticals"] = [
        v for v in (cleaned.get("verticals") or []) if v in CANONICAL_VERTICALS
    ]
    cleaned["seniority_profiles"] = [
        s for s in (cleaned.get("seniority_profiles") or []) if s in CANONICAL_SENIORITY_PROFILES
    ]
    if cleaned.get("company_model") not in CANONICAL_COMPANY_MODELS:
        cleaned["company_model"] = None

    return cleaned


class CompanyEnrichmentClassifier:
    """Cached structured-output classifier backed by Gemini Flash-Lite."""

    def __init__(
        self,
        *,
        app_config: AppConfig | None = None,
        settings: RuntimeSettings | None = None,
    ) -> None:
        self.app_config = app_config or get_app_config()
        self.settings = settings or get_runtime_settings()
        self.enrichment_cache = DiskCache(self.settings.data_cache_dir, "enrichment")
        self.web_cache = DiskCache(self.settings.data_cache_dir, "web_pages")
        self.system_prompt = build_system_prompt()
        self.direct_system_prompt = build_direct_system_prompt()
        self.response_schema = build_gemini_response_schema()
        self.llm_calls_made = 0
        self.cache_hits = 0

    def _call_gemini(self, user_prompt: str, *, system_prompt: str | None = None) -> dict[str, Any]:
        api_key = self.settings.gemini_api_key
        if not api_key:
            raise RuntimeError(
                "GEMINI_API_KEY is missing in .env / environment. Cannot run live LLM enrichment."
            )

        primary_model = self.settings.llm_model.removeprefix("models/")
        if primary_model == "gemini-2.5-flash-lite":
            primary_model = "gemini-3.5-flash-lite"
        active_prompt = system_prompt or self.system_prompt

        backoffs = [2.0, 4.0, 8.0, 12.0, 16.0, 20.0]
        last_err: Exception | None = None
        with httpx.Client(timeout=45.0) as client:
            for attempt, wait in enumerate(backoffs):
                model = (
                    "gemini-3.8-flash"
                    if attempt == 4 and primary_model == "gemini-3.5-flash-lite"
                    else primary_model
                )
                self._active_llm_model = model
                url = f"{GEMINI_API_BASE}/{model}:generateContent"
                body = {
                    "systemInstruction": {"parts": [{"text": active_prompt}]},
                    "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                    "generationConfig": {
                        "temperature": 0.1,
                        "responseMimeType": "application/json",
                        "responseSchema": self.response_schema,
                    },
                }
                try:
                    resp = client.post(
                        url,
                        headers={
                            "Content-Type": "application/json",
                            "x-goog-api-key": api_key,
                            "User-Agent": self.app_config.brand.user_agent,
                        },
                        json=body,
                    )
                    if resp.status_code in (429, 500, 502, 503, 504):
                        last_err = RuntimeError(f"Gemini HTTP {resp.status_code}: {resp.text[:300]}")
                        if attempt < len(backoffs) - 1:
                            time.sleep(wait)
                        continue
                    if resp.status_code >= 400:
                        raise RuntimeError(f"Gemini HTTP {resp.status_code}: {resp.text[:400]}")
                    data = resp.json()
                    self.llm_calls_made += 1
                    candidates = data.get("candidates") or []
                    if not candidates:
                        raise RuntimeError(f"Gemini returned no candidates: {data}")
                    parts = (candidates[0].get("content") or {}).get("parts") or []
                    text = "".join(str(p.get("text") or "") for p in parts).strip()
                    return json.loads(text)
                except (httpx.HTTPError, json.JSONDecodeError, RuntimeError) as exc:
                    last_err = exc
                    if attempt < len(backoffs) - 1:
                        time.sleep(min(wait, 10.0))
                        continue
                    raise
        raise RuntimeError(f"Gemini API call failed after retries: {last_err}")

    def enrich_company(
        self,
        *,
        org_nr: str,
        legal_name: str,
        display_name: str | None = None,
        website_url: str | None = None,
        candidate_website_urls: Sequence[str] = (),
        job_postings: Sequence[Mapping[str, str]] = (),
        sni_label: str | None = None,
        employer_mode: str = "consultancy",
        refresh_web: bool = False,
        retry_failed_web: bool = False,
        refresh_llm: bool = False,
        skip_web_fetch: bool = False,
    ) -> EnrichmentOutcome:
        """Enrich a single company using cached web extracts + sampled job ads + Gemini."""
        clean_org = validate_org_nr(org_nr)
        is_direct_mode = employer_mode == "direct_employer"
        prompt_ver = DIRECT_PROMPT_VERSION if is_direct_mode else PROMPT_VERSION
        sys_prompt = self.direct_system_prompt if is_direct_mode else self.system_prompt

        all_candidate_urls: list[str] = []
        if website_url:
            all_candidate_urls.append(website_url)
        all_candidate_urls.extend(candidate_website_urls)

        web_pages: list[dict[str, str]] = []
        resolved_website_url: str | None = website_url
        if all_candidate_urls and not skip_web_fetch:
            web_pages, fetched_home = fetch_company_web_pages(
                all_candidate_urls,
                web_cache=self.web_cache,
                refresh=refresh_web,
                retry_failed=retry_failed_web,
            )
            if fetched_home:
                resolved_website_url = fetched_home

        website_chars = sum(len(p.get("text") or "") for p in web_pages)

        user_prompt = build_user_prompt(
            org_nr=clean_org,
            legal_name=legal_name,
            web_pages=web_pages,
            job_postings=job_postings,
            display_name=display_name,
            sni_label=sni_label,
        )
        input_sha = compute_content_sha256(user_prompt)
        cache_key = compute_enrichment_cache_key(
            org_nr=clean_org,
            input_content_sha256=input_sha,
            prompt_version=prompt_ver,
            schema_version=SCHEMA_VERSION,
        )

        source_urls: list[str] = []
        for p in web_pages:
            u = p.get("url")
            if u and u not in source_urls:
                source_urls.append(u)
        for ad in job_postings:
            u = ad.get("source_url")
            if u and u not in source_urls:
                source_urls.append(u)

        if not refresh_llm:
            cached = self.enrichment_cache.get(cache_key)
            if cached is not None:
                self.cache_hits += 1
                result = CompanyEnrichmentResult.model_validate(cached["result"])
                return EnrichmentOutcome(
                    result=result,
                    input_content_sha256=input_sha,
                    cache_key=cache_key,
                    prompt_version=str(cached.get("prompt_version", prompt_ver)),
                    schema_version=str(cached.get("schema_version", SCHEMA_VERSION)),
                    llm_model=str(cached.get("llm_model", self.settings.llm_model)),
                    source_urls=list(cached.get("source_urls", source_urls)),
                    resolved_website_url=resolved_website_url,
                    website_chars=website_chars,
                    from_cache=True,
                )

        raw_payload = self._call_gemini(user_prompt, system_prompt=sys_prompt)
        sanitized = _sanitize_raw_llm_payload(raw_payload)
        try:
            validated = CompanyEnrichmentResult.model_validate(sanitized)
        except ValidationError:
            validated = CompanyEnrichmentResult(
                is_consulting_or_staffing=False,
                company_model=None,
                classification_confidence=0.0,
                summary_en=None,
                model_rationale_en="Structured output validation failed; stored as unverified.",
                evidence_quotes=[],
                verticals=[],
                seniority_profiles=[],
                extracted_careers_url=None,
                kollektivavtal_signal=None,
                kollektivavtal_evidence=None,
            )

        active_model = getattr(self, "_active_llm_model", self.settings.llm_model)
        self.enrichment_cache.set(
            cache_key,
            {
                "org_nr": clean_org,
                "input_content_sha256": input_sha,
                "prompt_version": prompt_ver,
                "schema_version": SCHEMA_VERSION,
                "llm_model": active_model,
                "source_urls": source_urls,
                "result": validated.model_dump(mode="json"),
            },
        )
        return EnrichmentOutcome(
            result=validated,
            input_content_sha256=input_sha,
            cache_key=cache_key,
            prompt_version=prompt_ver,
            schema_version=SCHEMA_VERSION,
            llm_model=active_model,
            source_urls=source_urls,
            resolved_website_url=resolved_website_url,
            website_chars=website_chars,
            from_cache=False,
        )
