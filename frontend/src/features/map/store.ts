import type { Coordinate } from 'ol/coordinate';
import { fromLonLat } from 'ol/proj';
import { create } from 'zustand';

import type { ChangeComparePeriod } from '@/types/insight';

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

interface BeforeAfterSwipeState {
  isOpen: boolean;
  comparePeriod: ChangeComparePeriod | null;
  positionPct: number;
  open: (comparePeriod: ChangeComparePeriod, positionPct: number) => void;
  close: () => void;
  setComparePeriod: (comparePeriod: ChangeComparePeriod) => void;
  setPositionPct: (positionPct: number) => void;
}

export const useBeforeAfterSwipeStore = create<BeforeAfterSwipeState>((set) => ({
  isOpen: false,
  comparePeriod: null,
  positionPct: 50,
  open: (comparePeriod, positionPct) => set({ isOpen: true, comparePeriod, positionPct }),
  close: () => set({ isOpen: false, comparePeriod: null }),
  setComparePeriod: (comparePeriod) => set({ comparePeriod }),
  setPositionPct: (positionPct) =>
    set({ positionPct: Math.min(100, Math.max(0, positionPct)) }),
}));
