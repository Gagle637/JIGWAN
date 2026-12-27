import { useIsAuthenticated } from '@/api/session';
import { Checkbox } from '@/components/ui/Checkbox';
import { Tooltip } from '@/components/ui/Tooltip';
import { layerAvailability } from '@/features/map/layerAvailability';
import { layerSlugs } from '@/features/map/layerSlugs';
import { cn } from '@/lib/cn';
import { useIsMobile } from '@/lib/useIsMobile';
import { useLayerPanelStore, useLayerVisible } from '@/stores/layerPanelStore';
import type { MapLayer } from '@/types/layer';

interface LayerRowProps {
  layer: MapLayer;
}

export function LayerRow({ layer }: LayerRowProps) {
  const visible = useLayerVisible(layer.slug, layer.default_visible);
  const setVisible = useLayerPanelStore((state) => state.setVisible);
  const isAuthenticated = useIsAuthenticated();
  const isMobile = useIsMobile();
  const { enabled, reason } = layerAvailability(layer, isAuthenticated);
  const isOn = enabled && visible;
  const hideNoticeWhenEnabled = layer.slug === layerSlugs.myBuildings && enabled;

  return (
    <li>
      <div className={cn('flex items-center gap-2', isMobile && 'w-full')}>
        <Checkbox
          label={layer.name}
          checked={isOn}
          disabled={!enabled}
          onChange={(event) => setVisible(layer.slug, event.target.checked)}
          className={cn(isMobile && 'min-h-11 w-full')}
        />
        {enabled && layer.notice && !isMobile && !hideNoticeWhenEnabled && <Tooltip content={layer.notice} />}
      </div>
      {!enabled && reason && <p className="ml-7 text-caption text-foreground-muted">{reason}</p>}
      {isMobile && isOn && layer.notice && !hideNoticeWhenEnabled && (
        <p className="ml-7 text-caption text-foreground-muted">{layer.notice}</p>
      )}
    </li>
  );
}
