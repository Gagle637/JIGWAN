import { useEffect, useState } from 'react';
import { transformExtent } from 'ol/proj';

import { useMapInstance } from '@/features/map/mapContext';

const debounceMs = 300;
const bboxPrecision = 1_000_000;

// 화면 가장자리 건물이 빠지지 않게 바깥쪽으로 반올림한다(min은 내림, max는 올림).
function roundOutward([minx, miny, maxx, maxy]: number[]): string {
  const floor = (value: number) => Math.floor(value * bboxPrecision) / bboxPrecision;
  const ceil = (value: number) => Math.ceil(value * bboxPrecision) / bboxPrecision;
  return `${floor(minx)},${floor(miny)},${ceil(maxx)},${ceil(maxy)}`;
}

export function useDebouncedMapBbox(): string | null {
  const map = useMapInstance();
  const [bbox, setBbox] = useState<string | null>(null);

  useEffect(() => {
    if (!map) return;

    let timeoutId: ReturnType<typeof setTimeout> | undefined;

    const updateBbox = () => {
      const view = map.getView();
      const size = map.getSize();
      if (!size) return;
      const extent = view.calculateExtent(size);
      const lonLatExtent = transformExtent(extent, 'EPSG:3857', 'EPSG:4326');
      setBbox(roundOutward(lonLatExtent));
    };

    const handleMoveEnd = () => {
      if (timeoutId) clearTimeout(timeoutId);
      timeoutId = setTimeout(updateBbox, debounceMs);
    };

    updateBbox();
    map.on('moveend', handleMoveEnd);

    return () => {
      if (timeoutId) clearTimeout(timeoutId);
      map.un('moveend', handleMoveEnd);
    };
  }, [map]);

  return bbox;
}
