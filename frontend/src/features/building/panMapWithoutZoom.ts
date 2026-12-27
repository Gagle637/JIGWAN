import type { Polygon } from 'geojson';
import type OlMap from 'ol/Map';

import { geoJsonFormat } from '@/features/map/layers/geoJsonFormat';

type PanMode = 'reveal' | 'center';

interface PanMapToGeometryOptions {
  padding: number[];
  mode: PanMode;
}

function axisShift(geomMin: number, geomMax: number, safeMin: number, safeMax: number, forceCenter: boolean): number {
  if (forceCenter || geomMax - geomMin > safeMax - safeMin) {
    return (safeMin + safeMax) / 2 - (geomMin + geomMax) / 2;
  }
  if (geomMin < safeMin) return safeMin - geomMin;
  if (geomMax > safeMax) return safeMax - geomMax;
  return 0;
}

export function panMapToGeometry(map: OlMap, geometryGeoJson: Polygon, options: PanMapToGeometryOptions): void {
  const geometry = geoJsonFormat.readGeometry(geometryGeoJson, {
    dataProjection: 'EPSG:4326',
    featureProjection: 'EPSG:3857',
  });
  if (!geometry) return;
  const size = map.getSize();
  if (!size) return;

  const [top, right, bottom, left] = options.padding;
  const extent = geometry.getExtent();
  const topLeftPx = map.getPixelFromCoordinate([extent[0], extent[3]]);
  const bottomRightPx = map.getPixelFromCoordinate([extent[2], extent[1]]);
  if (!topLeftPx || !bottomRightPx) return;

  const forceCenter = options.mode === 'center';
  const shiftX = axisShift(topLeftPx[0], bottomRightPx[0], left, size[0] - right, forceCenter);
  const shiftY = axisShift(topLeftPx[1], bottomRightPx[1], top, size[1] - bottom, forceCenter);
  if (shiftX === 0 && shiftY === 0) return;

  const viewCenterPx: [number, number] = [size[0] / 2, size[1] / 2];
  const newCenter = map.getCoordinateFromPixel([viewCenterPx[0] - shiftX, viewCenterPx[1] - shiftY]);
  if (!newCenter) return;

  const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  map.getView().animate({ center: newCenter, duration: prefersReducedMotion ? 0 : 300 });
}
