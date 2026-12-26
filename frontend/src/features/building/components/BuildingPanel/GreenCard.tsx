import { InfoSection } from '@/components/ui/InfoSection';
import { Tooltip } from '@/components/ui/Tooltip';
import { formatPercent, formatSignedPercentPoint } from '@/features/building/format';
import { getSectionMessage } from '@/features/building/missingReasonText';
import { formatPeriodMeta } from '@/lib/formatDate';
import type { Insight } from '@/types/insight';

import { GreenSeriesChart } from './GreenSeriesChart';
import { MissingDataCard } from './MissingDataCard';

interface GreenCardProps {
  insight: Insight;
}

const sectionTitle = '녹지';

export function GreenCard({ insight }: GreenCardProps) {
  const sectionMessage = getSectionMessage(insight.status, 'green', insight.missing);

  if (sectionMessage || !insight.green) {
    return <MissingDataCard title={sectionTitle} sectionMessage={sectionMessage} />;
  }

  const { green } = insight;
  return (
    <InfoSection title={sectionTitle} meta={formatPeriodMeta(insight.as_of.satellite_period, '위성영상')}>
      <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-3">
        <dt className="text-label text-foreground-muted">녹지율</dt>
        <dd className="text-right text-body tabular-nums">{formatPercent(green.ratio_pct)}</dd>
        <dt className="text-label text-foreground-muted">시·구 평균</dt>
        <dd className="text-right text-body tabular-nums">{formatPercent(green.region_avg_pct)}</dd>
        <dt className="text-label text-foreground-muted">평균 대비</dt>
        <dd className="text-right text-body tabular-nums">{formatSignedPercentPoint(green.diff_pp)}</dd>
        <dt className="flex items-center gap-1 text-label text-foreground-muted">
          구름 없는 화소 비율
          <Tooltip content="구름에 가려 분석에서 뺀 화소를 뺀 나머지 비율이에요." />
        </dt>
        <dd className="text-right text-body tabular-nums">{formatPercent(green.coverage_pct)}</dd>
      </dl>
      {green.series.length >= 2 && (
        <div className="mt-3">
          <GreenSeriesChart series={green.series} />
          {green.series.some((item) => item.ratio_pct === null) && (
            <p className="mt-1 text-caption text-foreground-muted">유효 화소가 부족한 계절은 비워 둠</p>
          )}
        </div>
      )}
    </InfoSection>
  );
}
