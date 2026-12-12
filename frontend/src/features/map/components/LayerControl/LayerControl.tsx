import { Button } from '@/components/ui/Button';
import { cn } from '@/lib/cn';
import { useFloatingPanelStore } from '@/stores/floatingPanelStore';

import { LayerPanelList } from './LayerPanelList';

export function LayerControl() {
  const isOpen = useFloatingPanelStore((state) => state.openPanel === 'layers');
  const togglePanel = useFloatingPanelStore((state) => state.togglePanel);

  return (
    <div className="absolute top-14 left-4 z-20">
      {isOpen && (
        <div className="absolute top-full left-0 mt-2 rounded-md border border-border bg-surface p-3 shadow-sm">
          <LayerPanelList />
        </div>
      )}
      <Button
        variant={isOpen ? 'primary' : 'ghost'}
        size="sm"
        className={cn('shadow-sm', !isOpen && 'border border-border bg-surface')}
        onClick={() => togglePanel('layers')}
      >
        레이어
      </Button>
    </div>
  );
}
