import { create } from 'zustand';

import type { ChangeComparePeriod } from '@/types/insight';

interface BeforeAfterSwipeState {
  isOpen: boolean;
  comparePeriod: ChangeComparePeriod | null;
  positionPct: number;
  open: (comparePeriod: ChangeComparePeriod, positionPct: number) => void;
  close: () => void;
  setComparePeriod: (comparePeriod: ChangeComparePeriod) => void;
  setPositionPct: (positionPct: number) => void;
}

export const useBeforeAfterSwipeStore = create<BeforeAfterSwipeState>((set) => ({
  isOpen: false,
  comparePeriod: null,
  positionPct: 50,
  open: (comparePeriod, positionPct) => set({ isOpen: true, comparePeriod, positionPct }),
  close: () => set({ isOpen: false, comparePeriod: null }),
  setComparePeriod: (comparePeriod) => set({ comparePeriod }),
  setPositionPct: (positionPct) =>
    set({ positionPct: Math.min(100, Math.max(0, positionPct)) }),
}));
