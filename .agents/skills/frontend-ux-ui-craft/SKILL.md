---
name: frontend-ux-ui-craft
description: Concrete Scandinavian SaaS design system, faceted directory information architecture, URL state synchronization, and WCAG AA accessibility standards mandatory for @dev-frontend and @qa on every UI task.
---

# Frontend UX/UI Craft (`frontend-ux-ui-craft`)

This skill defines **mandatory, measurable UI implementation and verification standards** for `@dev-frontend` and `@qa`. Every frontend component, view, and visual QA pass MUST satisfy the specifications below.

---

## 1. Brand & Copy Centralization (`appConfig` Rule)

1. **Zero Hardcoded Brand Strings:** Never hardcode `"KonsultApp"` or tagline strings in JSX, `index.html`, or route metadata.
2. **Single Source Consumption:** Import resolved brand metadata (`brand.name`, `brand.tagline`, `brand.subtitle`, `metaTitle`, `metaDescription`), regional labels (`scope.regionDisplayName`), and canonical filter labels (`taxonomy.*`) exclusively from `frontend/src/config/appConfig.ts` (backed by root `config/appConfig.json`).
3. **Dynamic `<head>` Sync:** Sync `document.title` and `<meta name="description">` from `appConfig` on app boot and filter updates (e.g., `"42 Firms (IT/Data/AI, 50%+ English) — {brand.name}"`).

---

## 2. Aesthetic Direction: Scandinavian SaaS Minimalism

### 2.1 Color Palette & Contrast Tokens (WCAG AA Verified)
Use crisp Nordic light-mode surfaces with restrained semantic accents. Define CSS custom properties in `index.css` and map them into Tailwind tokens:

| Token | Hex | Usage | Contrast Note |
| :--- | :--- | :--- | :--- |
| `--bg-canvas` | `#F8FAFC` (Slate 50) | Page background | Subtle warmth/separation vs pure white cards |
| `--bg-surface` | `#FFFFFF` | Company cards, filter rail, detail drawer | Crisp foreground surface |
| `--bg-subtle` | `#F1F5F9` (Slate 100) | Hover states, inactive chips, meter track | Non-intrusive grouping |
| `--border-hairline` | `#E2E8F0` (Slate 200) | Card, sidebar, and input borders (`1px solid`) | Replaces drop shadows |
| `--border-strong` | `#CBD5E1` (Slate 300) | Interactive control borders (checkbox, input) | >= 3.0:1 UI boundary awareness |
| `--text-primary` | `#0F172A` (Slate 900) | Company titles, headings, primary figures | **16.8:1** on `#FFFFFF` |
| `--text-secondary` | `#334155` (Slate 700) | Body copy, summaries, filter option labels | **10.3:1** on `#FFFFFF` |
| `--text-muted` | `#475569` (Slate 600) | Metadata, secondary counters, captions | **7.0:1** on `#FFFFFF` (never use `#94A3B8` for text) |
| `--accent-primary` | `#0F766E` (Teal 700) | Primary CTA, active checkboxes, focus rings | **5.4:1** with `#FFFFFF` text |
| `--accent-hover` | `#115E59` (Teal 800) | Primary CTA hover/active | **7.1:1** with `#FFFFFF` text |
| `--accent-surface` | `#F0FDFA` (Teal 50) | Active filter chip background (`#0F766E` border/text) | **5.0:1** text contrast |

#### Semantic Company Model Badges (Muted, High-Legibility)
- **`Konsultbolag` (Specialized Consultancy):** Background `#EFF6FF`, Border `#BFDBFE`, Text `#1E40AF` (Blue 800 — 8.1:1)
- **`Bemanning` (Staffing / Leasing):** Background `#FFFBEB`, Border `#FDE68A`, Text `#92400E` (Amber 800 — 7.4:1)
- **`Konsultmäklare` (Consulting Broker):** Background `#F0FDF4`, Border `#BBF7D0`, Text `#166534` (Green 800 — 7.1:1)
- **`Hybrid`:** Background `#F8FAFC`, Border `#CBD5E1`, Text `#334155` (Slate 700 — 9.8:1)

