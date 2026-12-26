import { useLocation, useNavigate } from 'react-router-dom';

import { visibleHeightPx } from '@/components/ui/BottomSheet/sheetGeometry';
import { Button } from '@/components/ui/Button';
import { InfoSection } from '@/components/ui/InfoSection';
import { formatArea, formatDistance } from '@/features/building/format';
import { getSectionMessage } from '@/features/building/missingReasonText';
import {
  getBuildingPanelWidthPx,
  getMobilePanPadding,
  getPanPaddingWithPanel,
  mobileTopInsetPx,
  panMaxZoomDefault,
} from '@/features/building/panelLayout';
import { geoJsonFormat } from '@/features/map/layers/geoJsonFormat';
import { useMapInstance } from '@/features/map/mapContext';
import { formatPeriodMeta } from '@/lib/formatDate';
import { readMobileLocationState } from '@/lib/mobileLocationState';
import { useIsMobile } from '@/lib/useIsMobile';
import { useBeforeAfterSwipeStore } from '@/stores/beforeAfterSwipeStore';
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

function availablePeriods(
  before: Partial<Record<ChangeComparePeriod, string>>,
): ChangeComparePeriod[] {
  return (['1y', '2y', '3y'] as const).filter((period) => before[period]);
}

export function ChangeCard({ insight }: ChangeCardProps) {
  const map = useMapInstance();
  const isMobile = useIsMobile();
  const location = useLocation();
  const navigate = useNavigate();
  const isSwipeOpen = useBeforeAfterSwipeStore((state) => state.isOpen);
  const comparePeriod = useBeforeAfterSwipeStore((state) => state.comparePeriod);
  const openSwipe = useBeforeAfterSwipeStore((state) => state.open);
  const closeSwipe = useBeforeAfterSwipeStore((state) => state.close);
  const setComparePeriod = useBeforeAfterSwipeStore((state) => state.setComparePeriod);

  const sectionMessage = getSectionMessage(insight.status, 'change', insight.missing);

  if (sectionMessage || !insight.change) {
    return <MissingDataCard sectionMessage={sectionMessage} />;
  }

  const { change } = insight;
  const periods = availablePeriods(change.tiles.before);
  const canSwipe = Boolean(change.tiles.after) && periods.length > 0;
  const isSheetFull = readMobileLocationState(location.state).mobileSheetFull === true;

  // 전체 시트에서 비교를 켜면 지도가 안 보여 절반으로 내린다 — 기존 시트의 기록 규칙과 같다.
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

  function handleToggleSwipe() {
    if (isSwipeOpen) {
      closeSwipe();
      return;
    }
    if (!map) return;

    const defaultPeriod = change.tiles.default_compare;
    const nextPeriod = defaultPeriod && periods.includes(defaultPeriod) ? defaultPeriod : periods[0];

    if (isMobile) {
      collapseSheetIfFull();
      openSwipe(nextPeriod, 50);
      return;
    }

    const mapSize = map.getSize();
    const containerWidthPx = mapSize?.[0] ?? 0;
    const visibleWidthPx = Math.max(containerWidthPx - getBuildingPanelWidthPx(), 0);
    const startPositionPct
      = containerWidthPx > 0 ? (visibleWidthPx / 2 / containerWidthPx) * 100 : 50;

    openSwipe(nextPeriod, startPositionPct);
  }

  return (
    <InfoSection title="개발 징후" meta={formatPeriodMeta(insight.as_of.satellite_period, '위성영상')}>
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
      {canSwipe && (
        <div className="mt-3 border-t border-border pt-3">
          <Button variant={isSwipeOpen ? 'primary' : 'ghost'} size="sm" onClick={handleToggleSwipe}>
            {isSwipeOpen ? '위성 영상 비교 끄기' : '위성 영상 비교'}
          </Button>
          {isSwipeOpen && (
            <div className="mt-2 flex gap-1">
              {periods.map((period) => (
                <Button
                  key={period}
                  variant={comparePeriod === period ? 'primary' : 'ghost'}
                  size="sm"
                  onClick={() => setComparePeriod(period)}
                >
                  {periodLabels[period]}
                </Button>
              ))}
            </div>
          )}
        </div>
      )}
    </InfoSection>
  );
}
