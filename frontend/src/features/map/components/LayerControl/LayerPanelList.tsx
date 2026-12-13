import { Legend } from '@/components/ui/Legend';
import { layerSlugs } from '@/features/map/layerSlugs';
import { useLayersQuery } from '@/features/map/queries';
import { useLayerVisible } from '@/stores/layerPanelStore';
import type { MapLayer } from '@/types/layer';

import { LayerRow } from './LayerRow';

interface LayerPanelListProps {
  currentCrimeGrade: number | null;
}

function selectAnalysisLayers(layers: MapLayer[]) {
  return layers.filter((layer) => layer.kind === 'analysis');
}

function groupLayers(layers: MapLayer[]): [string, MapLayer[]][] {
  const groups = new Map<string, MapLayer[]>();
  for (const layer of layers) {
    const group = groups.get(layer.group) ?? [];
    group.push(layer);
    groups.set(layer.group, group);
  }
  return [...groups.entries()];
}

function buildCrimeLegendAriaLabel(gradeCount: number, currentCrimeGrade: number | null): string {
  const base = `1등급 낮음부터 ${gradeCount}등급 높음까지 10단계`;
  return currentCrimeGrade !== null ? `${base}, 선택한 건물 50m 안 ${currentCrimeGrade}등급` : base;
}

export function LayerPanelList({ currentCrimeGrade }: LayerPanelListProps) {
  const { data: layers } = useLayersQuery(selectAnalysisLayers);
  const groups = groupLayers(layers ?? []);
  const crimeLayer = (layers ?? []).find((layer) => layer.slug === layerSlugs.crimeHotspot);
  const isCrimeLayerVisible = useLayerVisible(layerSlugs.crimeHotspot, crimeLayer?.default_visible ?? false);

  return (
    <div className="w-full">
      <div className="max-h-[32vh] overflow-y-auto">
        <h2 className="mb-2 text-title-sm font-serif">지도 레이어</h2>
        {groups.map(([group, groupLayers]) => (
          <div key={group} className="mb-2 last:mb-0">
            <ul className="space-y-1">
              {groupLayers.map((layer) => (
                <LayerRow key={layer.id} layer={layer} />
              ))}
            </ul>
          </div>
        ))}
      </div>
      {crimeLayer && isCrimeLayerVisible && crimeLayer.legend && (
        <div className="mt-1 border-t border-border pt-1">
          <Legend
            title="최근 1년 범죄 발생 밀도 등급"
            items={crimeLayer.legend}
            currentNo={currentCrimeGrade}
            ariaLabel={buildCrimeLegendAriaLabel(crimeLayer.legend.length, currentCrimeGrade)}
          />
        </div>
      )}
    </div>
  );
}
