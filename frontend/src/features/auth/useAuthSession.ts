import { useSessionStore } from '@/api/session';

export function useIsAuthenticated(): boolean {
  return useSessionStore((state) => state.refreshToken !== null);
}

export function useAuthEmail(): string | null {
  return useSessionStore((state) => state.email);
}

export function useIsRestoringSession(): boolean {
  return useSessionStore((state) => state.isRestoring);
}
