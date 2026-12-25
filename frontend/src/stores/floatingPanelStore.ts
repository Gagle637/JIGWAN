import { create } from 'zustand';

type FloatingPanelId = 'layers' | 'favorites';

interface FloatingPanelState {
  openPanel: FloatingPanelId | null;
  togglePanel: (panel: FloatingPanelId) => void;
  setOpenPanel: (panel: FloatingPanelId | null) => void;
}

// 레이어·내 건물 패널이 서로 다른 기능(features/map·features/favorites)에 속해 직접 못
// 가져와 공용 스토어에 "지금 열린 패널 하나"를 둔다.
export const useFloatingPanelStore = create<FloatingPanelState>((set) => ({
  openPanel: null,
  togglePanel: (panel) => set((state) => ({ openPanel: state.openPanel === panel ? null : panel })),
  // togglePanel은 "같으면 끈다"는 조건부라 POP 동기화처럼 무조건 특정 값으로 맞출 땐 못 쓴다.
  setOpenPanel: (panel) => set({ openPanel: panel }),
}));
