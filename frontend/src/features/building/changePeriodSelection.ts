import type { ChangeComparePeriod, InsightChangePeriod } from '@/types/insight';

export function resolveActiveChangePeriod(
  periods: InsightChangePeriod[] | undefined,
  override: ChangeComparePeriod | null,
): InsightChangePeriod | null {
  const periodsWithChange = (periods ?? []).filter((period) => period.area_count > 0);
  if (override !== null) {
    const overridden = periodsWithChange.find((period) => period.period === override);
    if (overridden) return overridden;
  }
  return periodsWithChange[0] ?? null;
}

export function formatChangePeriodRatio(period: InsightChangePeriod): string {
  if (period.area_count === 0) return '0%';
  if (period.area_ratio_pct === 0) return '0.1% 미만';
  return `${period.area_ratio_pct}%`;
}
