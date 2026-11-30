-- Canonical Normalized Schema (SQLite WAL + FK / PostgreSQL-portable ANSI DDL)
-- Canonical key invariant: org_nr is strictly 10 digits (^[0-9]{10}$), Luhn-validated in Python.

-- 1. Core Company Directory & Rollup Metrics
CREATE TABLE IF NOT EXISTS companies (
    org_nr                          TEXT PRIMARY KEY,
    legal_name                      TEXT NOT NULL,
    display_name                    TEXT NOT NULL,

    -- Directory Eligibility & Noise Exclusion (1-person ABs / direct OEMs / public sector)
    is_directory_eligible           BOOLEAN NOT NULL DEFAULT FALSE,
    eligibility_status              TEXT NOT NULL DEFAULT 'pending_review'
        CHECK (eligibility_status IN (
            'eligible',
            'excluded_direct_employer',
            'excluded_solo_ab',
            'excluded_out_of_scope',
            'pending_review'
        )),
    exclusion_reason                TEXT,

    -- Discovery & Hiring Signal Provenance
    discovery_source                TEXT NOT NULL DEFAULT 'platsbanken'
        CHECK (discovery_source IN ('platsbanken', 'curated_flagship')),
    hiring_signal_mode              TEXT NOT NULL DEFAULT 'platsbanken_tracked'
        CHECK (hiring_signal_mode IN ('platsbanken_tracked', 'career_site_only', 'broker_portal')),

    -- Canonical Swedish Consulting Market Classification (NULL if unverified or direct_employer)
    employer_type                   TEXT NOT NULL DEFAULT 'consultancy'
        CHECK (employer_type IN ('consultancy', 'direct_employer')),
    company_model                   TEXT
        CHECK (company_model IS NULL OR company_model IN (
            'Konsultbolag', 'Bemanning', 'Konsultmäklare', 'Hybrid'
        )),
    summary_en                      TEXT,

    -- Corporate & Geographic Metadata
    sni_primary_code                TEXT,
    sni_primary_label               TEXT,
    hq_municipality                 TEXT,
    has_gothenburg_office           BOOLEAN NOT NULL DEFAULT TRUE,
    website_url                     TEXT,
    careers_url                     TEXT,
    logo_url                        TEXT,

    -- Verified Trust & Collective Agreement Badges
    has_almega_kompetensforetagen   BOOLEAN NOT NULL DEFAULT FALSE,
    has_innovationsforetagen        BOOLEAN NOT NULL DEFAULT FALSE,
    has_kollektivavtal              BOOLEAN NOT NULL DEFAULT FALSE,
    almega_verified_at              TEXT,
    trust_source_url                TEXT,

    -- Deterministic Language Barrier Rollup (NULL pct when sampled_ads_count = 0)
    sampled_ads_count               INTEGER NOT NULL DEFAULT 0 CHECK (sampled_ads_count >= 0),
    english_ads_count               INTEGER NOT NULL DEFAULT 0 CHECK (english_ads_count >= 0),
    swedish_ads_count               INTEGER NOT NULL DEFAULT 0 CHECK (swedish_ads_count >= 0),
    other_lang_ads_count            INTEGER NOT NULL DEFAULT 0 CHECK (other_lang_ads_count >= 0),
    english_ratio_pct               REAL
        CHECK (english_ratio_pct IS NULL OR (english_ratio_pct >= 0.0 AND english_ratio_pct <= 100.0)),

    -- Active Gothenburg (1480) / Västra Götaland (14) Hiring Pulse & 90d Trend
    active_vgr_roles_count          INTEGER NOT NULL DEFAULT 0 CHECK (active_vgr_roles_count >= 0),
    active_gbg_roles_count          INTEGER NOT NULL DEFAULT 0 CHECK (active_gbg_roles_count >= 0),
    roles_posted_30d_count          INTEGER NOT NULL DEFAULT 0 CHECK (roles_posted_30d_count >= 0),
    roles_posted_90d_count          INTEGER NOT NULL DEFAULT 0 CHECK (roles_posted_90d_count >= 0),
    hiring_trend_90d                TEXT NOT NULL DEFAULT 'inactive'
        CHECK (hiring_trend_90d IN ('surging', 'steady', 'cooling', 'inactive')),

    first_seen_at                   TEXT NOT NULL,
    updated_at                      TEXT NOT NULL,

    CONSTRAINT chk_companies_org_nr_10digits
        CHECK (length(org_nr) = 10 AND ltrim(org_nr, '0123456789') = ''),
    CONSTRAINT chk_companies_zero_sample_honesty
        CHECK (
            (sampled_ads_count = 0 AND english_ratio_pct IS NULL)
            OR (sampled_ads_count > 0 AND english_ratio_pct IS NOT NULL)
        ),
    CONSTRAINT chk_companies_lang_sum
        CHECK (english_ads_count + swedish_ads_count + other_lang_ads_count = sampled_ads_count)
);

