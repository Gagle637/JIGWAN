import { useEffect, useRef } from 'react';

import {
  getPanPaddingWithoutPanel,
  getPanPaddingWithPanel,
  panMaxZoomDefault,
} from '@/features/building/panelLayout';
import { useInsightQuery } from '@/features/building/queries';
import { useBuildingSelection } from '@/features/building/useBuildingSelection';
import { geoJsonFormat } from '@/features/map/layers/geoJsonFormat';
import { useMapInstance } from '@/features/map/mapContext';

interface MapPanOnSelectionProps {
  padding?: number[];
  suspendRefit?: boolean;
  isPaddingReady?: boolean;
  isMinimized?: boolean;
}

function fitKeyOf(buildingId: number, radius: number, padding: number[]): string {
  return `${buildingId}:${radius}:${padding.join(',')}`;
}

export function MapPanOnSelection({
  padding,
  suspendRefit = false,
  isPaddingReady = true,
  isMinimized = false,
}: MapPanOnSelectionProps) {
  const map = useMapInstance();
  const { buildingId, radius, wasSelectedByClick } = useBuildingSelection();
  const { data: insight, isPlaceholderData } = useInsightQuery(buildingId, radius);
  const settledBuildingIdRef = useRef<number | null>(null);
  // 접기·펼치기만으로 다시 맞추지 않도록 isMinimized는 deps에 안 넣고 ref로 읽는다.
  const isMinimizedRef = useRef(isMinimized);
  isMinimizedRef.current = isMinimized;
  // 클릭으로 고른 건물인지 — 그 반경이 그대로인 한, padding이 바뀌어도(시트 높이 변화 등)
  // 다시 맞추지 않는다(명세 12-4: 지도 클릭 선택은 다시 맞추지 않음).
  const settledByClickRef = useRef(false);
  const settledRadiusRef = useRef<number | null>(null);
  // 마지막으로 실제 다시 맞춘 조건(건물·반경·padding)을 기억해, 그 조건이 그대로인 채
  // insight만 다시 오면(즐겨찾기 토글, 세션 복원 등) 다시 맞추지 않는다.
  const lastFittedKeyRef = useRef<string | null>(null);

  useEffect(() => {
    if (buildingId === null) {
      settledBuildingIdRef.current = null;
      settledByClickRef.current = false;
      settledRadiusRef.current = null;
      lastFittedKeyRef.current = null;
    }
  }, [buildingId]);

  useEffect(() => {
    if (!map || !insight || buildingId === null) return;
    // 반경을 막 바꾼 직후에는 insight가 이전 반경의 placeholderData를 잠깐 돌려준다 — 그
    // 임시 도형으로 fit하거나 키를 기록하면, 진짜 반경 데이터가 와도 키가 같아 보여 fit을
    // 건너뛴다. 진짜 데이터가 올 때까지 기다린다.
    if (isPlaceholderData) return;
    const effectivePadding = padding ?? getPanPaddingWithPanel();
    const key = fitKeyOf(buildingId, radius, effectivePadding);
    const isNewSelection = settledBuildingIdRef.current !== buildingId;

    if (isNewSelection) {
      if (wasSelectedByClick) {
        settledBuildingIdRef.current = buildingId;
        settledByClickRef.current = true;
        settledRadiusRef.current = radius;
        lastFittedKeyRef.current = key;
        return;
      }
      // 아직 시트 높이가 padding에 반영되기 전이면 settledBuildingIdRef를 커밋하지 않는다 —
      // 그래야 padding이 준비된 다음 렌더에서도 여전히 새 선택으로 보여 그때 한 번만 맞춘다.
      if (!isPaddingReady) return;
      settledBuildingIdRef.current = buildingId;
      settledByClickRef.current = false;
    } else if (settledByClickRef.current && radius === settledRadiusRef.current) {
      lastFittedKeyRef.current = key;
      return;
    } else if (suspendRefit) {
      return;
    } else if (key === lastFittedKeyRef.current) {
      return;
    }

    settledRadiusRef.current = radius;
    lastFittedKeyRef.current = key;
    const geometry = geoJsonFormat.readGeometry(insight.radius_geometry, {
      dataProjection: 'EPSG:4326',
      featureProjection: 'EPSG:3857',
    });
    if (!geometry) return;
    const fitPadding = padding
      ?? (isMinimizedRef.current ? getPanPaddingWithoutPanel() : getPanPaddingWithPanel());
    map.getView().fit(geometry.getExtent(), {
      padding: fitPadding,
      maxZoom: panMaxZoomDefault,
      duration: 300,
    });
  }, [map, insight, buildingId, radius, wasSelectedByClick, padding, suspendRefit, isPaddingReady, isPlaceholderData]);

  return null;
}
