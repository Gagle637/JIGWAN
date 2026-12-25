import { useMutation } from '@tanstack/react-query';

import { apiFetch } from '@/api/fetch';
import { applyEmail, applyTokens, clearSession, getRefreshToken } from '@/api/session';
import type {
  LoginRequest,
  LoginResponse,
  MeResponse,
  PasswordResetConfirmBody,
  PasswordResetRequestBody,
  RegisterRequest,
  RegisterResponse,
} from '@/types/auth';

export function useRegisterMutation() {
  return useMutation({
    mutationFn: (body: RegisterRequest) =>
      apiFetch<RegisterResponse>('/api/auth/register', { method: 'POST', json: body }),
    meta: { blocking: true },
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
    meta: { blocking: true },
  });
}

export function useLogout() {
  return () => {
    const refreshToken = getRefreshToken();
    clearSession();
    if (refreshToken) {
      void apiFetch<void>('/api/auth/logout', { method: 'POST', json: { refresh: refreshToken } })
        .catch(() => undefined);
    }
  };
}

export function useDeleteAccountMutation() {
  return useMutation({
    mutationFn: () => apiFetch<void>('/api/auth/me', { method: 'DELETE' }),
  });
}

export function useRequestPasswordResetMutation() {
  return useMutation({
    mutationFn: (body: PasswordResetRequestBody) =>
      apiFetch<void>('/api/auth/password-reset', { method: 'POST', json: body }),
    meta: { blocking: true },
  });
}

export function useConfirmPasswordResetMutation() {
  return useMutation({
    mutationFn: (body: PasswordResetConfirmBody) =>
      apiFetch<void>('/api/auth/password-reset/confirm', { method: 'POST', json: body }),
    meta: { blocking: true },
  });
}
