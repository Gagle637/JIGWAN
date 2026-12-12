import { create } from 'zustand';

interface LayerPanelState {
  overrides: Record<string, boolean>;
  setVisible: (slug: string, visible: boolean) => void;
}

export const useLayerPanelStore = create<LayerPanelState>((set) => ({
  overrides: {},
  setVisible: (slug, visible) =>
    set((state) => ({ overrides: { ...state.overrides, [slug]: visible } })),
}));

export function useLayerVisible(slug: string, defaultVisible: boolean): boolean {
  return useLayerPanelStore((state) => state.overrides[slug] ?? defaultVisible);
}
