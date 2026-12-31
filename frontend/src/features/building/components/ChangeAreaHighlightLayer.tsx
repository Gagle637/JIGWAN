import { useMemo } from 'react';

import { useInsightQuery } from '@/features/building/queries';
import { useBuildingSelection } from '@/features/building/useBuildingSelection';
import { changeAreaHoverStyle, changeAreaSelectedStyle } from '@/features/map/layers/mapStyle';
import { changeAreaHoverZIndex, changeAreaSelectedZIndex } from '@/features/map/layers/zIndex';
import { useGeoJsonLayer } from '@/features/map/useGeoJsonLayer';
import { useChangePeriodStore } from '@/stores/changePeriodStore';

export function ChangeAreaHighlightLayer() {
  const { buildingId, radius } = useBuildingSelection();
  const { data: insight } = useInsightQuery(buildingId, radius);
  const selectedPeriod = useChangePeriodStore((state) => state.selectedPeriod);
  const selectedAreaId = useChangePeriodStore((state) => state.selectedAreaId);
  const hoveredAreaId = useChangePeriodStore((state) => state.hoveredAreaId);
  const areas = useMemo(
    () => insight?.change?.periods.find((period) => period.period === selectedPeriod)?.areas ?? [],
    [insight, selectedPeriod],
  );

  const selectedGeometries = useMemo(
    () => areas.filter((area) => area.id === selectedAreaId).map((area) => area.geometry),
    [areas, selectedAreaId],
  );
  const hoveredGeometries = useMemo(
    () => areas.filter((area) => area.id === hoveredAreaId).map((area) => area.geometry),
    [areas, hoveredAreaId],
  );

  useGeoJsonLayer(selectedGeometries, { zIndex: changeAreaSelectedZIndex, style: changeAreaSelectedStyle });
  useGeoJsonLayer(hoveredGeometries, { zIndex: changeAreaHoverZIndex, style: changeAreaHoverStyle });

  return null;
}
