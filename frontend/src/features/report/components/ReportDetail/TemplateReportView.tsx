import type { TemplateReportResult } from '@/types/report';

import { EvidenceChips } from './EvidenceChips';

interface TemplateReportViewProps {
  result: TemplateReportResult;
}

function evidenceFor(result: TemplateReportResult, section: string, index: number) {
  return result.evidence.filter((item) => item.section === section && item.index === index);
}

export function TemplateReportView({ result }: TemplateReportViewProps) {
  return (
    <div className="space-y-4">
      <section>
        <h4 className="text-sm font-semibold text-foreground">세 줄 요약</h4>
        <ul className="mt-1 space-y-2">
          {result.summary_3lines.map((line, index) => (
            <li key={index}>
              <p className="whitespace-pre-line text-sm text-foreground">{line}</p>
              <EvidenceChips items={evidenceFor(result, 'summary', index)} />
            </li>
          ))}
        </ul>
      </section>

      {result.living_view && (
        <section>
          <h4 className="text-sm font-semibold text-foreground">생활 관점</h4>
          <p className="mt-1 whitespace-pre-line text-sm text-foreground">{result.living_view}</p>
          <EvidenceChips items={evidenceFor(result, 'living', 0)} />
        </section>
      )}

      {result.investment_view && (
        <section>
          <h4 className="text-sm font-semibold text-foreground">투자 관점</h4>
          <p className="mt-1 whitespace-pre-line text-sm text-foreground">{result.investment_view}</p>
          <EvidenceChips items={evidenceFor(result, 'investment', 0)} />
        </section>
      )}

      {result.risks.length > 0 && (
        <section>
          <h4 className="text-sm font-semibold text-foreground">위험 요소</h4>
          <ul className="mt-1 space-y-2">
            {result.risks.map((risk, index) => (
              <li key={index}>
                <p className="whitespace-pre-line text-sm text-foreground">{risk}</p>
                <EvidenceChips items={evidenceFor(result, 'risks', index)} />
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
