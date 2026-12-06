import { useSessionStore } from '@/api/session';

export function useAuthEmail(): string | null {
  return useSessionStore((state) => state.email);
}
