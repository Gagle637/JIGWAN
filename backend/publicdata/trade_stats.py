"""질문형 답 재료 계산(design/plans 6단계 1번) — 건물 하나의 전세가율·같은 단지 평형별
매매가와, 같은 시도 아파트 전체의 전세가율 분포(지역 비교)를 낸다. insight.py의 반경 기반
trades 섹션과 달리 전부 "같은 pnu"로 정확히 묶는다. 결과를 DB에 저장하지 않는다(조회 시 계산)."""
from datetime import date

from django.core.cache import cache
from django.db import connection
from django.utils import timezone

from core.areas import get_sgg_codes

from .matching import determine_house_types_for_building
from .models import Trade
from .trade_window import TRADES_MONTHS, latest_trade_sync_finished_at, months_window

PRICE_TREND_MONTHS = 12  # 평형별 매매가
MIN_TRADES_FOR_STATS = 3  # 매매·전세 각각 몇 건부터 중앙값을 낼지
REGION_SAMPLE_MIN = 30  # 지역 비교 표본(단지·면적 조합)이 이보다 적으면 비교를 내지 않는다
REGION_STATS_CACHE_TTL_SECONDS = 3600 * 24


def judge_percentile_level(ratio_pct: float, p25: float, p75: float) -> str:
    """p25 아래는 낮은 편, p75 위는 높은 편, 그 사이는 중간쯤. 호출하는 쪽이 이미 소수
    첫째 자리로 반올림한 값(화면에 나갈 값과 같은 값)을 넘겨야 한다."""
    if ratio_pct < p25:
        return "낮은 편"
    if ratio_pct > p75:
        return "높은 편"
    return "중간쯤"


def _representative_house_type_or_reason(building) -> tuple[str | None, str | None]:
    """(house_type, None) 또는 (None, reason_code). jeonse_ratio_by_area·
    price_by_area_same_complex가 공유한다.

    matching.determine_house_types_for_building는 이 pnu에 매칭된 거래가 하나도 없으면
    building.use_name만으로 추정한다 — "업무시설"엔 오피스텔뿐 아니라 백화점·일반 사무실도
    포함되므로, 추정이 '오피스텔'이면서 실제 매칭된 거래가 0건이면 추정 근거가 없는 것으로
    본다(거래가 1건이라도 있으면 매칭 자체가 실제 데이터 기반이라 그대로 믿는다).
    matching.py는 고치지 않는다 — insight.py가 같은 함수를 그대로 쓰고 있다."""
    representative_type, house_types = determine_house_types_for_building(building)
    if not house_types:
        return None, "housing_use_unconfirmed"
    if representative_type == Trade.HouseType.DETACHED:
        return None, "detached_not_linkable"
    if representative_type == Trade.HouseType.OFFICETEL:
        has_matched_trade = Trade.objects.filter(
            pnu=building.pnu, house_type=Trade.HouseType.OFFICETEL
        ).exists()
        if not has_matched_trade:
            return None, "housing_use_unconfirmed"
    return representative_type, None


_JEONSE_RATIO_SQL = """
SELECT round(area_m2)::int AS area_r,
       count(*) FILTER (WHERE deal_type = 'sale') AS sale_n,
       count(*) FILTER (
         WHERE deal_type = 'rent' AND monthly_rent = 0 AND contract_type = 'new'
       ) AS jeonse_n,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY price) FILTER (WHERE deal_type = 'sale')
         AS sale_med,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY deposit) FILTER (
         WHERE deal_type = 'rent' AND monthly_rent = 0 AND contract_type = 'new'
       ) AS jeonse_med
FROM trade
WHERE house_type = %s AND pnu = %s AND is_canceled = false AND area_m2 IS NOT NULL
  AND deal_ym >= %s AND deal_ym <= %s
GROUP BY area_r
HAVING count(*) FILTER (WHERE deal_type = 'sale') >= %s
   AND count(*) FILTER (
         WHERE deal_type = 'rent' AND monthly_rent = 0 AND contract_type = 'new'
       ) >= %s
ORDER BY area_r
"""


def jeonse_ratio_by_area(building, today: date | None = None) -> tuple[dict | None, str | None]:
    """재료 1: 면적별 전세가율(전세 보증금 중앙값 / 매매가 중앙값, contract_type=new만)."""
    house_type, reason = _representative_house_type_or_reason(building)
    if reason:
        return None, reason

    from_ym, to_ym = months_window(today or timezone.localdate(), TRADES_MONTHS)
    with connection.cursor() as cur:
        cur.execute(
            _JEONSE_RATIO_SQL,
            [house_type, building.pnu, from_ym, to_ym, MIN_TRADES_FOR_STATS, MIN_TRADES_FOR_STATS],
        )
        rows = cur.fetchall()

    if not rows:
        return None, "insufficient_trades"

    by_area = []
    for area_r, sale_n, jeonse_n, sale_med, jeonse_med in rows:
        if not sale_med:
            continue
        by_area.append(
            {
                "area_m2_rounded": area_r,
                "ratio_pct": round(float(jeonse_med) / float(sale_med) * 100, 1),
                "sale_median_price": round(float(sale_med), 1),
                "jeonse_median_deposit": round(float(jeonse_med), 1),
                "sale_count": sale_n,
                "jeonse_count": jeonse_n,
            }
        )
    if not by_area:
        return None, "insufficient_trades"

    return {"months": TRADES_MONTHS, "from_ym": from_ym, "to_ym": to_ym, "by_area": by_area}, None


