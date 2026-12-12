import { MapHint } from '@/components/ui/MapHint';
import { isAboveMinZoom } from '@/features/map/layers/zoomRange';
import { layerSlugs } from '@/features/map/layerSlugs';
import { useLayersQuery } from '@/features/map/queries';
import { useMapViewStore } from '@/stores/mapViewStore';
import type { MapLayer } from '@/types/layer';

function selectBuildingFootprint(layers: MapLayer[]) {
  return layers.find((layer) => layer.slug === layerSlugs.buildingFootprint);
}

export function BuildingZoomHint() {
  const { data: layerDef } = useLayersQuery(selectBuildingFootprint);
  const zoom = useMapViewStore((state) => state.zoom);

  if (!layerDef || isAboveMinZoom(zoom, layerDef.min_zoom)) return null;

  return <MapHint message="확대하면 건물이 보입니다" />;
}
