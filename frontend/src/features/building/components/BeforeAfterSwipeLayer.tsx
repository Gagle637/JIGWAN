import { useEffect, useMemo, useRef } from 'react';
import type { Polygon } from 'geojson';
import { getRenderPixel } from 'ol/render';
import type RenderEvent from 'ol/render/Event';

import { useInsightQuery } from '@/features/building/queries';
import { useBuildingSelection } from '@/features/building/useBuildingSelection';
import { XyzLayer } from '@/features/map/layers/XyzLayer';
import { selectionZIndexBase } from '@/features/map/layers/zIndex';
import { layerSlugs } from '@/features/map/layerSlugs';
import { useMapInstance } from '@/features/map/mapContext';
import { useLayersQuery } from '@/features/map/queries';
import { useOlLayer } from '@/features/map/useOlLayer';
import { useBeforeAfterSwipeStore } from '@/stores/beforeAfterSwipeStore';
import type { MapLayer, MapLayerRegion } from '@/types/layer';

function selectBeforeAfterLayerDef(layers: MapLayer[]) {
  return layers.find((layer) => layer.slug === layerSlugs.beforeAfter);
}

function polygonCentroid(geometry: Polygon): [number, number] {
  const ring = geometry.coordinates[0] ?? [];
  const [sumLon, sumLat] = ring.reduce(
    ([lon, lat], [x, y]) => [lon + x, lat + y],
    [0, 0],
  );
  return [sumLon / ring.length, sumLat / ring.length];
}

function findRegionForPoint(regions: MapLayerRegion[], [lon, lat]: [number, number]): MapLayerRegion | undefined {
  return regions.find(
    (region) => lon >= region.bbox[0] && lon <= region.bbox[2] && lat >= region.bbox[1] && lat <= region.bbox[3],
  );
}

export function BeforeAfterSwipeLayer() {
  const map = useMapInstance();
  const { buildingId, radius } = useBuildingSelection();
  const { data: insight } = useInsightQuery(buildingId, radius);
  const { data: beforeAfterLayerDef } = useLayersQuery(selectBeforeAfterLayerDef);
  const isOpen = useBeforeAfterSwipeStore((state) => state.isOpen);
  const comparePeriod = useBeforeAfterSwipeStore((state) => state.comparePeriod);
  const positionPct = useBeforeAfterSwipeStore((state) => state.positionPct);
  const close = useBeforeAfterSwipeStore((state) => state.close);
  const positionPctRef = useRef(positionPct);
  positionPctRef.current = positionPct;

  useEffect(() => {
    close();
  }, [buildingId, close]);

  const tiles = insight?.change?.tiles ?? null;
  const beforeUrl = comparePeriod ? tiles?.before[comparePeriod] : undefined;
  const afterUrl = tiles?.after ?? undefined;
  // max_zoom은 레이어를 숨기는 데 안 쓴다(확대하면 사라지던 문제) — 타일 요청 상한으로만 써서,
  // 그 줌을 넘으면 OL이 마지막 유효 줌 타일을 늘려 보여준다(createOlLayer의 titiler와 같은 방식).
  const sourceMaxZoom = beforeAfterLayerDef?.max_zoom ?? undefined;
  const active = isOpen && Boolean(beforeUrl) && Boolean(afterUrl);
  const regions = beforeAfterLayerDef?.source_params.regions ?? [];
  const region = insight ? findRegionForPoint(regions, polygonCentroid(insight.building.geometry)) : undefined;
  const attributions = region?.attribution ?? beforeAfterLayerDef?.attribution ?? undefined;

  const beforeLayer = useMemo(
    () =>
      beforeUrl
        ? new XyzLayer({
            url: beforeUrl,
            attributions,
            zIndex: selectionZIndexBase + 3,
            sourceMaxZoom,
            slug: 'change_swipe_before',
          })
        : null,
    [beforeUrl, attributions, sourceMaxZoom],
  );
  const afterLayer = useMemo(
    () =>
      afterUrl
        ? new XyzLayer({
            url: afterUrl,
            attributions,
            zIndex: selectionZIndexBase + 4,
            sourceMaxZoom,
            slug: 'change_swipe_after',
          })
        : null,
    [afterUrl, attributions, sourceMaxZoom],
  );

  useOlLayer(active ? beforeLayer : null);
  useOlLayer(active ? afterLayer : null);

  useEffect(() => {
    if (!map || !active || !afterLayer) return;
    const currentMap = map;

    function clip(event: RenderEvent) {
      const ctx = event.context;
      if (!(ctx instanceof CanvasRenderingContext2D)) return;
      const size = currentMap.getSize();
      if (!size) return;

      const widthCss = size[0] * (positionPctRef.current / 100);
      const topLeft = getRenderPixel(event, [widthCss, 0]);
      const topRight = getRenderPixel(event, [size[0], 0]);
      const bottomLeft = getRenderPixel(event, [widthCss, size[1]]);
      const bottomRight = getRenderPixel(event, [size[0], size[1]]);

      ctx.save();
      ctx.beginPath();
      ctx.moveTo(topLeft[0], topLeft[1]);
      ctx.lineTo(bottomLeft[0], bottomLeft[1]);
      ctx.lineTo(bottomRight[0], bottomRight[1]);
      ctx.lineTo(topRight[0], topRight[1]);
      ctx.closePath();
      ctx.clip();
    }
    function restore(event: RenderEvent) {
      if (event.context instanceof CanvasRenderingContext2D) event.context.restore();
    }

    afterLayer.on('prerender', clip);
    afterLayer.on('postrender', restore);
    currentMap.render();

    return () => {
      afterLayer.un('prerender', clip);
      afterLayer.un('postrender', restore);
    };
  }, [map, active, afterLayer]);

  useEffect(() => {
    if (map && active) map.render();
  }, [map, active, positionPct]);

  return null;
}
