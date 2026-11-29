# Phase 4 QA Audit & Live Browser Verification Report (`@qa`)

- **Branch:** `phase-4-qa-audit` (cut from `phase-3-mvp-app` at `c102934`)
- **Audit Date:** `2026-11-29`
- **Automated Test Suites:** [`tests/audit/test_phase4_qa_audit.py`](../../tests/audit/test_phase4_qa_audit.py), [`tests/api/test_api_v1.py`](../../tests/api/test_api_v1.py), [`tests/audit/test_phase2_sqlite_audit.py`](../../tests/audit/test_phase2_sqlite_audit.py), [`tests/unit/test_phase2_core.py`](../../tests/unit/test_phase2_core.py)
- **Live Browser Harness:** [`e2e/run_phase4_browser_qa.py`](../../e2e/run_phase4_browser_qa.py)
- **Screenshots:** [`docs/qa/screenshots/`](./screenshots/)

---

## 1. Automated Data, Repo Hygiene & API Contract Audit (`pytest`)

Command executed outside Windows sandbox (`BypassSandbox: true`):
```powershell
.\.venv\Scripts\pytest.exe tests/ -v
```

- **Result:** **18 passed, 0 failed in 1.75s**
- **API Latency (`30` live TestClient requests across 10 endpoints/filters):**
  - **`p50`:** `8.86 ms`
  - **`p95`:** **`11.95 ms`** (target `< 50 ms`)
  - **`max`:** `16.38 ms`
- **Brand Centralization & Zero-Mock Check:**
  - `0` occurrences of `"KonsultApp"` across `backend/app/`, `frontend/src/`, and `frontend/index.html`.
  - `0` mock/fallback company arrays in `frontend/src/`.
- **Repo Hygiene (`git ls-files`):**
  - `0` tracked `.env`, `.db`/`.sqlite*`, `.venv/`, `data/cache/`, `data/local/`, `data/raw/`, or `node_modules/` artifacts.
- **Almega Registry & False-Positive Check (`91` eligible firms):**
  - 100% of `Almega Kompetensföretagen Authorized` (`30`) and `Innovationsföretagen` (`19`) badges match exact canonical 10-digit `org_nr` records in cached Almega registries.
  - `0` public-sector prefixes and `0` OEM/hospital/hospitality direct employers in SQLite.

---

## 2. Stratified `EN` / `SV` Language Audit (`16` Postings Across Distinct Firms)

| # | `ad_id` | Employer | Headline | Stored Label (`conf`) | Recomputed & Human Check |
|---:|:---|:---|:---|:---|:---|
| 1 | `7abcd339a1fe7d452d4aa944321b5ec4baaf24b2` | Maxitech AB | Senior Sensing Function Owner – Gothenburg | `en` (`1.0`) | Match (`en`) |
| 2 | `31758689` | Knightec Group Compliance and Management AB | Software Developer within estimations | `en` (`1.0`) | Match (`en`) |
| 3 | `31749320` | Adecco Sweden Aktiebolag | Senior Industrial Sales Executive | `en` (`1.0`) | Match (`en`) |
| 4 | `31726079` | Alten Sverige Aktiebolag | Embedded HIL Engineer | `en` (`1.0`) | Match (`en`) |
| 5 | `31724237` | Hykmann Global Business Solutions AB | Product Development Project Manager Supplier Risk & Crisis - Automotive | `en` (`1.0`) | Match (`en`) |
| 6 | `31723256` | Friday Väst AB | Process / Production Engineer to Automotive Company | `en` (`0.996`) | Match (`en`) |
| 7 | `b90a5e7e6f5d7203fe9c8044cd9897617723757e` | Soros Consulting AB | Component Designer (Gothenburg) | `en` (`1.0`) | Match (`en`) |
| 8 | `31712878` | Integro Consulting AB | Embedded Software Product Owner – Infotainment | `en` (`0.846`) | Match (`en`) |
| 9 | `31765648` | Integro Consulting AB | Senior Component Owner – ECU Telematics | `sv` (`0.98`) | Match (`sv` — English title, Swedish body) |
| 10 | `31747725` | Bustos Konsulttjänster AB | Kalkylator anläggning | `sv` (`0.996`) | Match (`sv`) |
| 11 | `31731367` | DevPort AB | Senior Supplier Quality Engineer (SQE) – försvar, energi och industri | `sv` (`0.994`) | Match (`sv`) |
| 12 | `31729928` | Jovi Konsult AB | Svetsare sökes till kund i Göteborg's hamn | `sv` (`1.0`) | Match (`sv`) |
| 13 | `31729511` | Uniflex AB | Depåmedarbetare med truckkort sökes till uppdrag i Angered | `sv` (`0.991`) | Match (`sv`) |
| 14 | `31728665` | OnePartnerGroup Väst AB | Verkstadstekniker till AB Svetsteknik | `sv` (`0.995`) | Match (`sv`) |
| 15 | `31728024` | AFRY AB | Applikationsspecialist med fokus på Unit4 ERP | `sv` (`0.992`) | Match (`sv`) |
| 16 | `31727929` | Soros Consulting AB | AI Transformation Lead (Göteborg) | `sv` (`0.85`) | Match (`sv` — English title, Swedish body) |

**Agreement:** **16 / 16 (100.0%)**

