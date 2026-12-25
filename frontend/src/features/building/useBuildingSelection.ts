import { useCallback } from 'react';
import { useLocation, useSearchParams } from 'react-router-dom';

import { useIsMobile } from '@/lib/useIsMobile';
import { useSelectionOriginStore } from '@/stores/selectionOriginStore';
import { useMobileFloatingPanelClose } from '@/stores/useMobileFloatingPanelClose';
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
  const isMobile = useIsMobile();
  const { absorb } = useMobileFloatingPanelClose();
  const wasSelectedByClick = useSelectionOriginStore((state) => state.wasSelectedByClick);
  const setWasSelectedByClick = useSelectionOriginStore((state) => state.setWasSelectedByClick);

  const buildingId = parseBuildingId(searchParams.get('b'));
  const radius = parseRadius(searchParams.get('r'));

  const selectFromMapClick = useCallback(
    (id: number) => {
      setWasSelectedByClick(true);
      setSearchParams(
        (prev) => {
          const next = new URLSearchParams(prev);
          next.set('b', String(id));
          return next;
        },
        // 패널이 열린 채 고르면(모바일) 그 칸을 패널 없는 상태로 바꿔 끼운다 — 아니면 push돼 쌓인다.
        isMobile ? absorb() : { state: location.state },
      );
    },
    [absorb, isMobile, location.state, setSearchParams, setWasSelectedByClick],
  );

  const select = useCallback(
    (id: number) => {
      setWasSelectedByClick(false);
      if (searchParams.get('b') === String(id)) return;
      setSearchParams(
        (prev) => {
          const next = new URLSearchParams(prev);
          next.set('b', String(id));
          return next;
        },
        isMobile ? absorb() : { state: location.state },
      );
    },
    [absorb, isMobile, location.state, searchParams, setSearchParams, setWasSelectedByClick],
  );

  const setRadius = useCallback(
    (nextRadius: Radius) => {
      setSearchParams(
        (prev) => {
          const next = new URLSearchParams(prev);
          next.set('r', String(nextRadius));
          return next;
        },
        // 항상 replace — push하면 반경 버튼마다 기록이 쌓인다.
        isMobile ? absorb({}, { forceReplace: true }) : { replace: true, state: location.state },
      );
    },
    [absorb, isMobile, location.state, setSearchParams],
  );

  const clear = useCallback(() => {
    setSearchParams(
      (prev) => {
        const next = new URLSearchParams(prev);
        next.delete('b');
        return next;
      },
      isMobile ? absorb() : { state: location.state },
    );
  }, [absorb, isMobile, location.state, setSearchParams]);

  return { buildingId, radius, wasSelectedByClick, selectFromMapClick, select, setRadius, clear };
}
