"""질문형 답 재료 계산(design/plans 6단계 1번) — 건물 하나의 전세가율·같은 단지 평형별
매매가와, 같은 시도 아파트 전체의 전세가율 분포(지역 비교)를 낸다. insight.py의 반경 기반
trades 섹션과 달리 전부 "같은 pnu"로 정확히 묶는다. 결과를 DB에 저장하지 않는다(조회 시 계산)."""
from datetime import date

from django.core.cache import cache
from django.db import connection
from django.db.models import F
from django.utils import timezone

from buildings.models import Region
from core.areas import get_sgg_codes

from .matching import determine_house_types_for_building
from .models import Trade
from .pnu import lookup_bjd_code
from .trade_window import TRADES_MONTHS, latest_trade_sync_finished_at, months_window

RECENT_TRADE_MONTHS = 12  # 평형별 매매가·이 건물의 월세가 보는 최근 기간
MIN_TRADES_FOR_STATS = 3  # 매매·전세 각각 몇 건부터 중앙값을 낼지
REGION_SAMPLE_MIN = 30  # 지역 비교 표본(단지·면적 조합)이 이보다 적으면 비교를 내지 않는다
REGION_STATS_CACHE_TTL_SECONDS = 3600 * 24

# 5번: 이 동네 단독·다가구 전월세 — 경계값은 아래 구간에 포함(30㎡는 "30 이하").
AREA_BIN_BOUNDARIES = (30, 60)
AREA_BIN_LABELS = ("30㎡ 이하", "30㎡ 초과 ~ 60㎡ 이하", "60㎡ 초과")
DEPOSIT_BIN_BOUNDARIES = (500, 1000, 3000)
DEPOSIT_BIN_LABELS = (
    "500만원 이하", "500만원 초과 ~ 1,000만원 이하", "1,000만원 초과 ~ 3,000만원 이하", "3,000만원 초과",
)
NEIGHBORHOOD_SAMPLE_MIN = 10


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

    from_ym, to_ym = months_window(today or timezone.localdate(), RECENT_TRADE_MONTHS)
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
    return {"months": RECENT_TRADE_MONTHS, "from_ym": from_ym, "to_ym": to_ym, "by_area": by_area}, None


RECENT_RENT_CONTRACTS_LIMIT = 3


def rent_recent_by_area(building, today: date | None = None) -> tuple[dict | None, str | None]:
    """재료 4: 이 건물의 월세(contract_type=new, monthly_rent>0, 최근 12개월). 면적별 건수와
    가장 최근 계약(최대 3건, 계약월·보증금·월세)만 준다 — 보증금·월세는 중앙값을 내지 않는다
    (실제로 없는 조합이 될 수 있다). 전세로 환산하지도 않는다."""
    house_type, reason = _representative_house_type_or_reason(building)
    if reason:
        return None, reason

    from_ym, to_ym = months_window(today or timezone.localdate(), RECENT_TRADE_MONTHS)
    rows = Trade.objects.filter(
        pnu=building.pnu,
        house_type=house_type,
        deal_type=Trade.DealType.RENT,
        monthly_rent__gt=0,
        contract_type=Trade.ContractType.NEW,
        is_canceled=False,
        area_m2__isnull=False,
        deal_ym__gte=from_ym,
        deal_ym__lte=to_ym,
    ).order_by(
        "-deal_ym", F("deal_day").desc(nulls_last=True), "-id"
    ).values("area_m2", "deal_ym", "deposit", "monthly_rent")

    by_area: dict[int, dict] = {}
    for row in rows:
        area_r = round(row["area_m2"])
        entry = by_area.setdefault(
            area_r, {"area_m2_rounded": area_r, "count": 0, "recent_contracts": []}
        )
        entry["count"] += 1
        if len(entry["recent_contracts"]) < RECENT_RENT_CONTRACTS_LIMIT:
            entry["recent_contracts"].append(
                {
                    "deal_ym": row["deal_ym"],
                    "deposit": row["deposit"],
                    "monthly_rent": row["monthly_rent"],
                }
            )

    if not by_area:
        return None, "insufficient_trades"

    return {
        "months": RECENT_TRADE_MONTHS,
        "from_ym": from_ym,
        "to_ym": to_ym,
        "by_area": [by_area[area_r] for area_r in sorted(by_area)],
    }, None