---

## 3. Single-Line Rebrand Test (`config/appConfig.json`)

Temporarily changed `"name": "KonsultApp"` → `"name": "GothenburgRadarQA"` in `config/appConfig.json`:
- `GET http://127.0.0.1:8000/api/v1/meta` → `brand.name == "GothenburgRadarQA"`
- Live Vite UI (`http://localhost:5173/`):
  - `h1` text: `"GothenburgRadarQA"`
  - `document.title`: `"GothenburgRadarQA — Consulting & Staffing Firms in Gothenburg"`
  - Residual `"KonsultApp"` anywhere in rendered DOM/title: **`false`**
- Restored exact original `config/appConfig.json` and confirmed `GET /api/v1/meta` returned `"KonsultApp"` (`git diff config/appConfig.json` is empty).

---

## 4. Playwright Live Browser Verification (`1440×900` & `390×844`)

### Desktop `1440×900` Checks
- **Passed (`19 / 19` checks, `0` defects, `0` app console/network errors):**
  - Market Pulse strip renders `91 verified firms · 820 live Platsbanken roles · 20 firms ≥50% EN hiring · Last synced 2026-11-28`.
  - First company card (`Hykmann Global Business Solutions AB`) renders cleanly above the fold; zero horizontal overflow; all visible in-viewport logos loaded cleanly (`broken_initial: []`, `broken_curated: []`).
  - Quick filter chips (`English 50%+`, `Career-site / Curated` = `12` firms, `Brokers (Mäklare)` = `4` firms) sync cleanly with URL and browser `Back` button.
  - Honest Radar badges verified: `Sweco Sverige AB` shows `Career site` + `No Platsbanken sample`; `Ework Group AB` shows `Broker portal` + `No Platsbanken sample` (zero `0 live` or `0% EN`).
  - Detail drawer (`?company=5564207453` Alten): `Org.nr: 556420-7453`, `Allabolag`, `LinkedIn Gothenburg`, `LinkedIn Recruiters`, factual `Evidence: Official website + 47 Platsbanken ads` (no `Confidence:`), English-translated `Top 90d Hiring Role Areas` (`Software Developer (14)`, `M.Sc. Systems Engineering (5)`, etc.), `SV` badge on Swedish quote, and `Escape` closes cleanly.
  - Mixed-language detail drawer (`?company=5591411326` `Friday Väst AB`): `English only` toggle (`[data-testid="drawer-english-only-toggle"]`) is visible, `Read in English` links (`https://translate.google.com/translate?sl=sv&tl=en&u=...`) render on `SV` postings, and toggling `English only` filters out all `SV` ads (`translate-ad-*` count drops to `0`).
  - Shortlist bookmark persisted across `F5` reload (`My Shortlist (1)`) with `Export CSV` visible; `Methodology` modal opens and closes with `Escape`; smart empty state recovers cleanly on reset.

### Mobile `390×844` Checks
- **Passed (`4 / 4` checks, `0` console errors, `0` network errors):**
  - `mobile-filters-trigger` height `>= 44px`, zero console errors, zero network errors.
  - Mobile filter drawer opens cleanly showing `Show 91 firms` and closes on `Escape`.
  - Zero horizontal overflow on both directory (`mobile-directory-390x844.png`) and detail drawer (`mobile-drawer-390x844.png`).

---

## 5. Honest Observations & Visual Verification Notes

1. **Logo Fallback Behavior (`CompanyLogo.tsx`):**
   - During this Sunday audit, `arbetsformedlingen.se` logo endpoints returned **HTTP 503** due to scheduled weekend maintenance, and certain third-party favicons (e.g., `sigmatechnology.com`, `tatatechnologies.com` on `t1.gstatic.com`) returned **HTTP 404**.
   - Above-the-fold cards (`Hykmann`, `Friday Väst`, `StudentConsulting`, `Alten`) cleanly triggered `onError` and fell back to Google favicons or two-letter monograms (confirmed in `desktop-directory-1440x900.png` and `desktop-drawer-1440x900.png`).
   - `loading="lazy"` in `CompanyLogo.tsx` was intentionally retained; the Playwright audit scopes `broken_initial` / `broken_curated` checks to visible in-viewport `<img>` elements (`0` broken visible logos) and separates third-party asset 404/503 responses into `external_asset_warnings`.
2. **English-Only Toggle Scope (`drawer_english_only_toggle`):**
   - Verified green on mixed top-15 firm `Friday Väst AB` (`5591411326`), confirming `English only` toggles off all `SV` postings and `Read in English` Google Translate links appear on `SV` ads. On `Alten` (`5564207453`), all top `15` EN-first rows are `EN` (`41 EN / 6 SV` overall), so the toggle stays cleanly hidden when only one language is shown in the 15-ad slice.
3. **Visual Inspection Verdict on Captured Screenshots (`docs/qa/screenshots/*.png`):**
   - Typography (`Plus Jakarta Sans` + `Inter`), `#F8FAFC` / `#FFFFFF` / `#0F766E` palette, `tabular-nums` alignment, badge wrapping, drawer spacing, and mobile `390×844` responsiveness all look clean and adhere to `frontend-ux-ui-craft` (zero purple gradients, zero heavy card shadows, zero text truncation collisions).
