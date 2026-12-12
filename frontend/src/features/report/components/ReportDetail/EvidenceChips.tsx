import { evidenceKeyLabel } from '@/features/report/evidenceKeyLabels';
import type { ReportEvidenceItem } from '@/types/report';

interface EvidenceChipsProps {
  items: ReportEvidenceItem[];
}

export function EvidenceChips({ items }: EvidenceChipsProps) {
  const labels = items
    .flatMap((item) => item.keys)
    .map((key) => ({ key, label: evidenceKeyLabel(key) }))
    .filter((entry): entry is { key: string; label: string } => entry.label !== null);
  if (labels.length === 0) return null;

  return (
    <div className="mt-1 flex flex-wrap gap-1">
      {labels.map(({ key, label }, index) => (
        <span
          key={`${key}-${index}`}
          className="rounded bg-surface-muted px-1.5 py-0.5 text-xs text-foreground-muted"
        >
          {label}
        </span>
      ))}
    </div>
  );
}
