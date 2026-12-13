import { useState } from 'react';
import { faChevronDown, faChevronRight } from '@fortawesome/free-solid-svg-icons';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';

import { FloatPanel } from '@/components/ui/FloatPanel';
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
    return visible && layerAvailability(layer).enabled && (layer.attribution !== null || layer.notice !== null);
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
    <div className="absolute bottom-4 left-4 z-10 flex max-h-[80vh] w-auto max-w-72 flex-col-reverse gap-2 overflow-y-auto">
      {visibleLayers.map((layer) => {
        const isCollapsed = collapsedIds.has(layer.id);
        return (
          <FloatPanel key={layer.id} className="w-auto shrink-0 p-3">
            <button
              type="button"
              className="flex w-full items-center justify-between gap-4 text-label text-foreground"
              aria-expanded={!isCollapsed}
              onClick={() => toggleCollapsed(layer.id)}
            >
              {layer.name}
              <FontAwesomeIcon icon={isCollapsed ? faChevronRight : faChevronDown} />
            </button>
            {!isCollapsed && (
              <div className="mt-2 flex flex-col gap-1.5 border-t border-border pt-2">
                {layer.attribution && <p className="text-caption text-foreground-muted">{layer.attribution}</p>}
                {layer.notice && <p className="text-caption text-foreground-muted">{layer.notice}</p>}
              </div>
            )}
          </FloatPanel>
        );
      })}
    </div>
  );
}
