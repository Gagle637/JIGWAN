import { useEffect, useMemo } from 'react';
import type { GeoJSONGeometry } from 'ol/format/GeoJSON';
import type Style from 'ol/style/Style';

import { GeoJsonLayer } from './layers/GeoJsonLayer';
import { useOlLayer } from './useOlLayer';

interface UseGeoJsonLayerOptions {
  zIndex?: number;
  style?: Style | Style[];
  attributions?: string;
}

export function useGeoJsonLayer(
  geometries: GeoJSONGeometry[] | null,
  options: UseGeoJsonLayerOptions = {},
): void {
  const { zIndex, style, attributions } = options;
  const layer = useMemo(() => new GeoJsonLayer({ zIndex, style }), [zIndex, style]);
  useOlLayer(layer);

  useEffect(() => {
    layer.setGeoJson(geometries ?? [], attributions);
  }, [layer, geometries, attributions]);
}