#### Trust & Compliance Badges
- **Almega / Innovationsföretagen / Kollektivavtal:** Background `#F0FDFA`, Border `#99F6E4`, Text `#115E59` with subtle verified shield/check SVG (`14px`).

### 2.2 Typography & Numeric Alignment
- **Font Stack:** `Plus Jakarta Sans` (`600`, `700`) for `h1`–`h3` and brand wordmark; `Inter` (`400`, `500`, `600`) for body, filters, badges, and data tables. Fallback: `system-ui, -apple-system, sans-serif`.
- **Tabular Figures (Mandatory):** Apply `font-variant-numeric: tabular-nums` (`tabular-nums` utility) to ALL live facet counts, open job counters, and English-friendly percentages so columns and counters never jitter when filters update.
- **Scale & Rhythm:**
  - Page Header `h1`: `24px` (`1.5rem`), line-height `1.25`, tracking `-0.02em`, weight `700`.
  - Card Company Title `h2`: `18px` (`1.125rem`), line-height `1.35`, tracking `-0.01em`, weight `600`.
  - Body / Summary: `14px` (`0.875rem`), line-height `1.55`, max line width `68ch`.
  - Micro-labels / Badges: `12px` (`0.75rem`), line-height `1.2`, weight `500`–`600`.

### 2.3 Elevation, Spacing & Strictly Forbidden Tropes
- **8px/4px Spatial Grid:** Card padding `20px` (`p-5`), grid gap `16px` (`gap-4`), section gap `24px`–`32px`.
- **Border-First Depth:** Cards use `1px solid var(--border-hairline)`, `border-radius: 10px` (`rounded-[10px]`), `box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04)`. Hover transitions (`150ms ease`) darken border to `#CBD5E1` (`--border-strong`).
- **Strictly Forbidden:**
  - NO purple/violet/magenta AI gradients (`from-indigo-500 via-purple-500 to-pink-500` is strictly banned).
  - NO glowing neon borders, glassmorphism blur soup, particle/grid mesh backgrounds, or hero "pulsing dot" pill banners.
  - NO heavy drop shadows (`shadow-xl` / `shadow-2xl` banned on cards; `shadow-xl` allowed ONLY on the slide-over detail drawer and mobile modal sheet).
  - NO dashboard KPI widgets or decorative charts above the directory — job seekers must reach the search + first company cards above the fold (`<= 180px` compact header on desktop).

---

## 3. Information Architecture & Faceted Filtering UX

### 3.1 Desktop & Mobile Layout Shell
- **Container:** `max-width: 1280px`, centered, horizontal padding `16px` (mobile) / `24px` (desktop).
- **Compact Header (`<= 180px` height):** Brand wordmark + Gothenburg/Västra Götaland scope badge, 1-line subtitle from `appConfig`, and prominent keyword search input (`placeholder="Search company, tech stack, or industry (e.g. Embedded, Python, Automotive)..."`).
- **Desktop (`>= 1024px`):** Two-column layout:
  - **Left Sticky Filter Sidebar:** `width: 288px` (`w-72`), `position: sticky; top: 16px; max-height: calc(100vh - 32px); overflow-y: auto`.
  - **Right Results Stream:** Active filter bar + sort bar (`Most open jobs in Gothenburg`, `Highest English-friendly %`, `Alphabetical A–Z`) + single-column scannable horizontal company cards (or 2-column compact grid on `>= 1280px` if all 7 card slots remain uncluttered without truncation soup; single-column structured rows or 2-col cards must never wrap badges awkwardly).
- **Mobile / Tablet (`< 1024px`):**
  - Sticky top compact search + `"Filters (N active)"` trigger button (`min-height: 44px`).
  - Accessible slide-up/left **Filter Drawer** with live-updating sticky footer CTA: `"Show {totalMatching} firms"` + `"Reset"`.

### 3.2 Filter Sidebar Specification (With Live Facet Counters)
Every filter group must display **live result counts** (`tabular-nums`) reflecting how many firms match if toggled, disabling `0`-count options cleanly (`opacity-50`, `aria-disabled="true"`) UNLESS currently selected:
1. **Company Model** (Multi-select checkboxes + 1-line helper tooltip explaining the Swedish market model):
   - `Konsultbolag` · `Bemanning` · `Konsultmäklare` · `Hybrid`
