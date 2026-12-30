import type { Polygon } from 'geojson';
import type OlMap from 'ol/Map';

import { getPanPaddingWithoutPanel, getPanPaddingWithPanel } from '@/features/building/panelLayout';
import { geoJsonFormat } from '@/features/map/layers/geoJsonFormat';
import { panMaxZoomDefault } from '@/features/map/mapZoom';

interface FitMapToRadiusGeometryOptions {
  padding?: number[];
  isMinimized?: boolean;
}

export function fitMapToRadiusGeometry(
  map: OlMap,
  radiusGeometry: Polygon,
  options: FitMapToRadiusGeometryOptions = {},
): void {
  const geometry = geoJsonFormat.readGeometry(radiusGeometry, {
    dataProjection: 'EPSG:4326',
    featureProjection: 'EPSG:3857',
  });
  if (!geometry) return;
  const fitPadding = options.padding
    ?? (options.isMinimized ? getPanPaddingWithoutPanel() : getPanPaddingWithPanel());
  map.getView().fit(geometry.getExtent(), {
    padding: fitPadding,
    maxZoom: panMaxZoomDefault,
    duration: 300,
  });
}
