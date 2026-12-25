import type { ReactNode, RefObject } from 'react';

import { MobileBuildingSheet } from '@/features/building/components/BuildingPanel/MobileBuildingSheet';

import { MobileSearchBar } from './MobileSearchBar';
import { MobileSideButtons } from './MobileSideButtons';

interface MobileMapOverlayProps {
  searchInputRef: RefObject<HTMLInputElement | null>;
  reportListSlot: ReactNode;
  onSelectBuilding: (buildingId: number) => void;
  onSheetHeightChange: (heightPx: number) => void;
}

export function MobileMapOverlay({
  searchInputRef,
  reportListSlot,
  onSelectBuilding,
  onSheetHeightChange,
}: MobileMapOverlayProps) {
  return (
    <>
      <div className="absolute inset-x-m-inset top-m-inset z-30">
        <MobileSearchBar searchInputRef={searchInputRef} />
      </div>
      <MobileSideButtons onSelectBuilding={onSelectBuilding} />
      <MobileBuildingSheet reportListSlot={reportListSlot} onHeightChange={onSheetHeightChange} />
    </>
  );
}
