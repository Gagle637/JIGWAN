import { useLayersQuery } from '@/features/map/queries';
import type { MapLayer } from '@/types/layer';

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

  return (
    <div className="max-h-96 w-64 overflow-y-auto">
      {groups.map(([group, groupLayers]) => (
        <div key={group} className="mb-3 last:mb-0">
          <h3 className="mb-1 text-xs font-semibold text-foreground-muted">{group}</h3>
          <ul className="space-y-1">
            {groupLayers.map((layer) => (
              <LayerRow key={layer.id} layer={layer} />
            ))}
          </ul>
        </div>
      ))}
    </div>
  );
}
