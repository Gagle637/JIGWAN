import { create } from 'zustand';

import { onLoggedOut } from '@/api/session';

export type ToastTone = 'success' | 'error';

export interface ToastItem {
  key: string;
  message: string;
  tone: ToastTone;
  actionLabel?: string;
  onAction?: () => void;
}

interface ToastStoreState {
  toasts: ToastItem[];
  push: (toast: ToastItem) => void;
  dismiss: (key: string) => void;
  reset: () => void;
}

export const useToastStore = create<ToastStoreState>((set, get) => ({
  toasts: [],
  // report:{id} 같은 키로 같은 알림이 StrictMode의 effect 중복 실행으로 두 번 뜨는 것을 막는다.
  push: (toast) => {
    if (get().toasts.some((item) => item.key === toast.key)) return;
    set((state) => ({ toasts: [...state.toasts, toast] }));
  },
  dismiss: (key) => set((state) => ({ toasts: state.toasts.filter((item) => item.key !== key) })),
  reset: () => set({ toasts: [] }),
}));

onLoggedOut(() => {
  useToastStore.getState().reset();
});