-- 2. JobTech Platsbanken Postings (Tagged per Swedish hub region_id)
CREATE TABLE IF NOT EXISTS job_postings (
    ad_id                           TEXT PRIMARY KEY,
    org_nr                          TEXT NOT NULL
        REFERENCES companies(org_nr) ON DELETE CASCADE,
    region_id                       TEXT NOT NULL DEFAULT 'gothenburg',
    headline                        TEXT NOT NULL,
    description_snippet             TEXT,
    detected_language               TEXT NOT NULL
        CHECK (detected_language IN ('en', 'sv', 'other')),
    language_confidence             REAL NOT NULL DEFAULT 1.0
        CHECK (language_confidence >= 0.0 AND language_confidence <= 1.0),
    county_code                     TEXT NOT NULL,
    municipality_code               TEXT,
    municipality_name               TEXT,
    occupation_label                TEXT,
    number_of_vacancies             INTEGER NOT NULL DEFAULT 1 CHECK (number_of_vacancies >= 1),
    application_url                 TEXT,
    source_url                      TEXT NOT NULL,
    published_at                    TEXT NOT NULL,
    application_deadline_at         TEXT,
    removed_at                      TEXT,
    is_active                       BOOLEAN NOT NULL DEFAULT TRUE,
    ingested_at                     TEXT NOT NULL,

    CONSTRAINT chk_job_postings_org_nr_10digits
        CHECK (length(org_nr) = 10 AND ltrim(org_nr, '0123456789') = '')
);

-- 3. Source-Grounded Enrichment & Classifier Provenance (1:1 Canonical Latest per org_nr)
CREATE TABLE IF NOT EXISTS enrichments (
    org_nr                          TEXT PRIMARY KEY
        REFERENCES companies(org_nr) ON DELETE CASCADE,
    is_consulting_or_staffing       BOOLEAN,
    company_model                   TEXT
        CHECK (company_model IS NULL OR company_model IN (
            'Konsultbolag', 'Bemanning', 'Konsultmäklare', 'Hybrid'
        )),
    classification_confidence       REAL NOT NULL DEFAULT 0.0
        CHECK (classification_confidence >= 0.0 AND classification_confidence <= 1.0),
    summary_en                      TEXT,
    model_rationale_en              TEXT,
    evidence_quotes_json            TEXT NOT NULL DEFAULT '[]',
    verticals_json                  TEXT NOT NULL DEFAULT '[]',
    seniority_profiles_json         TEXT NOT NULL DEFAULT '[]',
    extracted_careers_url           TEXT,
    kollektivavtal_signal           BOOLEAN,
    kollektivavtal_evidence         TEXT,
    source_urls_json                TEXT NOT NULL DEFAULT '[]',
    input_content_sha256            TEXT NOT NULL CHECK (length(input_content_sha256) = 64),
    prompt_version                  TEXT NOT NULL,
    schema_version                  TEXT NOT NULL,
    llm_model                       TEXT,
    enriched_at                     TEXT NOT NULL,

    CONSTRAINT chk_enrichments_org_nr_10digits
        CHECK (length(org_nr) = 10 AND ltrim(org_nr, '0123456789') = '')
);

-- 4. Normalized M:N Facet Projection Tables (ANSI SQL Facet Filtering & Disjunctive Counting)
CREATE TABLE IF NOT EXISTS company_verticals (
    org_nr                          TEXT NOT NULL
        REFERENCES companies(org_nr) ON DELETE CASCADE,
    vertical                        TEXT NOT NULL
        CHECK (vertical IN (
            'Automotive/Mobility',
            'Industrial/Manufacturing',
            'IT/Data/AI',
            'Energy/GreenTech',
            'MedTech/Life Sciences',
            'Finance',
            'Public Sector'
        )),
    PRIMARY KEY (org_nr, vertical),
    CONSTRAINT chk_cv_org_nr_10digits
        CHECK (length(org_nr) = 10 AND ltrim(org_nr, '0123456789') = '')
);

