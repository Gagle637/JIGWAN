import { useEffect, useRef } from 'react';

import { FloatPanel } from '@/components/ui/FloatPanel';
import { Legend } from '@/components/ui/Legend';
import { layerSlugs } from '@/features/map/layerSlugs';
import { legendBottomGapPx, mobileAttributionBottomOffset } from '@/features/map/mobileOverlayOffset';
import { useLayersQuery } from '@/features/map/queries';
import { useIsMobile } from '@/lib/useIsMobile';
import { useLayerVisible } from '@/stores/layerPanelStore';
import type { MapLayer } from '@/types/layer';

const mobileLegendStyle = {
  bottom: `calc(${mobileAttributionBottomOffset} + ${legendBottomGapPx}px)`,
};

interface CrimeLegendOverlayProps {
  currentCrimeGrade: number | null;
}

function selectCrimeLayer(layers: MapLayer[]) {
  return layers.find((layer) => layer.slug === layerSlugs.crimeHotspot);
}

function buildCrimeLegendAriaLabel(gradeCount: number, currentCrimeGrade: number | null): string {
  const base = `1등급 낮음부터 ${gradeCount}등급 높음까지 10단계`;
  return currentCrimeGrade !== null ? `${base}, 선택한 건물 50m 안 ${currentCrimeGrade}등급` : base;
}

export function CrimeLegendOverlay({ currentCrimeGrade }: CrimeLegendOverlayProps) {
  const { data: crimeLayer } = useLayersQuery(selectCrimeLayer);
  const isVisible = useLayerVisible(layerSlugs.crimeHotspot, crimeLayer?.default_visible ?? false);
  const isMobile = useIsMobile();
  const legendRef = useRef<HTMLDivElement | null>(null);
  const showLegend = Boolean(crimeLayer && isVisible && crimeLayer.legend);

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

  if (!crimeLayer || !isVisible || !crimeLayer.legend) return null;

  return (
    <FloatPanel
      ref={legendRef}
      data-mobile-map-overlay={isMobile ? 'crime-legend' : undefined}
      className={
        isMobile
          ? 'absolute left-4 z-10 w-auto px-3 py-2 motion-safe:transition-[bottom] motion-safe:duration-[240ms] motion-safe:ease-out'
          : 'absolute bottom-16 left-4 z-10'
      }
      style={isMobile ? mobileLegendStyle : undefined}
    >
      <Legend
        title="최근 1년 범죄 발생 밀도 등급"
        items={crimeLayer.legend}
        currentNo={currentCrimeGrade}
        ariaLabel={buildCrimeLegendAriaLabel(crimeLayer.legend.length, currentCrimeGrade)}
        compact={isMobile}
      />
    </FloatPanel>
  );
}
