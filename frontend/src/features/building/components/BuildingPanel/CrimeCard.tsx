import { Disclaimer } from '@/components/ui/Disclaimer';
import { InfoSection } from '@/components/ui/InfoSection';
import { formatArea, formatPercent } from '@/features/building/format';
import { getSectionMessage } from '@/features/building/missingReasonText';
import { layerSlugs } from '@/features/map/layerSlugs';
import { useLayersQuery } from '@/features/map/queries';
import { formatPeriodMeta } from '@/lib/formatDate';
import type { Insight } from '@/types/insight';
import type { MapLayer } from '@/types/layer';

import { MissingDataCard } from './MissingDataCard';

interface CrimeCardProps {
  insight: Insight;
}

function selectCrimeHotspotNotice(layers: MapLayer[]): string | null {
  const layer = layers.find((item) => item.slug === layerSlugs.crimeHotspot);
  return layer?.notice ?? null;
}

const sectionTitle = '범죄 발생 밀도';

export function CrimeCard({ insight }: CrimeCardProps) {
  const { data: notice } = useLayersQuery(selectCrimeHotspotNotice);
  const sectionMessage = getSectionMessage(insight.status, 'crime', insight.missing);

  if (sectionMessage || !insight.crime) {
    return <MissingDataCard title={sectionTitle} sectionMessage={sectionMessage} />;
  }

  const { crime } = insight;
  return (
    <InfoSection title={sectionTitle} meta={formatPeriodMeta(insight.as_of.crime_data_period, '범죄 데이터')}>
      <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-3">
        <dt className="break-keep text-label text-foreground-muted">반경 안 최고 등급</dt>
        <dd className="text-right text-body tabular-nums">{`${crime.max_grad}등급`}</dd>
        <dt className="break-keep text-label text-foreground-muted">건물 50m 이내 최고 등급</dt>
        <dd className="text-right text-body tabular-nums">
          {crime.near_grad !== null ? `${crime.near_grad}등급` : '주의구간 미지정'}
        </dd>
        <dt className="text-label text-foreground-muted">주의구간 면적</dt>
        <dd className="text-right text-body tabular-nums">{formatArea(crime.flagged_area_m2)}</dd>
        <dt className="text-label text-foreground-muted">고등급 비중</dt>
        <dd className="text-right text-body tabular-nums">{formatPercent(crime.high_share_pct)}</dd>
      </dl>
      {notice && <Disclaimer variant="source">{notice}</Disclaimer>}
    </InfoSection>
  );
}
