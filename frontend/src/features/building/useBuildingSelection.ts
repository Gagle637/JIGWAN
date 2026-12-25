import { useCallback } from 'react';
import { useLocation, useSearchParams } from 'react-router-dom';

import { useSelectionOriginStore } from '@/stores/selectionOriginStore';
import type { Radius } from '@/types/insight';

function parseRadius(value: string | null): Radius {
  return value === '1000' ? 1000 : 500;
}

function parseBuildingId(value: string | null): number | null {
  if (value === null) return null;
  const parsed = Number(value);
  return Number.isInteger(parsed) && parsed > 0 ? parsed : null;
}

export function useBuildingSelection() {
  const [searchParams, setSearchParams] = useSearchParams();
  const location = useLocation();
  const wasSelectedByClick = useSelectionOriginStore((state) => state.wasSelectedByClick);
  const setWasSelectedByClick = useSelectionOriginStore((state) => state.setWasSelectedByClick);

  const buildingId = parseBuildingId(searchParams.get('b'));
  const radius = parseRadius(searchParams.get('r'));

  const selectFromMapClick = useCallback(
    (id: number) => {
      setWasSelectedByClick(true);
      setSearchParams((prev) => {
        const next = new URLSearchParams(prev);
        next.set('b', String(id));
        return next;
      });
    },
    [setSearchParams, setWasSelectedByClick],
  );

  const select = useCallback(
    (id: number) => {
      setWasSelectedByClick(false);
      if (searchParams.get('b') === String(id)) return;
      setSearchParams((prev) => {
        const next = new URLSearchParams(prev);
        next.set('b', String(id));
        return next;
      });
    },
    [searchParams, setSearchParams, setWasSelectedByClick],
  );

  const setRadius = useCallback(
    (nextRadius: Radius) => {
      setSearchParams(
        (prev) => {
          const next = new URLSearchParams(prev);
          next.set('r', String(nextRadius));
          return next;
        },
        // state를 안 넘기면 react-router가 null로 덮어써, 모바일에서 시트를 전체로 편 채
        // 반경을 바꾸면 location.state의 mobileSheetFull이 지워져 버린다 — 그대로 들고 간다.
        { replace: true, state: location.state },
      );
    },
    [setSearchParams, location.state],
  );

  const clear = useCallback(() => {
    setSearchParams((prev) => {
      const next = new URLSearchParams(prev);
      next.delete('b');
      return next;
    });
  }, [setSearchParams]);

  return { buildingId, radius, wasSelectedByClick, selectFromMapClick, select, setRadius, clear };
}