def _area_bin(idx: int) -> dict:
    lo = None if idx == 0 else AREA_BIN_BOUNDARIES[idx - 1]
    hi = None if idx == len(AREA_BIN_BOUNDARIES) else AREA_BIN_BOUNDARIES[idx]
    return {"label": AREA_BIN_LABELS[idx], "min": lo, "max": hi}


def _deposit_bin(idx: int) -> dict:
    lo = None if idx == 0 else DEPOSIT_BIN_BOUNDARIES[idx - 1]
    hi = None if idx == len(DEPOSIT_BIN_BOUNDARIES) else DEPOSIT_BIN_BOUNDARIES[idx]
    return {"label": DEPOSIT_BIN_LABELS[idx], "min": lo, "max": hi}


def _canonical_dong_name(bjd_code: str) -> str | None:
    """building.bjd_name은 '대전광역시 서구 갈마동'처럼 전체 주소라 trade.raw_bjd_name(예:
    '갈마동')과 형식이 다르다 — region(level=bjd)에서 법정동 이름만 다시 찾는다."""
    return Region.objects.filter(region_code=bjd_code, level="bjd").values_list("name", flat=True).first()


def _candidate_raw_bjd_names(sgg_code: str, bjd_code: str, dong_name: str) -> list[str]:
    """같은 시군구 안에서 이 법정동(bjd_code)과 같은 곳을 가리키는 raw_bjd_name 전부(이표기
    포함) — lookup_bjd_code로 확인한다(spec: 다른 구의 같은 이름 동과 섞이지 않게 sgg_code도
    같이 쓴다). 이 법정동의 공식 이름은 거래에 안 쓰였어도 항상 후보에 넣는다."""
    distinct_names = (
        Trade.objects.filter(house_type=Trade.HouseType.DETACHED, sgg_code=sgg_code)
        .exclude(raw_bjd_name__isnull=True)
        .exclude(raw_bjd_name="")
        .values_list("raw_bjd_name", flat=True)
        .distinct()
    )
    candidates = {dong_name}
    candidates.update(name for name in distinct_names if lookup_bjd_code(sgg_code, name) == bjd_code)
    return list(candidates)


_NEIGHBORHOOD_MONTHLY_RENT_SQL = """
WITH base AS (
  SELECT
    CASE WHEN area_m2 <= %s THEN 0 WHEN area_m2 <= %s THEN 1 ELSE 2 END AS area_bin_idx,
    CASE WHEN deposit <= %s THEN 0 WHEN deposit <= %s THEN 1 WHEN deposit <= %s THEN 2 ELSE 3 END
      AS deposit_bin_idx,
    monthly_rent
  FROM trade
  WHERE house_type = 'detached' AND deal_type = 'rent' AND monthly_rent > 0
    AND contract_type = 'new' AND is_canceled = false
    AND sgg_code = %s AND raw_bjd_name = ANY(%s)
    AND area_m2 IS NOT NULL AND deposit IS NOT NULL
    AND deal_ym >= %s AND deal_ym <= %s
)
SELECT area_bin_idx, deposit_bin_idx, count(*),
       percentile_cont(0.25) WITHIN GROUP (ORDER BY monthly_rent),
       percentile_cont(0.5) WITHIN GROUP (ORDER BY monthly_rent),
       percentile_cont(0.75) WITHIN GROUP (ORDER BY monthly_rent)
FROM base
GROUP BY area_bin_idx, deposit_bin_idx
HAVING count(*) >= %s
ORDER BY area_bin_idx, deposit_bin_idx
"""

