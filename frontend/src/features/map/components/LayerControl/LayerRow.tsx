import { useIsAuthenticated } from '@/api/session';
import { Tooltip } from '@/components/ui/Tooltip';
import { layerAvailability } from '@/features/map/layerAvailability';
import { layerSlugs } from '@/features/map/layerSlugs';
import { cn } from '@/lib/cn';
import { useBeforeAfterSwipeStore } from '@/stores/beforeAfterSwipeStore';
import { useLayerPanelStore, useLayerVisible } from '@/stores/layerPanelStore';
import type { MapLayer } from '@/types/layer';

interface LayerRowProps {
  layer: MapLayer;
}

export function LayerRow({ layer }: LayerRowProps) {
  const visible = useLayerVisible(layer.slug, layer.default_visible);
  const setVisible = useLayerPanelStore((state) => state.setVisible);
  const isSwipeOpen = useBeforeAfterSwipeStore((state) => state.isOpen);
  const isCoveredBySwipe = layer.slug === layerSlugs.beforeAfter && isSwipeOpen;
  const isAuthenticated = useIsAuthenticated();
  const { enabled, reason } = layerAvailability(layer, isCoveredBySwipe, isAuthenticated);

  return (
    <li>
      <div className="flex items-center gap-2">
        <label
          className={cn(
            'flex items-center gap-2 text-sm text-foreground',
            !enabled && 'text-foreground-muted',
          )}
        >
          <input
            type="checkbox"
            checked={enabled && visible}
            disabled={!enabled}
            onChange={(event) => setVisible(layer.slug, event.target.checked)}
          />
          {layer.name}
        </label>
        {enabled && layer.notice && <Tooltip content={layer.notice} />}
      </div>
      {!enabled && reason && <p className="ml-6 text-xs text-foreground-muted">{reason}</p>}
    </li>
  );
}
