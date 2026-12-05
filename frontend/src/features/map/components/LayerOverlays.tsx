import { Card } from '@/components/ui/Card';
import { useLayersQuery } from '@/features/map/queries';
import { useLayerPanelStore } from '@/features/map/store';
import { cn } from '@/lib/cn';
import type { MapLayer } from '@/types/layer';

interface LayerOverlaysProps {
  rightOffsetPx: number;
}

function selectAnalysisLayers(layers: MapLayer[]) {
  return layers.filter((layer) => layer.kind === 'analysis');
}

export function LayerOverlays({ rightOffsetPx }: LayerOverlaysProps) {
  const { data: layers } = useLayersQuery(selectAnalysisLayers);
  const overrides = useLayerPanelStore((state) => state.overrides);

  const visibleLayers = (layers ?? []).filter((layer) => {
    const visible = overrides[layer.slug] ?? layer.default_visible;
    return visible && (layer.legend || layer.notice);
  });

  if (visibleLayers.length === 0) return null;

  return (
    <div
      className="absolute top-4 z-10 flex max-w-xs flex-col gap-2"
      style={{ right: rightOffsetPx }}
    >
      {visibleLayers.map((layer) => (
        <Card key={layer.id} title={layer.name} className="text-xs">
          {layer.legend && (
            <ul className="space-y-1">
              {layer.legend.map((item) => (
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
          {layer.notice && (
            <p className={cn('text-foreground-muted', layer.legend && 'mt-2')}>{layer.notice}</p>
          )}
        </Card>
      ))}
    </div>
  );
}
