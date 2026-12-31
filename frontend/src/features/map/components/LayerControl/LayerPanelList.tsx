import { useLayersQuery } from '@/features/map/queries';
import { cn } from '@/lib/cn';
import { useIsMobile } from '@/lib/useIsMobile';
import type { MapLayer } from '@/types/layer';

import { LayerAttributionList } from './LayerAttributionList';
import { LayerRow } from './LayerRow';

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

export function LayerPanelList() {
  const { data: layers } = useLayersQuery(selectAnalysisLayers);
  const groups = groupLayers(layers ?? []);
  const isMobile = useIsMobile();

  return (
    <div className="w-full">
      <h2 className="mb-1 text-title-sm font-serif">지도 레이어</h2>
      {groups.map(([group, groupLayers]) => (
        <div key={group} className={cn('mb-2 last:mb-0', isMobile && 'mb-0')}>
          <ul className={cn('space-y-1', isMobile && 'space-y-0')}>
            {groupLayers.map((layer) => (
              <LayerRow key={layer.id} layer={layer} />
            ))}
          </ul>
        </div>
      ))}
      <LayerAttributionList />
    </div>
  );
}
