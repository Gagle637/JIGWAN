import { evidenceKeyLabel } from '@/features/report/evidenceKeyLabels';
import type { ReportEvidenceItem } from '@/types/report';

interface EvidenceChipsProps {
  items: ReportEvidenceItem[];
}

export function EvidenceChips({ items }: EvidenceChipsProps) {
  const keys = items.flatMap((item) => item.keys);
  if (keys.length === 0) return null;

  return (
    <div className="mt-1 flex flex-wrap gap-1">
      {keys.map((key, index) => (
        <span
          key={`${key}-${index}`}
          className="rounded bg-surface-muted px-1.5 py-0.5 text-xs text-foreground-muted"
        >
          {evidenceKeyLabel(key)}
        </span>
      ))}
    </div>
  );
}
