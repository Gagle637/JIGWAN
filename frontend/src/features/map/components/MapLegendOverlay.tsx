import { useEffect, useRef } from 'react';
import type { ReactNode } from 'react';

import { FloatPanel } from '@/components/ui/FloatPanel';
import { Legend } from '@/components/ui/Legend';
import { layerSlugs } from '@/features/map/layerSlugs';
import {
  desktopAttributionBottomOffset,
  legendBottomGapPx,
  mobileAttributionBottomOffset,
} from '@/features/map/mobileOverlayOffset';
import { useLayersQuery } from '@/features/map/queries';
import { cn } from '@/lib/cn';
import { useIsMobile } from '@/lib/useIsMobile';
import { useLayerVisible } from '@/stores/layerPanelStore';
import type { MapLayer } from '@/types/layer';

const mobileLegendStyle = {
  bottom: `calc(${mobileAttributionBottomOffset} + ${legendBottomGapPx}px)`,
};

const desktopLegendStyle = {
  bottom: `calc(${desktopAttributionBottomOffset} + ${legendBottomGapPx}px)`,
};

interface MapLegendOverlayProps {
  currentCrimeGrade: number | null;
  changeLegendSlot: ReactNode;
}

function selectCrimeLayer(layers: MapLayer[]) {
  return layers.find((layer) => layer.slug === layerSlugs.crimeHotspot);
}

function buildCrimeLegendAriaLabel(gradeCount: number, currentCrimeGrade: number | null): string {
  const base = `1등급 낮음부터 ${gradeCount}등급 높음까지 10단계`;
  return currentCrimeGrade !== null ? `${base}, 선택한 건물 50m 안 ${currentCrimeGrade}등급` : base;
}

export function MapLegendOverlay({ currentCrimeGrade, changeLegendSlot }: MapLegendOverlayProps) {
  const { data: crimeLayer } = useLayersQuery(selectCrimeLayer);
  const isCrimeVisible = useLayerVisible(layerSlugs.crimeHotspot, crimeLayer?.default_visible ?? false);
  const isMobile = useIsMobile();
  const legendRef = useRef<HTMLDivElement | null>(null);
  const showCrimeRow = Boolean(crimeLayer && isCrimeVisible && crimeLayer.legend);
  const showChangeRow = changeLegendSlot !== null;
  const showLegend = showCrimeRow || showChangeRow;
  const isSingleRow = showCrimeRow !== showChangeRow;

  useEffect(() => {
    if (!isMobile || !showLegend || !legendRef.current) {
      document.documentElement.style.removeProperty('--m-legend-height');
      return undefined;
    }
    const el = legendRef.current;
    const observer = new ResizeObserver(() => {
      document.documentElement.style.setProperty('--m-legend-height', `${el.getBoundingClientRect().height}px`);
    });
    observer.observe(el);
    return () => {
      observer.disconnect();
      document.documentElement.style.removeProperty('--m-legend-height');
    };
  }, [isMobile, showLegend]);

  if (!showLegend) return null;

  return (
    <FloatPanel
      ref={legendRef}
      data-mobile-map-overlay={isMobile ? 'crime-legend' : undefined}
      className={cn(
        'absolute z-10 grid w-auto grid-cols-[auto_auto] items-center gap-x-3',
        isMobile
          ? 'left-m-inset px-2 text-caption motion-safe:transition-[bottom] motion-safe:duration-[240ms] motion-safe:ease-out'
          : 'left-4 px-3 text-label',
        isSingleRow
          ? (isMobile ? 'h-[26px] py-0' : 'h-map-control py-0')
          : (isMobile ? 'gap-y-0.5 py-1' : 'gap-y-0.5 py-1.5'),
      )}
      style={isMobile ? mobileLegendStyle : desktopLegendStyle}
    >
      {showChangeRow && changeLegendSlot}
      {showCrimeRow && crimeLayer?.legend && (
        <Legend
          title="최근 1년 범죄 발생 밀도 등급"
          items={crimeLayer.legend}
          currentNo={currentCrimeGrade}
          ariaLabel={buildCrimeLegendAriaLabel(crimeLayer.legend.length, currentCrimeGrade)}
        />
      )}
    </FloatPanel>
  );
}
