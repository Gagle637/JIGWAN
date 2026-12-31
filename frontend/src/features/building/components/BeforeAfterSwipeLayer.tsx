import { useEffect, useMemo, useRef } from 'react';
import { getRenderPixel } from 'ol/render';
import type RenderEvent from 'ol/render/Event';

import { getRegionTimeline } from '@/features/building/beforeAfterTimeline';
import { resolveActiveChangePeriod } from '@/features/building/changePeriodSelection';
import { getBuildingPanelWidthPx } from '@/features/building/panelLayout';
import { useInsightQuery } from '@/features/building/queries';
import { useBeforeAfterReferenceRegion } from '@/features/building/useBeforeAfterReferenceRegion';
import { useBuildingSelection } from '@/features/building/useBuildingSelection';
import { XyzLayer } from '@/features/map/layers/XyzLayer';
import { beforeAfterCompareZIndexBase } from '@/features/map/layers/zIndex';
import { layerSlugs } from '@/features/map/layerSlugs';
import { useMapInstance } from '@/features/map/mapContext';
import { useLayersQuery } from '@/features/map/queries';
import { useOlLayer } from '@/features/map/useOlLayer';
import { useIsMobile } from '@/lib/useIsMobile';
import { useBeforeAfterSwipeStore } from '@/stores/beforeAfterSwipeStore';
import { useBuildingPanelStore } from '@/stores/buildingPanelStore';
import { useChangePeriodStore } from '@/stores/changePeriodStore';
import { useLayerVisible } from '@/stores/layerPanelStore';
import type { ChangeComparePeriod } from '@/types/insight';
import type { MapLayer, MapLayerRegion } from '@/types/layer';

const emptyRegions: MapLayerRegion[] = [];

function selectBeforeAfterLayerDef(layers: MapLayer[]) {
  return layers.find((layer) => layer.slug === layerSlugs.beforeAfter);
}

