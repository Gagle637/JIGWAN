import type { Mark } from '@/types/favorite';

export const emptyMark: Mark = { is_favorite: false, folder_id: null, color: null, label: null, memo: null };

export function mergeMark(current: Mark | null, patch: Partial<Mark>): Mark {
  return { ...(current ?? emptyMark), ...patch };
}
