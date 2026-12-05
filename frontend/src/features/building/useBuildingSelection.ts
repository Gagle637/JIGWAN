import { useCallback } from 'react';
import { useSearchParams } from 'react-router-dom';
import { create } from 'zustand';

import type { Radius } from '@/types/insight';

interface SelectionOriginState {
  wasSelectedByClick: boolean;
  setWasSelectedByClick: (value: boolean) => void;
}

const useSelectionOriginStore = create<SelectionOriginState>((set) => ({
  wasSelectedByClick: false,
  setWasSelectedByClick: (value) => set({ wasSelectedByClick: value }),
}));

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
        { replace: true },
      );
    },
    [setSearchParams],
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