export function BeforeAfterSwipeLayer() {
  const map = useMapInstance();
  const isMobile = useIsMobile();
  const { buildingId, radius } = useBuildingSelection();
  const { data: insight } = useInsightQuery(buildingId, radius);
  const isMinimized = useBuildingPanelStore((state) => state.isMinimized);
  const { data: layerDef } = useLayersQuery(selectBeforeAfterLayerDef);
  const isVisible = useLayerVisible(layerSlugs.beforeAfter, layerDef?.default_visible ?? false);
  const selectedYear = useBeforeAfterSwipeStore((state) => state.selectedYear);
  const setSelectedYear = useBeforeAfterSwipeStore((state) => state.setSelectedYear);
  const selectedAfterYear = useBeforeAfterSwipeStore((state) => state.selectedAfterYear);
  const setSelectedAfterYear = useBeforeAfterSwipeStore((state) => state.setSelectedAfterYear);
  const positionPct = useBeforeAfterSwipeStore((state) => state.positionPct);
  const setPositionPct = useBeforeAfterSwipeStore((state) => state.setPositionPct);
  const positionPctRef = useRef(positionPct);
  positionPctRef.current = positionPct;
  const overridePeriod = useChangePeriodStore((state) => state.selectedPeriod);
  const resolvedPeriod = useMemo(
    () => resolveActiveChangePeriod(insight?.change?.periods, overridePeriod),
    [insight, overridePeriod],
  );
  const resolvedPeriodKey: ChangeComparePeriod | null = resolvedPeriod?.period ?? null;
  const syncedPeriodKeyRef = useRef<ChangeComparePeriod | null>(null);

  const regions = layerDef?.source_params.regions ?? emptyRegions;
  const referenceRegion = useBeforeAfterReferenceRegion(regions);
  const sourceMaxZoom = layerDef?.max_zoom ?? undefined;

  useEffect(() => {
    if (!isVisible) {
      if (selectedYear !== null) setSelectedYear(null);
      if (selectedAfterYear !== null) setSelectedAfterYear(null);
      if (positionPct !== null) setPositionPct(null);
      syncedPeriodKeyRef.current = null;
      return;
    }
    if (positionPct === null) {
      const containerWidthPx = map?.getSize()?.[0] ?? 0;
      const visibleWidthPx = isMobile || buildingId === null || isMinimized
        ? containerWidthPx
        : Math.max(containerWidthPx - getBuildingPanelWidthPx(), 0);
      setPositionPct(containerWidthPx > 0 ? (visibleWidthPx / 2 / containerWidthPx) * 100 : 50);
    }
    if (referenceRegion) {
      const timeline = getRegionTimeline(referenceRegion);
      const beforeOptions = timeline.slice(0, -1);
      const afterOptions = timeline.slice(1);
      const beforeValid = selectedYear !== null && beforeOptions.some((item) => item.year === selectedYear);
      const afterValid = selectedAfterYear !== null && afterOptions.some((item) => item.year === selectedAfterYear);
      // 기간이 사라진 것만으로는(패널 닫힘 등) 보던 연도를 기본값으로 되돌리지 않는다.
      const periodChanged = resolvedPeriodKey !== null && syncedPeriodKeyRef.current !== resolvedPeriodKey;
      if (resolvedPeriodKey !== null) syncedPeriodKeyRef.current = resolvedPeriodKey;
      // 한쪽만 되돌리면 왼쪽이 오른쪽과 같거나 더 최신이 될 수 있어 둘 다 같이 기본값으로 되돌린다.
      if (!beforeValid || !afterValid || periodChanged) {
        const periodBeforeYear = resolvedPeriod && beforeOptions.some((item) => item.year === resolvedPeriod.from_year)
          ? resolvedPeriod.from_year
          : null;
        const periodAfterYear = resolvedPeriod && afterOptions.some((item) => item.year === resolvedPeriod.to_year)
          ? resolvedPeriod.to_year
          : null;
        setSelectedYear(periodBeforeYear ?? beforeOptions[beforeOptions.length - 1]?.year ?? null);
        setSelectedAfterYear(periodAfterYear ?? afterOptions[afterOptions.length - 1]?.year ?? null);
      }
    }
  }, [
    isVisible,
    referenceRegion,
    selectedYear,
    selectedAfterYear,
    positionPct,
    map,
    isMobile,
    buildingId,
    isMinimized,
    resolvedPeriod,
    resolvedPeriodKey,
    setSelectedYear,
    setSelectedAfterYear,
    setPositionPct,
  ]);

  // 한쪽 연도만 바뀌어도 다른 쪽 OL 레이어가 다시 만들어지지 않도록 두 메모를 분리한다.
  const afterLayers = useMemo(
    () =>
      regions.map((region) => {
        const afterTile = selectedAfterYear !== null
          ? getRegionTimeline(region).find((item) => item.year === selectedAfterYear)
          : undefined;
        const tile = afterTile ?? { tile_url: region.tile_url, attribution: region.attribution };
        return new XyzLayer({
          url: tile.tile_url,
          attributions: tile.attribution ?? undefined,
          zIndex: beforeAfterCompareZIndexBase + 1,
          sourceMaxZoom,
          slug: `before_after_after_${region.region_code}`,
        });
      }),
    [regions, selectedAfterYear, sourceMaxZoom],
  );

  const beforeLayers = useMemo(
    () =>
      regions.flatMap((region) => {
        const beforeTile = selectedYear !== null
          ? getRegionTimeline(region).find((item) => item.year === selectedYear)
          : undefined;
        if (!beforeTile) return [];
        return [
          new XyzLayer({
            url: beforeTile.tile_url,
            attributions: beforeTile.attribution ?? undefined,
            zIndex: beforeAfterCompareZIndexBase,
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
    const clippedAfterLayers = afterLayers.filter((_, index) => {
      const region = regions[index];
      if (!region) return false;
      const timeline = getRegionTimeline(region);
      const hasAfter = selectedAfterYear !== null && timeline.some((item) => item.year === selectedAfterYear);
      const hasBefore = selectedYear !== null && timeline.some((item) => item.year === selectedYear);
      return hasAfter && hasBefore;
    });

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
  }, [map, ready, afterLayers, beforeLayers, regions, selectedYear, selectedAfterYear]);

  useEffect(() => {
    if (map && ready) map.render();
  }, [map, ready, positionPct]);

  return null;
}
