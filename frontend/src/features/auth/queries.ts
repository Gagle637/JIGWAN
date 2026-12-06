import { useMutation } from '@tanstack/react-query';

import { apiFetch } from '@/api/fetch';
import { applyEmail, applyTokens, clearSession } from '@/api/session';
import type {
  LoginRequest,
  LoginResponse,
  MeResponse,
  RegisterRequest,
  RegisterResponse,
} from '@/types/auth';

export function useRegisterMutation() {
  return useMutation({
    mutationFn: (body: RegisterRequest) =>
      apiFetch<RegisterResponse>('/api/auth/register', { method: 'POST', json: body }),
  });
}

export function useLoginMutation() {
  return useMutation({
    mutationFn: (body: LoginRequest) =>
      apiFetch<LoginResponse>('/api/auth/login', { method: 'POST', json: body }),
    onSuccess: async ({ access, refresh }) => {
      applyTokens(access, refresh);
      const me = await apiFetch<MeResponse>('/api/auth/me');
      applyEmail(me.email);
    },
  });
}

export function useLogout() {
  return () => clearSession();
}

export function useDeleteAccountMutation() {
  return useMutation({
    mutationFn: () => apiFetch<void>('/api/auth/me', { method: 'DELETE' }),
  });
}
