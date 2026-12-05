import { Card } from '@/components/ui/Card';
import { formatPercent, formatSignedPercentPoint } from '@/features/building/format';
import { getSectionMessage } from '@/features/building/missingReasonText';
import type { Insight } from '@/types/insight';

import { GreenSeriesChart } from './GreenSeriesChart';
import { MissingDataCard } from './MissingDataCard';

interface GreenCardProps {
  insight: Insight;
}

export function GreenCard({ insight }: GreenCardProps) {
  const sectionMessage = getSectionMessage(insight.status, 'green', insight.missing);

  if (sectionMessage || !insight.green) {
    return <MissingDataCard title="녹지" sectionMessage={sectionMessage} />;
  }

  const { green } = insight;
  return (
    <Card title="녹지">
      <dl className="grid grid-cols-2 gap-x-4 gap-y-1 text-sm">
        <dt className="text-foreground-muted">녹지율</dt>
        <dd>{formatPercent(green.ratio_pct)}</dd>
        <dt className="text-foreground-muted">시·구 평균</dt>
        <dd>{formatPercent(green.region_avg_pct)}</dd>
        <dt className="text-foreground-muted">평균 대비</dt>
        <dd>{formatSignedPercentPoint(green.diff_pp)}</dd>
        <dt className="text-foreground-muted">유효 비율</dt>
        <dd>{formatPercent(green.coverage_pct)}</dd>
      </dl>
      {green.series.length >= 2 && (
        <div className="mt-2">
          <GreenSeriesChart series={green.series} />
          {green.series.some((item) => item.ratio_pct === null) && (
            <p className="mt-1 text-xs text-foreground-muted">유효 화소가 부족한 계절은 비워 둠</p>
          )}
        </div>
      )}
    </Card>
  );
}
