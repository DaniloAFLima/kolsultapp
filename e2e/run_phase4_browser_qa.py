"""Phase 4 Live Browser QA Verification (Playwright Desktop 1440x900 + Mobile 390x844 + Single-Line Rebrand).

Run outside the Windows sandbox against local FastAPI + Vite:
    .venv/Scripts/python.exe e2e/run_phase4_browser_qa.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import httpx
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[1]
APP_CONFIG_PATH = REPO_ROOT / "config" / "appConfig.json"
QA_DIR = REPO_ROOT / "docs" / "qa"
SCREENSHOT_DIR = QA_DIR / "screenshots"
RESULTS_PATH = QA_DIR / "playwright-results.json"

API_URL = "http://127.0.0.1:8000"
WEB_URL = "http://localhost:5173"


def _is_up(url: str) -> bool:
    try:
        r = httpx.get(url, timeout=2.0)
        return r.status_code == 200
    except Exception:
        return False


def _wait_for_up(url: str, timeout_sec: float = 30.0) -> None:
    deadline = time.monotonic() + timeout_sec
    while time.monotonic() < deadline:
        if _is_up(url):
            return
        time.sleep(0.4)
    raise RuntimeError(f"Timed out waiting for {url}")


def _terminate_proc(proc: subprocess.Popen[bytes] | None) -> None:
    if proc is None or proc.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
            capture_output=True,
            check=False,
        )
    else:
        proc.terminate()


def main() -> int:
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    spawned_procs: list[subprocess.Popen[bytes]] = []
    results: dict[str, Any] = {
        "rebrand_test": {},
        "desktop": {"checks": {}, "logos": {}, "console_errors": [], "network_errors": []},
        "mobile": {"checks": {}, "console_errors": [], "network_errors": []},
        "defects": [],
    }

    try:
        # 1. Ensure FastAPI and Vite are running
        if not _is_up(f"{API_URL}/health"):
            py_exe = str(REPO_ROOT / ".venv" / "Scripts" / "python.exe")
            api_proc = subprocess.Popen(
                [py_exe, "-m", "uvicorn", "app.main:app", "--app-dir", "backend", "--host", "127.0.0.1", "--port", "8000"],
                cwd=str(REPO_ROOT),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            spawned_procs.append(api_proc)
            _wait_for_up(f"{API_URL}/health", 30.0)

        if not _is_up(WEB_URL):
            web_proc = subprocess.Popen(
                ["npm.cmd", "run", "dev"],
                cwd=str(REPO_ROOT / "frontend"),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            spawned_procs.append(web_proc)
            _wait_for_up(WEB_URL, 30.0)

        with sync_playwright() as p:
            try:
                browser = p.chromium.launch(channel="chrome", headless=True)
            except Exception:
                browser = p.chromium.launch(headless=True)

            # ------------------------------------------------------------------
            # 2. Single-Line Rebrand Test (temporarily mutate config/appConfig.json)
            # ------------------------------------------------------------------
            orig_config_bytes = APP_CONFIG_PATH.read_bytes()
            try:
                orig_text = orig_config_bytes.decode("utf-8")
                assert '"name": "KonsultApp"' in orig_text
                rebranded_text = orig_text.replace('"name": "KonsultApp"', '"name": "GothenburgRadarQA"', 1)
                APP_CONFIG_PATH.write_text(rebranded_text, encoding="utf-8")

                api_meta = httpx.get(f"{API_URL}/api/v1/meta", timeout=5.0).json()
                ctx = browser.new_context(viewport={"width": 1440, "height": 900})
                page = ctx.new_page()
                page.goto(WEB_URL, wait_until="networkidle")
                page.wait_for_selector("h1", timeout=10000)
                h1_text = page.locator("h1").inner_text().strip()
                doc_title = page.title()
                body_text = page.locator("body").inner_text()
                results["rebrand_test"] = {
                    "api_brand_name": api_meta["brand"]["name"],
                    "ui_h1": h1_text,
                    "document_title": doc_title,
                    "residual_konsultapp_in_dom": "KonsultApp" in body_text or "KonsultApp" in doc_title,
                    "passed": (
                        api_meta["brand"]["name"] == "GothenburgRadarQA"
                        and h1_text == "GothenburgRadarQA"
                        and "GothenburgRadarQA" in doc_title
                        and "KonsultApp" not in body_text
                        and "KonsultApp" not in doc_title
                    ),
                }
                ctx.close()
            finally:
                APP_CONFIG_PATH.write_bytes(orig_config_bytes)

            # Confirm restored
            restored_meta = httpx.get(f"{API_URL}/api/v1/meta", timeout=5.0).json()
            results["rebrand_test"]["restored_brand_name"] = restored_meta["brand"]["name"]
            if not results["rebrand_test"]["passed"]:
                results["defects"].append("Single-line rebrand test failed")

            # ------------------------------------------------------------------
            # 3. Desktop 1440x900 Verification
            # ------------------------------------------------------------------
            def _attach_error_listeners(
                page,
                console_errors: list[str],
                net_errors: list[str],
                external_warnings: list[str],
            ) -> None:
                def _on_console(msg):
                    if msg.type != "error":
                        return
                    loc_url = (msg.location or {}).get("url", "")
                    if (
                        "Failed to load resource:" in msg.text
                        and loc_url
                        and not loc_url.startswith((WEB_URL, API_URL))
                    ):
                        external_warnings.append(f"console: {msg.text} ({loc_url})")
                        return
                    console_errors.append(f"{msg.type}: {msg.text} ({loc_url})" if loc_url else f"{msg.type}: {msg.text}")

                def _on_response(resp):
                    if resp.status < 400:
                        return
                    if resp.url.startswith((WEB_URL, API_URL)):
                        net_errors.append(f"HTTP {resp.status} {resp.url}")
                    else:
                        external_warnings.append(f"HTTP {resp.status} {resp.url}")

                page.on("console", _on_console)
                page.on("pageerror", lambda err: console_errors.append(f"pageerror: {err}"))
                page.on("response", _on_response)

            d_ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            d_page = d_ctx.new_page()
            d_console: list[str] = []
            d_net_err: list[str] = []
            d_ext_warn: list[str] = []
            _attach_error_listeners(d_page, d_console, d_net_err, d_ext_warn)

            d_page.goto(WEB_URL, wait_until="networkidle")
            d_page.wait_for_selector('[data-testid="market-pulse-strip"]', timeout=10000)

            pulse_text = d_page.locator('[data-testid="market-pulse-strip"]').inner_text()
            first_card_box = d_page.locator('[data-testid^="company-card-"]').first.bounding_box()
            horiz_overflow = d_page.evaluate("document.documentElement.scrollWidth > window.innerWidth")

            # Logo audit on visible in-viewport images (preserving loading="lazy")
            d_page.wait_for_timeout(1200)
            initial_imgs = d_page.evaluate(
                """() => Array.from(document.querySelectorAll('img'))
                    .filter(img => {
                        const r = img.getBoundingClientRect();
                        return r.top < window.innerHeight && r.bottom > 0;
                    })
                    .map(img => ({
                        alt: img.alt,
                        src: img.src,
                        complete: img.complete,
                        naturalWidth: img.naturalWidth
                    }))"""
            )
            broken_initial = [i for i in initial_imgs if not i["complete"] or i["naturalWidth"] == 0]

            # Save Desktop directory screenshot
            d_page.screenshot(path=str(SCREENSHOT_DIR / "desktop-directory-1440x900.png"), full_page=False)

            # Quick chip: English 50%+
            d_page.click('[data-testid="quick-chip-en50"]')
            d_page.wait_for_function("() => window.location.search.includes('min_en=50')")
            d_page.wait_for_timeout(400)
            en50_url = d_page.url

            # Clear all & click Career-site / Curated
            d_page.click('[data-testid="clear-all-filters"]')
            d_page.click('[data-testid="quick-chip-curated"]')
            d_page.wait_for_function("() => window.location.search.includes('source=curated_flagship')")
            d_page.wait_for_timeout(1200)
            curated_cards = d_page.locator('[data-testid^="company-card-"]').count()
            sweco_text = d_page.locator('[data-testid="company-card-5567679849"]').inner_text()
            ework_text = d_page.locator('[data-testid="company-card-5565878708"]').inner_text()
            curated_imgs = d_page.evaluate(
                """() => Array.from(document.querySelectorAll('img'))
                    .filter(img => {
                        const r = img.getBoundingClientRect();
                        return r.top < window.innerHeight && r.bottom > 0;
                    })
                    .map(img => ({
                        alt: img.alt,
                        src: img.src,
                        complete: img.complete,
                        naturalWidth: img.naturalWidth
                    }))"""
            )
            broken_curated = [i for i in curated_imgs if not i["complete"] or i["naturalWidth"] == 0]

            # Clear all & click Brokers (Mäklare) + test Back button
            d_page.click('[data-testid="clear-all-filters"]')
            d_page.click('[data-testid="quick-chip-brokers"]')
            d_page.wait_for_function("() => window.location.search.includes('Konsultm%C3%A4klare') || window.location.search.includes('Konsultm')")
            d_page.wait_for_timeout(400)
            broker_cards = d_page.locator('[data-testid^="company-card-"]').count()
            d_page.go_back()
            d_page.wait_for_timeout(400)
            back_restored_clear = "model=" not in d_page.url

            # Open Alten detail drawer (?company=5564207453) for provenance & English role areas
            d_page.click('[data-testid="clear-all-filters"]') if d_page.locator('[data-testid="clear-all-filters"]').count() > 0 else None
            d_page.goto(f"{WEB_URL}/?company=5564207453", wait_until="networkidle")
            d_page.wait_for_selector('[data-testid="company-drawer"]', timeout=10000)
            d_page.wait_for_timeout(600)
            drawer_text = d_page.locator('[data-testid="company-drawer"]').inner_text()

            d_page.screenshot(path=str(SCREENSHOT_DIR / "desktop-drawer-1440x900.png"), full_page=False)
            d_page.keyboard.press("Escape")
            d_page.wait_for_timeout(200)
            drawer_closed_on_esc = d_page.locator('[data-testid="company-drawer"]').count() == 0

            # Open Friday Väst AB (?company=5591411326) to verify English-only toggle + Read in English links on SV ads
            d_page.goto(f"{WEB_URL}/?company=5591411326", wait_until="networkidle")
            d_page.wait_for_selector('[data-testid="company-drawer"]', timeout=10000)
            d_page.wait_for_timeout(400)
            friday_drawer_text = d_page.locator('[data-testid="company-drawer"]').inner_text()
            has_en_toggle = d_page.locator('[data-testid="drawer-english-only-toggle"]').is_visible()
            translate_links = d_page.locator('a[data-testid^="translate-ad-"]')
            translate_links_before = translate_links.count()
            first_translate_href = translate_links.first.get_attribute("href") if translate_links_before > 0 else ""
            if has_en_toggle:
                d_page.click('[data-testid="drawer-english-only-toggle"]')
                d_page.wait_for_timeout(200)
                translate_links_after_en_only = d_page.locator('a[data-testid^="translate-ad-"]').count()
                d_page.click('[data-testid="drawer-english-only-toggle"]')
            else:
                translate_links_after_en_only = -1
            d_page.keyboard.press("Escape")
            d_page.wait_for_timeout(200)

            # Shortlist bookmark + F5 reload persistence
            d_page.goto(WEB_URL, wait_until="networkidle")
            d_page.wait_for_selector('[data-testid="shortlist-toggle-5594904012"]', timeout=10000)
            d_page.click('[data-testid="shortlist-toggle-5594904012"]')
            d_page.reload(wait_until="networkidle")
            d_page.wait_for_selector('[data-testid="quick-chip-shortlist"]', timeout=10000)
            shortlist_chip_after_f5 = d_page.locator('[data-testid="quick-chip-shortlist"]').inner_text()
            d_page.click('[data-testid="quick-chip-shortlist"]')
            d_page.wait_for_timeout(400)
            shortlist_cards = d_page.locator('[data-testid^="company-card-"]').count()
            export_csv_visible = d_page.locator('[data-testid="export-shortlist-csv"]').is_visible()
            # Clean up shortlist state
            d_page.click('[data-testid="shortlist-toggle-5594904012"]')
            d_page.click('[data-testid="clear-all-filters"]')

            # Methodology modal + Smart Empty State
            d_page.click('[data-testid="methodology-trigger"]')
            methodology_visible = d_page.locator('[data-testid="methodology-modal"]').is_visible()
            d_page.keyboard.press("Escape")
            d_page.wait_for_timeout(200)
            methodology_closed = d_page.locator('[data-testid="methodology-modal"]').count() == 0

            d_page.fill('[data-testid="search-input"]', "zzzznonexistentfirm")
            d_page.wait_for_selector('[data-testid="empty-state"]', timeout=5000)
            d_page.click('[data-testid="empty-state-reset"]')
            d_page.wait_for_timeout(400)
            reset_pulse_ok = "91 verified firms" in d_page.locator('[data-testid="market-pulse-strip"]').inner_text()

            results["desktop"]["checks"] = {
                "pulse_shows_91_firms": "91 verified firms" in pulse_text,
                "first_card_above_fold": bool(first_card_box and first_card_box["y"] < 900),
                "no_horizontal_overflow": not horiz_overflow,
                "en50_url_sync": "min_en=50" in en50_url,
                "curated_count_12": curated_cards == 12,
                "sweco_career_site_honest": "Career site" in sweco_text and "0 live" not in sweco_text and "No Platsbanken sample" in sweco_text,
                "ework_broker_portal_honest": "Broker portal" in ework_text and "0 live" not in ework_text and "No Platsbanken sample" in ework_text,
                "brokers_count_4": broker_cards == 4,
                "browser_back_restored": back_restored_clear,
                "drawer_org_nr_formatted": "556420-7453" in drawer_text,
                "drawer_allabolag_and_linkedin": "Allabolag" in drawer_text and "LinkedIn Gothenburg" in drawer_text and "LinkedIn Recruiters" in drawer_text,
                "drawer_factual_evidence_badge": "Evidence:" in drawer_text and "Confidence:" not in drawer_text,
                "drawer_english_role_areas": "Mjukvaruutvecklare" not in drawer_text and "Software Developer" in drawer_text,
                "drawer_english_only_toggle": "Friday Väst" in friday_drawer_text and has_en_toggle and translate_links_before > 0 and translate_links_after_en_only == 0,
                "drawer_read_in_english_link": first_translate_href.startswith("https://translate.google.com/translate?sl=sv&tl=en&u="),
                "drawer_closed_on_escape": drawer_closed_on_esc,
                "shortlist_persisted_f5": "My Shortlist (1)" in shortlist_chip_after_f5 and shortlist_cards == 1 and export_csv_visible,
                "methodology_modal_open_and_esc": methodology_visible and methodology_closed,
                "empty_state_recovery": reset_pulse_ok,
            }
            results["desktop"]["logos"] = {
                "initial_visible_img_count": len(initial_imgs),
                "broken_initial": broken_initial,
                "curated_visible_img_count": len(curated_imgs),
                "broken_curated": broken_curated,
            }
            results["desktop"]["console_errors"] = d_console
            results["desktop"]["network_errors"] = d_net_err
            results["desktop"]["external_asset_warnings"] = d_ext_warn
            d_ctx.close()

            # ------------------------------------------------------------------
            # 4. Mobile 390x844 Verification
            # ------------------------------------------------------------------
            m_ctx = browser.new_context(viewport={"width": 390, "height": 844})
            m_page = m_ctx.new_page()
            m_console: list[str] = []
            m_net_err: list[str] = []
            m_ext_warn: list[str] = []
            _attach_error_listeners(m_page, m_console, m_net_err, m_ext_warn)

            m_page.goto(WEB_URL, wait_until="networkidle")
            m_page.wait_for_selector('[data-testid="mobile-filters-trigger"]', timeout=10000)
            m_trigger_box = m_page.locator('[data-testid="mobile-filters-trigger"]').bounding_box()
            m_overflow_dir = m_page.evaluate("document.documentElement.scrollWidth > window.innerWidth")
            m_page.screenshot(path=str(SCREENSHOT_DIR / "mobile-directory-390x844.png"), full_page=False)

            m_page.click('[data-testid="mobile-filters-trigger"]')
            m_page.wait_for_timeout(250)
            m_filter_cta = "Show 91 firms" in m_page.locator('[role="dialog"]').inner_text()
            m_page.keyboard.press("Escape")
            m_page.wait_for_timeout(200)

            m_page.goto(f"{WEB_URL}/?company=5564207453", wait_until="networkidle")
            m_page.wait_for_selector('[data-testid="company-drawer"]', timeout=10000)
            m_page.wait_for_timeout(400)
            m_overflow_drawer = m_page.evaluate("document.documentElement.scrollWidth > window.innerWidth")
            m_page.screenshot(path=str(SCREENSHOT_DIR / "mobile-drawer-390x844.png"), full_page=False)

            results["mobile"]["checks"] = {
                "mobile_filter_btn_min_44px": bool(m_trigger_box and m_trigger_box["height"] >= 44),
                "no_horizontal_overflow_directory": not m_overflow_dir,
                "mobile_filter_drawer_show_91": m_filter_cta,
                "no_horizontal_overflow_drawer": not m_overflow_drawer,
            }
            results["mobile"]["console_errors"] = m_console
            results["mobile"]["network_errors"] = m_net_err
            results["mobile"]["external_asset_warnings"] = m_ext_warn
            m_ctx.close()
            browser.close()

        # Record any failing checks/errors as defects
        for section in ("desktop", "mobile"):
            for k, v in results[section]["checks"].items():
                if not v:
                    results["defects"].append(f"{section}.{k} failed")
            if results[section]["console_errors"]:
                results["defects"].append(f"{section} console errors: {results[section]['console_errors']}")
            if results[section]["network_errors"]:
                results["defects"].append(f"{section} network errors: {results[section]['network_errors']}")
        if results["desktop"]["logos"]["broken_initial"] or results["desktop"]["logos"]["broken_curated"]:
            results["defects"].append(
                f"Broken logo images: initial={results['desktop']['logos']['broken_initial']}, curated={results['desktop']['logos']['broken_curated']}"
            )

        RESULTS_PATH.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps(results, indent=2, ensure_ascii=False))
        return 0 if not results["defects"] else 1
    finally:
        for proc in spawned_procs:
            _terminate_proc(proc)


if __name__ == "__main__":
    raise SystemExit(main())
