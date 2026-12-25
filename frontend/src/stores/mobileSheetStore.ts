import { create } from 'zustand';

export type SheetRestingHeight = 'peek' | 'half';

interface MobileSheetState {
  restingHeight: SheetRestingHeight;
  setRestingHeight: (height: SheetRestingHeight) => void;
}

export const useMobileSheetStore = create<MobileSheetState>((set) => ({
  restingHeight: 'half',
  setRestingHeight: (height) => set({ restingHeight: height }),
}));
