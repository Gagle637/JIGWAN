import type { MeResponse, RefreshResponse } from '@/types/auth';

import {
  applyEmail,
  applyTokens,
  clearSession,
  finishRestoring,
  getAccessToken,
  getRefreshToken,
  rehydrateSession,
} from './session';

interface ApiErrorBody {
  code?: string;
  message?: string;
  fields?: Record<string, string[]>;
}

interface ApiFetchOptions {
  method?: string;
  json?: unknown;
  params?: Record<string, string | number | boolean | undefined>;
  signal?: AbortSignal;
}

export class ApiError extends Error {
  code: string;
  status: number;
  fields?: Record<string, string[]>;

  constructor(code: string, message: string, status: number, fields?: Record<string, string[]>) {
    super(message);
    this.name = 'ApiError';
    this.code = code;
    this.status = status;
    this.fields = fields;
  }
}

// 이 경로들은 401이 와도 갱신을 시도하지 않는다(refresh·logout은 재귀 호출이 되어버린다).
const authExcludedPaths = [
  '/api/auth/login',
  '/api/auth/register',
  '/api/auth/refresh',
  '/api/auth/logout',
];

function isAuthExcludedPath(path: string): boolean {
  return authExcludedPaths.some((excluded) => path.startsWith(excluded));
}

const refreshLockName = 'jigwan-token-refresh';

let refreshInFlight: Promise<string | null> | null = null;

async function refreshAccessToken(): Promise<string | null> {
  if (refreshInFlight) return refreshInFlight;
  refreshInFlight = (async () => {
    const runRefresh = async (): Promise<string | null> => {
      await rehydrateSession();
      const refreshToken = getRefreshToken();
      if (!refreshToken) return null;
      try {
        const { access, refresh } = await apiFetch<RefreshResponse>('/api/auth/refresh', {
          method: 'POST',
          json: { refresh: refreshToken },
        });
        applyTokens(access, refresh);
        return access;
      } catch {
        return null;
      }
    };
    if (navigator.locks?.request) {
      return navigator.locks.request(refreshLockName, runRefresh);
    }
    return runRefresh();
  })();
  try {
    return await refreshInFlight;
  } finally {
    refreshInFlight = null;
  }
}

let restoreInFlight: Promise<void> | null = null;

// React 18/19 StrictMode가 개발 모드에서 effect를 두 번 실행해도 복원 로직은 한 번만
// 돌게 한다(안 그러면 /api/auth/me가 중복으로 나간다).
export function restoreSession(): Promise<void> {
  if (restoreInFlight) return restoreInFlight;
  restoreInFlight = (async () => {
    if (!getRefreshToken()) {
      finishRestoring();
      return;
    }
    try {
      const access = await refreshAccessToken();
      if (!access) throw new Error('refresh failed');
      const me = await apiFetch<MeResponse>('/api/auth/me');
      applyEmail(me.email);
    } catch {
      clearSession();
    } finally {
      finishRestoring();
    }
  })();
  return restoreInFlight;
}

const defaultApiBase = '';

function apiBase(): string {
  return import.meta.env.VITE_API_BASE ?? defaultApiBase;
}

function parseErrorBody(text: string): ApiErrorBody | null {
  try {
    const body = JSON.parse(text) as { error?: ApiErrorBody };
    return body.error ?? null;
  } catch {
    return null;
  }
}

async function toApiError(response: Response): Promise<ApiError> {
  const text = await response.text();
  const error = parseErrorBody(text);
  if (error?.code && error?.message) {
    return new ApiError(error.code, error.message, response.status, error.fields);
  }
  return new ApiError('UNKNOWN', '서버 오류가 발생했습니다.', response.status);
}

function buildUrl(path: string, params?: ApiFetchOptions['params']): string {
  const url = resolveApiUrl(path);
  if (!params) return url;
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined) query.set(key, String(value));
  }
  const queryString = query.toString();
  return queryString ? `${url}?${queryString}` : url;
}

export function resolveApiUrl(path: string): string {
  if (!path || path.startsWith('http')) return path;
  return `${apiBase()}${path}`;
}

async function sendRequest(path: string, options: ApiFetchOptions): Promise<Response> {
  const { method, json, params, signal } = options;
  const headers = new Headers();
  const body = json !== undefined ? JSON.stringify(json) : undefined;
  if (body !== undefined) {
    headers.set('Content-Type', 'application/json');
  }
  const accessToken = getAccessToken();
  if (accessToken) {
    headers.set('Authorization', `Bearer ${accessToken}`);
  }

  try {
    return await fetch(buildUrl(path, params), { method, headers, body, signal });
  } catch (cause) {
    if (cause instanceof DOMException && cause.name === 'AbortError') throw cause;
    throw new ApiError('NETWORK', '서버에 연결할 수 없습니다.', 0);
  }
}

async function performFetch<T>(
  path: string,
  options: ApiFetchOptions,
  allowRefreshRetry: boolean,
): Promise<T> {
  const response = await sendRequest(path, options);

  if (response.status === 401 && !isAuthExcludedPath(path)) {
    if (allowRefreshRetry && getRefreshToken()) {
      const newAccess = await refreshAccessToken();
      if (newAccess) {
        return performFetch<T>(path, options, false);
      }
    }
    clearSession();
  }

  if (!response.ok) {
    throw await toApiError(response);
  }
  const text = await response.text();
  if (!text) {
    return undefined as T;
  }
  return JSON.parse(text) as T;
}

export function apiFetch<T>(path: string, options: ApiFetchOptions = {}): Promise<T> {
  return performFetch<T>(path, options, true);
}
