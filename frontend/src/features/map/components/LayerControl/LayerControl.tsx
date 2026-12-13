import { Button } from '@/components/ui/Button';
import { FloatPanel } from '@/components/ui/FloatPanel';
import { cn } from '@/lib/cn';
import { useFloatingPanelStore } from '@/stores/floatingPanelStore';

import { LayerPanelList } from './LayerPanelList';

interface LayerControlProps {
  currentCrimeGrade: number | null;
}

export function LayerControl({ currentCrimeGrade }: LayerControlProps) {
  const isOpen = useFloatingPanelStore((state) => state.openPanel === 'layers');
  const togglePanel = useFloatingPanelStore((state) => state.togglePanel);

  return (
    <div className="absolute top-14 left-4 z-20">
      {isOpen && (
        <FloatPanel className="absolute top-full left-0 mt-2">
          <LayerPanelList currentCrimeGrade={currentCrimeGrade} />
        </FloatPanel>
      )}
      <Button
        variant={isOpen ? 'primary' : 'ghost'}
        size="sm"
        className={cn(!isOpen && 'border border-border-strong bg-surface')}
        onClick={() => togglePanel('layers')}
      >
        레이어
      </Button>
    </div>
  );
}
