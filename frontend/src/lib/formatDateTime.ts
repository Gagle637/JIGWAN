const emptyValue = '데이터 없음';

export function formatDateTime(value: string | null): string {
  if (value === null) return emptyValue;
  const date = new Date(value);
  return date.toLocaleString('ko-KR', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  });
}
