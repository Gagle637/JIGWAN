import { useEffect, useMemo, useRef } from 'react';
import { getRenderPixel } from 'ol/render';
import type RenderEvent from 'ol/render/Event';

import { getBuildingPanelWidthPx } from '@/features/building/panelLayout';
import { useBeforeAfterReferenceRegion } from '@/features/building/useBeforeAfterReferenceRegion';
import { useBuildingSelection } from '@/features/building/useBuildingSelection';
import { XyzLayer } from '@/features/map/layers/XyzLayer';
import { selectionZIndexBase } from '@/features/map/layers/zIndex';
import { layerSlugs } from '@/features/map/layerSlugs';
import { useMapInstance } from '@/features/map/mapContext';
import { useLayersQuery } from '@/features/map/queries';
import { useOlLayer } from '@/features/map/useOlLayer';
import { useIsMobile } from '@/lib/useIsMobile';
import { useBeforeAfterSwipeStore } from '@/stores/beforeAfterSwipeStore';
import { useBuildingPanelStore } from '@/stores/buildingPanelStore';
import { useLayerVisible } from '@/stores/layerPanelStore';
import type { MapLayer, MapLayerRegion } from '@/types/layer';

const emptyRegions: MapLayerRegion[] = [];

function selectBeforeAfterLayerDef(layers: MapLayer[]) {
  return layers.find((layer) => layer.slug === layerSlugs.beforeAfter);
}

export function BeforeAfterSwipeLayer() {
  const map = useMapInstance();
  const isMobile = useIsMobile();
  const { buildingId } = useBuildingSelection();
  const isMinimized = useBuildingPanelStore((state) => state.isMinimized);
  const { data: layerDef } = useLayersQuery(selectBeforeAfterLayerDef);
  const isVisible = useLayerVisible(layerSlugs.beforeAfter, layerDef?.default_visible ?? false);
  const selectedYear = useBeforeAfterSwipeStore((state) => state.selectedYear);
  const setSelectedYear = useBeforeAfterSwipeStore((state) => state.setSelectedYear);
  const positionPct = useBeforeAfterSwipeStore((state) => state.positionPct);
  const setPositionPct = useBeforeAfterSwipeStore((state) => state.setPositionPct);
  const positionPctRef = useRef(positionPct);
  positionPctRef.current = positionPct;

  const regions = layerDef?.source_params.regions ?? emptyRegions;
  const referenceRegion = useBeforeAfterReferenceRegion(regions);
  const sourceMaxZoom = layerDef?.max_zoom ?? undefined;

  useEffect(() => {
    if (!isVisible) {
      if (selectedYear !== null) setSelectedYear(null);
      if (positionPct !== null) setPositionPct(null);
      return;
    }
    if (positionPct === null) {
      const containerWidthPx = map?.getSize()?.[0] ?? 0;
      const visibleWidthPx = isMobile || buildingId === null || isMinimized
        ? containerWidthPx
        : Math.max(containerWidthPx - getBuildingPanelWidthPx(), 0);
      setPositionPct(containerWidthPx > 0 ? (visibleWidthPx / 2 / containerWidthPx) * 100 : 50);
    }
    if (
      referenceRegion
      && (selectedYear === null || !referenceRegion.compare.some((item) => item.year === selectedYear))
    ) {
      setSelectedYear(referenceRegion.compare[0]?.year ?? null);
    }
  }, [
    isVisible,
    referenceRegion,
    selectedYear,
    positionPct,
    map,
    isMobile,
    buildingId,
    isMinimized,
    setSelectedYear,
    setPositionPct,
  ]);

  const afterLayers = useMemo(
    () =>
      regions.map(
        (region) =>
          new XyzLayer({
            url: region.tile_url,
            attributions: region.attribution ?? undefined,
            zIndex: selectionZIndexBase + 4,
            sourceMaxZoom,
            slug: `before_after_after_${region.region_code}`,
          }),
      ),
    [regions, sourceMaxZoom],
  );

  const beforeLayers = useMemo(
    () =>
      regions.flatMap((region) => {
        const compare = region.compare.find((item) => item.year === selectedYear);
        if (!compare) return [];
        return [
          new XyzLayer({
            url: compare.tile_url,
            attributions: compare.attribution ?? undefined,
            zIndex: selectionZIndexBase + 3,
            sourceMaxZoom,
            slug: `before_after_before_${region.region_code}`,
          }),
        ];
      }),
    [regions, selectedYear, sourceMaxZoom],
  );

  // positionPct가 아직 null인 첫 프레임엔 이전 영상을 안 붙여 엉뚱한 위치에서 깜빡이지 않게 한다.
  const ready = isVisible && positionPct !== null;

  useOlLayer(isVisible ? afterLayers : null);
  useOlLayer(ready ? beforeLayers : null);

  useEffect(() => {
    if (!map || !ready || beforeLayers.length === 0) return;
    const currentMap = map;
    const clippedAfterLayers = afterLayers.filter((_, index) =>
      regions[index]?.compare.some((item) => item.year === selectedYear));

    function clip(event: RenderEvent) {
      const ctx = event.context;
      if (!(ctx instanceof CanvasRenderingContext2D)) return;
      const size = currentMap.getSize();
      if (!size) return;

      const widthCss = size[0] * ((positionPctRef.current ?? 50) / 100);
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

    clippedAfterLayers.forEach((layer) => {
      layer.on('prerender', clip);
      layer.on('postrender', restore);
    });
    currentMap.render();

    return () => {
      clippedAfterLayers.forEach((layer) => {
        layer.un('prerender', clip);
        layer.un('postrender', restore);
      });
    };
  }, [map, ready, afterLayers, beforeLayers, regions, selectedYear]);

  useEffect(() => {
    if (map && ready) map.render();
  }, [map, ready, positionPct]);

  return null;
}
