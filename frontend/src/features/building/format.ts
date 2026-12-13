const emptyValue = '데이터 없음';
const noAsOfValue = '기준일 없음';
const periodPattern = /^(\d{4})-(\d{2})(?:-\d{2})?\/(\d{4})-(\d{2})(?:-\d{2})?$/;

function pad2(n: number): string {
  return String(n).padStart(2, '0');
}

export function formatPercent(value: number | null, digits = 1): string {
  if (value === null) return emptyValue;
  return `${value.toFixed(digits)}%`;
}

export function formatSignedPercentPoint(value: number | null): string {
  if (value === null) return emptyValue;
  const sign = value > 0 ? '+' : '';
  return `${sign}${value.toFixed(1)}%p`;
}

export function formatArea(value: number | null): string {
  if (value === null) return emptyValue;
  return `${value.toLocaleString('ko-KR', { maximumFractionDigits: 0 })}㎡`;
}

export function formatDistance(value: number | null): string {
  if (value === null) return emptyValue;
  return `${value.toLocaleString('ko-KR', { maximumFractionDigits: 0 })}m`;
}

export function formatYears(value: number | null): string {
  if (value === null) return emptyValue;
  return `${value}년`;
}

export function formatCount(value: number): string {
  return `${value.toLocaleString('ko-KR')}건`;
}

export function formatPricePerArea(value: number | null): string {
  if (value === null) return emptyValue;
  return `${value.toLocaleString('ko-KR', { maximumFractionDigits: 1 })}만원/㎡`;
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
