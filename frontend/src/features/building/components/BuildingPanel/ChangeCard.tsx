import { useLocation, useNavigate } from 'react-router-dom';

import { visibleHeightPx } from '@/components/ui/BottomSheet/sheetGeometry';
import { InfoSection } from '@/components/ui/InfoSection';
import { formatArea, formatDistance } from '@/features/building/format';
import { getSectionMessage } from '@/features/building/missingReasonText';
import {
  getMobilePanPadding,
  getPanPaddingWithPanel,
  mobileTopInsetPx,
} from '@/features/building/panelLayout';
import { geoJsonFormat } from '@/features/map/layers/geoJsonFormat';
import { useMapInstance } from '@/features/map/mapContext';
import { panMaxZoomDefault } from '@/features/map/mapZoom';
import { formatPeriodMeta } from '@/lib/formatDate';
import { readMobileLocationState } from '@/lib/mobileLocationState';
import { useIsMobile } from '@/lib/useIsMobile';
import type { ChangeComparePeriod, Insight, InsightChangeArea } from '@/types/insight';

import { MissingDataCard } from './MissingDataCard';

interface ChangeCardProps {
  insight: Insight;
}

const periodLabels: Record<ChangeComparePeriod, string> = {
  '1y': '최근 1년',
  '2y': '최근 2년',
  '3y': '최근 3년',
};

const sectionTitle = '개발 징후';

export function ChangeCard({ insight }: ChangeCardProps) {
  const map = useMapInstance();
  const isMobile = useIsMobile();
  const location = useLocation();
  const navigate = useNavigate();

  const sectionMessage = getSectionMessage(insight.status, 'change', insight.missing);

  if (sectionMessage || !insight.change) {
    return <MissingDataCard title={sectionTitle} sectionMessage={sectionMessage} />;
  }

  const { change } = insight;
  const isSheetFull = readMobileLocationState(location.state).mobileSheetFull === true;

  // 전체 시트에서 구역으로 이동하면 지도가 안 보여 절반으로 내린다 — 기존 시트의 기록 규칙과 같다.
  function collapseSheetIfFull() {
    if (isMobile && isSheetFull) navigate(-1);
  }

  function handleAreaClick(area: InsightChangeArea) {
    if (!map) return;
    const geometry = geoJsonFormat.readGeometry(area.geometry, {
      dataProjection: 'EPSG:4326',
      featureProjection: 'EPSG:3857',
    });
    if (!geometry) return;
    collapseSheetIfFull();
    const mapHeightPx = map.getSize()?.[1] ?? 0;
    const padding = isMobile
      ? getMobilePanPadding(visibleHeightPx('half', mapHeightPx), mobileTopInsetPx)
      : getPanPaddingWithPanel();
    map.getView().fit(geometry.getExtent(), {
      padding,
      maxZoom: panMaxZoomDefault,
      duration: 300,
    });
  }

  return (
    <InfoSection title={sectionTitle} meta={formatPeriodMeta(insight.as_of.satellite_period, '위성영상')}>
      <p className="text-sm">
        반경 내 총 변화 면적 <strong>{formatArea(change.total_area_m2)}</strong>
      </p>
      {change.areas.length > 0 && (
        <ul className="mt-2 space-y-1 text-sm text-foreground-muted">
          {change.areas.map((area) => (
            <li key={area.id}>
              <button
                type="button"
                className="text-left hover:text-foreground hover:underline"
                onClick={() => handleAreaClick(area)}
              >
                {`${formatArea(area.area_m2)} · ${formatDistance(area.distance_m)} · ${periodLabels[area.period]}`}
              </button>
            </li>
          ))}
        </ul>
      )}
    </InfoSection>
  );
}
