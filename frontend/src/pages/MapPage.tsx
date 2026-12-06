import type { CSSProperties } from 'react';
import { useEffect, useRef } from 'react';

import { ErrorState } from '@/components/ui/ErrorState';
import { BeforeAfterSwipeControl } from '@/features/building/components/BeforeAfterSwipeControl';
import { BeforeAfterSwipeLayer } from '@/features/building/components/BeforeAfterSwipeLayer';
import { BuildingClickHandler } from '@/features/building/components/BuildingClickHandler';
import { BuildingHighlightLayer } from '@/features/building/components/BuildingHighlightLayer';
import { BuildingPanel } from '@/features/building/components/BuildingPanel/BuildingPanel';
import { BuildingSearch } from '@/features/building/components/BuildingSearch';
import { ChangeAreasLayer } from '@/features/building/components/ChangeAreasLayer';
import { MapPanOnSelection } from '@/features/building/components/MapPanOnSelection';
import { RadiusLayer } from '@/features/building/components/RadiusLayer';
import { buildingPanelWidthPx } from '@/features/building/panelLayout';
import { useBuildingSelection } from '@/features/building/useBuildingSelection';
import { FavoritesPanel } from '@/features/favorites/components/FavoritesPanel';
import { MyBuildingsLayer } from '@/features/favorites/components/MyBuildingsLayer';
import { AnalysisTileLayers } from '@/features/map/components/AnalysisTileLayers';
import { BackgroundLayer } from '@/features/map/components/BackgroundLayer';
import { BuildingLayer } from '@/features/map/components/BuildingLayer';
import { BuildingZoomHint } from '@/features/map/components/BuildingZoomHint';
import { LayerControl } from '@/features/map/components/LayerControl/LayerControl';
import { LayerOverlays } from '@/features/map/components/LayerOverlays';
import { MapProvider } from '@/features/map/components/MapProvider';
import { TitilerZoomHint } from '@/features/map/components/TitilerZoomHint';
import { useLayersQuery } from '@/features/map/queries';
import { ReportDetail } from '@/features/report/components/ReportDetail/ReportDetail';
import { ReportList } from '@/features/report/components/ReportList/ReportList';
import { useReportSelection } from '@/features/report/useReportSelection';

type MapZoomOffsetStyle = CSSProperties & { '--zoom-right-offset': string };

const zoomRightMarginPx = 16;

export function MapPage() {
  const { isError, refetch } = useLayersQuery();
  const { buildingId, radius, select } = useBuildingSelection();
  const { reportId, openReport, closeReport } = useReportSelection();

  const previousBuildingIdRef = useRef(buildingId);
  useEffect(() => {
    const previousBuildingId = previousBuildingIdRef.current;
    previousBuildingIdRef.current = buildingId;
    // 리포트를 연 채 다른 건물을 고르거나(b가 바뀜) 패널을 닫으면(buildingId가 null) 엉뚱한
    // 건물의 리포트가 새 패널에 뜨는 것을 막는다. 첫 렌더(진입 시 ?b=&report=)에는 안 바뀐다.
    if (previousBuildingId !== buildingId && reportId !== null) {
      closeReport();
    }
  }, [buildingId, reportId, closeReport]);

  const reportListSlot = buildingId !== null
    ? <ReportList buildingId={buildingId} radius={radius} onOpenReport={openReport} />
    : null;
  const reportDetailSlot = buildingId !== null && reportId !== null
    ? (
        <ReportDetail
          buildingId={buildingId}
          reportId={reportId}
          onBack={closeReport}
          onRetry={(newReportId) => openReport(newReportId, { replace: true })}
        />
      )
    : null;

  const zoomRightOffsetPx
    = buildingId !== null ? buildingPanelWidthPx + zoomRightMarginPx * 2 : zoomRightMarginPx;
  const mapStyle: MapZoomOffsetStyle = { '--zoom-right-offset': `${zoomRightOffsetPx}px` };

  return (
    <MapProvider style={mapStyle}>
      <BackgroundLayer />
      <BuildingLayer />
      <AnalysisTileLayers />
      <BuildingZoomHint />
      <TitilerZoomHint />
      <BuildingClickHandler />
      <BuildingHighlightLayer />
      <RadiusLayer />
      <ChangeAreasLayer />
      <MyBuildingsLayer />
      <BeforeAfterSwipeLayer />
      <BeforeAfterSwipeControl />
      <MapPanOnSelection />
      <BuildingPanel reportListSlot={reportListSlot} reportDetailSlot={reportDetailSlot} />
      <BuildingSearch />
      <LayerControl />
      <FavoritesPanel onSelectBuilding={select} />
      <LayerOverlays />
      {isError && (
        <ErrorState
          className="absolute inset-0 z-20 bg-surface/90"
          message="지도 레이어를 불러올 수 없습니다."
          onRetry={() => refetch()}
        />
      )}
    </MapProvider>
  );
}
