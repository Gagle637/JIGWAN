import type { InsightGreenSeriesItem, InsightTrades } from '@/types/insight';

const seasonLabels: Record<InsightGreenSeriesItem['season'], string> = {
  spring: '봄',
  summer: '여름',
  fall: '가을',
  winter: '겨울',
};

function formatSeasonLabel(item: InsightGreenSeriesItem): string {
  return `${String(item.year).slice(-2)} ${seasonLabels[item.season]}`;
}

function parseYm(ym: string): { year: number; month: number } {
  const [year, month] = ym.split('-').map(Number);
  return { year, month };
}

function formatYm(year: number, month: number): string {
  const normalizedYear = year + Math.floor((month - 1) / 12);
  const normalizedMonth = (((month - 1) % 12) + 12) % 12 + 1;
  return `${normalizedYear}-${String(normalizedMonth).padStart(2, '0')}`;
}

function formatYmShortLabel(ym: string): string {
  const { year, month } = parseYm(ym);
  return `${String(year).slice(-2)}.${String(month).padStart(2, '0')}`;
}

export function buildGreenSeriesChartData(series: InsightGreenSeriesItem[]): {
  labels: string[];
  values: (number | null)[];
} {
  return {
    labels: series.map(formatSeasonLabel),
    values: series.map((item) => item.ratio_pct),
  };
}

export function buildTradeMonthKeys(fromYm: string, toYm: string): string[] {
  const from = parseYm(fromYm);
  const to = parseYm(toYm);
  const totalMonths = (to.year - from.year) * 12 + (to.month - from.month) + 1;
  return Array.from({ length: totalMonths }, (_, index) => formatYm(from.year, from.month + index));
}

export function buildTradesChartData(trades: InsightTrades): {
  labels: string[];
  values: (number | null)[];
  counts: number[];
} {
  const monthKeys = buildTradeMonthKeys(trades.from_ym, trades.to_ym);
  const byYm = new Map(trades.monthly.map((item) => [item.ym, item]));
  return {
    labels: monthKeys.map(formatYmShortLabel),
    values: monthKeys.map((ym) => byYm.get(ym)?.median_price_per_m2 ?? null),
    counts: monthKeys.map((ym) => byYm.get(ym)?.count ?? 0),
  };
}
