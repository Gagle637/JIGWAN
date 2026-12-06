import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

interface SessionStoreState {
  refreshToken: string | null;
  email: string | null;
  isRestoring: boolean;
  setRefreshToken: (refreshToken: string | null) => void;
  setEmail: (email: string | null) => void;
  finishRestoring: () => void;
}

const storageKey = 'jigwan-auth';

const safeLocalStorage = {
  getItem(name: string): string | null {
    try {
      return localStorage.getItem(name);
    } catch {
      return null;
    }
  },
  setItem(name: string, value: string): void {
    try {
      localStorage.setItem(name, value);
    } catch {
      // 저장소를 못 쓰는 환경(시크릿 모드 등)에서도 세션은 메모리로만 동작한다.
    }
  },
  removeItem(name: string): void {
    try {
      localStorage.removeItem(name);
    } catch {
      // ignore
    }
  },
};

interface PersistedSessionShape {
  state?: { refreshToken?: string | null };
}

function isPersistedSessionShape(value: unknown): value is PersistedSessionShape {
  return typeof value === 'object' && value !== null;
}

function hasPersistedRefreshToken(): boolean {
  try {
    const raw = localStorage.getItem(storageKey);
    if (!raw) return false;
    const parsed: unknown = JSON.parse(raw);
    return isPersistedSessionShape(parsed) && Boolean(parsed.state?.refreshToken);
  } catch {
    return false;
  }
}

export const useSessionStore = create<SessionStoreState>()(
  persist(
    (set) => ({
      refreshToken: null,
      email: null,
      isRestoring: hasPersistedRefreshToken(),
      setRefreshToken: (refreshToken) => set({ refreshToken }),
      setEmail: (email) => set({ email }),
      finishRestoring: () => set({ isRestoring: false }),
    }),
    {
      name: storageKey,
      storage: createJSONStorage(() => safeLocalStorage),
      partialize: (state) => ({ refreshToken: state.refreshToken }),
    },
  ),
);

let accessToken: string | null = null;

export function getAccessToken(): string | null {
  return accessToken;
}

export function getRefreshToken(): string | null {
  return useSessionStore.getState().refreshToken;
}

export function applyAccessToken(access: string): void {
  accessToken = access;
}

export function applyTokens(access: string, refresh: string): void {
  accessToken = access;
  useSessionStore.getState().setRefreshToken(refresh);
}

export function applyEmail(email: string): void {
  useSessionStore.getState().setEmail(email);
}

export function clearSession(): void {
  accessToken = null;
  useSessionStore.getState().setRefreshToken(null);
  useSessionStore.getState().setEmail(null);
}

export function finishRestoring(): void {
  useSessionStore.getState().finishRestoring();
}
