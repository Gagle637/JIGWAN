import { useState } from 'react';
import { faCamera, faCheck, faChevronDown } from '@fortawesome/free-solid-svg-icons';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import type { Extent } from 'ol/extent';
import { useLocation, useNavigate } from 'react-router-dom';

import { visibleHeightPx } from '@/components/ui/BottomSheet/sheetGeometry';
import { InfoSection } from '@/components/ui/InfoSection';
import { Menu } from '@/components/ui/Menu';
import type { MenuItemConfig } from '@/components/ui/Menu';
import { formatArea, formatDistance } from '@/features/building/format';
import { getSectionMessage } from '@/features/building/missingReasonText';
import {
  getMobilePanPadding,
  getPanPaddingWithPanel,
  mobileTopInsetPx,
} from '@/features/building/panelLayout';
import { geoJsonFormat } from '@/features/map/layers/geoJsonFormat';
import { layerSlugs } from '@/features/map/layerSlugs';
import { useMapInstance } from '@/features/map/mapContext';
import { panMaxZoomForChangeArea } from '@/features/map/mapZoom';
import { useLayersQuery } from '@/features/map/queries';
import { cn } from '@/lib/cn';
import { formatPeriodEndMeta } from '@/lib/formatDate';
import { readMobileLocationState } from '@/lib/mobileLocationState';
import { useIsMobile } from '@/lib/useIsMobile';
import { useBeforeAfterSwipeStore } from '@/stores/beforeAfterSwipeStore';
import { useChangePeriodStore } from '@/stores/changePeriodStore';
import { useLayerPanelStore, useLayerVisible } from '@/stores/layerPanelStore';
import type { ChangeComparePeriod, Insight, InsightChangePeriodArea } from '@/types/insight';
import type { MapLayer } from '@/types/layer';

import { MissingDataCard } from './MissingDataCard';

interface ChangeCardProps {
  insight: Insight;
}

const sectionTitle = '개발 징후';
const listedAreaLimit = 3;
const mobileMenuItemHeightPx = 44;

function selectBeforeAfterLayerDef(layers: MapLayer[]) {
  return layers.find((layer) => layer.slug === layerSlugs.beforeAfter);
}

function selectChangeAreaLayerDef(layers: MapLayer[]) {
  return layers.find((layer) => layer.slug === layerSlugs.changeArea);
}

function paddedExtentBySize(extent: Extent): Extent {
  const width = extent[2] - extent[0];
  const height = extent[3] - extent[1];
  return [extent[0] - width, extent[1] - height, extent[2] + width, extent[3] + height];
}

function formatAreaDistance(distanceM: number): string {
  return distanceM < 1 ? '이 건물과 겹침' : formatDistance(distanceM);
}

function formatAreaRatioPhrase(areaRatioPct: number, totalAreaM2: number): string {
  if (totalAreaM2 > 0 && areaRatioPct === 0) return '0.1% 미만';
  return `약 ${areaRatioPct}%`;
}

