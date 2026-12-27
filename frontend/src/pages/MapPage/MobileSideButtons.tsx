import { useEffect, useRef } from 'react';
import type { CSSProperties } from 'react';
import { faLayerGroup, faStar } from '@fortawesome/free-solid-svg-icons';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { Link, useLocation, useNavigate, useNavigationType } from 'react-router-dom';

import { useIsAuthenticated } from '@/api/session';
import { FloatPanel } from '@/components/ui/FloatPanel';
import { mobileTopInsetPx } from '@/features/building/panelLayout';
import { FavoritesPanelContent } from '@/features/favorites/components/FavoritesPanelContent';
import { LayerPanelList } from '@/features/map/components/LayerControl/LayerPanelList';
import { useMapInstance } from '@/features/map/mapContext';
import { cn } from '@/lib/cn';
import { buildLoginPath } from '@/lib/loginRedirect';
import { pushMobileLocationState, readMobileLocationState } from '@/lib/mobileLocationState';
import { useFloatingPanelStore } from '@/stores/floatingPanelStore';

type FloatingPanelId = 'layers' | 'favorites';

interface MobileSideButtonsProps {
  onSelectBuilding: (buildingId: number) => void;
}

const buttonClassName = 'grid size-m-map-btn flex-none place-content-center';
const floatPanelMaxWidthPx = 320;
const floatPanelGapPx = 8;
// 버튼 묶음 폭(48px+테두리 2px)·간격(8px)만큼 왼쪽으로 띄우고, 높이는 시트 위 가장자리까지로 제한한다.
const floatPanelStyle: CSSProperties = {
  width: `min(${floatPanelMaxWidthPx}px, calc(100vw - var(--spacing-m-inset) - var(--size-m-map-btn) - 2px - ${floatPanelGapPx}px - var(--spacing-m-inset)))`,
  maxHeight: `calc(100dvh - ${mobileTopInsetPx}px - max(var(--m-sheet-offset, 0px), var(--spacing-m-inset)))`,
};

export function MobileSideButtons({ onSelectBuilding }: MobileSideButtonsProps) {
  const isAuthenticated = useIsAuthenticated();
  const location = useLocation();
  const navigate = useNavigate();
  const navigationType = useNavigationType();
  const map = useMapInstance();
  const openPanel = useFloatingPanelStore((state) => state.openPanel);
  const togglePanel = useFloatingPanelStore((state) => state.togglePanel);
  const setOpenPanel = useFloatingPanelStore((state) => state.setOpenPanel);
  const isLayersOpen = openPanel === 'layers';
  const isFavoritesOpen = openPanel === 'favorites';
  const mobileFloating = readMobileLocationState(location.state).mobileFloating ?? null;
  const isSearchOpen = readMobileLocationState(location.state).mobileSearchOpen === true;
  const lastLocationKeyRef = useRef(location.key);
  const rootRef = useRef<HTMLDivElement>(null);

  // zustand와 라우터가 한 틱 어긋나는 사이 막 연 패널을 되돌리지 않게 location.key 변화만 본다.
  useEffect(() => {
    if (location.key === lastLocationKeyRef.current) return;
    lastLocationKeyRef.current = location.key;
    if (navigationType === 'POP' && mobileFloating !== openPanel) {
      setOpenPanel(mobileFloating);
    }
  }, [location.key, navigationType, mobileFloating, openPanel, setOpenPanel]);

  // 클릭이 다 끝난 뒤(setTimeout)에도 패널이 여전히 열려 있을 때만 닫는다 — 같은 클릭의 다른
  // 기록 변경(건물 선택 등)은 useMobileFloatingPanelClose가 먼저 흡수해 이땐 이미 닫혀 있다.
  useEffect(() => {
    if (openPanel === null) return undefined;
    function handleDocumentClick(event: MouseEvent) {
      if (!(event.target instanceof Element)) return;
      const target = event.target;
      if (rootRef.current?.contains(target)) return;
      if (map?.getTargetElement()?.contains(target)) return;
      if (target.closest('[data-m-panel-self-close]')) return;
      window.setTimeout(() => {
        if (useFloatingPanelStore.getState().openPanel === null) return;
        navigate(-1);
      }, 0);
    }
    document.addEventListener('click', handleDocumentClick);
    return () => document.removeEventListener('click', handleDocumentClick);
  }, [openPanel, map, navigate]);

  function handleToggle(panel: FloatingPanelId) {
    if (openPanel === panel) {
      navigate(-1);
      return;
    }
    const isSwitching = openPanel !== null || isSearchOpen;
    togglePanel(panel);
    pushMobileLocationState(
      navigate,
      location,
      { mobileFloating: panel, mobileSearchOpen: undefined },
      { replace: isSwitching },
    );
  }

  return (
    <div ref={rootRef} className="absolute right-m-inset z-20" style={{ top: mobileTopInsetPx }}>
      <div className="relative flex flex-col border border-border-strong bg-surface">
        {isLayersOpen && (
          <FloatPanel className="absolute top-0 right-full mr-2 overflow-y-auto" style={floatPanelStyle}>
            <LayerPanelList />
          </FloatPanel>
        )}
        {isFavoritesOpen && isAuthenticated && (
          <FloatPanel className="absolute top-0 right-full mr-2 overflow-y-auto" style={floatPanelStyle}>
            <FavoritesPanelContent isOpen={isFavoritesOpen} onSelectBuilding={onSelectBuilding} />
          </FloatPanel>
        )}
        <button
          type="button"
          aria-expanded={isLayersOpen}
          aria-label="레이어 목록 열기"
          onClick={() => handleToggle('layers')}
          className={cn(buttonClassName, isLayersOpen ? 'bg-foreground text-surface' : 'text-foreground')}
        >
          <FontAwesomeIcon icon={faLayerGroup} className="h-[18px] w-[18px]" aria-hidden="true" />
        </button>

        {isAuthenticated
          ? (
              <button
                type="button"
                aria-expanded={isFavoritesOpen}
                aria-label="내 건물 폴더 열기"
                onClick={() => handleToggle('favorites')}
                className={cn(
                  buttonClassName,
                  'border-t border-border-strong',
                  isFavoritesOpen ? 'bg-foreground text-surface' : 'text-foreground',
                )}
              >
                <FontAwesomeIcon icon={faStar} className="h-[18px] w-[18px]" aria-hidden="true" />
              </button>
            )
          : (
              <Link
                to={buildLoginPath(location)}
                aria-label="내 건물 폴더 열기"
                replace={openPanel !== null || isSearchOpen}
                onClick={() => { if (openPanel !== null) setOpenPanel(null); }}
                className={cn(buttonClassName, 'border-t border-border-strong text-foreground')}
              >
                <FontAwesomeIcon icon={faStar} className="h-[18px] w-[18px]" aria-hidden="true" />
              </Link>
            )}
      </div>
    </div>
  );
}
