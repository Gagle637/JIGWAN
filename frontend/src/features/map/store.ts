import type { Coordinate } from 'ol/coordinate';
import { fromLonLat } from 'ol/proj';
import { create } from 'zustand';

interface MapViewState {
  center: Coordinate;
  zoom: number;
  setView: (center: Coordinate, zoom: number) => void;
}

const daejeonCenter: Coordinate = [127.385, 36.35];
const defaultZoom = 12;

export const useMapViewStore = create<MapViewState>((set) => ({
  center: fromLonLat(daejeonCenter),
  zoom: defaultZoom,
  setView: (center, zoom) => set({ center, zoom }),
}));

interface LayerPanelState {
  isOpen: boolean;
  togglePanel: () => void;
  overrides: Record<string, boolean>;
  setVisible: (slug: string, visible: boolean) => void;
}

export const useLayerPanelStore = create<LayerPanelState>((set) => ({
  isOpen: false,
  togglePanel: () => set((state) => ({ isOpen: !state.isOpen })),
  overrides: {},
  setVisible: (slug, visible) =>
    set((state) => ({ overrides: { ...state.overrides, [slug]: visible } })),
}));

export function useLayerVisible(slug: string, defaultVisible: boolean): boolean {
  return useLayerPanelStore((state) => state.overrides[slug] ?? defaultVisible);
}
