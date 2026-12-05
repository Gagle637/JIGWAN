import { useMemo } from 'react';

import { useInsightQuery } from '@/features/building/queries';
import { useBuildingSelection } from '@/features/building/useBuildingSelection';
import { radiusStyle } from '@/features/map/layers/mapStyle';
import { selectionZIndexBase } from '@/features/map/layers/zIndex';
import { useGeoJsonLayer } from '@/features/map/useGeoJsonLayer';

export function RadiusLayer() {
  const { buildingId, radius } = useBuildingSelection();
  const { data: insight } = useInsightQuery(buildingId, radius);
  const geometry = insight?.radius_geometry;
  const geometries = useMemo(() => (geometry ? [geometry] : null), [geometry]);

  useGeoJsonLayer(geometries, {
    zIndex: selectionZIndexBase + 1,
    style: radiusStyle,
  });

  return null;
}
