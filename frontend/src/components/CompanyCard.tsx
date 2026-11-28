import { ArrowUpRight, Bookmark, Briefcase, Globe, MapPin, ShieldCheck } from 'lucide-react';
import type { CompanyCardItem, CompanyModel, TrustBadgeId } from '../api/types';
import { CompanyLogo } from './CompanyLogo';
import { EnglishMeter } from './EnglishMeter';

interface CompanyCardProps {
  company: CompanyCardItem;
  trustLabels: Map<TrustBadgeId, string>;
  isShortlisted: boolean;
  onToggleShortlist: (orgNr: string) => void;
  onSelectCompany: (orgNr: string, triggerEl: HTMLElement) => void;
}

const MODEL_BADGE_STYLES: Record<CompanyModel, string> = {
  Konsultbolag: 'bg-[#EFF6FF] border-[#BFDBFE] text-[#1E40AF]',
  Bemanning: 'bg-[#FFFBEB] border-[#FDE68A] text-[#92400E]',
  Konsultmäklare: 'bg-[#F0FDF4] border-[#BBF7D0] text-[#166534]',
  Hybrid: 'bg-[#F8FAFC] border-[#CBD5E1] text-[#334155]',
};

export function CompanyCard({
  company,
  trustLabels,
  isShortlisted,
  onToggleShortlist,
  onSelectCompany,
}: CompanyCardProps) {
  const modelStyle = company.company_model
    ? MODEL_BADGE_STYLES[company.company_model]
    : 'bg-[#F8FAFC] border-[#CBD5E1] text-[#334155]';

  const topVerticals = company.verticals.slice(0, 3);
  const extraVerticalCount = Math.max(0, company.verticals.length - 3);
  const directActionUrl = company.careers_url || company.website_url;
  const directActionLabel =
    company.hiring_signal_mode === 'broker_portal' ? 'Assignments' : 'Careers';

  const renderHiringSignal = () => {
    if (company.hiring_signal_mode === 'career_site_only') {
      return (
        <div className="flex flex-col gap-0.5">
          <div className="flex items-center gap-1.5">
            <span className="inline-flex items-center gap-1 rounded-md border border-[#CBD5E1] bg-[#F8FAFC] px-2 py-0.5 text-xs font-medium text-[#334155]">
              <Globe className="h-3 w-3 text-[#0F766E]" aria-hidden="true" />
              Career site
            </span>
          </div>
          <span className="text-xs text-[#475569]">Hires via own career portal</span>
        </div>
      );
    }

    if (company.hiring_signal_mode === 'broker_portal') {
      return (
        <div className="flex flex-col gap-0.5">
          <div className="flex items-center gap-1.5">
            <span className="inline-flex items-center gap-1 rounded-md border border-[#BBF7D0] bg-[#F0FDF4] px-2 py-0.5 text-xs font-medium text-[#166534]">
              <Briefcase className="h-3 w-3" aria-hidden="true" />
              Broker portal
            </span>
          </div>
          <span className="text-xs text-[#475569]">Assignments via consultant hub</span>
        </div>
      );
    }

    return (
      <div className="flex flex-col gap-0.5">
        <span className="text-[11px] font-medium uppercase tracking-wide text-[#475569]">
          Platsbanken signal · Greater Gothenburg
        </span>
        <div className="tabular-nums flex items-baseline gap-1.5 text-sm">
          <span className="font-semibold text-[#0F172A]">
            {company.active_gbg_roles_count} live
          </span>
          <span className="text-xs text-[#475569]">
            · {company.roles_posted_90d_count} in 90d
          </span>
        </div>
      </div>
    );
  };

  return (
    <article
      data-testid={`company-card-${company.org_nr}`}
      className="rounded-[10px] border border-[#E2E8F0] bg-[#FFFFFF] p-5 shadow-[0_1px_2px_rgba(15,23,42,0.04)] transition-colors duration-150 hover:border-[#CBD5E1]"
    >
      {/* Slot 1: Logo + Header row (Title + Company Model + Verified Trust Badges + Shortlist) */}
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-start gap-3 min-w-0">
          <CompanyLogo
            orgNr={company.org_nr}
            displayName={company.display_name}
            logoUrl={company.logo_url}
            websiteDomain={company.website_domain}
            size="sm"
          />
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="font-heading text-lg font-semibold leading-[1.35] tracking-[-0.01em] text-[#0F172A]">
                <button
                  type="button"
                  onClick={(e) => onSelectCompany(company.org_nr, e.currentTarget)}
                  className="text-left hover:text-[#0F766E] focus:outline-none"
                >
                  {company.display_name}
                </button>
              </h2>
              {company.company_model && (
                <span
                  className={`inline-flex items-center rounded-md border px-2 py-0.5 text-xs font-semibold ${modelStyle}`}
                >
                  {company.company_model}
                </span>
              )}
            </div>

            {company.top_municipalities.length > 0 && (
              <div className="mt-0.5 flex items-center gap-1 text-xs text-[#475569]">
                <MapPin className="h-3 w-3 shrink-0 text-[#475569]" aria-hidden="true" />
                <span>{company.top_municipalities.join(' · ')}</span>
              </div>
            )}
          </div>
        </div>

        <div className="flex items-center gap-2">
          {/* Strictly verified trust badges only (never warning icons for non-Almega firms) */}
          {company.trust_badges.length > 0 && (
            <div className="flex flex-wrap items-center gap-1.5">
              {company.trust_badges.map((badgeId) => {
                if (
                  badgeId === 'kollektivavtal' &&
                  (company.trust_badges.includes('almega_kompetensforetagen') ||
                    company.trust_badges.includes('innovationsforetagen'))
                ) {
                  return null;
                }
                return (
                  <span
                    key={badgeId}
                    className="inline-flex items-center gap-1 rounded-md border border-[#99F6E4] bg-[#F0FDFA] px-2 py-0.5 text-xs font-medium text-[#115E59]"
                  >
                    <ShieldCheck className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                    <span>{trustLabels.get(badgeId) ?? badgeId}</span>
                  </span>
                );
              })}
            </div>
          )}

          <button
            type="button"
            aria-pressed={isShortlisted}
            aria-label={
              isShortlisted
                ? `Remove ${company.display_name} from shortlist`
                : `Save ${company.display_name} to shortlist`
            }
            data-testid={`shortlist-toggle-${company.org_nr}`}
            onClick={() => onToggleShortlist(company.org_nr)}
            className={`inline-flex h-8 w-8 items-center justify-center rounded-lg border transition-colors ${
              isShortlisted
                ? 'border-[#0F766E] bg-[#F0FDFA] text-[#0F766E]'
                : 'border-[#E2E8F0] bg-[#FFFFFF] text-[#475569] hover:border-[#CBD5E1] hover:bg-[#F1F5F9]'
            }`}
          >
            <Bookmark
              className="h-4 w-4"
              fill={isShortlisted ? 'currentColor' : 'none'}
              aria-hidden="true"
            />
          </button>
        </div>
      </div>

      {/* Slot 2: Concise summary */}
      {company.summary_en && (
        <p className="mt-2.5 line-clamp-2 max-w-[68ch] text-sm leading-[1.55] text-[#334155]">
          {company.summary_en}
        </p>
      )}

      {/* Slots 3 & 4: English-Friendly Meter + Honest Hiring Signal */}
      <div className="mt-3.5 flex flex-wrap items-center justify-between gap-4 border-t border-[#F1F5F9] pt-3">
        <div className="flex flex-wrap items-center gap-6">
          <EnglishMeter
            orgNr={company.org_nr}
            englishRatioPct={company.english_ratio_pct}
            enSampleSize={company.en_sample_size}
          />
          {renderHiringSignal()}
        </div>

        {company.seniority_profiles.length > 0 && (
          <div className="flex flex-wrap items-center gap-1.5">
            {company.seniority_profiles.map((s) => (
              <span
                key={s}
                className="rounded bg-[#F1F5F9] px-2 py-0.5 text-xs font-medium text-[#334155]"
              >
                {s}
              </span>
            ))}
          </div>
        )}
      </div>

      {/* Slots 5 & 6: Top Verticals + Actions */}
      <div className="mt-3.5 flex flex-wrap items-center justify-between gap-3 border-t border-[#F1F5F9] pt-3">
        <div className="flex flex-wrap items-center gap-1.5">
          {topVerticals.map((v) => (
            <span
              key={v}
              className="rounded-md border border-[#E2E8F0] bg-[#F8FAFC] px-2 py-0.5 text-xs font-medium text-[#334155]"
            >
              {v}
            </span>
          ))}
          {extraVerticalCount > 0 && (
            <span className="tabular-nums rounded-md bg-[#F1F5F9] px-2 py-0.5 text-xs font-medium text-[#475569]">
              +{extraVerticalCount} more
            </span>
          )}
        </div>

        <div className="flex items-center gap-2">
          {directActionUrl && (
            <a
              href={directActionUrl}
              target="_blank"
              rel="noopener noreferrer"
              aria-label={`Open ${company.display_name} ${directActionLabel.toLowerCase()} page in new tab`}
              className="inline-flex min-h-[36px] items-center gap-1 rounded-lg border border-[#CBD5E1] bg-[#FFFFFF] px-3 text-xs font-medium text-[#334155] transition-colors hover:bg-[#F1F5F9] hover:text-[#0F172A]"
            >
              <span>{directActionLabel}</span>
              <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
            </a>
          )}
          <button
            type="button"
            data-testid={`view-profile-${company.org_nr}`}
            onClick={(e) => onSelectCompany(company.org_nr, e.currentTarget)}
            className="inline-flex min-h-[36px] items-center gap-1 rounded-lg bg-[#0F766E] px-3.5 text-xs font-semibold text-white transition-colors hover:bg-[#115E59]"
          >
            <span>View profile &amp; roles</span>
          </button>
        </div>
      </div>
    </article>
  );
}
