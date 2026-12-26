import { useMemo } from 'react';

import { createOlLayer } from '@/features/map/layers/createOlLayer';
import { analysisRasterZIndexBase } from '@/features/map/layers/zIndex';
import { layerSlugs } from '@/features/map/layerSlugs';
import { useLayersQuery } from '@/features/map/queries';
import { useOlLayer } from '@/features/map/useOlLayer';
import { useLayerVisible } from '@/stores/layerPanelStore';
import type { MapLayer } from '@/types/layer';

type TileDrawableLayer = Extract<
  MapLayer,
  { source_type: 'raster_tile' | 'vector_tile' | 'titiler' | 'wms' }
>;

interface AnalysisTileLayerProps {
  layer: TileDrawableLayer;
}

function isAnalysisTileLayer(layer: MapLayer): layer is TileDrawableLayer {
  return layer.kind === 'analysis' && layer.source_type !== 'geojson';
}

function selectAnalysisTileLayers(layers: MapLayer[]) {
  return layers.filter(isAnalysisTileLayer);
}

function AnalysisTileLayer({ layer }: AnalysisTileLayerProps) {
  const storeVisible = useLayerVisible(layer.slug, layer.default_visible);
  // before_after는 BeforeAfterSwipeLayer가 전담해서 그린다 — 여기서 또 그리면 중복된다.
  const isBeforeAfter = layer.slug === layerSlugs.beforeAfter;
  const visible = isBeforeAfter ? false : storeVisible;
  const olLayer = useMemo(
    () => createOlLayer(layer, { zIndex: analysisRasterZIndexBase + layer.order }),
    [layer],
  );

  useOlLayer(visible ? olLayer : null);

  return null;
}

export function AnalysisTileLayers() {
  const { data: layers } = useLayersQuery(selectAnalysisTileLayers);

  return (
    <>
      {layers?.map((layer) => (
        <AnalysisTileLayer key={layer.id} layer={layer} />
      ))}
    </>
  );
}
