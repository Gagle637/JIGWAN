import type { Mark } from '@/types/favorite';

export const emptyMark: Mark = { is_favorite: false, folder_id: null, color: null, label: null, memo: null };

export function mergeMark(current: Mark | null, patch: Partial<Mark>): Mark {
  // current가 InsightMy(= Mark + report_count)일 수 있어, 필드 5개만 골라 반환한다
  // (안 그러면 report_count가 PUT 본문에 그대로 실려 나간다).
  const merged = { ...(current ?? emptyMark), ...patch };
  return {
    is_favorite: merged.is_favorite,
    folder_id: merged.folder_id,
    color: merged.color,
    label: merged.label,
    memo: merged.memo,
  };
}