2. **English-Friendly Hiring Threshold** (Segmented radio pills):
   - `Any` · `25%+ English ads` · `50%+ English ads` · `80%+ English ads`
3. **Active Hiring Pulse** (Toggle + count):
   - `Actively hiring now (1+ open Gothenburg roles)` (default: toggleable, clearly showing total vs currently hiring)
4. **Industry Verticals** (Multi-select checkboxes):
   - `Automotive/Mobility`, `Industrial/Manufacturing`, `IT/Data/AI`, `Energy/GreenTech`, `MedTech/Life Sciences`, `Finance`, `Public Sector`
5. **Typical Seniority** (Multi-select checkboxes):
   - `Junior/Graduate-friendly`, `Mid-level`, `Senior/Interim`
6. **Trust & Collective Agreements** (Multi-select checkboxes):
   - `Almega Kompetensföretagen`, `Innovationsföretagen`, `Kollektivavtal`

### 3.3 Active Filter Chips Bar
- Positioned directly above the results count (`"Showing 28 of 46 verified firms in Gothenburg / Västra Götaland"`).
- Renders a removable pill (`button` with `×` icon and `aria-label="Remove filter: Konsultbolag"`) for every active query/filter.
- Includes a single `"Clear all filters"` button whenever `activeFilterCount >= 1`.

### 3.4 Scannable Company Card Anatomy (7 Mandatory Slots)
Every Company Card must communicate core fit in `< 3 seconds` of eye-scanning without opening the drawer:
1. **Header Row:** Company Name (`h2`) + **Company Model Tag** (`Konsultbolag` / `Bemanning` / `Mäklare` / `Hybrid`) + **Trust Badge(s)** (if verified Almega / *Innovationsföretagen* / *Kollektivavtal*).
2. **Concise Summary:** 1–2 line (`line-clamp-2`) source-grounded English positioning statement + typical seniority tag(s).
3. **Visual English-Friendly Meter:**
   - Horizontal 64px–80px progress bar + explicit percentage (`e.g., 68% English`) + sample denominator (`15/22 ads`).
   - Color semantics: `>= 60%` Teal (`#0F766E`), `25%–59%` Slate-Blue (`#1D4ED8`), `< 25%` Slate (`#64748B`), `0 sampled ads` muted `"Insufficient ad sample"` (NEVER render `0% English` when `sampled_ads == 0`!).
4. **Active Hiring Pulse:** Prominent Gothenburg open positions counter (`e.g., "14 open roles in VGR"` + subtle recent 30d/90d pulse indicator).
5. **Top Verticals:** Up to **3 industry vertical pills**, plus `+N more` pill if more than 3 apply.
6. **Card Actions (Footer / Right Column):**
   - Primary ghost/secondary button: `"View profile & roles"` (opens Slide-Over Detail Drawer).
   - Direct external link: `"Careers ↗"` (`target="_blank" rel="noopener noreferrer"`, `aria-label="Open {company.name} careers page in new tab"`).

### 3.5 Slide-Over Detail Drawer
- Triggered by clicking `"View profile & roles"` or the card title; syncs `?company={org_nr}` in URL so deep-links open directly into a firm's profile.
- Width: `100vw` on mobile, `560px` (`max-w-xl`) on desktop, anchored right with subtle backdrop (`bg-slate-900/25`, NO heavy blur).
- Contents:
  - Full company header, normalized `Org.nr` formatted for human reading (`XXXXXX-XXXX` in UI display ONLY while keeping 10-digit canonical ID in URLs/API), headquarters/Gothenburg presence, SNI classification label, and verified Almega / *Kollektivavtal* status with source timestamp.
  - Detailed Model Breakdown (why classified as `Konsultbolag` / `Bemanning` / `Konsultmäklare` / `Hybrid`, backed by evidence snippet/source URL).
  - Language Barrier Breakdown: exact English vs. Swedish job ad counts over the 90-day window.
  - **Real Active Roles Sample:** Up to 5–10 recent Gothenburg job postings with title, language tag (`EN` / `SV`), publication date, and direct JobTech / Platsbanken / employer application link.
  - Prominent footer CTAs: `"Visit Company Careers Page ↗"` and `"View All Open Roles"`.

