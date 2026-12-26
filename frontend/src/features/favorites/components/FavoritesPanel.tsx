import { faStar } from '@fortawesome/free-solid-svg-icons';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { Link, useLocation } from 'react-router-dom';

import { useIsAuthenticated } from '@/api/session';
import { FloatPanel } from '@/components/ui/FloatPanel';
import { cn } from '@/lib/cn';
import { buildLoginPath } from '@/lib/loginRedirect';
import { useFloatingPanelStore } from '@/stores/floatingPanelStore';

import { FavoritesPanelContent } from './FavoritesPanelContent';

interface FavoritesPanelProps {
  onSelectBuilding: (buildingId: number) => void;
}

export function FavoritesPanel({ onSelectBuilding }: FavoritesPanelProps) {
  const isAuthenticated = useIsAuthenticated();
  const location = useLocation();
  const isOpen = useFloatingPanelStore((state) => state.openPanel === 'favorites');
  const togglePanel = useFloatingPanelStore((state) => state.togglePanel);

  if (!isAuthenticated) {
    return (
      <div className="relative z-20">
        <Link
          to={buildLoginPath(location)}
          className="inline-flex h-map-control items-center gap-1.5 whitespace-nowrap border border-border-strong bg-surface px-3 text-label font-medium text-foreground hover:border-foreground"
        >
          <FontAwesomeIcon icon={faStar} className="h-3.5 w-3.5" aria-hidden="true" />
          내 건물
        </Link>
      </div>
    );
  }

  return (
    <div className="relative z-20">
      {isOpen && (
        <FloatPanel className="absolute top-full left-0 mt-2 max-h-[32rem] overflow-y-auto">
          <FavoritesPanelContent isOpen={isOpen} onSelectBuilding={onSelectBuilding} />
        </FloatPanel>
      )}
      <button
        type="button"
        aria-expanded={isOpen}
        className={cn(
          'flex h-map-control items-center gap-1.5 whitespace-nowrap border border-border-strong px-3 text-label font-medium',
          isOpen
            ? 'border-foreground bg-foreground text-surface'
            : 'bg-surface text-foreground hover:border-foreground',
        )}
        onClick={() => togglePanel('favorites')}
      >
        <FontAwesomeIcon icon={faStar} className="h-3.5 w-3.5" aria-hidden="true" />
        내 건물
      </button>
    </div>
  );
}
