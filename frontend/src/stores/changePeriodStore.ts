import { create } from 'zustand';

import type { ChangeComparePeriod } from '@/types/insight';

interface ChangePeriodState {
  selectedPeriod: ChangeComparePeriod;
  selectedAreaId: number | null;
  hoveredAreaId: number | null;
  cardOpenedLayers: string[];
  setSelectedPeriod: (period: ChangeComparePeriod) => void;
  setSelectedAreaId: (id: number | null) => void;
  setHoveredAreaId: (id: number | null) => void;
  addCardOpenedLayer: (slug: string) => void;
  removeCardOpenedLayer: (slug: string) => void;
  reset: () => void;
}

const defaultPeriod: ChangeComparePeriod = '1y';

export const useChangePeriodStore = create<ChangePeriodState>((set) => ({
  selectedPeriod: defaultPeriod,
  selectedAreaId: null,
  hoveredAreaId: null,
  cardOpenedLayers: [],
  setSelectedPeriod: (period) => set({ selectedPeriod: period }),
  setSelectedAreaId: (id) => set({ selectedAreaId: id }),
  setHoveredAreaId: (id) => set({ hoveredAreaId: id }),
  addCardOpenedLayer: (slug) =>
    set((state) => (
      state.cardOpenedLayers.includes(slug)
        ? state
        : { cardOpenedLayers: [...state.cardOpenedLayers, slug] }
    )),
  removeCardOpenedLayer: (slug) =>
    set((state) => ({ cardOpenedLayers: state.cardOpenedLayers.filter((item) => item !== slug) })),
  reset: () => set({
    selectedPeriod: defaultPeriod,
    selectedAreaId: null,
    hoveredAreaId: null,
    cardOpenedLayers: [],
  }),
}));
