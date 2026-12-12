import { MapHint } from '@/components/ui/MapHint';
import { isBelowMaxZoom } from '@/features/map/layers/zoomRange';
import { useLayersQuery } from '@/features/map/queries';
import { useLayerPanelStore } from '@/stores/layerPanelStore';
import { useMapViewStore } from '@/stores/mapViewStore';
import type { MapLayer } from '@/types/layer';

type TitilerLayer = Extract<MapLayer, { source_type: 'titiler' }>;

function selectTitilerLayers(layers: MapLayer[]): TitilerLayer[] {
  return layers.filter((layer): layer is TitilerLayer => layer.source_type === 'titiler');
}

export function TitilerZoomHint() {
  const { data: titilerLayers } = useLayersQuery(selectTitilerLayers);
  const zoom = useMapViewStore((state) => state.zoom);
  const overrides = useLayerPanelStore((state) => state.overrides);

  const shouldShow = (titilerLayers ?? []).some((layer) => {
    const visible = overrides[layer.slug] ?? layer.default_visible;
    return visible && !isBelowMaxZoom(zoom, layer.max_zoom);
  });

  if (!shouldShow) return null;

  return <MapHint message="10m 해상도라 더 확대하면 표시하지 않아요" />;
}
