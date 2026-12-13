import { useIsAuthenticated } from '@/api/session';
import { FloatPanel } from '@/components/ui/FloatPanel';
import { layerAvailability } from '@/features/map/layerAvailability';
import { layerSlugs } from '@/features/map/layerSlugs';
import { useLayersQuery } from '@/features/map/queries';
import { useBeforeAfterSwipeStore } from '@/stores/beforeAfterSwipeStore';
import { useLayerPanelStore } from '@/stores/layerPanelStore';
import type { MapLayer } from '@/types/layer';

const YEAR_SUFFIX = /\s+(\d{4})(?:[–-](\d{4}))?$/;

function selectAnalysisLayers(layers: MapLayer[]) {
  return layers.filter((layer) => layer.kind === 'analysis');
}

function mergeAttributionsByYear(attributions: string[]): string[] {
  const order: string[] = [];
  const yearsByBase = new Map<string, Set<number>>();
  for (const text of attributions) {
    const match = text.match(YEAR_SUFFIX);
    const base = match ? text.slice(0, match.index) : text;
    if (!yearsByBase.has(base)) {
      order.push(base);
      yearsByBase.set(base, new Set());
    }
    if (match) {
      yearsByBase.get(base)!.add(Number(match[1]));
      if (match[2]) yearsByBase.get(base)!.add(Number(match[2]));
    }
  }
  return order.map((base) => {
    const years = [...yearsByBase.get(base)!].sort((a, b) => a - b);
    return years.length > 0 ? `${base} ${years.join(', ')}` : base;
  });
}

export function LayerOverlays() {
  const { data: layers } = useLayersQuery(selectAnalysisLayers);
  const overrides = useLayerPanelStore((state) => state.overrides);
  const isAuthenticated = useIsAuthenticated();
  const isSwipeOpen = useBeforeAfterSwipeStore((state) => state.isOpen);

  const visibleLayers = (layers ?? []).filter((layer) => {
    const visible = overrides[layer.slug] ?? layer.default_visible;
    const isCoveredBySwipe = layer.slug === layerSlugs.beforeAfter && isSwipeOpen;
    return (
      visible
      && layerAvailability(layer, isCoveredBySwipe, isAuthenticated).enabled
      && (layer.attribution !== null || layer.notice !== null)
    );
  });

  if (visibleLayers.length === 0) return null;

  const attributions = mergeAttributionsByYear(
    [...new Set(visibleLayers.map((layer) => layer.attribution).filter((value): value is string => value !== null))],
  );
  const notices = [...new Set(visibleLayers.map((layer) => layer.notice).filter((value): value is string => value !== null))];

  return (
    <FloatPanel className="absolute bottom-4 left-4 z-10 max-h-[40vh] w-auto max-w-72 overflow-y-auto p-3">
      <div className="flex flex-col gap-1.5 text-caption text-foreground-muted">
        {attributions.map((text) => (
          <p key={text}>{text}</p>
        ))}
        {notices.map((text) => (
          <p key={text}>{text}</p>
        ))}
      </div>
    </FloatPanel>
  );
}
