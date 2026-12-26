import { create } from 'zustand';

interface BuildingPanelState {
  isMinimized: boolean;
  setMinimized: (value: boolean) => void;
}

export const useBuildingPanelStore = create<BuildingPanelState>((set) => ({
  isMinimized: false,
  setMinimized: (value) => set({ isMinimized: value }),
}));
