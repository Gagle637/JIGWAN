import { create } from 'zustand';

interface BeforeAfterSwipeState {
  selectedYear: number | null;
  selectedAfterYear: number | null;
  positionPct: number | null;
  setSelectedYear: (selectedYear: number | null) => void;
  setSelectedAfterYear: (selectedAfterYear: number | null) => void;
  setPositionPct: (positionPct: number | null) => void;
}

export const useBeforeAfterSwipeStore = create<BeforeAfterSwipeState>((set) => ({
  selectedYear: null,
  selectedAfterYear: null,
  positionPct: null,
  setSelectedYear: (selectedYear) => set({ selectedYear }),
  setSelectedAfterYear: (selectedAfterYear) => set({ selectedAfterYear }),
  setPositionPct: (positionPct) =>
    set({ positionPct: positionPct === null ? null : Math.min(100, Math.max(0, positionPct)) }),
}));
