import { buildFootnotes } from '@/features/report/buildFootnotes';
import type { ReportDataAsOf, TemplateReportResult } from '@/types/report';

import { FootnoteList } from './FootnoteList';
import { FootnoteRef } from './FootnoteRef';

interface TemplateReportViewProps {
  result: TemplateReportResult;
  dataAsOf: ReportDataAsOf;
}

function evidenceFor(result: TemplateReportResult, section: string, index: number) {
  return result.evidence.filter((item) => item.section === section && item.index === index);
}

export function TemplateReportView({ result, dataAsOf }: TemplateReportViewProps) {
  const groups = [
    ...result.summary_3lines.map((_, index) => evidenceFor(result, 'summary', index)),
    ...(result.living_view ? [evidenceFor(result, 'living', 0)] : []),
    ...(result.investment_view ? [evidenceFor(result, 'investment', 0)] : []),
    ...result.risks.map((_, index) => evidenceFor(result, 'risks', index)),
  ];
  const { numberFor, footnotes } = buildFootnotes(groups, dataAsOf);
  let groupIndex = 0;

  return (
    <div>
      <section>
        <h4 className="mt-10 mb-3 font-serif text-title-md text-foreground">세 줄 요약</h4>
        <ul className="space-y-2">
          {result.summary_3lines.map((line, index) => {
            const number = numberFor(groupIndex++);
            return (
              <li key={index}>
                <p className="whitespace-pre-line text-body-lg text-foreground">
                  {line}
                  <FootnoteRef number={number} />
                </p>
              </li>
            );
          })}
        </ul>
      </section>

      {result.living_view && (
        <section>
          <h4 className="mt-10 mb-3 font-serif text-title-md text-foreground">생활 관점</h4>
          <p className="whitespace-pre-line text-body-lg text-foreground">
            {result.living_view}
            <FootnoteRef number={numberFor(groupIndex++)} />
          </p>
        </section>
      )}

      {result.investment_view && (
        <section>
          <h4 className="mt-10 mb-3 font-serif text-title-md text-foreground">투자 관점</h4>
          <p className="whitespace-pre-line text-body-lg text-foreground">
            {result.investment_view}
            <FootnoteRef number={numberFor(groupIndex++)} />
          </p>
        </section>
      )}

      {result.risks.length > 0 && (
        <section>
          <h4 className="mt-10 mb-3 font-serif text-title-md text-foreground">유의할 점</h4>
          <ul className="space-y-2">
            {result.risks.map((risk, index) => {
              const number = numberFor(groupIndex++);
              return (
                <li key={index}>
                  <p className="whitespace-pre-line text-body-lg text-foreground">
                    {risk}
                    <FootnoteRef number={number} />
                  </p>
                </li>
              );
            })}
          </ul>
        </section>
      )}

      <FootnoteList footnotes={footnotes} />
    </div>
  );
}
