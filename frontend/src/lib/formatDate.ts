const emptyValue = '데이터 없음';
const noAsOfValue = '기준일 없음';
const periodPattern = /^(\d{4})-(\d{2})(?:-\d{2})?\/(\d{4})-(\d{2})(?:-\d{2})?$/;

function pad2(n: number): string {
  return String(n).padStart(2, '0');
}

export function formatDate(value: string | null): string {
  if (value === null) return emptyValue;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return emptyValue;
  return `${date.getFullYear()}.${pad2(date.getMonth() + 1)}.${pad2(date.getDate())}`;
}

export function formatPeriodMeta(period: string | null, suffix: string): string {
  if (period === null) return noAsOfValue;
  const match = period.match(periodPattern);
  if (!match) return `${period} ${suffix}`;
  const [, startYear, startMonth, endYear, endMonth] = match;
  return `${startYear}.${startMonth}–${endYear}.${endMonth} ${suffix}`;
}

export function formatPeriodEndMeta(period: string | null): string | null {
  if (period === null) return null;
  const match = period.match(periodPattern);
  if (!match) return null;
  const [, , , endYear, endMonth] = match;
  return `${endYear}.${endMonth} 기준`;
}

export function formatSyncMeta(value: string | null, suffix = '동기화'): string {
  if (value === null) return noAsOfValue;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return `${value} ${suffix}`;
  return `${date.getFullYear()}.${pad2(date.getMonth() + 1)}.${pad2(date.getDate())} ${suffix}`;
}
