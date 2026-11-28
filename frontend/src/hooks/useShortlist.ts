import { useCallback, useMemo, useState } from 'react';
import type { CompanyCardItem } from '../api/types';

export type ShortlistStatus = 'To Review' | 'Contacted' | 'Applied';

export interface ShortlistEntry {
  status: ShortlistStatus;
  note: string;
  savedAt: string;
}

const STORAGE_KEY = 'gothenburg_radar_shortlist_v1';

function readInitialShortlist(): Record<string, ShortlistEntry> {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return {};
    const parsed = JSON.parse(raw) as Record<string, ShortlistEntry>;
    return parsed && typeof parsed === 'object' ? parsed : {};
  } catch {
    return {};
  }
}

export function useShortlist() {
  const [shortlist, setShortlist] = useState<Record<string, ShortlistEntry>>(() =>
    readInitialShortlist()
  );

  const persist = useCallback((next: Record<string, ShortlistEntry>) => {
    setShortlist(next);
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    } catch {
      // Ignore storage quota errors cleanly
    }
  }, []);

  const shortlistOrgNrs = useMemo(() => Object.keys(shortlist), [shortlist]);
  const shortlistCount = shortlistOrgNrs.length;

  const isShortlisted = useCallback(
    (orgNr: string) => Boolean(shortlist[orgNr]),
    [shortlist]
  );

  const toggleShortlist = useCallback(
    (orgNr: string) => {
      const next = { ...shortlist };
      if (next[orgNr]) {
        delete next[orgNr];
      } else {
        next[orgNr] = {
          status: 'To Review',
          note: '',
          savedAt: new Date().toISOString().slice(0, 10),
        };
      }
      persist(next);
    },
    [shortlist, persist]
  );

  const updateShortlistItem = useCallback(
    (orgNr: string, patch: Partial<ShortlistEntry>) => {
      const current = shortlist[orgNr] ?? {
        status: 'To Review' as ShortlistStatus,
        note: '',
        savedAt: new Date().toISOString().slice(0, 10),
      };
      persist({
        ...shortlist,
        [orgNr]: { ...current, ...patch },
      });
    },
    [shortlist, persist]
  );

  const exportShortlistCsv = useCallback(
    (companies: CompanyCardItem[]) => {
      const escapeCsv = (val: string | number | null | undefined) => {
        const s = val == null ? '' : String(val);
        return `"${s.replace(/"/g, '""')}"`;
      };

      const headers = [
        'Display Name',
        'Org Nr',
        'Model',
        'Hiring Signal Mode',
        'Live Platsbanken Roles',
        '90d Platsbanken Roles',
        'English Ratio %',
        'EN Sample Size',
        'Verticals',
        'Website',
        'Careers / Portal URL',
        'Shortlist Status',
        'Personal Note',
      ];

      const rows = companies.map((c) => {
        const entry = shortlist[c.org_nr];
        return [
          c.display_name,
          c.org_nr,
          c.company_model ?? '',
          c.hiring_signal_mode,
          c.active_gbg_roles_count,
          c.roles_posted_90d_count,
          c.english_ratio_pct ?? '',
          c.en_sample_size,
          c.verticals.join('; '),
          c.website_url ?? '',
          c.careers_url ?? '',
          entry?.status ?? 'To Review',
          entry?.note ?? '',
        ]
          .map(escapeCsv)
          .join(',');
      });

      const csvContent = '\uFEFF' + [headers.map(escapeCsv).join(','), ...rows].join('\r\n');
      const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `gothenburg-radar-shortlist-${new Date().toISOString().slice(0, 10)}.csv`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    },
    [shortlist]
  );

  return {
    shortlist,
    shortlistOrgNrs,
    shortlistCount,
    isShortlisted,
    toggleShortlist,
    updateShortlistItem,
    exportShortlistCsv,
  };
}