---

## 4. Usability, State Sync & Accessibility Standards

### 4.1 URL Query State Synchronization (Mandatory)
All filter, search, sort, pagination, and open-drawer states MUST live in URL search parameters as single source of truth:
- Canonical query keys:
  - `q` (string, debounced `200ms` via `history.replaceState`)
  - `model` (comma-separated: `Konsultbolag,Bemanning`)
  - `min_en` (`25` | `50` | `80`)
  - `active` (`1` | `0`)
  - `vertical` (comma-separated slugs/names)
  - `seniority` (comma-separated)
  - `trust` (comma-separated)
  - `sort` (`jobs_desc` | `english_desc` | `name_asc`)
  - `page` (integer >= 1)
  - `company` (10-digit `org_nr` for open detail drawer)
- Browser Back/Forward (`popstate`) must deterministically restore exact filter + drawer state.

### 4.2 Loading, Empty & Error States
- **Initial Load:** Render 6 structured Company Card skeletons matching exact card dimensions (`min-height` matched to prevent CLS) + sidebar facet skeletons.
- **Filter Refetch:** Keep current cards visible at `opacity-60` with a subtle `2px` top progress indicator if latency exceeds `120ms` — never flash full-screen spinners on facet toggles.
- **Smart Empty State:** When 0 firms match:
  - Headline: `"No Gothenburg firms match all {N} active filters"`
  - Actionable recovery: Suggest one-click chips to relax the most restrictive active filter (e.g., `"Remove 80%+ English requirement"`, `"Clear 'Finance' vertical"`) plus a primary `"Reset all filters"` button.
- **API Error State:** Calm inline alert card with retry CTA (`"Retry loading directory"`) — never a blank white screen.

### 4.3 Accessibility & Testability Contract
- **WCAG 2.1 AA Contrast:** `>= 4.5:1` for all text `< 18pt`; `>= 3.0:1` for interactive boundaries, meter fills, and icons.
- **Keyboard Operability:** Visible `:focus-visible` ring (`2px solid #0F766E`, `outline-offset: 2px`) on every control. Slide-over drawer and mobile filter sheet MUST trap focus while open, close on `Escape`, and restore focus to the triggering element on close.
- **Live Announcements:** Results count container uses `aria-live="polite"` so screen readers announce updated match totals when filters change.
- **Deterministic QA Selectors:** Every interactive control and key data slot must carry stable `data-testid` attributes (`filter-model-Konsultbolag`, `search-input`, `active-filter-chip-*`, `clear-all-filters`, `company-card-{org_nr}`, `english-meter-{org_nr}`, `company-drawer`, `empty-state-reset`).

---

## 5. Mandatory `@qa` Visual & Functional Sign-Off Checklist

Before Phase 3/4 UI work can be marked Done, `@qa` must verify in a real browser across Desktop (`1440×900`) and Mobile (`390×844`):
1. [ ] **Brand Centralization:** Changing `brand.name` in `config/appConfig.json` updates header, `<title>`, and metadata with zero residual hardcoded `"KonsultApp"` strings.
2. [ ] **Aesthetic Compliance:** Zero purple gradients, zero heavy card shadows, crisp tabular numerals, above-the-fold first company card visibility on desktop.
3. [ ] **Faceted Filtering & URL Sync:** Toggling multiple filters updates URL query string, updates facet counters accurately, survives full page reload, and restores via browser Back button.
4. [ ] **Zero-Sample Honesty:** Firms with `0` sampled ads display `"Insufficient ad sample"` rather than a misleading `0% English` bar.
5. [ ] **Drawer & Mobile Sheet:** Keyboard `Tab` focus trap, `Escape` dismissal, deep-link `?company={org_nr}` auto-open, and zero horizontal overflow at `390px` viewport width.
6. [ ] **Clean Console:** Zero uncaught JS errors, zero React key warnings, zero failed API requests during filter combinations and empty-state recovery.
