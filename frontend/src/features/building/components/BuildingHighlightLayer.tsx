import { useMemo } from 'react';

import { useInsightQuery } from '@/features/building/queries';
import { useBuildingSelection } from '@/features/building/useBuildingSelection';
import { buildingHighlightCompareStyle, buildingHighlightStyle } from '@/features/map/layers/mapStyle';
import { selectionZIndexBase } from '@/features/map/layers/zIndex';
import { layerSlugs } from '@/features/map/layerSlugs';
import { useLayersQuery } from '@/features/map/queries';
import { useGeoJsonLayer } from '@/features/map/useGeoJsonLayer';
import { useLayerVisible } from '@/stores/layerPanelStore';
import type { MapLayer } from '@/types/layer';

function selectBeforeAfterLayerDef(layers: MapLayer[]) {
  return layers.find((layer) => layer.slug === layerSlugs.beforeAfter);
}

export function BuildingHighlightLayer() {
  const { buildingId, radius } = useBuildingSelection();
  const { data: insight } = useInsightQuery(buildingId, radius);
  const { data: beforeAfterLayerDef } = useLayersQuery(selectBeforeAfterLayerDef);
  const isComparing = useLayerVisible(layerSlugs.beforeAfter, beforeAfterLayerDef?.default_visible ?? false);
  const geometry = insight?.building.geometry;
  const geometries = useMemo(() => (geometry ? [geometry] : null), [geometry]);

  useGeoJsonLayer(geometries, {
    zIndex: selectionZIndexBase,
    style: isComparing ? buildingHighlightCompareStyle : buildingHighlightStyle,
  });

  return null;
}
