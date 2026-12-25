import { buildFootnotes } from '@/features/report/buildFootnotes';
import type { CustomReportResult, ReportDataAsOf } from '@/types/report';

import { FootnoteList } from './FootnoteList';
import { FootnoteRef } from './FootnoteRef';

interface CustomReportViewProps {
  result: CustomReportResult;
  dataAsOf: ReportDataAsOf;
}

export function CustomReportView({ result, dataAsOf }: CustomReportViewProps) {
  const { numberFor, footnotes } = buildFootnotes([result.evidence], dataAsOf);

  return (
    <div>
      <section>
        <h4 className="mt-10 mb-3 font-serif text-title-md text-foreground">{result.title}</h4>
        <p className="whitespace-pre-line text-body-lg text-foreground">
          {result.answer}
          <FootnoteRef number={numberFor(0)} />
        </p>
      </section>

      {result.limitations.length > 0 && (
        <section>
          <h4 className="mt-10 mb-3 font-serif text-title-md text-foreground">참고할 점</h4>
          <ul className="space-y-1">
            {result.limitations.map((limitation, index) => (
              <li key={index} className="whitespace-pre-line text-body-lg text-foreground-muted">
                {limitation}
              </li>
            ))}
          </ul>
        </section>
      )}

      <FootnoteList footnotes={footnotes} />
    </div>
  );
}
