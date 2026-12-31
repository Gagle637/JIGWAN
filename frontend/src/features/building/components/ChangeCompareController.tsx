import { useEffect, useRef } from 'react';

import { useBuildingSelection } from '@/features/building/useBuildingSelection';
import { useChangePeriodStore } from '@/stores/changePeriodStore';

export function ChangeCompareController() {
  const { buildingId } = useBuildingSelection();
  const setSelectedPeriod = useChangePeriodStore((state) => state.setSelectedPeriod);
  const previousBuildingIdRef = useRef(buildingId);

  useEffect(() => {
    if (previousBuildingIdRef.current === buildingId) return;
    previousBuildingIdRef.current = buildingId;
    setSelectedPeriod(null);
  }, [buildingId, setSelectedPeriod]);

  return null;
}
