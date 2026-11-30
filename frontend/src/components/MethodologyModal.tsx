import { useEffect, useRef } from 'react';
import { Info, X } from 'lucide-react';

interface MethodologyModalProps {
  isOpen: boolean;
  onClose: () => void;
}

export function MethodologyModal({ isOpen, onClose }: MethodologyModalProps) {
  const closeRef = useRef<HTMLButtonElement | null>(null);

  useEffect(() => {
    if (!isOpen) return;
    const prev = document.activeElement as HTMLElement | null;
    closeRef.current?.focus();

    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        onClose();
      }
    };
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('keydown', onKey);
      prev?.focus();
    };
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4"
      role="dialog"
      aria-modal="true"
      aria-label="Radar Methodology"
      data-testid="methodology-modal"
    >
      <div className="fixed inset-0 bg-slate-900/30" onClick={onClose} aria-hidden="true" />
      <div className="relative z-10 w-full max-w-lg rounded-[10px] border border-[#E2E8F0] bg-[#FFFFFF] p-6 shadow-xl">
        <div className="flex items-start justify-between gap-4 border-b border-[#E2E8F0] pb-3.5">
          <div className="flex items-center gap-2">
            <Info className="h-5 w-5 text-[#0F766E]" aria-hidden="true" />
            <h2 className="font-heading text-lg font-bold text-[#0F172A]">
              How This Radar Works
            </h2>
          </div>
          <button
            ref={closeRef}
            type="button"
            onClick={onClose}
            aria-label="Close methodology dialog"
            className="rounded-lg p-1.5 text-[#475569] hover:bg-[#F1F5F9] hover:text-[#0F172A]"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="mt-4 space-y-4 text-sm leading-[1.6] text-[#334155]">
          <div>
            <h3 className="font-semibold text-[#0F172A]">
              1. Multi-Hub Platsbanken Hiring Signals
            </h3>
            <p className="mt-1 text-xs text-[#475569]">
              We track live and 90-day historical Arbetsförmedlingen Platsbanken postings across
              Sweden&apos;s four major tech &amp; engineering hubs: Greater Gothenburg, Stockholm,
              Malmö &amp; Skåne, and Linköping &amp; Östergötland. English-friendly ratios are
              computed deterministically over the full 90-day stored sample so single ads never
              distort percentages.
            </p>
          </div>

          <div>
            <h3 className="font-semibold text-[#0F172A]">
              2. Consultancies &amp; Staffing vs. Direct Employers
            </h3>
            <p className="mt-1 text-xs text-[#475569]">
              Consultancies and staffing agencies are grouped in clear English categories
              (<strong>Consulting Firm</strong>, <strong>Staffing &amp; Recruiting</strong>,{' '}
              <strong>Consultant Broker</strong>, and <strong>Consulting &amp; Staffing</strong>).
              Private companies hiring directly for internal teams appear under{' '}
              <strong>Direct Employers</strong> (public-sector agencies and municipalities are
              excluded). Flagships that recruit mainly on their own portals display{' '}
              <strong>Career site</strong> or <strong>Broker portal</strong> badges with direct links.
            </p>
          </div>

          <div>
            <h3 className="font-semibold text-[#0F172A]">
              3. Almega &amp; Collective Agreements
            </h3>
            <p className="mt-1 text-xs text-[#475569]">
              Badges indicate verified membership in Almega Kompetensföretagen or
              Innovationsföretagen via public Swedish registries. Major IT and engineering firms
              without an Almega badge (such as Alten, Capgemini, Combitech, Knowit, or CGI) are
              commonly covered through TechSverige or Teknikföretagen instead — absence of a badge
              never implies lack of a collective agreement.
            </p>
          </div>
        </div>

        <div className="mt-5 flex justify-end border-t border-[#E2E8F0] pt-3.5">
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg bg-[#0F766E] px-4 py-2 text-xs font-semibold text-white hover:bg-[#115E59]"
          >
            Got it
          </button>
        </div>
      </div>
    </div>
  );
}
