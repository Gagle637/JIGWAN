import type { CSSProperties } from 'react';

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

type MapZoomOffsetStyle = CSSProperties & { '--zoom-right-offset': string };

const zoomRightMarginPx = 16;

export function MapPage() {
  const { isError, refetch } = useLayersQuery();
  const { buildingId, select } = useBuildingSelection();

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
      <BuildingPanel />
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
