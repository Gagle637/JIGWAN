import { create } from 'zustand';

type FloatingPanelId = 'layers' | 'favorites';

interface FloatingPanelState {
  openPanel: FloatingPanelId | null;
  togglePanel: (panel: FloatingPanelId) => void;
}

// 레이어 패널과 내 건물 패널이 features/map·features/favorites로 서로 다른 기능에 속해
// 있어 서로 import할 수 없다 — 둘 다 import할 수 있는 lib에 "지금 열린 패널 하나"를 두고
// 패널을 열 때 다른 쪽을 닫는다.
export const useFloatingPanelStore = create<FloatingPanelState>((set) => ({
  openPanel: null,
  togglePanel: (panel) => set((state) => ({ openPanel: state.openPanel === panel ? null : panel })),
}));
