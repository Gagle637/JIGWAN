import { useEffect, useRef } from 'react';

import { panMapToGeometry } from '@/features/building/panMapWithoutZoom';
import { useInsightQuery } from '@/features/building/queries';
import { useBuildingSelection } from '@/features/building/useBuildingSelection';
import { useMapInstance } from '@/features/map/mapContext';

interface MobileRevealClickedBuildingProps {
  padding: number[];
  isPaddingReady: boolean;
}

export function MobileRevealClickedBuilding({ padding, isPaddingReady }: MobileRevealClickedBuildingProps) {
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
    panMapToGeometry(map, insight.building.geometry, { padding, mode: 'reveal' });
  }, [map, buildingId, wasSelectedByClick, isPaddingReady, insight, isPlaceholderData, padding]);

  return null;
}
