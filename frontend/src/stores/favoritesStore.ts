import { create } from 'zustand';

import { onLoggedOut } from '@/api/session';
import { useFloatingPanelStore } from '@/stores/floatingPanelStore';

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

onLoggedOut(() => {
  useFavoritesStore.getState().reset();
});
