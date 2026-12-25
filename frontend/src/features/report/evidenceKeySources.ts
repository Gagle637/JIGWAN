import { formatPeriodMeta, formatSyncMeta, formatYearMonthMeta } from '@/lib/formatDate';
import type { ReportDataAsOf } from '@/types/report';

const sourceLabelByPrefix: Record<string, string> = {
  green: '위성영상 녹지 분석',
  change: '위성영상 변화 탐지',
  trades: '국토교통부 실거래가',
  crime: '생활안전지도',
  spec: 'GIS건물통합정보',
};

function prefixOf(key: string): string {
  return key.split('.', 1)[0];
}

export function evidenceSourceLabel(key: string): string | null {
  return sourceLabelByPrefix[prefixOf(key)] ?? null;
}

export function evidencePeriodText(key: string, dataAsOf: ReportDataAsOf): string | null {
  switch (prefixOf(key)) {
    case 'green':
    case 'change':
      return dataAsOf.satellite_period ? formatPeriodMeta(dataAsOf.satellite_period, '').trim() : null;
    case 'crime':
      return dataAsOf.crime_data_period ? formatPeriodMeta(dataAsOf.crime_data_period, '').trim() : null;
    case 'trades':
      if (dataAsOf.trades_from_ym && dataAsOf.trades_to_ym) {
        return formatPeriodMeta(`${dataAsOf.trades_from_ym}-01/${dataAsOf.trades_to_ym}-01`, '').trim();
      }
      return dataAsOf.trade_synced_at ? formatSyncMeta(dataAsOf.trade_synced_at) : null;
    case 'spec':
      return dataAsOf.building_source_date ? formatYearMonthMeta(dataAsOf.building_source_date, '').trim() : null;
    default:
      return null;
  }
}
