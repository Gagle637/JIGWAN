import { evidenceKeyLabel } from '@/features/report/evidenceKeyLabels';
import type { ReportEvidenceItem } from '@/types/report';

export interface ReportFootnote {
  number: number;
  text: string;
}

export interface ReportFootnotes {
  numberFor: (index: number) => number | null;
  footnotes: ReportFootnote[];
}

export function buildFootnotes(groupsInOrder: ReportEvidenceItem[][]): ReportFootnotes {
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
      const text = keys.map(evidenceKeyLabel).filter((label): label is string => label !== null).join(', ');
      footnotes.push({ number, text });
    }
    numbers.push(number);
  }

  return { numberFor: (index) => numbers[index] ?? null, footnotes };
}
