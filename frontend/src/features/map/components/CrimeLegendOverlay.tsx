import { FloatPanel } from '@/components/ui/FloatPanel';
import { Legend } from '@/components/ui/Legend';
import { layerSlugs } from '@/features/map/layerSlugs';
import { useLayersQuery } from '@/features/map/queries';
import { useLayerVisible } from '@/stores/layerPanelStore';
import type { MapLayer } from '@/types/layer';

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

  if (!crimeLayer || !isVisible || !crimeLayer.legend) return null;

  return (
    <FloatPanel className="absolute bottom-16 left-4 z-10">
      <Legend
        title="최근 1년 범죄 발생 밀도 등급"
        items={crimeLayer.legend}
        currentNo={currentCrimeGrade}
        ariaLabel={buildCrimeLegendAriaLabel(crimeLayer.legend.length, currentCrimeGrade)}
      />
    </FloatPanel>
  );
}
