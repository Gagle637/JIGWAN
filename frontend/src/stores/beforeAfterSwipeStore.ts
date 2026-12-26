import { create } from 'zustand';

interface BeforeAfterSwipeState {
  selectedYear: number | null;
  positionPct: number | null;
  setSelectedYear: (selectedYear: number | null) => void;
  setPositionPct: (positionPct: number | null) => void;
}

export const useBeforeAfterSwipeStore = create<BeforeAfterSwipeState>((set) => ({
  selectedYear: null,
  positionPct: null,
  setSelectedYear: (selectedYear) => set({ selectedYear }),
  setPositionPct: (positionPct) =>
    set({ positionPct: positionPct === null ? null : Math.min(100, Math.max(0, positionPct)) }),
}));
