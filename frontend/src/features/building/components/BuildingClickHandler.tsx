import { useEffect } from 'react';
import type MapBrowserEvent from 'ol/MapBrowserEvent';
import { useNavigate } from 'react-router-dom';

import { useBuildingSelection } from '@/features/building/useBuildingSelection';
import { layerSlugs } from '@/features/map/layerSlugs';
import { useMapInstance } from '@/features/map/mapContext';
import { useIsMobile } from '@/lib/useIsMobile';
import { useFloatingPanelStore } from '@/stores/floatingPanelStore';

export function BuildingClickHandler() {
  const map = useMapInstance();
  const navigate = useNavigate();
  const isMobile = useIsMobile();
  const openPanel = useFloatingPanelStore((state) => state.openPanel);
  const { selectFromMapClick } = useBuildingSelection();

  useEffect(() => {
    if (!map) return;

    const handleClick = (event: MapBrowserEvent) => {
      const feature = map.forEachFeatureAtPixel(event.pixel, (found) => found, {
        layerFilter: (layer) => layer.get('slug') === layerSlugs.buildingFootprint,
      });
      const id = feature?.get('id');
      if (typeof id === 'number') {
        selectFromMapClick(id);
        return;
      }
      // 빈 곳을 눌렀을 때 패널이 열려 있으면(모바일) 패널만 닫는다 — 건물 선택과 달리
      // 기록을 바꾸는 게 아니라 그냥 뒤로 가기다.
      if (isMobile && openPanel !== null) {
        navigate(-1);
      }
    };

    map.on('singleclick', handleClick);
    return () => {
      map.un('singleclick', handleClick);
    };
  }, [map, selectFromMapClick, isMobile, openPanel, navigate]);

  return null;
}
