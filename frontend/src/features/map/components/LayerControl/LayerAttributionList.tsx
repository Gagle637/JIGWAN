import { useIsAuthenticated } from '@/api/session';
import { layerAvailability } from '@/features/map/layerAvailability';
import { useLayersQuery } from '@/features/map/queries';
import { useLayerPanelStore } from '@/stores/layerPanelStore';
import type { MapLayer } from '@/types/layer';

function isLayerDrawn(layer: MapLayer, overrides: Record<string, boolean>, isAuthenticated: boolean): boolean {
  const visible = overrides[layer.slug] ?? layer.default_visible;
  return visible && layerAvailability(layer, isAuthenticated).enabled;
}

export function LayerAttributionList() {
  const { data: layers } = useLayersQuery();
  const overrides = useLayerPanelStore((state) => state.overrides);
  const isAuthenticated = useIsAuthenticated();

  const attributions = [
    ...new Set(
      (layers ?? [])
        .filter((layer) => isLayerDrawn(layer, overrides, isAuthenticated))
        .map((layer) => layer.attribution)
        .filter((attribution): attribution is string => Boolean(attribution)),
    ),
  ];

  if (attributions.length === 0) return null;

  return (
    <p className="mt-2 border-t border-border pt-2 text-caption text-foreground-muted">
      출처 · {attributions.join(' · ')}
    </p>
  );
}
