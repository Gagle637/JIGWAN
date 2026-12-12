import { create } from 'zustand';

interface SelectionOriginState {
  wasSelectedByClick: boolean;
  setWasSelectedByClick: (value: boolean) => void;
}

export const useSelectionOriginStore = create<SelectionOriginState>((set) => ({
  wasSelectedByClick: false,
  setWasSelectedByClick: (value) => set({ wasSelectedByClick: value }),
}));
