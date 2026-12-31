import { useMemo } from 'react';

import { resolveActiveChangePeriod } from '@/features/building/changePeriodSelection';
import { useInsightQuery } from '@/features/building/queries';
import { useBuildingSelection } from '@/features/building/useBuildingSelection';
import { changeAreaCompareStyle, changeAreaStyle } from '@/features/map/layers/mapStyle';
import { selectionZIndexBase } from '@/features/map/layers/zIndex';
import { layerSlugs } from '@/features/map/layerSlugs';
import { useLayersQuery } from '@/features/map/queries';
import { useGeoJsonLayer } from '@/features/map/useGeoJsonLayer';
import { useChangePeriodStore } from '@/stores/changePeriodStore';
import { useLayerVisible } from '@/stores/layerPanelStore';
import type { MapLayer } from '@/types/layer';

function selectChangeAreaLayerDef(layers: MapLayer[]) {
  return layers.find((layer) => layer.slug === layerSlugs.changeArea);
}

function selectBeforeAfterLayerDef(layers: MapLayer[]) {
  return layers.find((layer) => layer.slug === layerSlugs.beforeAfter);
}

export function ChangeAreasLayer() {
  const { buildingId, radius } = useBuildingSelection();
  const { data: insight } = useInsightQuery(buildingId, radius);
  const { data: layerDef } = useLayersQuery(selectChangeAreaLayerDef);
  const visible = useLayerVisible(layerSlugs.changeArea, layerDef?.default_visible ?? false);
  const { data: beforeAfterLayerDef } = useLayersQuery(selectBeforeAfterLayerDef);
  const isComparing = useLayerVisible(layerSlugs.beforeAfter, beforeAfterLayerDef?.default_visible ?? false);
  const overridePeriod = useChangePeriodStore((state) => state.selectedPeriod);
  const resolvedPeriod = useMemo(
    () => resolveActiveChangePeriod(insight?.change?.periods, overridePeriod),
    [insight, overridePeriod],
  );
  const areas = visible ? resolvedPeriod?.areas : undefined;
  const geometries = useMemo(() => areas?.map((area) => area.geometry) ?? null, [areas]);

  useGeoJsonLayer(geometries, {
    zIndex: selectionZIndexBase + 2,
    style: isComparing ? changeAreaCompareStyle : changeAreaStyle,
    attributions: layerDef?.attribution ?? undefined,
  });

  return null;
}
