import { create } from 'zustand';

import type { ChangeComparePeriod } from '@/types/insight';

interface ChangePeriodState {
  selectedPeriod: ChangeComparePeriod | null;
  setSelectedPeriod: (period: ChangeComparePeriod | null) => void;
}

export const useChangePeriodStore = create<ChangePeriodState>((set) => ({
  selectedPeriod: null,
  setSelectedPeriod: (period) => set({ selectedPeriod: period }),
}));
