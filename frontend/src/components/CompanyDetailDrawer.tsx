import { useEffect, useRef } from 'react';
import {
  ArrowUpRight,
  Building2,
  ExternalLink,
  Globe,
  Quote,
  Search,
  ShieldCheck,
  X,
} from 'lucide-react';
import type { CompanyDetailResponse, TrustBadgeId } from '../api/types';
import { formatOrgNrDisplay } from '../config/appConfig';
import { EnglishMeter } from './EnglishMeter';

interface CompanyDetailDrawerProps {
  orgNr: string | null;
  detail: CompanyDetailResponse | null;
  loading: boolean;
  error: string | null;
  trustLabels: Map<TrustBadgeId, string>;
  onClose: () => void;
  onRetry: () => void;
}

export function CompanyDetailDrawer({
  orgNr,
  detail,
  loading,
  error,
  trustLabels,
  onClose,
  onRetry,
}: CompanyDetailDrawerProps) {
  const closeBtnRef = useRef<HTMLButtonElement | null>(null);
  const panelRef = useRef<HTMLDivElement | null>(null);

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
          'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])'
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
        `${detail.display_name} Göteborg`
      )}`
    : null;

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
        <div className="flex items-start justify-between gap-4 border-b border-[#E2E8F0] px-6 py-4">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="font-heading text-xl font-bold tracking-[-0.01em] text-[#0F172A]">
                {detail ? detail.display_name : 'Loading company...'}
              </h2>
              {detail?.company_model && (
                <span className="rounded-md border border-[#CBD5E1] bg-[#F8FAFC] px-2 py-0.5 text-xs font-semibold text-[#334155]">
                  {detail.company_model}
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
                    <span>LinkedIn Gothenburg</span>
                  </a>
                )}
              </div>

              {/* Summary & Verticals */}
              <section>
                <h3 className="text-xs font-semibold uppercase tracking-wider text-[#475569]">
                  Company Overview
                </h3>
                <p className="mt-1.5 text-sm leading-[1.6] text-[#334155]">
                  {detail.summary_en || 'No summary extracted yet.'}
                </p>
                {(detail.verticals.length > 0 || detail.seniority_profiles.length > 0) && (
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {detail.verticals.map((v) => (
                      <span
                        key={v}
                        className="rounded-md border border-[#E2E8F0] bg-[#F8FAFC] px-2.5 py-1 text-xs font-medium text-[#334155]"
                      >
                        {v}
                      </span>
                    ))}
                    {detail.seniority_profiles.map((s) => (
                      <span
                        key={s}
                        className="rounded-md bg-[#F1F5F9] px-2.5 py-1 text-xs font-medium text-[#475569]"
                      >
                        {s}
                      </span>
                    ))}
                  </div>
                )}
              </section>

              {/* Verified Registry Badges */}
              {detail.trust_badges.length > 0 && (
                <section className="rounded-lg border border-[#99F6E4] bg-[#F0FDFA] p-4">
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

              {/* Platsbanken Language & Hiring Signal */}
              <section className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-4">
                <div className="flex flex-wrap items-center justify-between gap-4">
                  <div>
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-[#475569]">
                      Platsbanken signal · Greater Gothenburg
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
              </section>

              {/* Model Rationale & Evidence Quotes */}
              {(detail.model_rationale_en || detail.evidence_quotes.length > 0) && (
                <section>
                  <div className="flex items-center justify-between">
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-[#475569]">
                      Model Classification Provenance
                    </h3>
                    <span className="tabular-nums text-xs text-[#475569]">
                      Confidence: {Math.round(detail.classification_confidence * 100)}%
                    </span>
                  </div>
                  {detail.model_rationale_en && (
                    <p className="mt-1.5 text-sm text-[#334155]">{detail.model_rationale_en}</p>
                  )}
                  {detail.evidence_quotes.length > 0 && (
                    <ul className="mt-2.5 space-y-2">
                      {detail.evidence_quotes.slice(0, 3).map((q, idx) => (
                        <li
                          key={idx}
                          className="rounded-lg border border-[#E2E8F0] bg-[#FFFFFF] p-3 text-xs text-[#334155]"
                        >
                          <div className="flex items-start gap-2">
                            <Quote className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#475569]" aria-hidden="true" />
                            <div className="min-w-0">
                              <p className="italic">&ldquo;{q.quote}&rdquo;</p>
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
              <section>
                <h3 className="text-xs font-semibold uppercase tracking-wider text-[#475569]">
                  Recent Platsbanken Postings ({detail.active_postings.length})
                </h3>
                {detail.active_postings.length === 0 ? (
                  <p className="mt-2 text-sm text-[#475569]">
                    No Greater Gothenburg Platsbanken postings in the 90-day window. Check the{' '}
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
                  <ul className="mt-2.5 divide-y divide-[#E2E8F0] rounded-lg border border-[#E2E8F0]">
                    {detail.active_postings.map((job) => (
                      <li key={job.ad_id} className="flex items-start justify-between gap-3 p-3.5">
                        <div className="min-w-0">
                          <a
                            href={job.application_url || job.source_url}
                            target="_blank"
                            rel="noopener noreferrer"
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
                            <span className="tabular-nums">{job.published_at.slice(0, 10)}</span>
                            {!job.is_active && (
                              <span className="rounded bg-[#F1F5F9] px-1.5 py-0.5 text-[11px] text-[#475569]">
                                90d archive
                              </span>
                            )}
                          </div>
                        </div>
                        <a
                          href={job.source_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          aria-label={`Open Platsbanken ad for ${job.headline}`}
                          className="shrink-0 rounded p-1.5 text-[#475569] hover:bg-[#F1F5F9] hover:text-[#0F172A]"
                        >
                          <ExternalLink className="h-4 w-4" aria-hidden="true" />
                        </a>
                      </li>
                    ))}
                  </ul>
                )}
              </section>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
