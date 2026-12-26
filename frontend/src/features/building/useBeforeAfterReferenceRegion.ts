import { useRef } from 'react';
import { toLonLat } from 'ol/proj';

import { useMapViewStore } from '@/stores/mapViewStore';
import type { MapLayerRegion } from '@/types/layer';

export function findRegionForPoint(
  regions: MapLayerRegion[],
  point: [number, number],
): MapLayerRegion | undefined {
  const [lon, lat] = point;
  return regions.find(
    (region) => lon >= region.bbox[0] && lon <= region.bbox[2] && lat >= region.bbox[1] && lat <= region.bbox[3],
  );
}

// 중심이 어느 지역 bbox에도 안 들어가도 경계선·라벨이 사라지지 않게 직전 기준 지역을 유지한다.
export function useBeforeAfterReferenceRegion(regions: MapLayerRegion[]): MapLayerRegion | undefined {
  const center = useMapViewStore((state) => state.center);
  const lastCodeRef = useRef<string | undefined>(undefined);
  const point = toLonLat(center);
  const found = findRegionForPoint(regions, [point[0], point[1]]);
  if (found) lastCodeRef.current = found.region_code;
  return found ?? regions.find((region) => region.region_code === lastCodeRef.current) ?? regions[0];
}
