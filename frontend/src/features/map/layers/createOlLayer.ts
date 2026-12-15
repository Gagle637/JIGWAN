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
        // 배경지도에만 CSS filter(map-tile-filter)를 걸기 위해 고유 className으로 캔버스를
        // 분리한다 — wms·titiler 분기는 그대로 둬 필터 영향을 받지 않는다.
        className: 'basemap-tile-layer',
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
              // max_zoom은 레이어를 숨기는 데 안 쓴다(확대하면 사라지던 문제) — 타일 요청
              // 상한으로만 써서, 그 줌을 넘으면 OL이 마지막 유효 줌 타일을 늘려 보여준다.
              sourceMaxZoom: def.max_zoom ?? undefined,
              slug: def.slug,
            }),
        ),
        zIndex: options.zIndex,
        opacity: def.opacity,
        minZoom: toOlMinZoom(def.min_zoom),
        properties: { slug: def.slug },
      });
    case 'wms':
      return new XyzLayer({
        url: resolveApiUrl(`/api/layers/${def.id}/tiles/{z}/{x}/{y}.png`),
        attributions,
        zIndex: options.zIndex,
        minZoom: toOlMinZoom(def.min_zoom),
        maxZoom: def.max_zoom ?? undefined,
        // def.opacity도 디자인 토큰 opacity-crime-layer(0.45)도 쓰지 않는다: 실제 타일을
        // 받아 확인한 결과 alpha가 픽셀마다 0~약 84%로 들쭉날쭉하고, 특히 눈에 덜 띄어야
        // 하는 낮은 등급(1~2등급, 옅은 황색)일수록 alpha도 낮다 — 여기에 0.45를 추가로
        // 곱하면 저등급 띠가 배경지도 색에 묻혀 거의 안 보인다(실제 타일을 OSM 배경 위에
        // 올려 opacity 1 대 0.45로 비교해 확인함).
        opacity: 1,
        slug: def.slug,
      });
    default: {
      const exhaustiveCheck: never = def;
      throw new Error(`지원하지 않는 source_type입니다: ${exhaustiveCheck}`);
    }
  }
}
