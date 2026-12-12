import type { CustomReportResult, ReportEvidenceItem } from '@/types/report';

import { EvidenceChips } from './EvidenceChips';

interface CustomReportViewProps {
  result: CustomReportResult;
}

const evidenceSectionLabels: Record<string, string> = {
  answer: '답변',
};

function groupEvidenceBySection(evidence: ReportEvidenceItem[]): Map<string, ReportEvidenceItem[]> {
  const bySection = new Map<string, ReportEvidenceItem[]>();
  for (const item of evidence) {
    const group = bySection.get(item.section) ?? [];
    group.push(item);
    bySection.set(item.section, group);
  }
  return bySection;
}

export function CustomReportView({ result }: CustomReportViewProps) {
  const evidenceBySection = groupEvidenceBySection(result.evidence);

  return (
    <div className="space-y-4">
      <section>
        <h4 className="text-sm font-semibold text-foreground">{result.title}</h4>
        <p className="mt-1 whitespace-pre-line text-sm text-foreground">{result.answer}</p>
      </section>

      {evidenceBySection.size > 0 && (
        <section>
          <h4 className="text-sm font-semibold text-foreground">근거</h4>
          <div className="mt-1 space-y-2">
            {[...evidenceBySection.entries()].map(([section, items]) => (
              <div key={section}>
                <p className="text-xs text-foreground-muted">{evidenceSectionLabels[section] ?? section}</p>
                <EvidenceChips items={items} />
              </div>
            ))}
          </div>
        </section>
      )}

      {result.limitations.length > 0 && (
        <section>
          <h4 className="text-sm font-semibold text-foreground">참고할 점</h4>
          <ul className="mt-1 space-y-1">
            {result.limitations.map((limitation, index) => (
              <li key={index} className="whitespace-pre-line text-sm text-foreground-muted">
                {limitation}
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
