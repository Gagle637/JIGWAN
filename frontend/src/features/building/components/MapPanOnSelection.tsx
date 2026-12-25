import { useEffect, useRef } from 'react';

import { getPanPaddingWithPanel, panMaxZoomDefault } from '@/features/building/panelLayout';
import { useInsightQuery } from '@/features/building/queries';
import { useBuildingSelection } from '@/features/building/useBuildingSelection';
import { geoJsonFormat } from '@/features/map/layers/geoJsonFormat';
import { useMapInstance } from '@/features/map/mapContext';

interface MapPanOnSelectionProps {
  padding?: number[];
  suspendRefit?: boolean;
}

export function MapPanOnSelection({ padding, suspendRefit = false }: MapPanOnSelectionProps) {
  const map = useMapInstance();
  const { buildingId, radius, wasSelectedByClick } = useBuildingSelection();
  const { data: insight } = useInsightQuery(buildingId, radius);
  const pannedBuildingIdRef = useRef<number | null>(null);

  useEffect(() => {
    if (buildingId === null) {
      pannedBuildingIdRef.current = null;
    }
  }, [buildingId]);

  useEffect(() => {
    if (!map || !insight || buildingId === null) return;
    const isNewSelection = pannedBuildingIdRef.current !== buildingId;
    if (isNewSelection) {
      pannedBuildingIdRef.current = buildingId;
      if (wasSelectedByClick) return;
    } else if (suspendRefit) {
      return;
    }

    const geometry = geoJsonFormat.readGeometry(insight.radius_geometry, {
      dataProjection: 'EPSG:4326',
      featureProjection: 'EPSG:3857',
    });
    if (!geometry) return;
    map.getView().fit(geometry.getExtent(), {
      padding: padding ?? getPanPaddingWithPanel(),
      maxZoom: panMaxZoomDefault,
      duration: 300,
    });
  }, [map, insight, buildingId, wasSelectedByClick, padding, suspendRefit]);

  return null;
}
