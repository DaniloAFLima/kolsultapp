import type { CompanyModel } from '../api/types';

export const MODEL_BADGE_STYLES: Record<CompanyModel, string> = {
  Konsultbolag: 'bg-sky-50 text-sky-800 border-sky-200',
  Bemanning: 'bg-amber-50 text-amber-800 border-amber-200',
  Konsultmäklare: 'bg-indigo-50 text-indigo-800 border-indigo-200',
  Hybrid: 'bg-teal-50 text-teal-800 border-teal-200',
};

export const MODEL_BADGE_FALLBACK = 'bg-slate-50 text-slate-700 border-slate-200';