CREATE TABLE IF NOT EXISTS company_seniorities (
    org_nr                          TEXT NOT NULL
        REFERENCES companies(org_nr) ON DELETE CASCADE,
    seniority                       TEXT NOT NULL
        CHECK (seniority IN ('Junior/Graduate-friendly', 'Mid-level', 'Senior/Interim')),
    PRIMARY KEY (org_nr, seniority),
    CONSTRAINT chk_cs_org_nr_10digits
        CHECK (length(org_nr) = 10 AND ltrim(org_nr, '0123456789') = '')
);

-- 5. Per-Region Company Metrics & Presence (Normalized 1:N across Swedish Hubs)
CREATE TABLE IF NOT EXISTS company_regions (
    org_nr                          TEXT NOT NULL
        REFERENCES companies(org_nr) ON DELETE CASCADE,
    region_id                       TEXT NOT NULL,
    is_curated_in_region            BOOLEAN NOT NULL DEFAULT FALSE,
    sampled_ads_count               INTEGER NOT NULL DEFAULT 0 CHECK (sampled_ads_count >= 0),
    english_ads_count               INTEGER NOT NULL DEFAULT 0 CHECK (english_ads_count >= 0),
    swedish_ads_count               INTEGER NOT NULL DEFAULT 0 CHECK (swedish_ads_count >= 0),
    other_lang_ads_count            INTEGER NOT NULL DEFAULT 0 CHECK (other_lang_ads_count >= 0),
    english_ratio_pct               REAL
        CHECK (english_ratio_pct IS NULL OR (english_ratio_pct >= 0.0 AND english_ratio_pct <= 100.0)),
    active_roles_count              INTEGER NOT NULL DEFAULT 0 CHECK (active_roles_count >= 0),
    roles_posted_30d_count          INTEGER NOT NULL DEFAULT 0 CHECK (roles_posted_30d_count >= 0),
    roles_posted_90d_count          INTEGER NOT NULL DEFAULT 0 CHECK (roles_posted_90d_count >= 0),
    hiring_trend_90d                TEXT NOT NULL DEFAULT 'inactive'
        CHECK (hiring_trend_90d IN ('surging', 'steady', 'cooling', 'inactive')),
    updated_at                      TEXT NOT NULL,

    PRIMARY KEY (org_nr, region_id),
    CONSTRAINT chk_company_regions_org_nr_10digits
        CHECK (length(org_nr) = 10 AND ltrim(org_nr, '0123456789') = ''),
    CONSTRAINT chk_company_regions_zero_sample
        CHECK (
            (sampled_ads_count = 0 AND english_ratio_pct IS NULL)
            OR (sampled_ads_count > 0 AND english_ratio_pct IS NOT NULL)
        ),
    CONSTRAINT chk_company_regions_lang_sum
        CHECK (english_ads_count + swedish_ads_count + other_lang_ads_count = sampled_ads_count)
);

CREATE INDEX IF NOT EXISTS idx_companies_dir_jobs
    ON companies (is_directory_eligible, active_vgr_roles_count DESC, display_name ASC);
CREATE INDEX IF NOT EXISTS idx_companies_dir_english
    ON companies (is_directory_eligible, english_ratio_pct DESC, sampled_ads_count DESC);
CREATE INDEX IF NOT EXISTS idx_companies_dir_model
    ON companies (is_directory_eligible, company_model);
CREATE INDEX IF NOT EXISTS idx_job_postings_org_active_pub
    ON job_postings (org_nr, is_active, published_at DESC);
CREATE INDEX IF NOT EXISTS idx_job_postings_org_lang
    ON job_postings (org_nr, detected_language);
CREATE INDEX IF NOT EXISTS idx_company_verticals_lookup
    ON company_verticals (vertical, org_nr);
CREATE INDEX IF NOT EXISTS idx_company_seniorities_lookup
    ON company_seniorities (seniority, org_nr);
CREATE INDEX IF NOT EXISTS idx_company_regions_region_roles
    ON company_regions (region_id, active_roles_count DESC, roles_posted_90d_count DESC, org_nr);
CREATE INDEX IF NOT EXISTS idx_company_regions_region_en
    ON company_regions (region_id, english_ratio_pct DESC, sampled_ads_count DESC, org_nr);
