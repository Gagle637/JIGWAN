import { EmptyValue } from '@/components/ui/EmptyValue';
import { InfoSection } from '@/components/ui/InfoSection';
import { formatArea, formatPercent, formatYears } from '@/features/building/format';
import { getSectionMessage } from '@/features/building/missingReasonText';
import { formatDate, formatYearMonthMeta } from '@/lib/formatDate';
import type { Insight } from '@/types/insight';

import { MissingDataCard } from './MissingDataCard';

interface SpecCardProps {
  insight: Insight;
}

const sectionTitle = '건물 정보';

export function SpecCard({ insight }: SpecCardProps) {
  const sectionMessage = getSectionMessage(insight.status, 'spec', insight.missing);

  if (sectionMessage || !insight.spec) {
    return <MissingDataCard title={sectionTitle} sectionMessage={sectionMessage} />;
  }

  const { spec } = insight;
  return (
    <InfoSection title={sectionTitle} meta={formatYearMonthMeta(insight.as_of.building_source_date, '건물 데이터')}>
      <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-3">
        <dt className="text-label text-foreground-muted">용도</dt>
        <dd className="text-right text-body tabular-nums">
          {spec.use ?? <EmptyValue reason="건축물대장 미기재" />}
        </dd>
        <dt className="text-label text-foreground-muted">대지면적</dt>
        <dd className="text-right text-body tabular-nums">
          {spec.land_area_m2 !== null ? formatArea(spec.land_area_m2) : <EmptyValue reason="건축물대장 미기재" />}
        </dd>
        <dt className="text-label text-foreground-muted">연면적</dt>
        <dd className="text-right text-body tabular-nums">
          {spec.total_floor_area_m2 !== null
            ? (
                formatArea(spec.total_floor_area_m2)
              )
            : (
                <EmptyValue reason="건축물대장 미기재" />
              )}
        </dd>
        <dt className="text-label text-foreground-muted">건폐율</dt>
        <dd className="text-right text-body tabular-nums">
          {spec.bcr_pct !== null ? formatPercent(spec.bcr_pct) : <EmptyValue reason="건축물대장 미기재" />}
        </dd>
        <dt className="text-label text-foreground-muted">용적률</dt>
        <dd className="text-right text-body tabular-nums">
          {spec.far_pct !== null ? formatPercent(spec.far_pct) : <EmptyValue reason="건축물대장 미기재" />}
        </dd>
        <dt className="text-label text-foreground-muted">사용승인일</dt>
        <dd className="text-right text-body tabular-nums">
          {spec.approval_date
            ? `${formatDate(spec.approval_date)} (${formatYears(spec.age_years)})`
            : <EmptyValue reason="건축물대장 미기재" />}
        </dd>
      </dl>
    </InfoSection>
  );
}
