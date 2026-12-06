import type BaseLayer from 'ol/layer/Base';
import LayerGroup from 'ol/layer/Group';
import type Style from 'ol/style/Style';

import { resolveApiUrl } from '@/api/fetch';
import type { MapLayer } from '@/types/layer';

import { MvtLayer } from './MvtLayer';
import { XyzLayer } from './XyzLayer';
import { toOlMinZoom } from './zoomRange';

type DrawableMapLayer = Extract<
  MapLayer,
  { source_type: 'raster_tile' | 'vector_tile' | 'titiler' | 'wms' }
>;

interface CreateOlLayerOptions {
  zIndex?: number;
  visibleFromZoom?: number | null;
  style?: Style;
}

export function createOlLayer(def: DrawableMapLayer, options: CreateOlLayerOptions = {}): BaseLayer {
  const attributions = def.attribution ?? undefined;

  switch (def.source_type) {
    case 'raster_tile':
      return new XyzLayer({
        url: resolveApiUrl(def.source_params.url),
        attributions,
        zIndex: options.zIndex,
        slug: def.slug,
      });
    case 'vector_tile':
      return new MvtLayer({
        url: resolveApiUrl(def.source_params.url),
        attributions,
        zIndex: options.zIndex,
        visibleFromZoom: options.visibleFromZoom,
        style: options.style,
        slug: def.slug,
      });
    case 'titiler':
      return new LayerGroup({
        layers: def.source_params.regions.map(
          (region) =>
            new XyzLayer({
              url: region.tile_url,
              attributions: region.attribution ?? attributions,
              slug: def.slug,
            }),
        ),
        zIndex: options.zIndex,
        opacity: def.opacity,
        minZoom: toOlMinZoom(def.min_zoom),
        maxZoom: def.max_zoom ?? undefined,
        properties: { slug: def.slug },
      });
    case 'wms':
      return new XyzLayer({
        url: resolveApiUrl(`/api/layers/${def.id}/tiles/{z}/{x}/{y}.png`),
        attributions,
        zIndex: options.zIndex,
        minZoom: toOlMinZoom(def.min_zoom),
        maxZoom: def.max_zoom ?? undefined,
        // def.opacity를 쓰지 않는다: 외부 WMS 타일은 이미 자체 alpha가 매우 낮아
        // (예: crime_hotspot 원본 픽셀 alpha 최대 ~60%) 추가로 곱하면 거의 안 보인다.
        opacity: 1,
        slug: def.slug,
      });
    default: {
      const exhaustiveCheck: never = def;
      throw new Error(`지원하지 않는 source_type입니다: ${exhaustiveCheck}`);
    }
  }
}
