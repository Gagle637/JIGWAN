import { InfoSection } from '@/components/ui/InfoSection';
import { formatChangePeriodRatio } from '@/features/building/changePeriodSelection';
import { getSectionMessage } from '@/features/building/missingReasonText';
import { formatPeriodMeta } from '@/lib/formatDate';
import type { Insight, InsightChangePeriod } from '@/types/insight';

import { MissingDataCard } from './MissingDataCard';

interface ChangeCardProps {
  insight: Insight;
}

const sectionTitle = '개발 징후';
const barScaleFloorPct = 5;

function formatSummaryRatioPhrase(periods: InsightChangePeriod[]): string {
  const roundedSum = Math.round(periods.reduce((total, period) => total + period.area_ratio_pct, 0));
  return roundedSum < 1 ? '1% 미만이' : `약 ${roundedSum}%가`;
}

export function ChangeCard({ insight }: ChangeCardProps) {
  const sectionMessage = getSectionMessage(insight.status, 'change', insight.missing);

  if (sectionMessage || !insight.change) {
    return <MissingDataCard title={sectionTitle} sectionMessage={sectionMessage} />;
  }

  const { change } = insight;
  const allPeriodsEmpty = change.periods.every((period) => period.area_count === 0);
  const scaleMax = Math.max(barScaleFloorPct, ...change.periods.map((period) => period.area_ratio_pct));

  return (
    <InfoSection title={sectionTitle} meta={formatPeriodMeta(insight.as_of.satellite_period, '위성영상')}>
      {allPeriodsEmpty
        ? (
            <p className="text-body text-foreground-muted">최근 3년간 큰 변화가 없었어요.</p>
          )
        : (
            <>
              <p className="text-body text-foreground-muted">
                {`최근 3년 동안 반경의 ${formatSummaryRatioPhrase(change.periods)} 바뀌었어요`}
              </p>
              <div className="mt-4 space-y-2">
                {change.periods.map((period) => (
                  <div key={period.period} className="flex items-center gap-3">
                    <span className="w-20 shrink-0 whitespace-nowrap text-label text-foreground-muted">
                      {`${period.from_year}–${period.to_year}`}
                    </span>
                    <div className="h-2.5 flex-1">
                      {period.area_count > 0 && (
                        <div
                          className="h-full bg-map-dev-zone"
                          style={{ width: `max(2px, ${(period.area_ratio_pct / scaleMax) * 100}%)` }}
                        />
                      )}
                    </div>
                    <span className="w-20 shrink-0 whitespace-nowrap text-right text-label tabular-nums text-foreground-muted">
                      {formatChangePeriodRatio(period)}
                    </span>
                  </div>
                ))}
              </div>
            </>
          )}
      <p className="mt-4 text-caption text-foreground-muted">
        3,000㎡보다 작은 변화는 찾지 못하고, 무엇이 들어서는지는 알 수 없어요.
      </p>
    </InfoSection>
  );
}
