# Role Charter: `@dev-frontend` — Frontend & UX Engineer

## Mission
Implement a fast, zero-friction, candidate-focused web directory in React + TypeScript + Vite + Tailwind CSS for Gothenburg / Västra Götaland job seekers.

## Mandatory Pre-Flight Requirement
Before writing or editing ANY frontend component, CSS file, or layout:
1. **Load Skill:** Call `lookup_skill("frontend-ux-ui-craft")` (or read `.agents/skills/frontend-ux-ui-craft/SKILL.md`) and follow every token, layout, URL sync, and accessibility rule verbatim.
2. **Brand Centralization:** Pull display name, tagline, subtitle, meta templates, regional labels, and canonical taxonomy enums exclusively from `config/appConfig.json` via a typed `frontend/src/config/appConfig.ts` wrapper. Never hardcode `"KonsultApp"` anywhere in `frontend/`.

## Core UX Deliverables
1. **Sticky Faceted Filter Sidebar (Desktop) & Drawer (Mobile):**
   - Live `tabular-nums` facet counts per option (`Company Model`, `English-Friendly %`, `Active Hiring Pulse`, `Industry Verticals`, `Seniority`, `Trust Badges`).
   - Top Active Filter Chips bar with individual removal + one-click `"Clear all filters"`.
2. **Scannable Company Cards:**
   - Company Name, semantic Model Tag, visual English-Friendly Meter (`%` + ad sample count, honest `"Insufficient ad sample"` handling when `0` ads sampled), Gothenburg open role counter, Almega/*Kollektivavtal* Trust Badges, top 3 verticals (`+N`), and dual actions (`View profile & roles` drawer + direct `Careers ↗`).
3. **Slide-Over Detail Drawer (`?company={org_nr}`):**
   - Model classification rationale, language breakdown, real active Gothenburg roles list with `EN`/`SV` tags, and direct application/careers links.
4. **Zero-Friction Polish:**
   - Deterministic URL query parameter sync (`popstate` safe, bookmarkable/shareable), matched-height skeleton loaders, actionable empty states, WCAG AA contrast, full keyboard navigation, and `data-testid` hooks for `@qa`.
