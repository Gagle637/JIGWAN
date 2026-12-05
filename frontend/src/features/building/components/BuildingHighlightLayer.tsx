import { useMemo } from 'react';

import { useInsightQuery } from '@/features/building/queries';
import { useBuildingSelection } from '@/features/building/useBuildingSelection';
import { buildingHighlightStyle } from '@/features/map/layers/mapStyle';
import { selectionZIndexBase } from '@/features/map/layers/zIndex';
import { useGeoJsonLayer } from '@/features/map/useGeoJsonLayer';

export function BuildingHighlightLayer() {
  const { buildingId, radius } = useBuildingSelection();
  const { data: insight } = useInsightQuery(buildingId, radius);
  const geometry = insight?.building.geometry;
  const geometries = useMemo(() => (geometry ? [geometry] : null), [geometry]);

  useGeoJsonLayer(geometries, {
    zIndex: selectionZIndexBase,
    style: buildingHighlightStyle,
  });

  return null;
}
