import { useEffect, useMemo, useState } from 'react';

interface CompanyLogoProps {
  orgNr: string;
  displayName: string;
  logoUrl: string | null;
  websiteDomain: string | null;
  size?: 'sm' | 'md';
}

const MONOGRAM_PALETTES = [
  'bg-[#EFF6FF] text-[#1E40AF] border-[#BFDBFE]',
  'bg-[#F0FDFA] text-[#0F766E] border-[#99F6E4]',
  'bg-[#F0FDF4] text-[#166534] border-[#BBF7D0]',
  'bg-[#FFFBEB] text-[#92400E] border-[#FDE68A]',
  'bg-[#F1F5F9] text-[#334155] border-[#CBD5E1]',
];

function getInitials(name: string): string {
  const cleaned = name
    .replace(/\b(AB|Aktiebolag|Sverige|Sweden|Nordics|Group|Consulting|Consult)\b/gi, ' ')
    .trim();
  const words = (cleaned || name).split(/\s+/).filter(Boolean);
  if (words.length >= 2) {
    return `${words[0][0]}${words[1][0]}`.toUpperCase();
  }
  return (words[0] || 'CO').slice(0, 2).toUpperCase();
}

function paletteIndex(orgNr: string): number {
  let sum = 0;
  for (let i = 0; i < orgNr.length; i += 1) {
    sum += orgNr.charCodeAt(i);
  }
  return sum % MONOGRAM_PALETTES.length;
}

export function CompanyLogo({
  orgNr,
  displayName,
  logoUrl,
  websiteDomain,
  size = 'sm',
}: CompanyLogoProps) {
  const candidates = useMemo(() => {
    const list: string[] = [];
    if (logoUrl) list.push(logoUrl);
    if (websiteDomain) {
      list.push(`https://www.google.com/s2/favicons?domain=${encodeURIComponent(websiteDomain)}&sz=128`);
    }
    return list;
  }, [logoUrl, websiteDomain]);

  const [attemptIdx, setAttemptIdx] = useState(0);

  useEffect(() => {
    setAttemptIdx(0);
  }, [orgNr, logoUrl, websiteDomain]);

  const dimClass = size === 'md' ? 'h-12 w-12 text-sm' : 'h-10 w-10 text-xs';
  const currentSrc = candidates[attemptIdx];

  if (!currentSrc) {
    const initials = getInitials(displayName);
    const palette = MONOGRAM_PALETTES[paletteIndex(orgNr)];
    return (
      <div
        aria-hidden="true"
        className={`flex shrink-0 items-center justify-center rounded-lg border font-heading font-bold tracking-tight ${dimClass} ${palette}`}
      >
        {initials}
      </div>
    );
  }

  return (
    <div
      className={`flex shrink-0 items-center justify-center overflow-hidden rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-1.5 ${dimClass}`}
    >
      <img
        src={currentSrc}
        alt={`${displayName} logo`}
        loading="lazy"
        onError={() => setAttemptIdx((i) => i + 1)}
        className="h-full w-full object-contain"
      />
    </div>
  );
}