export function ChangeCard({ insight }: ChangeCardProps) {
  const map = useMapInstance();
  const isMobile = useIsMobile();
  const location = useLocation();
  const navigate = useNavigate();
  const { data: beforeAfterLayerDef } = useLayersQuery(selectBeforeAfterLayerDef);
  const isBeforeAfterVisible = useLayerVisible(layerSlugs.beforeAfter, beforeAfterLayerDef?.default_visible ?? false);
  const { data: changeAreaLayerDef } = useLayersQuery(selectChangeAreaLayerDef);
  const isChangeAreaVisible = useLayerVisible(layerSlugs.changeArea, changeAreaLayerDef?.default_visible ?? false);
  const setLayerVisible = useLayerPanelStore((state) => state.setVisible);
  const selectedPeriod = useChangePeriodStore((state) => state.selectedPeriod);
  const setSelectedPeriod = useChangePeriodStore((state) => state.setSelectedPeriod);
  const selectedAreaId = useChangePeriodStore((state) => state.selectedAreaId);
  const setSelectedAreaId = useChangePeriodStore((state) => state.setSelectedAreaId);
  const setHoveredAreaId = useChangePeriodStore((state) => state.setHoveredAreaId);
  const addCardOpenedLayer = useChangePeriodStore((state) => state.addCardOpenedLayer);
  const setSelectedYear = useBeforeAfterSwipeStore((state) => state.setSelectedYear);
  const setSelectedAfterYear = useBeforeAfterSwipeStore((state) => state.setSelectedAfterYear);
  const setPositionPct = useBeforeAfterSwipeStore((state) => state.setPositionPct);
  const [periodMenuAnchor, setPeriodMenuAnchor] = useState<{ x: number; y: number } | null>(null);

  const sectionMessage = getSectionMessage(insight.status, 'change', insight.missing);

  if (sectionMessage || !insight.change) {
    return <MissingDataCard title={sectionTitle} sectionMessage={sectionMessage} />;
  }

  const { change } = insight;
  const isSheetFull = readMobileLocationState(location.state).mobileSheetFull === true;
  const allPeriodsEmpty = change.periods.every((period) => period.area_count === 0);
  const selected = change.periods.find((period) => period.period === selectedPeriod) ?? change.periods[0];
  const largerPeriod = change.periods
    .filter((period) => period.total_area_m2 > selected.total_area_m2)
    .sort((a, b) => b.total_area_m2 - a.total_area_m2)[0];

  function collapseSheetIfFull() {
    if (isMobile && isSheetFull) navigate(-1);
  }

  function handleTogglePhoto() {
    if (isBeforeAfterVisible) {
      setLayerVisible(layerSlugs.beforeAfter, false);
      return;
    }
    collapseSheetIfFull();
    setLayerVisible(layerSlugs.beforeAfter, true);
    addCardOpenedLayer(layerSlugs.beforeAfter);
    if (!isChangeAreaVisible) {
      setLayerVisible(layerSlugs.changeArea, true);
      addCardOpenedLayer(layerSlugs.changeArea);
    }
    setSelectedYear(selected.from_year);
    setSelectedAfterYear(selected.to_year);
    setPositionPct(null);
  }

  function handleSelectArea(area: InsightChangePeriodArea) {
    if (!map) return;
    const geometry = geoJsonFormat.readGeometry(area.geometry, {
      dataProjection: 'EPSG:4326',
      featureProjection: 'EPSG:3857',
    });
    if (!geometry) return;
    collapseSheetIfFull();
    setSelectedAreaId(area.id);
    const mapHeightPx = map.getSize()?.[1] ?? 0;
    const padding = isMobile
      ? getMobilePanPadding(visibleHeightPx('half', mapHeightPx), mobileTopInsetPx)
      : getPanPaddingWithPanel();
    map.getView().fit(paddedExtentBySize(geometry.getExtent()), {
      padding,
      maxZoom: panMaxZoomForChangeArea,
      duration: 300,
    });
  }

  function handleSelectPeriod(period: ChangeComparePeriod) {
    setSelectedPeriod(period);
    setPeriodMenuAnchor(null);
    setSelectedAreaId(null);
    setHoveredAreaId(null);
    if (!isBeforeAfterVisible) return;
    const nextPeriod = change.periods.find((item) => item.period === period);
    if (!nextPeriod) return;
    setSelectedYear(nextPeriod.from_year);
    setSelectedAfterYear(nextPeriod.to_year);
  }

  const periodMenuItems: MenuItemConfig[] = change.periods.map((period) => ({
    key: period.period,
    label: period.area_count > 0
      ? `${period.from_year}–${period.to_year} · ${formatArea(period.total_area_m2)}`
      : `${period.from_year}–${period.to_year} · 변화 없음`,
    icon: period.period === selected.period ? faCheck : undefined,
    onSelect: () => handleSelectPeriod(period.period),
  }));

  const listedAreas = selected.areas.slice(0, listedAreaLimit);
  const extraAreaCount = selected.areas.length - listedAreas.length;

  return (
    <InfoSection
      title={sectionTitle}
      meta={!allPeriodsEmpty && (
        <button
          type="button"
          className="flex items-center gap-1 hover:text-foreground"
          onClick={(event) => {
            const rect = event.currentTarget.getBoundingClientRect();
            setPeriodMenuAnchor({ x: rect.left, y: rect.bottom });
          }}
        >
          {`${selected.from_year}–${selected.to_year} 변화`}
          <FontAwesomeIcon icon={faChevronDown} className="h-2.5 w-2.5" />
        </button>
      )}
    >
      {allPeriodsEmpty
        ? (
            <p className="text-body text-foreground-muted">최근 3년간 큰 변화가 없었어요.</p>
          )
        : (
            <>
              {selected.area_count > 0
                ? (
                    <p className="text-body text-foreground-muted">
                      {`바뀐 면적 ${formatArea(selected.total_area_m2)} (반경의 ${formatAreaRatioPhrase(selected.area_ratio_pct, selected.total_area_m2)})`}
                    </p>
                  )
                : (
                    <p className="text-body text-foreground-muted">이 기간에는 큰 변화가 없었어요.</p>
                  )}
              {largerPeriod && (
                <button
                  type="button"
                  className="mt-1 block text-left text-body text-foreground-muted underline hover:text-foreground"
                  onClick={() => handleSelectPeriod(largerPeriod.period)}
                >
                  {`${largerPeriod.from_year}–${largerPeriod.to_year}에 더 큰 변화가 있었어요 (${formatAreaRatioPhrase(largerPeriod.area_ratio_pct, largerPeriod.total_area_m2)})`}
                </button>
              )}
            </>
          )}
      <button
        type="button"
        className="mt-3 flex items-center gap-2 text-label text-foreground underline hover:text-foreground-muted"
        onClick={handleTogglePhoto}
      >
        <FontAwesomeIcon icon={faCamera} className="h-3 w-3" aria-hidden="true" />
        {isBeforeAfterVisible ? '위성사진 끄기' : '위성사진으로 비교하기'}
      </button>
      {listedAreas.length > 0 && (
        <ul className="mt-3 space-y-1.5">
          {listedAreas.map((area) => {
            const isSelected = selectedAreaId === area.id;
            return (
              <li key={area.id}>
                <button
                  type="button"
                  className={cn(
                    'flex w-full items-center justify-between gap-3 text-left text-label hover:text-foreground',
                    isSelected ? 'font-semibold text-foreground' : 'text-foreground-muted',
                  )}
                  onClick={() => handleSelectArea(area)}
                  onPointerEnter={(event) => {
                    if (event.pointerType === 'mouse') setHoveredAreaId(area.id);
                  }}
                  onPointerLeave={(event) => {
                    if (event.pointerType === 'mouse') setHoveredAreaId(null);
                  }}
                  onFocus={(event) => {
                    if (event.currentTarget.matches(':focus-visible')) setHoveredAreaId(area.id);
                  }}
                  onBlur={() => setHoveredAreaId(null)}
                >
                  <span>{`${formatArea(area.area_m2)} · ${formatAreaDistance(area.distance_m)}`}</span>
                  <span className="shrink-0 whitespace-nowrap underline">위치 보기</span>
                </button>
              </li>
            );
          })}
          {extraAreaCount > 0 && (
            <li className="text-label text-foreground-muted">{`외 ${extraAreaCount}곳`}</li>
          )}
        </ul>
      )}
      <p className="mt-4 text-caption text-foreground-muted">
        {`여름 위성사진끼리 비교했어요. ${formatPeriodEndMeta(insight.as_of.satellite_period) ?? ''}`}
        <br />
        3,000㎡보다 작은 변화는 찾지 못하고, 무엇이 들어서는지는 알 수 없어요.
      </p>
      <Menu
        open={periodMenuAnchor !== null}
        anchor={periodMenuAnchor}
        items={periodMenuItems}
        onClose={() => setPeriodMenuAnchor(null)}
        itemMinHeightPx={isMobile ? mobileMenuItemHeightPx : undefined}
      />
    </InfoSection>
  );
}
