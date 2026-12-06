// reports/snapshot.py가 담는 insight 스냅샷의 키 중 실제로 근거로 쓰이는 것들(backend/prompts의
// 예시 기준)만 추려, 화면에 이미 쓰는 한국어 라벨(SpecCard·GreenCard·CrimeCard·ChangeCard)을 그대로 쓴다.
const evidenceKeyLabels: Record<string, string> = {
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
  'green.coverage_pct': '녹지 유효 비율',
  'change.total_area_m2': '총 변화 면적',
  'trades.count': '거래 건수',
  'trades.monthly': '월별 거래',
  'trades.months': '거래 집계 기간',
  'trades.from_ym': '거래 집계 시작월',
  'trades.to_ym': '거래 집계 종료월',
  'crime.max_grad': '최고 등급',
  'crime.near_grad': '인접 등급',
  'crime.flagged_area_m2': '주의구역 면적',
  'crime.high_share_pct': '고등급 비중',
  'missing': '데이터 없음',
};

export function evidenceKeyLabel(key: string): string {
  return evidenceKeyLabels[key] ?? key;
}
