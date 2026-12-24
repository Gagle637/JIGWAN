import { FloatPanel } from '@/components/ui/FloatPanel';
import { cn } from '@/lib/cn';
import { useFloatingPanelStore } from '@/stores/floatingPanelStore';

import { LayerPanelList } from './LayerPanelList';

export function LayerControl() {
  const isOpen = useFloatingPanelStore((state) => state.openPanel === 'layers');
  const togglePanel = useFloatingPanelStore((state) => state.togglePanel);

  return (
    <div className="relative z-20">
      {isOpen && (
        <FloatPanel className="absolute top-full left-0 mt-2">
          <LayerPanelList />
        </FloatPanel>
      )}
      <button
        type="button"
        aria-expanded={isOpen}
        className={cn(
          'h-map-control whitespace-nowrap border border-border-strong px-3 text-label font-medium',
          isOpen
            ? 'border-foreground bg-foreground text-surface'
            : 'bg-surface text-foreground hover:border-foreground',
        )}
        onClick={() => togglePanel('layers')}
      >
        레이어
      </button>
    </div>
  );
}
