import { Button } from '@/components/ui/Button';
import { useLayerPanelStore } from '@/features/map/store';

import { LayerPanelList } from './LayerPanelList';

export function LayerControl() {
  const isOpen = useLayerPanelStore((state) => state.isOpen);
  const togglePanel = useLayerPanelStore((state) => state.togglePanel);

  return (
    <div className="absolute bottom-28 left-2 z-20">
      {isOpen && (
        <div className="absolute bottom-full left-0 mb-2 rounded-md border border-border bg-surface p-3 shadow-sm">
          <LayerPanelList />
        </div>
      )}
      <Button
        variant={isOpen ? 'primary' : 'ghost'}
        size="sm"
        className="border border-border bg-surface shadow-sm"
        onClick={togglePanel}
      >
        레이어
      </Button>
    </div>
  );
}
