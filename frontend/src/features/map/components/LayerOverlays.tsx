import { useState } from 'react';
import { faChevronDown, faChevronRight } from '@fortawesome/free-solid-svg-icons';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';

import { Card } from '@/components/ui/Card';
import { layerAvailability } from '@/features/map/layerAvailability';
import { useLayersQuery } from '@/features/map/queries';
import { useLayerPanelStore } from '@/stores/layerPanelStore';
import type { MapLayer } from '@/types/layer';

function selectAnalysisLayers(layers: MapLayer[]) {
  return layers.filter((layer) => layer.kind === 'analysis');
}

export function LayerOverlays() {
  const { data: layers } = useLayersQuery(selectAnalysisLayers);
  const overrides = useLayerPanelStore((state) => state.overrides);
  const [collapsedIds, setCollapsedIds] = useState<ReadonlySet<number>>(new Set());

  const visibleLayers = (layers ?? []).filter((layer) => {
    const visible = overrides[layer.slug] ?? layer.default_visible;
    return visible && layerAvailability(layer).enabled && layer.legend;
  });

  if (visibleLayers.length === 0) return null;

  function toggleCollapsed(layerId: number) {
    setCollapsedIds((previous) => {
      const next = new Set(previous);
      if (next.has(layerId)) {
        next.delete(layerId);
      } else {
        next.add(layerId);
      }
      return next;
    });
  }

  return (
    <div className="absolute bottom-4 left-4 z-10 flex max-h-[80vh] w-64 flex-col-reverse gap-2 overflow-y-auto">
      {visibleLayers.map((layer) => {
        const isCollapsed = collapsedIds.has(layer.id);
        return (
          <Card key={layer.id} className="shrink-0 text-xs">
            <button
              type="button"
              className="mb-2 flex w-full items-center justify-between text-sm font-semibold text-foreground"
              aria-expanded={!isCollapsed}
              onClick={() => toggleCollapsed(layer.id)}
            >
              {layer.name}
              <FontAwesomeIcon icon={isCollapsed ? faChevronRight : faChevronDown} />
            </button>
            {!isCollapsed && (
              <ul className="space-y-1">
                {(layer.legend ?? []).map((item) => (
                  <li key={item.no} className="flex items-center gap-2">
                    <span
                      className="h-3 w-3 shrink-0 rounded-sm"
                      style={{ backgroundColor: item.color }}
                    />
                    <span>{item.label}</span>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        );
      })}
    </div>
  );
}
