import { evidenceKeyLabel } from '@/features/report/evidenceKeyLabels';
import { evidencePeriodText, evidenceSourceLabel } from '@/features/report/evidenceKeySources';
import type { ReportDataAsOf, ReportEvidenceItem } from '@/types/report';

export interface ReportFootnote {
  number: number;
  text: string;
}

export interface ReportFootnotes {
  numberFor: (index: number) => number | null;
  footnotes: ReportFootnote[];
}

function footnoteTextFor(keys: string[], dataAsOf: ReportDataAsOf): string {
  const sourceOrder: string[] = [];
  const bySource = new Map<string, { labels: string[]; period: string | null }>();
  const sourcelessLabels: string[] = [];

  for (const key of keys) {
    const label = evidenceKeyLabel(key);
    if (label === null) continue;
    const source = evidenceSourceLabel(key);
    if (source === null) {
      sourcelessLabels.push(label);
      continue;
    }
    let bucket = bySource.get(source);
    if (!bucket) {
      bucket = { labels: [], period: evidencePeriodText(key, dataAsOf) };
      bySource.set(source, bucket);
      sourceOrder.push(source);
    }
    bucket.labels.push(label);
  }

  if (sourceOrder.length === 0) return sourcelessLabels.join(', ');

  return sourceOrder
    .map((source) => {
      const { labels, period } = bySource.get(source)!;
      const labelText = labels.join(', ');
      return period ? `${labelText} — ${source}, ${period}` : `${labelText} — ${source}`;
    })
    .join(' · ');
}

export function buildFootnotes(groupsInOrder: ReportEvidenceItem[][], dataAsOf: ReportDataAsOf): ReportFootnotes {
  const footnotes: ReportFootnote[] = [];
  const numberByKeySet = new Map<string, number>();
  const numbers: Array<number | null> = [];

  for (const group of groupsInOrder) {
    const keys = [...new Set(group.flatMap((item) => item.keys))];
    if (keys.length === 0) {
      numbers.push(null);
      continue;
    }
    const canonicalKey = [...keys].sort().join('|');
    let number = numberByKeySet.get(canonicalKey);
    if (number === undefined) {
      number = footnotes.length + 1;
      numberByKeySet.set(canonicalKey, number);
      footnotes.push({ number, text: footnoteTextFor(keys, dataAsOf) });
    }
    numbers.push(number);
  }

  return { numberFor: (index) => numbers[index] ?? null, footnotes };
}
