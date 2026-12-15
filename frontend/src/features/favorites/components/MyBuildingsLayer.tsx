import { useEffect, useMemo } from 'react';
import { createEmpty, extend } from 'ol/extent';
import type Feature from 'ol/Feature';
import type MapBrowserEvent from 'ol/MapBrowserEvent';

import { useIsAuthenticated, useIsRestoringSession } from '@/api/session';
import { panMaxZoomDefault } from '@/features/building/panelLayout';
import { useMeBuildingsQuery } from '@/features/favorites/queries';
import { useDebouncedMapBbox } from '@/features/favorites/useDebouncedMapBbox';
import { MyBuildingsClusterLayer } from '@/features/map/layers/MyBuildingsClusterLayer';
import { MyBuildingsLayer as MyBuildingsOlLayer } from '@/features/map/layers/MyBuildingsLayer';
import { myBuildingsZIndex } from '@/features/map/layers/zIndex';
import { toOlMinZoom } from '@/features/map/layers/zoomRange';
import { layerSlugs } from '@/features/map/layerSlugs';
import { useMapInstance } from '@/features/map/mapContext';
import { useLayersQuery } from '@/features/map/queries';
import { useOlLayer } from '@/features/map/useOlLayer';
import { useFavoritesStore } from '@/stores/favoritesStore';
import { useLayerVisible } from '@/stores/layerPanelStore';
import type { MyBuildingFeatureCollection } from '@/types/favorite';
import type { MapLayer } from '@/types/layer';

const labelVisibleFromZoom = 16;
const clusterFitPadding = [40, 40, 40, 40];
const emptyFeatureCollection: MyBuildingFeatureCollection = { type: 'FeatureCollection', features: [] };

function selectMyBuildingsLayerDef(layers: MapLayer[]) {
  return layers.find((layer) => layer.slug === layerSlugs.myBuildings);
}

function selectBuildingFootprintLayerDef(layers: MapLayer[]) {
  return layers.find((layer) => layer.slug === layerSlugs.buildingFootprint);
}

export function MyBuildingsLayer() {
  const map = useMapInstance();
  const isAuthenticated = useIsAuthenticated();
  const isRestoring = useIsRestoringSession();
  const { data: layerDef } = useLayersQuery(selectMyBuildingsLayerDef);
  const { data: buildingFootprintLayerDef } = useLayersQuery(selectBuildingFootprintLayerDef);
  const visible = useLayerVisible(layerSlugs.myBuildings, layerDef?.default_visible ?? false);
  const bbox = useDebouncedMapBbox();
  const folderFilter = useFavoritesStore((state) => state.selectedFolderFilter);

  const { data } = useMeBuildingsQuery({
    bbox,
    folderFilter,
    enabled: isAuthenticated && !isRestoring && visible,
  });

  const labelMaxResolution = useMemo(
    () => map?.getView().getResolutionForZoom(labelVisibleFromZoom) ?? 0,
    [map],
  );
  // 건물 폴리곤이 보이기 시작하는 줌과 맞춘다 — 그 줌보다 확대하면 내 건물도 폴리곤으로,
  // 축소하면 클러스터로 바뀐다.
  const switchZoom = toOlMinZoom(buildingFootprintLayerDef?.min_zoom ?? null);

  // building_footprint 레이어 정의가 로딩되기 전엔 전환 줌을 몰라 두 레이어 다 안 만든다
  // (BuildingLayer.tsx와 같은 패턴) — 둘 다 안 보이거나 둘 다 보이는 구간이 생기지 않게.
  const polygonLayer = useMemo(
    () =>
      buildingFootprintLayerDef
        ? new MyBuildingsOlLayer({ zIndex: myBuildingsZIndex, labelMaxResolution, minZoom: switchZoom })
        : null,
    [labelMaxResolution, switchZoom, buildingFootprintLayerDef],
  );
  const clusterLayer = useMemo(
    () =>
      polygonLayer
        ? new MyBuildingsClusterLayer({
            source: polygonLayer.getSource(),
            zIndex: myBuildingsZIndex,
            maxZoom: switchZoom,
          })
        : null,
    [polygonLayer, switchZoom],
  );

  const layers = useMemo(
    () => (polygonLayer && clusterLayer ? [polygonLayer, clusterLayer] : null),
    [polygonLayer, clusterLayer],
  );
  useOlLayer(layers);

  useEffect(() => {
    polygonLayer?.setFeatureCollection(visible ? data ?? emptyFeatureCollection : emptyFeatureCollection);
  }, [polygonLayer, visible, data]);

  useEffect(() => {
    if (!map || !clusterLayer) return;

    const handleClick = (event: MapBrowserEvent) => {
      const clusterFeature = map.forEachFeatureAtPixel(event.pixel, (found) => found, {
        layerFilter: (layer) => layer === clusterLayer,
      });
      const clusteredFeatures: Feature[] = clusterFeature?.get('features') ?? [];
      if (clusteredFeatures.length === 0) return;

      const extent = createEmpty();
      for (const feature of clusteredFeatures) {
        const geometry = feature.getGeometry();
        if (geometry) extend(extent, geometry.getExtent());
      }
      map.getView().fit(extent, { padding: clusterFitPadding, maxZoom: panMaxZoomDefault, duration: 300 });
    };

    map.on('singleclick', handleClick);
    return () => {
      map.un('singleclick', handleClick);
    };
  }, [map, clusterLayer]);

  return null;
}
