import { create } from 'zustand';

import type { ChangeComparePeriod } from '@/types/insight';

interface BeforeAfterSwipeState {
  isOpen: boolean;
  comparePeriod: ChangeComparePeriod | null;
  positionPct: number;
  // 비교를 켜기 직전의 위성 영상(최신 1장) 레이어 표시 여부 — 시트의 "비교 끄기"로 끌 때
  // 그 상태로 되돌린다(레이어 목록 체크 해제는 이 값과 상관없이 항상 끈다).
  layerVisibleBeforeOpen: boolean;
  open: (comparePeriod: ChangeComparePeriod, positionPct: number, layerVisibleBeforeOpen: boolean) => void;
  close: () => void;
  setComparePeriod: (comparePeriod: ChangeComparePeriod) => void;
  setPositionPct: (positionPct: number) => void;
}

export const useBeforeAfterSwipeStore = create<BeforeAfterSwipeState>((set) => ({
  isOpen: false,
  comparePeriod: null,
  positionPct: 50,
  layerVisibleBeforeOpen: false,
  open: (comparePeriod, positionPct, layerVisibleBeforeOpen) =>
    set({ isOpen: true, comparePeriod, positionPct, layerVisibleBeforeOpen }),
  close: () => set({ isOpen: false, comparePeriod: null }),
  setComparePeriod: (comparePeriod) => set({ comparePeriod }),
  setPositionPct: (positionPct) =>
    set({ positionPct: Math.min(100, Math.max(0, positionPct)) }),
}));
