import type { CompanyModel, EmployerType } from '../api/types';

export const MODEL_BADGE_STYLES: Record<CompanyModel, string> = {
  Konsultbolag: 'bg-sky-50 text-sky-800 border-sky-200',
  Bemanning: 'bg-amber-50 text-amber-800 border-amber-200',
  Konsultmäklare: 'bg-indigo-50 text-indigo-800 border-indigo-200',
  Hybrid: 'bg-teal-50 text-teal-800 border-teal-200',
};

export const MODEL_DISPLAY_LABELS: Record<CompanyModel, string> = {
  Konsultbolag: 'Consulting Firm',
  Bemanning: 'Staffing & Recruiting',
  Konsultmäklare: 'Consultant Broker',
  Hybrid: 'Consulting & Staffing',
};

export const DIRECT_EMPLOYER_LABEL = 'Direct Employer';
export const DIRECT_EMPLOYER_BADGE_STYLE = 'bg-emerald-50 text-emerald-800 border-emerald-200';
export const MODEL_BADGE_FALLBACK = 'bg-slate-50 text-slate-700 border-slate-200';

export function getFirmTypeLabel(
  model: CompanyModel | null,
  employerType: EmployerType = 'consultancy'
): string | null {
  if (employerType === 'direct_employer') {
    return DIRECT_EMPLOYER_LABEL;
  }
  return model ? MODEL_DISPLAY_LABELS[model] ?? model : null;
}

export function getFirmTypeBadgeStyle(
  model: CompanyModel | null,
  employerType: EmployerType = 'consultancy'
): string {
  if (employerType === 'direct_employer') {
    return DIRECT_EMPLOYER_BADGE_STYLE;
  }
  return model ? MODEL_BADGE_STYLES[model] ?? MODEL_BADGE_FALLBACK : MODEL_BADGE_FALLBACK;
}
