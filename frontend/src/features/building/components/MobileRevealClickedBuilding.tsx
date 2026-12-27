import { useEffect, useRef } from 'react';

import { getMobileRevealPadding, mobileTopInsetPx } from '@/features/building/panelLayout';
import { getMobileRevealBottomPaddingPx, panMapToGeometry } from '@/features/building/panMapWithoutZoom';
import { useInsightQuery } from '@/features/building/queries';
import { useBuildingSelection } from '@/features/building/useBuildingSelection';
import { useMapInstance } from '@/features/map/mapContext';

interface MobileRevealClickedBuildingProps {
  sheetHeightPx: number;
  isPaddingReady: boolean;
}

export function MobileRevealClickedBuilding({ sheetHeightPx, isPaddingReady }: MobileRevealClickedBuildingProps) {
  const map = useMapInstance();
  const { buildingId, radius, wasSelectedByClick } = useBuildingSelection();
  const { data: insight, isPlaceholderData } = useInsightQuery(buildingId, radius);
  const revealedBuildingIdRef = useRef<number | null>(null);

  useEffect(() => {
    if (buildingId === null) revealedBuildingIdRef.current = null;
  }, [buildingId]);

  useEffect(() => {
    if (!map || buildingId === null || !wasSelectedByClick) return;
    if (!isPaddingReady || !insight || isPlaceholderData) return;
    if (revealedBuildingIdRef.current === buildingId) return;
    revealedBuildingIdRef.current = buildingId;
    const [top, right, minBottom, left] = getMobileRevealPadding(sheetHeightPx, mobileTopInsetPx);
    const bottom = getMobileRevealBottomPaddingPx(map, minBottom, sheetHeightPx);
    panMapToGeometry(map, insight.building.geometry, { padding: [top, right, bottom, left], mode: 'reveal' });
  }, [map, buildingId, wasSelectedByClick, isPaddingReady, insight, isPlaceholderData, sheetHeightPx]);

  return null;
}
