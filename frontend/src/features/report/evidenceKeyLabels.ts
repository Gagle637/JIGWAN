import { isDevMode } from '@/lib/devMode';

const evidenceKeyLabels: Record<string, string> = {
  'radius_m': '조회 반경',
  'spec.use': '용도',
  'spec.land_area_m2': '대지면적',
  'spec.total_floor_area_m2': '연면적',
  'spec.bcr_pct': '건폐율',
  'spec.far_pct': '용적률',
  'spec.approval_date': '사용승인일',
  'spec.age_years': '사용승인 후 경과 연수',
  'green.ratio_pct': '녹지율',
  'green.region_avg_pct': '시·구 평균 녹지율',
  'green.diff_pp': '평균 대비',
  'green.diff_pp_abs': '지역 평균과의 차이',
  'green.coverage_pct': '녹지 유효 비율',
  'green.yoy_diff_pp_abs': '1년 전 같은 계절과의 차이',
  'change.total_area_m2': '총 변화 면적',
  'change.largest_area_m2': '가장 큰 변화 구역 면적',
  'change.largest_distance_m': '그 구역과 건물 사이 거리',
  'change.area_share_pct': '반경 대비 개발 징후 비중',
  'change.nearest_distance_m': '가장 가까운 개발 징후 구역까지 거리',
  'change.area_count': '반경 안 개발 징후 구역 수',
  'trades.count': '거래 건수',
  'trades.monthly': '월별 거래',
  'trades.months': '거래 집계 기간',
  'trades.from_ym': '거래 집계 시작월',
  'trades.to_ym': '거래 집계 종료월',
  'trades.radius_m': '실거래 집계 반경',
  'trades.latest_ym': '최근 거래월',
  'trades.latest_median_price_per_m2': '최근 거래월 실거래가(㎡당)',
  'trades.latest_count': '최근 거래월 거래 건수',
  'trades.recent_window_avg_price_per_m2': '최근 12개월 평균 실거래가(㎡당)',
  'trades.prior_window_avg_price_per_m2': '그 전 12개월 평균 실거래가(㎡당)',
  'trades.trend_diff_per_m2': '두 기간 평균가 차이(㎡당)',
  'trades.trend_diff_pct': '두 기간 평균가 변화율',
  'trades.volume_recent_count': '최근 12개월 거래 건수',
  'trades.volume_prior_count': '그 전 12개월 거래 건수',
  'crime.max_grad': '반경 안 최고 등급',
  'crime.near_grad': '건물 50m 이내 최고 등급',
  'crime.flagged_area_m2': '주의구역 면적',
  'crime.high_share_pct': '고등급 비중',
};

export function evidenceKeyLabel(key: string): string | null {
  const label = evidenceKeyLabels[key];
  if (label === undefined && isDevMode) {
    console.warn(`evidenceKeyLabels에 없는 근거 키: ${key}`);
  }
  return label ?? null;
}
