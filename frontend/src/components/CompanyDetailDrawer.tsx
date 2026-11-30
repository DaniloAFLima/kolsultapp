import { useEffect, useRef, useState } from 'react';
import {
  ArrowUpRight,
  Bookmark,
  Building2,
  ExternalLink,
  Globe,
  MapPin,
  Quote,
  Search,
  ShieldCheck,
  Users,
  X,
} from 'lucide-react';
import type { CompanyDetailResponse, TrustBadgeId } from '../api/types';
import { formatOrgNrDisplay } from '../config/appConfig';
import type { ShortlistEntry, ShortlistStatus } from '../hooks/useShortlist';
import { CompanyLogo } from './CompanyLogo';
import { EnglishMeter } from './EnglishMeter';
import { getFirmTypeBadgeStyle, getFirmTypeLabel } from './modelBadgeStyles';

interface CompanyDetailDrawerProps {
  orgNr: string | null;
  detail: CompanyDetailResponse | null;
  loading: boolean;
  error: string | null;
  regionDisplayName: string;
  linkedInLabel: string;
  linkedInQuery: string;
  trustLabels: Map<TrustBadgeId, string>;
  isShortlisted: boolean;
  shortlistEntry: ShortlistEntry | undefined;
  onToggleShortlist: (orgNr: string) => void;
  onUpdateShortlist: (orgNr: string, patch: Partial<ShortlistEntry>) => void;
  onClose: () => void;
  onRetry: () => void;
}

const SHORTLIST_STATUSES: ShortlistStatus[] = ['To Review', 'Contacted', 'Applied'];

