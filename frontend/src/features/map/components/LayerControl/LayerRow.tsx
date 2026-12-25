import { useIsAuthenticated } from '@/api/session';
import { Checkbox } from '@/components/ui/Checkbox';
import { Tooltip } from '@/components/ui/Tooltip';
import { layerAvailability } from '@/features/map/layerAvailability';
import { layerSlugs } from '@/features/map/layerSlugs';
import { useIsMobile } from '@/lib/useIsMobile';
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
  const isMobile = useIsMobile();
  const { enabled, reason } = layerAvailability(layer, isCoveredBySwipe, isAuthenticated);
  const isOn = enabled && visible;

  return (
    <li>
      <div className="flex items-center gap-2">
        <Checkbox
          label={layer.name}
          checked={isOn}
          disabled={!enabled}
          onChange={(event) => setVisible(layer.slug, event.target.checked)}
        />
        {/* 휴대폰에는 마우스 올리기가 없어 툴팁 대신 켜졌을 때 고지 원문을 그 아래 펼친다 */}
        {enabled && layer.notice && !isMobile && <Tooltip content={layer.notice} />}
      </div>
      {!enabled && reason && <p className="ml-7 text-caption text-foreground-muted">{reason}</p>}
      {isMobile && isOn && layer.notice && (
        <p className="ml-7 text-caption text-foreground-muted">{layer.notice}</p>
      )}
    </li>
  );
}
