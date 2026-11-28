interface EnglishMeterProps {
  orgNr: string;
  englishRatioPct: number | null;
  enSampleSize: number;
}

export function EnglishMeter({ orgNr, englishRatioPct, enSampleSize }: EnglishMeterProps) {
  if (enSampleSize === 0 || englishRatioPct === null) {
    return (
      <div
        data-testid={`english-meter-${orgNr}`}
        className="flex flex-col gap-1"
      >
        <div className="flex items-center gap-2">
          <span className="tabular-nums text-sm font-semibold text-[#475569]">—</span>
          <span className="text-xs text-[#475569]">No Platsbanken sample</span>
        </div>
        <div className="h-1.5 w-20 overflow-hidden rounded-full bg-[#F1F5F9]" aria-hidden="true" />
      </div>
    );
  }

  const rounded = Math.round(englishRatioPct);
  const barColor =
    rounded >= 60 ? 'bg-[#0F766E]' : rounded >= 25 ? 'bg-[#1D4ED8]' : 'bg-[#64748B]';
  const textColor =
    rounded >= 60 ? 'text-[#0F766E]' : rounded >= 25 ? 'text-[#1E40AF]' : 'text-[#475569]';

  return (
    <div data-testid={`english-meter-${orgNr}`} className="flex flex-col gap-1">
      <div className="flex items-baseline gap-1.5">
        <span className={`tabular-nums text-sm font-semibold ${textColor}`}>
          {rounded}% EN
        </span>
        <span className="tabular-nums text-xs text-[#475569]">
          ({enSampleSize} {enSampleSize === 1 ? 'ad' : 'ads'})
        </span>
      </div>
      <div
        className="h-1.5 w-20 overflow-hidden rounded-full bg-[#F1F5F9]"
        role="progressbar"
        aria-valuenow={rounded}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-label={`${rounded}% English job postings across ${enSampleSize} sampled ads`}
      >
        <div
          className={`h-full rounded-full ${barColor}`}
          style={{ width: `${Math.max(4, Math.min(100, rounded))}%` }}
        />
      </div>
    </div>
  );
}
