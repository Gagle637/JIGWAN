import { useMemo } from 'react';

import { useInsightQuery } from '@/features/building/queries';
import { useBuildingSelection } from '@/features/building/useBuildingSelection';
import { radiusStyle } from '@/features/map/layers/mapStyle';
import { selectionZIndexBase } from '@/features/map/layers/zIndex';
import { layerSlugs } from '@/features/map/layerSlugs';
import { useLayersQuery } from '@/features/map/queries';
import { useGeoJsonLayer } from '@/features/map/useGeoJsonLayer';
import { useLayerVisible } from '@/stores/layerPanelStore';
import type { MapLayer } from '@/types/layer';

function selectRadiusLayerDef(layers: MapLayer[]) {
  return layers.find((layer) => layer.slug === layerSlugs.analysisRadius);
}

export function RadiusLayer() {
  const { buildingId, radius } = useBuildingSelection();
  const { data: insight } = useInsightQuery(buildingId, radius);
  const { data: layerDef } = useLayersQuery(selectRadiusLayerDef);
  const visible = useLayerVisible(layerSlugs.analysisRadius, layerDef?.default_visible ?? false);
  const geometry = visible ? insight?.radius_geometry : undefined;
  const geometries = useMemo(() => (geometry ? [geometry] : null), [geometry]);

  useGeoJsonLayer(geometries, {
    zIndex: selectionZIndexBase + 1,
    style: radiusStyle,
  });

  return null;
}
