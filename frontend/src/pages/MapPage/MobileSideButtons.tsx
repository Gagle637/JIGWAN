import { faFolder, faLayerGroup } from '@fortawesome/free-solid-svg-icons';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { Link, useLocation } from 'react-router-dom';

import { useIsAuthenticated } from '@/api/session';
import { FloatPanel } from '@/components/ui/FloatPanel';
import { mobileTopInsetPx } from '@/features/building/panelLayout';
import { FavoritesPanelContent } from '@/features/favorites/components/FavoritesPanelContent';
import { LayerPanelList } from '@/features/map/components/LayerControl/LayerPanelList';
import { cn } from '@/lib/cn';
import { buildLoginPath } from '@/lib/loginRedirect';
import { useFloatingPanelStore } from '@/stores/floatingPanelStore';

interface MobileSideButtonsProps {
  onSelectBuilding: (buildingId: number) => void;
}

const buttonClassName
  = 'flex size-m-map-btn flex-none flex-col items-center justify-center gap-[2px] text-[11px] font-medium';

export function MobileSideButtons({ onSelectBuilding }: MobileSideButtonsProps) {
  const isAuthenticated = useIsAuthenticated();
  const location = useLocation();
  const openPanel = useFloatingPanelStore((state) => state.openPanel);
  const togglePanel = useFloatingPanelStore((state) => state.togglePanel);
  const isLayersOpen = openPanel === 'layers';
  const isFavoritesOpen = openPanel === 'favorites';

  return (
    <div className="absolute right-m-inset z-20 flex flex-col items-end gap-2" style={{ top: mobileTopInsetPx }}>
      {isLayersOpen && (
        <FloatPanel>
          <LayerPanelList />
        </FloatPanel>
      )}
      {isFavoritesOpen && isAuthenticated && (
        <FloatPanel className="max-h-[60vh] overflow-y-auto">
          <FavoritesPanelContent isOpen={isFavoritesOpen} onSelectBuilding={onSelectBuilding} />
        </FloatPanel>
      )}
      <div className="flex flex-col border border-border-strong bg-surface">
        <button
          type="button"
          aria-expanded={isLayersOpen}
          aria-label="레이어 목록 열기"
          onClick={() => togglePanel('layers')}
          className={cn(
            buttonClassName,
            isLayersOpen ? 'bg-foreground text-surface' : 'text-foreground',
          )}
        >
          <FontAwesomeIcon icon={faLayerGroup} className="h-4 w-4" aria-hidden="true" />
          레이어
        </button>

        {isAuthenticated
          ? (
              <button
                type="button"
                aria-expanded={isFavoritesOpen}
                aria-label="내 건물 폴더 열기"
                onClick={() => togglePanel('favorites')}
                className={cn(
                  buttonClassName,
                  'border-t border-border-strong',
                  isFavoritesOpen ? 'bg-foreground text-surface' : 'text-foreground',
                )}
              >
                <FontAwesomeIcon icon={faFolder} className="h-4 w-4" aria-hidden="true" />
                내 건물
              </button>
            )
          : (
              <Link
                to={buildLoginPath(location)}
                aria-label="내 건물 폴더 열기"
                className={cn(buttonClassName, 'border-t border-border-strong text-foreground')}
              >
                <FontAwesomeIcon icon={faFolder} className="h-4 w-4" aria-hidden="true" />
                내 건물
              </Link>
            )}
      </div>
    </div>
  );
}
