import { create } from 'zustand';

import { useSessionStore } from '@/api/session';
import { useFloatingPanelStore } from '@/lib/floatingPanelStore';

export type FolderFilter = 'all' | 'unfiled' | number;

interface FavoritesStoreState {
  selectedFolderFilter: FolderFilter;
  setSelectedFolderFilter: (filter: FolderFilter) => void;
  reset: () => void;
}

export const useFavoritesStore = create<FavoritesStoreState>((set) => ({
  selectedFolderFilter: 'all',
  setSelectedFolderFilter: (filter) => set({ selectedFolderFilter: filter }),
  reset: () => {
    set({ selectedFolderFilter: 'all' });
    if (useFloatingPanelStore.getState().openPanel === 'favorites') {
      useFloatingPanelStore.getState().togglePanel('favorites');
    }
  },
}));

let previousRefreshToken = useSessionStore.getState().refreshToken;

// features/auth를 import하지 않고 features/auth/useSessionQuerySync.ts와 같은 신호(세션
// store의 refreshToken)를 직접 구독해 같은 justLoggedOut 판정을 미러링한다.
useSessionStore.subscribe((state) => {
  const justLoggedOut = previousRefreshToken !== null && state.refreshToken === null;
  previousRefreshToken = state.refreshToken;
  if (justLoggedOut) {
    useFavoritesStore.getState().reset();
  }
});
