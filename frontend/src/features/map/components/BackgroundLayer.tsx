import { useMemo } from 'react';
import type BaseLayer from 'ol/layer/Base';

import { createOlLayer } from '@/features/map/layers/createOlLayer';
import { MapPaperLayer } from '@/features/map/layers/MapPaperLayer';
import { backgroundPaperZIndex, backgroundZIndexBase } from '@/features/map/layers/zIndex';
import { useLayersQuery } from '@/features/map/queries';
import { useOlLayer } from '@/features/map/useOlLayer';
import type { MapLayer } from '@/types/layer';

function isBackgroundRasterLayer(
  layer: MapLayer,
): layer is Extract<MapLayer, { source_type: 'raster_tile' }> {
  return layer.kind === 'background' && layer.source_type === 'raster_tile';
}

function selectBackgroundRasterLayers(layers: MapLayer[]) {
  return layers.filter(isBackgroundRasterLayer).sort((a, b) => a.order - b.order);
}

export function BackgroundLayer() {
  const { data: layerDefs } = useLayersQuery(selectBackgroundRasterLayers);

  const olLayers = useMemo<BaseLayer[] | null>(
    () =>
      layerDefs
        ? [
            ...layerDefs.map((def) => createOlLayer(def, { zIndex: backgroundZIndexBase + def.order })),
            new MapPaperLayer({ zIndex: backgroundPaperZIndex }),
          ]
        : null,
    [layerDefs],
  );

  useOlLayer(olLayers);

  return null;
}
