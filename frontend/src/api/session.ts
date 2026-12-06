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

// features/auth·map·favorites가 모두 로그인 여부를 똑같이 판정해야 하는데, 그 기능들은
// 서로 import할 수 없다(지도 기반인 features/map만 예외). 이 둘은 api/ 계층(세션 상태
// 자체)에 두어 어떤 기능이든 가져다 쓸 수 있게 한다 — 다른 React 훅은 features/auth에 둔다.
export function useIsAuthenticated(): boolean {
  return useSessionStore((state) => state.refreshToken !== null);
}

export function useIsRestoringSession(): boolean {
  return useSessionStore((state) => state.isRestoring);
}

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

type LoggedOutListener = () => void;

const loggedOutListeners = new Set<LoggedOutListener>();
let previousRefreshTokenForLogout = useSessionStore.getState().refreshToken;

useSessionStore.subscribe((state) => {
  const justLoggedOut = previousRefreshTokenForLogout !== null && state.refreshToken === null;
  previousRefreshTokenForLogout = state.refreshToken;
  if (justLoggedOut) {
    for (const listener of loggedOutListeners) listener();
  }
});

// "방금 로그아웃됨"(버튼 로그아웃·refresh 실패 둘 다 refreshToken이 null로 바뀐다) 판정을
// 여기 한 곳에만 둔다 — features/auth·favorites가 각자 따로 구현하면 판정이 어긋날 수 있다.
export function onLoggedOut(listener: LoggedOutListener): () => void {
  loggedOutListeners.add(listener);
  return () => loggedOutListeners.delete(listener);
}
