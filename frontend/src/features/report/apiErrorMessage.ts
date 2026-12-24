import { ApiError } from '@/api/fetch';

export function apiErrorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return '처리하지 못했어요. 잠시 후 다시 시도해 주세요.';
}
