import { useEffect, useRef } from 'react';

import { getPanPaddingWithPanel, panMaxZoomDefault } from '@/features/building/panelLayout';
import { useInsightQuery } from '@/features/building/queries';
import { useBuildingSelection } from '@/features/building/useBuildingSelection';
import { geoJsonFormat } from '@/features/map/layers/geoJsonFormat';
import { useMapInstance } from '@/features/map/mapContext';

interface MapPanOnSelectionProps {
  padding?: number[];
  suspendRefit?: boolean;
}

function fitKeyOf(buildingId: number, radius: number, padding: number[]): string {
  return `${buildingId}:${radius}:${padding.join(',')}`;
}

export function MapPanOnSelection({ padding, suspendRefit = false }: MapPanOnSelectionProps) {
  const map = useMapInstance();
  const { buildingId, radius, wasSelectedByClick } = useBuildingSelection();
  const { data: insight } = useInsightQuery(buildingId, radius);
  const settledBuildingIdRef = useRef<number | null>(null);
  // 마지막으로 실제 다시 맞춘 조건(건물·반경·padding)을 기억해, 그 조건이 그대로인 채
  // insight만 다시 오면(즐겨찾기 토글, 세션 복원 등) 다시 맞추지 않는다.
  const lastFittedKeyRef = useRef<string | null>(null);

  useEffect(() => {
    if (buildingId === null) {
      settledBuildingIdRef.current = null;
      lastFittedKeyRef.current = null;
    }
  }, [buildingId]);

  useEffect(() => {
    if (!map || !insight || buildingId === null) return;
    const effectivePadding = padding ?? getPanPaddingWithPanel();
    const key = fitKeyOf(buildingId, radius, effectivePadding);
    const isNewSelection = settledBuildingIdRef.current !== buildingId;

    if (isNewSelection) {
      settledBuildingIdRef.current = buildingId;
      if (wasSelectedByClick) {
        lastFittedKeyRef.current = key;
        return;
      }
    } else if (suspendRefit) {
      return;
    } else if (key === lastFittedKeyRef.current) {
      return;
    }

    lastFittedKeyRef.current = key;
    const geometry = geoJsonFormat.readGeometry(insight.radius_geometry, {
      dataProjection: 'EPSG:4326',
      featureProjection: 'EPSG:3857',
    });
    if (!geometry) return;
    map.getView().fit(geometry.getExtent(), {
      padding: effectivePadding,
      maxZoom: panMaxZoomDefault,
      duration: 300,
    });
  }, [map, insight, buildingId, radius, wasSelectedByClick, padding, suspendRefit]);

  return null;
}
