import { useEffect, useMemo } from 'react';

import { useIsAuthenticated, useIsRestoringSession } from '@/api/session';
import { useMeBuildingsQuery } from '@/features/favorites/queries';
import { useDebouncedMapBbox } from '@/features/favorites/useDebouncedMapBbox';
import { MyBuildingsLayer as MyBuildingsOlLayer } from '@/features/map/layers/MyBuildingsLayer';
import { myBuildingsZIndex } from '@/features/map/layers/zIndex';
import { layerSlugs } from '@/features/map/layerSlugs';
import { useMapInstance } from '@/features/map/mapContext';
import { useLayersQuery } from '@/features/map/queries';
import { useOlLayer } from '@/features/map/useOlLayer';
import { useFavoritesStore } from '@/stores/favoritesStore';
import { useLayerVisible } from '@/stores/layerPanelStore';
import type { MyBuildingFeatureCollection } from '@/types/favorite';
import type { MapLayer } from '@/types/layer';

const labelVisibleFromZoom = 16;
const emptyFeatureCollection: MyBuildingFeatureCollection = { type: 'FeatureCollection', features: [] };

function selectMyBuildingsLayerDef(layers: MapLayer[]) {
  return layers.find((layer) => layer.slug === layerSlugs.myBuildings);
}

export function MyBuildingsLayer() {
  const map = useMapInstance();
  const isAuthenticated = useIsAuthenticated();
  const isRestoring = useIsRestoringSession();
  const { data: layerDef } = useLayersQuery(selectMyBuildingsLayerDef);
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

  const layer = useMemo(
    () => new MyBuildingsOlLayer({ zIndex: myBuildingsZIndex, labelMaxResolution }),
    [labelMaxResolution],
  );

  useOlLayer(layer);

  useEffect(() => {
    layer.setFeatureCollection(visible ? data ?? emptyFeatureCollection : emptyFeatureCollection);
  }, [layer, visible, data]);

  return null;
}