export function CompanyDetailDrawer({
  orgNr,
  detail,
  loading,
  error,
  regionDisplayName,
  linkedInLabel,
  linkedInQuery,
  trustLabels,
  isShortlisted,
  shortlistEntry,
  onToggleShortlist,
  onUpdateShortlist,
  onClose,
  onRetry,
}: CompanyDetailDrawerProps) {
  const closeBtnRef = useRef<HTMLButtonElement | null>(null);
  const panelRef = useRef<HTMLDivElement | null>(null);
  const [englishOnly, setEnglishOnly] = useState(false);

  useEffect(() => {
    setEnglishOnly(false);
  }, [orgNr]);

  useEffect(() => {
    if (!orgNr) return;
    closeBtnRef.current?.focus();

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        onClose();
        return;
      }
      if (e.key === 'Tab' && panelRef.current) {
        const focusables = panelRef.current.querySelectorAll<HTMLElement>(
          'a[href], button:not([disabled]), input:not([disabled]), textarea:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])'
        );
        if (focusables.length === 0) return;
        const first = focusables[0];
        const last = focusables[focusables.length - 1];
        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first.focus();
        }
      }
    };

    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, [orgNr, onClose]);

  if (!orgNr) return null;

  const formattedOrgNr = formatOrgNrDisplay(orgNr);
  const allabolagUrl = `https://www.allabolag.se/${orgNr}`;
  const linkedInSearchUrl = detail
    ? `https://www.linkedin.com/search/results/all/?keywords=${encodeURIComponent(
        `${detail.display_name} ${linkedInQuery}`
      )}`
    : null;
  const linkedInRecruitersUrl = detail
    ? `https://www.linkedin.com/search/results/people/?keywords=${encodeURIComponent(
        `${detail.display_name} ${linkedInQuery} recruiter OR konsultchef OR talent`
      )}`
    : null;

  const evidenceSummaryLabel = (() => {
    if (!detail) return '';
    if (detail.has_website_evidence && detail.en_sample_size > 0) {
      return `Evidence: Official website + ${detail.en_sample_size} Platsbanken ads`;
    }
    if (detail.has_website_evidence) {
      return 'Evidence: Official website (Curated flagship)';
    }
    return `Evidence: ${detail.en_sample_size} Platsbanken ads`;
  })();

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end"
      role="dialog"
      aria-modal="true"
      aria-label={detail ? `${detail.display_name} profile` : 'Company profile'}
      data-testid="company-drawer"
    >
      <div className="fixed inset-0 bg-slate-900/25" onClick={onClose} aria-hidden="true" />

      <div
        ref={panelRef}
        className="relative z-10 flex h-full w-full max-w-xl flex-col border-l border-[#E2E8F0] bg-[#FFFFFF] shadow-xl"
      >
        {/* Drawer Header */}
        <div className="flex items-start justify-between gap-4 border-b border-slate-200/90 bg-slate-50/80 px-6 py-4">
          <div className="flex items-start gap-3 min-w-0">
            {detail && (
              <CompanyLogo
                orgNr={detail.org_nr}
                displayName={detail.display_name}
                logoUrl={detail.logo_url}
                websiteDomain={detail.website_domain}
                size="md"
              />
            )}
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="font-heading text-xl font-bold tracking-[-0.01em] text-slate-900">
                  {detail ? detail.display_name : 'Loading company...'}
                </h2>
                {detail && getFirmTypeLabel(detail.company_model, detail.employer_type) && (
                  <span
                    className={`rounded-md border px-2 py-0.5 text-xs font-semibold ${getFirmTypeBadgeStyle(
                      detail.company_model,
                      detail.employer_type
                    )}`}
                  >
                    {getFirmTypeLabel(detail.company_model, detail.employer_type)}
                  </span>
                )}
              </div>
              <div className="mt-1 flex flex-wrap items-center gap-3 text-xs text-[#475569]">
                <span className="tabular-nums">Org.nr: {formattedOrgNr}</span>
                <a
                  href={allabolagUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 font-medium text-[#0F766E] hover:underline"
                >
                  <span>Allabolag</span>
                  <ExternalLink className="h-3 w-3" aria-hidden="true" />
                </a>
                {detail?.hq_municipality && (
                  <span className="inline-flex items-center gap-1">
                    <Building2 className="h-3 w-3" aria-hidden="true" />
                    {detail.hq_municipality}
                  </span>
                )}
              </div>
            </div>
          </div>

          <div className="flex items-center gap-1.5">
            <button
              type="button"
              aria-pressed={isShortlisted}
              onClick={() => onToggleShortlist(orgNr)}
              data-testid="drawer-shortlist-toggle"
              className={`inline-flex h-9 items-center gap-1.5 rounded-lg border px-2.5 text-xs font-medium transition-colors ${
                isShortlisted
                  ? 'border-[#0F766E] bg-[#F0FDFA] text-[#0F766E]'
                  : 'border-[#CBD5E1] bg-[#FFFFFF] text-[#334155] hover:bg-[#F1F5F9]'
              }`}
            >
              <Bookmark
                className="h-3.5 w-3.5"
                fill={isShortlisted ? 'currentColor' : 'none'}
                aria-hidden="true"
              />
              <span>{isShortlisted ? 'Saved' : 'Save'}</span>
            </button>

            <button
              ref={closeBtnRef}
              type="button"
              onClick={onClose}
              aria-label="Close company profile"
              data-testid="drawer-close"
              className="rounded-lg p-2 text-[#475569] hover:bg-[#F1F5F9] hover:text-[#0F172A]"
            >
              <X className="h-5 w-5" />
            </button>
          </div>
        </div>

        {/* Drawer Body */}
        <div className="flex-1 space-y-6 overflow-y-auto px-6 py-5">
          {loading && (
            <div className="space-y-4">
              <div className="h-5 w-2/3 animate-pulse rounded bg-[#F1F5F9]" />
              <div className="h-16 w-full animate-pulse rounded bg-[#F1F5F9]" />
              <div className="h-28 w-full animate-pulse rounded bg-[#F1F5F9]" />
            </div>
          )}

          {error && !loading && (
            <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-900">
              <p className="font-medium">Could not load company profile</p>
              <p className="mt-1 text-xs text-red-800">{error}</p>
              <button
                type="button"
                onClick={onRetry}
                className="mt-3 rounded-md border border-red-300 bg-white px-3 py-1.5 text-xs font-medium text-red-900 hover:bg-red-100"
              >
                Retry
              </button>
            </div>
          )}

          {detail && !loading && (
            <>
              {/* Quick Traceability Links */}
              <div className="flex flex-wrap gap-2">
                {detail.careers_url && (
                  <a
                    href={detail.careers_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex min-h-[38px] items-center gap-1.5 rounded-lg bg-[#0F766E] px-3.5 text-xs font-semibold text-white hover:bg-[#115E59]"
                  >
                    <span>
                      {detail.hiring_signal_mode === 'broker_portal'
                        ? 'Open Assignment Portal'
                        : 'Open Careers Page'}
                    </span>
                    <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
                  </a>
                )}
                {detail.website_url && (
                  <a
                    href={detail.website_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex min-h-[38px] items-center gap-1.5 rounded-lg border border-[#CBD5E1] bg-[#FFFFFF] px-3 text-xs font-medium text-[#334155] hover:bg-[#F1F5F9]"
                  >
                    <Globe className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>Website</span>
                  </a>
                )}
                {linkedInSearchUrl && (
                  <a
                    href={linkedInSearchUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex min-h-[38px] items-center gap-1.5 rounded-lg border border-[#CBD5E1] bg-[#FFFFFF] px-3 text-xs font-medium text-[#334155] hover:bg-[#F1F5F9]"
                  >
                    <Search className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>LinkedIn {linkedInLabel}</span>
                  </a>
                )}
                {linkedInRecruitersUrl && (
                  <a
                    href={linkedInRecruitersUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    data-testid="linkedin-recruiters-link"
                    className="inline-flex min-h-[38px] items-center gap-1.5 rounded-lg border border-[#CBD5E1] bg-[#FFFFFF] px-3 text-xs font-medium text-[#334155] hover:bg-[#F1F5F9]"
                  >
                    <Users className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>LinkedIn Recruiters</span>
                  </a>
                )}
              </div>

              {/* Personal Shortlist Notes & Status (localStorage) */}
              {isShortlisted && shortlistEntry && (
                <section
                  data-testid="drawer-shortlist-panel"
                  className="rounded-xl border border-teal-200 bg-teal-50/60 p-4"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-[#115E59]">
                      Personal Shortlist Tracker
                    </h3>
                    <div className="flex items-center gap-1.5">
                      {SHORTLIST_STATUSES.map((st) => (
                        <button
                          key={st}
                          type="button"
                          onClick={() => onUpdateShortlist(detail.org_nr, { status: st })}
                          className={`rounded-md border px-2 py-0.5 text-xs font-medium transition-colors ${
                            shortlistEntry.status === st
                              ? 'border-[#0F766E] bg-[#0F766E] text-white'
                              : 'border-[#CBD5E1] bg-[#FFFFFF] text-[#334155] hover:bg-[#F1F5F9]'
                          }`}
                        >
                          {st}
                        </button>
                      ))}
                    </div>
                  </div>
                  <textarea
                    value={shortlistEntry.note}
                    onChange={(e) =>
                      onUpdateShortlist(detail.org_nr, { note: e.target.value })
                    }
                    rows={2}
                    placeholder="Add personal notes (recruiter contact, assignment fit, application date)..."
                    className="mt-2.5 w-full rounded-md border border-[#CBD5E1] bg-[#FFFFFF] px-3 py-2 text-xs text-[#0F172A] placeholder:text-[#475569] focus:border-[#0F766E] focus:outline-none"
                  />
                </section>
              )}

              {/* Summary & Verticals */}
              <section className="rounded-xl border border-slate-200/90 bg-slate-50/50 p-4">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-600">
                  Company Overview
                </h3>
                <p className="mt-1.5 text-sm leading-[1.6] text-slate-700">
                  {detail.summary_en || 'No summary extracted yet.'}
                </p>
                {(detail.verticals.length > 0 || detail.seniority_profiles.length > 0) && (
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {detail.verticals.map((v) => (
                      <span
                        key={v}
                        className="rounded-md border border-slate-200/80 bg-white px-2.5 py-1 text-xs font-medium text-slate-700"
                      >
                        {v}
                      </span>
                    ))}
                    {detail.seniority_profiles.map((s) => (
                      <span
                        key={s}
                        className="rounded-md border border-slate-200/60 bg-slate-100/90 px-2.5 py-1 text-xs font-medium text-slate-600"
                      >
                        {s}
                      </span>
                    ))}
                  </div>
                )}
              </section>

              {/* Verified Registry Badges */}
              {detail.trust_badges.length > 0 && (
                <section className="rounded-xl border border-teal-200 bg-teal-50/70 p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      {detail.trust_badges.map((b) => (
                        <span
                          key={b}
                          className="inline-flex items-center gap-1 text-xs font-semibold text-[#115E59]"
                        >
                          <ShieldCheck className="h-4 w-4" aria-hidden="true" />
                          {trustLabels.get(b) ?? b}
                        </span>
                      ))}
                    </div>
                    {detail.trust_source_url && (
                      <a
                        href={detail.trust_source_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1 text-xs font-medium text-[#0F766E] hover:underline"
                      >
                        <span>Registry source</span>
                        <ExternalLink className="h-3 w-3" aria-hidden="true" />
                      </a>
                    )}
                  </div>
                  {detail.kollektivavtal_evidence && (
                    <p className="mt-2 text-xs text-[#115E59]">
                      Evidence: &ldquo;{detail.kollektivavtal_evidence}&rdquo;
                    </p>
                  )}
                </section>
              )}

              {/* Platsbanken Language, Municipalities & Role Areas */}
              <section className="rounded-xl border border-slate-200/90 bg-slate-50/60 p-4 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-4">
                  <div>
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-600">
                      Platsbanken signal · {regionDisplayName}
                    </h3>
                    <div className="mt-1.5">
                      <EnglishMeter
                        orgNr={detail.org_nr}
                        englishRatioPct={detail.english_ratio_pct}
                        enSampleSize={detail.en_sample_size}
                      />
                    </div>
                  </div>
                  <div className="tabular-nums text-right text-xs text-[#334155]">
                    {detail.hiring_signal_mode === 'platsbanken_tracked' ? (
                      <>
                        <div className="font-semibold text-[#0F172A]">
                          {detail.active_gbg_roles_count} live · {detail.roles_posted_90d_count} in 90d
                        </div>
                        {detail.en_sample_size > 0 && (
                          <div className="mt-0.5 text-[#475569]">
                            {detail.english_ads_count} EN / {detail.swedish_ads_count} SV
                          </div>
                        )}
                      </>
                    ) : (
                      <div className="font-medium text-[#334155]">
                        {detail.hiring_signal_mode === 'broker_portal'
                          ? 'Broker portal (assignments outside Platsbanken)'
                          : 'Career site (hires outside Platsbanken)'}
                      </div>
                    )}
                  </div>
                </div>

                {detail.municipality_breakdown.length > 0 && (
                  <div className="border-t border-slate-200/80 pt-2.5 text-xs text-slate-700">
                    <span className="inline-flex items-center gap-1 font-semibold text-slate-600">
                      <MapPin className="h-3 w-3" aria-hidden="true" />
                      90d Municipalities:
                    </span>{' '}
                    <span className="tabular-nums">
                      {detail.municipality_breakdown
                        .map((m) => `${m.label} (${m.count})`)
                        .join(' · ')}
                    </span>
                  </div>
                )}

                {detail.top_role_areas.length > 0 && (
                  <div className="border-t border-slate-200/80 pt-2.5">
                    <div className="text-xs font-semibold text-slate-600">
                      Top 90d Hiring Role Areas
                    </div>
                    <div className="mt-1.5 flex flex-wrap gap-1.5">
                      {detail.top_role_areas.map((ra) => (
                        <span
                          key={ra.label}
                          className="tabular-nums rounded-md border border-slate-200/80 bg-white px-2 py-0.5 text-xs text-slate-700"
                        >
                          {ra.label} ({ra.count})
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </section>

              {/* Model Rationale & Factual Evidence Provenance */}
              {(detail.model_rationale_en || detail.evidence_quotes.length > 0) && (
                <section className="rounded-xl border border-slate-200/90 bg-slate-50/50 p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-600">
                      Model Classification Provenance
                    </h3>
                    <span className="tabular-nums rounded-md border border-slate-200/80 bg-white px-2 py-0.5 text-xs font-medium text-slate-700">
                      {evidenceSummaryLabel}
                    </span>
                  </div>
                  {detail.model_rationale_en && (
                    <p className="mt-1.5 text-sm text-slate-700">{detail.model_rationale_en}</p>
                  )}
                  {detail.evidence_quotes.length > 0 && (
                    <ul className="mt-2.5 space-y-2">
                      {detail.evidence_quotes.slice(0, 3).map((q, idx) => (
                        <li
                          key={idx}
                          className="rounded-lg border border-slate-200/80 bg-white p-3 text-xs text-slate-700 shadow-xs"
                        >
                          <div className="flex items-start gap-2">
                            <Quote className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-500" aria-hidden="true" />
                            <div className="min-w-0 flex-1">
                              <div className="flex items-start justify-between gap-2">
                                <p className="italic">&ldquo;{q.quote}&rdquo;</p>
                                {q.language === 'sv' && (
                                  <span className="shrink-0 rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-slate-600">
                                    SV
                                  </span>
                                )}
                              </div>
                              {q.source_url && (
                                <a
                                  href={q.source_url}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  className="mt-1 inline-flex items-center gap-1 text-[11px] font-medium text-[#0F766E] hover:underline"
                                >
                                  <span>Source</span>
                                  <ExternalLink className="h-3 w-3" aria-hidden="true" />
                                </a>
                              )}
                            </div>
                          </div>
                        </li>
                      ))}
                    </ul>
                  )}
                </section>
              )}

              {/* Recent Platsbanken Postings */}
              {(() => {
                const hasEn = detail.active_postings.some((p) => p.detected_language === 'en');
                const hasSv = detail.active_postings.some((p) => p.detected_language === 'sv');
                const showEnToggle = hasEn && hasSv;
                const displayedPostings = englishOnly
                  ? detail.active_postings.filter((p) => p.detected_language === 'en')
                  : detail.active_postings;

                return (
                  <section className="rounded-xl border border-slate-200/90 bg-slate-50/50 p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-600">
                        Recent Platsbanken Postings ({displayedPostings.length})
                      </h3>
                      {showEnToggle && (
                        <button
                          type="button"
                          aria-pressed={englishOnly}
                          data-testid="drawer-english-only-toggle"
                          onClick={() => setEnglishOnly((prev) => !prev)}
                          className={`rounded-full border px-2.5 py-0.5 text-xs font-medium transition-colors ${
                            englishOnly
                              ? 'border-[#0F766E] bg-[#F0FDFA] text-[#0F766E]'
                              : 'border-slate-300/80 bg-white text-slate-700 hover:bg-slate-100'
                          }`}
                        >
                          English only
                        </button>
                      )}
                    </div>

                    {displayedPostings.length === 0 ? (
                      <p className="mt-2 text-sm text-slate-600">
                        No {regionDisplayName} Platsbanken postings in the 90-day window. Check the{' '}
                        {detail.careers_url ? (
                          <a
                            href={detail.careers_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="font-medium text-[#0F766E] hover:underline"
                          >
                            official portal
                          </a>
                        ) : (
                          'company website'
                        )}{' '}
                        directly.
                      </p>
                    ) : (
                      <ul className="mt-2.5 divide-y divide-slate-200/80 rounded-lg border border-slate-200/80 bg-white shadow-xs">
                        {displayedPostings.map((job) => {
                          const toValidHttpUrl = (raw: string | null | undefined): string | null => {
                            if (!raw) return null;
                            const trimmed = raw.trim();
                            return /^https?:\/\//i.test(trimmed) ? trimmed : null;
                          };
                          const directApplicationUrl = toValidHttpUrl(job.application_url);
                          const companyFallbackUrl =
                            toValidHttpUrl(detail.careers_url) || toValidHttpUrl(detail.website_url);
                          const platsbankenUrl = toValidHttpUrl(job.source_url);
                          const primaryUrl =
                            directApplicationUrl ||
                            companyFallbackUrl ||
                            platsbankenUrl ||
                            job.source_url;
                          const primaryTitle = directApplicationUrl
                            ? 'Open direct employer application page'
                            : companyFallbackUrl
                              ? 'Open company careers page'
                              : 'Open on Platsbanken';
                          const translateUrl = `https://translate.google.com/translate?sl=sv&tl=en&u=${encodeURIComponent(
                            job.source_url
                          )}`;
                          return (
                            <li
                              key={job.ad_id}
                              className="flex items-start justify-between gap-3 p-3.5"
                            >
                              <div className="min-w-0">
                                <a
                                  href={primaryUrl}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  title={primaryTitle}
                                  data-testid={`primary-ad-link-${job.ad_id}`}
                                  className="text-sm font-medium text-[#0F172A] hover:text-[#0F766E] hover:underline"
                                >
                                  {job.headline}
                                </a>
                                <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-[#475569]">
                                  <span
                                    className={`rounded px-1.5 py-0.5 text-[11px] font-semibold uppercase ${
                                      job.detected_language === 'en'
                                        ? 'bg-[#F0FDFA] text-[#0F766E]'
                                        : 'bg-[#F1F5F9] text-[#334155]'
                                    }`}
                                  >
                                    {job.detected_language}
                                  </span>
                                  {job.municipality_name && <span>{job.municipality_name}</span>}
                                  <span className="tabular-nums">
                                    {job.published_at.slice(0, 10)}
                                  </span>
                                  {!job.is_active && (
                                    <span className="rounded bg-[#F1F5F9] px-1.5 py-0.5 text-[11px] text-[#475569]">
                                      90d archive
                                    </span>
                                  )}
                                </div>
                              </div>

                              <div className="flex shrink-0 items-center gap-2">
                                {job.detected_language === 'sv' && (
                                  <a
                                    href={translateUrl}
                                    target="_blank"
                                    rel="noopener noreferrer"
                                    data-testid={`translate-ad-${job.ad_id}`}
                                    className="inline-flex items-center gap-1 rounded border border-[#E2E8F0] bg-[#F8FAFC] px-2 py-1 text-[11px] font-medium text-[#0F766E] hover:border-[#CBD5E1] hover:bg-[#F0FDFA]"
                                  >
                                    <span>Read in English</span>
                                    <ArrowUpRight className="h-3 w-3" aria-hidden="true" />
                                  </a>
                                )}
                                {platsbankenUrl && platsbankenUrl !== primaryUrl && (
                                  <a
                                    href={platsbankenUrl}
                                    target="_blank"
                                    rel="noopener noreferrer"
                                    data-testid={`platsbanken-ad-${job.ad_id}`}
                                    aria-label={`Open Platsbanken ad for ${job.headline}`}
                                    className="inline-flex items-center gap-0.5 rounded px-1.5 py-1 text-[11px] font-medium text-[#475569] hover:bg-[#F1F5F9] hover:text-[#0F172A]"
                                  >
                                    <span>Platsbanken</span>
                                    <ArrowUpRight className="h-3 w-3" aria-hidden="true" />
                                  </a>
                                )}
                              </div>
                            </li>
                          );
                        })}
                      </ul>
                    )}
                  </section>
                );
              })()}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