_REGION_APT_PERCENTILE_SQL = """
WITH base AS (
  SELECT pnu, round(area_m2)::int AS area_r, deal_type, monthly_rent, contract_type, price, deposit
  FROM trade
  WHERE house_type = %s AND sgg_code = ANY(%s) AND is_canceled = false
    AND pnu IS NOT NULL AND area_m2 IS NOT NULL
    AND deal_ym >= %s AND deal_ym <= %s
),
agg AS (
  SELECT pnu, area_r,
    percentile_cont(0.5) WITHIN GROUP (ORDER BY price) FILTER (WHERE deal_type = 'sale')
      AS sale_med,
    percentile_cont(0.5) WITHIN GROUP (ORDER BY deposit) FILTER (
      WHERE deal_type = 'rent' AND monthly_rent = 0 AND contract_type = 'new'
    ) AS jeonse_med
  FROM base
  GROUP BY pnu, area_r
  HAVING count(*) FILTER (WHERE deal_type = 'sale') >= %s
     AND count(*) FILTER (
           WHERE deal_type = 'rent' AND monthly_rent = 0 AND contract_type = 'new'
         ) >= %s
),
ratios AS (SELECT jeonse_med / sale_med * 100 AS ratio_pct FROM agg WHERE sale_med > 0)
SELECT count(*),
       percentile_cont(0.25) WITHIN GROUP (ORDER BY ratio_pct),
       percentile_cont(0.5) WITHIN GROUP (ORDER BY ratio_pct),
       percentile_cont(0.75) WITHIN GROUP (ORDER BY ratio_pct)
FROM ratios
"""


def _compute_region_apartment_percentiles(sido_code: str, from_ym: str, to_ym: str) -> dict | None:
    sgg_codes = get_sgg_codes(sido_code)  # ValueError는 호출하는 쪽(region_apartment_percentiles)이 잡는다
    with connection.cursor() as cur:
        cur.execute(
            _REGION_APT_PERCENTILE_SQL,
            [
                Trade.HouseType.APARTMENT,
                sgg_codes,
                from_ym,
                to_ym,
                MIN_TRADES_FOR_STATS,
                MIN_TRADES_FOR_STATS,
            ],
        )
        sample_size, p25, p50, p75 = cur.fetchone()

    if not sample_size or sample_size < REGION_SAMPLE_MIN:
        return None
    return {
        "sample_size": sample_size,
        "p25": round(float(p25), 1),
        "p50": round(float(p50), 1),
        "p75": round(float(p75), 1),
    }


_INSUFFICIENT_SAMPLE_MARKER = "insufficient"  # 캐시에 넣을 수 있는 "표본 부족" 표시(dict가 아님)


def region_apartment_percentiles(building, today: date | None = None) -> tuple[dict | None, str | None]:
    """재료 2: 같은 시도 아파트 전체의 전세가율 p25/p75(아파트일 때만). 시도는 건물의
    법정동코드 앞 2자리로 정한다(하드코딩 없음). 무거운 계산이라 캐시한다 — 키에 시도·
    집계 기간(to_ym)·실거래 기준일을 모두 넣어, 달만 바뀌고 거래를 새로 안 받은 날에도
    기간이 맞게 다시 계산되게 한다."""
    representative_type, _house_types = determine_house_types_for_building(building)
    if representative_type != Trade.HouseType.APARTMENT:
        return None, "not_apartment"

    sido_code = building.bjd_code[:2]
    from_ym, to_ym = months_window(today or timezone.localdate(), TRADES_MONTHS)
    trade_synced_at = latest_trade_sync_finished_at()
    synced_part = trade_synced_at.isoformat() if trade_synced_at else "none"
    cache_key = f"trade_stats:apt_jeonse_pct:v1:{sido_code}:{to_ym}:{synced_part}"

    cached = cache.get(cache_key)
    if cached is not None:
        if cached == _INSUFFICIENT_SAMPLE_MARKER:
            return None, "region_sample_too_small"
        return cached, None

    try:
        result = _compute_region_apartment_percentiles(sido_code, from_ym, to_ym)
    except ValueError:
        return None, "region_not_found"

    cache.set(
        cache_key,
        result if result is not None else _INSUFFICIENT_SAMPLE_MARKER,
        timeout=REGION_STATS_CACHE_TTL_SECONDS,
    )
    if result is None:
        return None, "region_sample_too_small"
    return result, None


_PRICE_BY_AREA_SQL = """
SELECT round(area_m2)::int AS area_r,
       count(*) AS n,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY price) AS med,
       max(deal_ym) AS latest_ym
FROM trade
WHERE house_type = %s AND pnu = %s AND deal_type = 'sale' AND is_canceled = false
  AND area_m2 IS NOT NULL
  AND deal_ym >= %s AND deal_ym <= %s
GROUP BY area_r
HAVING count(*) >= %s
ORDER BY area_r
"""


def price_by_area_same_complex(building, today: date | None = None) -> tuple[dict | None, str | None]:
    """재료 3: 같은 pnu의 평형별 매매가(최근 12개월, 매매만, 면적별 3건 이상)."""
    house_type, reason = _representative_house_type_or_reason(building)
    if reason:
        return None, reason

    from_ym, to_ym = months_window(today or timezone.localdate(), PRICE_TREND_MONTHS)
    with connection.cursor() as cur:
        cur.execute(
            _PRICE_BY_AREA_SQL,
            [house_type, building.pnu, from_ym, to_ym, MIN_TRADES_FOR_STATS],
        )
        rows = cur.fetchall()

    if not rows:
        return None, "insufficient_trades"

    by_area = [
        {
            "area_m2_rounded": area_r,
            "median_price": round(float(med), 1),
            "count": n,
            "latest_ym": latest_ym,
        }
        for area_r, n, med, latest_ym in rows
    ]
    return {"months": PRICE_TREND_MONTHS, "from_ym": from_ym, "to_ym": to_ym, "by_area": by_area}, None
