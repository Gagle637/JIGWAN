import { useMemo } from 'react';

import { resolveActiveChangePeriod } from '@/features/building/changePeriodSelection';
import { useInsightQuery } from '@/features/building/queries';
import { useBuildingSelection } from '@/features/building/useBuildingSelection';
import { layerSlugs } from '@/features/map/layerSlugs';
import { useLayersQuery } from '@/features/map/queries';
import { useChangePeriodStore } from '@/stores/changePeriodStore';
import { useLayerVisible } from '@/stores/layerPanelStore';
import type { InsightChangePeriod } from '@/types/insight';
import type { MapLayer } from '@/types/layer';

export interface ChangeLegendData {
  periodsWithChange: InsightChangePeriod[];
  resolvedPeriod: InsightChangePeriod;
}

function selectChangeAreaLayerDef(layers: MapLayer[]) {
  return layers.find((layer) => layer.slug === layerSlugs.changeArea);
}

export function useChangeLegendPeriods(): ChangeLegendData | null {
  const { buildingId, radius } = useBuildingSelection();
  const { data: insight } = useInsightQuery(buildingId, radius);
  const { data: layerDef } = useLayersQuery(selectChangeAreaLayerDef);
  const isVisible = useLayerVisible(layerSlugs.changeArea, layerDef?.default_visible ?? false);
  const overridePeriod = useChangePeriodStore((state) => state.selectedPeriod);
  const periods = insight?.change?.periods;

  return useMemo(() => {
    if (buildingId === null || !isVisible || !periods) return null;
    const periodsWithChange = periods.filter((period) => period.area_count > 0);
    const resolvedPeriod = resolveActiveChangePeriod(periods, overridePeriod);
    if (periodsWithChange.length === 0 || !resolvedPeriod) return null;
    return { periodsWithChange, resolvedPeriod };
  }, [buildingId, isVisible, periods, overridePeriod]);
}
