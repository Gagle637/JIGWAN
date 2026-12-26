import { useMemo } from 'react';

import { useInsightQuery } from '@/features/building/queries';
import { useBuildingSelection } from '@/features/building/useBuildingSelection';
import { changeAreaStyle } from '@/features/map/layers/mapStyle';
import { selectionZIndexBase } from '@/features/map/layers/zIndex';
import { layerSlugs } from '@/features/map/layerSlugs';
import { useLayersQuery } from '@/features/map/queries';
import { useGeoJsonLayer } from '@/features/map/useGeoJsonLayer';
import { useLayerVisible } from '@/stores/layerPanelStore';
import type { MapLayer } from '@/types/layer';

function selectChangeAreaLayerDef(layers: MapLayer[]) {
  return layers.find((layer) => layer.slug === layerSlugs.changeArea);
}

export function ChangeAreasLayer() {
  const { buildingId, radius } = useBuildingSelection();
  const { data: insight } = useInsightQuery(buildingId, radius);
  const { data: layerDef } = useLayersQuery(selectChangeAreaLayerDef);
  const visible = useLayerVisible(layerSlugs.changeArea, layerDef?.default_visible ?? false);
  const areas = visible ? insight?.change?.areas : undefined;
  const geometries = useMemo(() => areas?.map((area) => area.geometry) ?? null, [areas]);

  useGeoJsonLayer(geometries, {
    zIndex: selectionZIndexBase + 2,
    style: changeAreaStyle,
    attributions: layerDef?.attribution ?? undefined,
  });

  return null;
}
