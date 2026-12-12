import { useEffect, useMemo, useRef } from 'react';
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
import type { MapLayer } from '@/types/layer';

function selectBeforeAfterLayerDef(layers: MapLayer[]) {
  return layers.find((layer) => layer.slug === layerSlugs.beforeAfter);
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
  const maxZoom = beforeAfterLayerDef?.max_zoom ?? undefined;
  const active = isOpen && Boolean(beforeUrl) && Boolean(afterUrl);

  const beforeLayer = useMemo(
    () =>
      beforeUrl
        ? new XyzLayer({
            url: beforeUrl,
            zIndex: selectionZIndexBase + 3,
            maxZoom,
            slug: 'change_swipe_before',
          })
        : null,
    [beforeUrl, maxZoom],
  );
  const afterLayer = useMemo(
    () =>
      afterUrl
        ? new XyzLayer({
            url: afterUrl,
            zIndex: selectionZIndexBase + 4,
            maxZoom,
            slug: 'change_swipe_after',
          })
        : null,
    [afterUrl, maxZoom],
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
