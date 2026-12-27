import { layerSlugs } from '@/features/map/layerSlugs';
import type { MapLayer } from '@/types/layer';

interface LayerAvailability {
  enabled: boolean;
  reason: string | null;
}

const connectedGeoJsonSlugs: string[] = [
  layerSlugs.analysisRadius,
  layerSlugs.changeArea,
  layerSlugs.myBuildings,
];

export function layerAvailability(
  layer: MapLayer,
  isAuthenticated: boolean = true,
): LayerAvailability {
  if (layer.slug === layerSlugs.myBuildings && !isAuthenticated) {
    return { enabled: false, reason: layer.notice ?? '로그인이 필요합니다.' };
  }
  if (layer.source_type === 'titiler') {
    return layer.source_params.regions.length > 0
      ? { enabled: true, reason: null }
      : { enabled: false, reason: '아직 결과 없음' };
  }
  if (layer.source_type === 'geojson' && !connectedGeoJsonSlugs.includes(layer.slug)) {
    return { enabled: false, reason: layer.notice };
  }
  return { enabled: true, reason: null };
}
