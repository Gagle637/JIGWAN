import { layerSlugs } from '@/features/map/layerSlugs';
import type { MapLayer } from '@/types/layer';

interface LayerAvailability {
  enabled: boolean;
  reason: string | null;
}

const connectedGeoJsonSlugs: string[] = [layerSlugs.analysisRadius, layerSlugs.changeArea];

export function layerAvailability(
  layer: MapLayer,
  isCoveredBySwipe: boolean = false,
): LayerAvailability {
  if (layer.slug === layerSlugs.beforeAfter && isCoveredBySwipe) {
    return { enabled: false, reason: '건물 패널의 개발 징후에서 비교 중' };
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