_NEIGHBORHOOD_JEONSE_SQL = """
WITH base AS (
  SELECT
    CASE WHEN area_m2 <= %s THEN 0 WHEN area_m2 <= %s THEN 1 ELSE 2 END AS area_bin_idx,
    deposit
  FROM trade
  WHERE house_type = 'detached' AND deal_type = 'rent' AND monthly_rent = 0
    AND contract_type = 'new' AND is_canceled = false
    AND sgg_code = %s AND raw_bjd_name = ANY(%s)
    AND area_m2 IS NOT NULL AND deposit IS NOT NULL
    AND deal_ym >= %s AND deal_ym <= %s
)
SELECT area_bin_idx, count(*),
       percentile_cont(0.25) WITHIN GROUP (ORDER BY deposit),
       percentile_cont(0.5) WITHIN GROUP (ORDER BY deposit),
       percentile_cont(0.75) WITHIN GROUP (ORDER BY deposit)
FROM base
GROUP BY area_bin_idx
HAVING count(*) >= %s
ORDER BY area_bin_idx
"""


def neighborhood_detached_rent_stats(
    building, today: date | None = None
) -> tuple[dict | None, str | None]:
    """재료 5: 이 동네(같은 법정동) 단독·다가구 전월세 — 건물이 단독·다가구일 때만(거래를
    건물(pnu)에 연결할 수 없어서 동 전체로 본다). 단독과 다가구는 지금 저장된 값으로 나눌 수
    없어 나누지 않는다. 기준은 재료 4와 같다(최근 12개월, 신규만, 해제 제외)."""
    representative_type, _house_types = determine_house_types_for_building(building)
    if representative_type != Trade.HouseType.DETACHED:
        return None, "not_detached_building"

    dong_name = _canonical_dong_name(building.bjd_code)
    if dong_name is None:
        return None, "region_not_found"

    sgg_code = building.bjd_code[:5]
    candidate_names = _candidate_raw_bjd_names(sgg_code, building.bjd_code, dong_name)
    from_ym, to_ym = months_window(today or timezone.localdate(), RECENT_TRADE_MONTHS)

    with connection.cursor() as cur:
        cur.execute(
            _NEIGHBORHOOD_MONTHLY_RENT_SQL,
            [
                *AREA_BIN_BOUNDARIES,
                *DEPOSIT_BIN_BOUNDARIES,
                sgg_code,
                candidate_names,
                from_ym,
                to_ym,
                NEIGHBORHOOD_SAMPLE_MIN,
            ],
        )
        monthly_rent_rows = cur.fetchall()

        cur.execute(
            _NEIGHBORHOOD_JEONSE_SQL,
            [*AREA_BIN_BOUNDARIES, sgg_code, candidate_names, from_ym, to_ym, NEIGHBORHOOD_SAMPLE_MIN],
        )
        jeonse_rows = cur.fetchall()

    monthly_rent = [
        {
            "area_bin": _area_bin(area_idx),
            "deposit_bin": _deposit_bin(deposit_idx),
            "count": n,
            "p25": round(float(p25), 1),
            "p50": round(float(p50), 1),
            "p75": round(float(p75), 1),
        }
        for area_idx, deposit_idx, n, p25, p50, p75 in monthly_rent_rows
    ]
    jeonse = [
        {
            "area_bin": _area_bin(area_idx),
            "count": n,
            "p25": round(float(p25), 1),
            "p50": round(float(p50), 1),
            "p75": round(float(p75), 1),
        }
        for area_idx, n, p25, p50, p75 in jeonse_rows
    ]

    if not monthly_rent and not jeonse:
        return None, "insufficient_trades"

    return {
        "bjd_name": dong_name,
        "sgg_code": sgg_code,
        "aggregation_unit": "법정동 전체",
        "months": RECENT_TRADE_MONTHS,
        "from_ym": from_ym,
        "to_ym": to_ym,
        "monthly_rent": monthly_rent,
        "jeonse": jeonse,
    }, None
