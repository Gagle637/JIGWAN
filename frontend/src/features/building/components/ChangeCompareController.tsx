import { useEffect, useRef } from 'react';

import { useInsightQuery } from '@/features/building/queries';
import { useBuildingSelection } from '@/features/building/useBuildingSelection';
import { layerSlugs } from '@/features/map/layerSlugs';
import { useLayersQuery } from '@/features/map/queries';
import { useChangePeriodStore } from '@/stores/changePeriodStore';
import { useLayerPanelStore, useLayerVisible } from '@/stores/layerPanelStore';
import type { MapLayer } from '@/types/layer';

function selectBeforeAfterLayerDef(layers: MapLayer[]) {
  return layers.find((layer) => layer.slug === layerSlugs.beforeAfter);
}

function selectChangeAreaLayerDef(layers: MapLayer[]) {
  return layers.find((layer) => layer.slug === layerSlugs.changeArea);
}

export function ChangeCompareController() {
  const { buildingId, radius } = useBuildingSelection();
  const { data: insight } = useInsightQuery(buildingId, radius);
  const { data: beforeAfterLayerDef } = useLayersQuery(selectBeforeAfterLayerDef);
  const isBeforeAfterVisible = useLayerVisible(layerSlugs.beforeAfter, beforeAfterLayerDef?.default_visible ?? false);
  const { data: changeAreaLayerDef } = useLayersQuery(selectChangeAreaLayerDef);
  const isChangeAreaVisible = useLayerVisible(layerSlugs.changeArea, changeAreaLayerDef?.default_visible ?? false);
  const setLayerVisible = useLayerPanelStore((state) => state.setVisible);
  const selectedPeriod = useChangePeriodStore((state) => state.selectedPeriod);
  const selectedAreaId = useChangePeriodStore((state) => state.selectedAreaId);
  const setSelectedAreaId = useChangePeriodStore((state) => state.setSelectedAreaId);
  const removeCardOpenedLayer = useChangePeriodStore((state) => state.removeCardOpenedLayer);
  const reset = useChangePeriodStore((state) => state.reset);
  const previousBuildingIdRef = useRef(buildingId);

  useEffect(() => {
    if (previousBuildingIdRef.current === buildingId) return;
    previousBuildingIdRef.current = buildingId;
    const { cardOpenedLayers } = useChangePeriodStore.getState();
    cardOpenedLayers.forEach((slug) => setLayerVisible(slug, false));
    reset();
  }, [buildingId, setLayerVisible, reset]);

  useEffect(() => {
    if (isBeforeAfterVisible) return;
    removeCardOpenedLayer(layerSlugs.beforeAfter);
  }, [isBeforeAfterVisible, removeCardOpenedLayer]);

  useEffect(() => {
    if (isChangeAreaVisible) return;
    removeCardOpenedLayer(layerSlugs.changeArea);
  }, [isChangeAreaVisible, removeCardOpenedLayer]);

  useEffect(() => {
    if (selectedAreaId === null) return;
    const topAreaIds = insight?.change?.periods
      .find((period) => period.period === selectedPeriod)?.areas.slice(0, 3).map((area) => area.id) ?? [];
    if (!topAreaIds.includes(selectedAreaId)) setSelectedAreaId(null);
  }, [insight, selectedPeriod, selectedAreaId, setSelectedAreaId]);

  return null;
}
