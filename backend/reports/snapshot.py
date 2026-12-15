"""리포트 입력 스냅샷(spec 7-2: "insight 응답에서 geometry·tiles·my를 뺀 JSON").

v3 자리 표시(spec 5-7·7-3)는 목록 칸 번호(trades.monthly.0 등)를 금지하므로, 모델이 써야
할 "최근 달"·"가장 큰 변화 구역" 같은 목록 값은 여기서 미리 계산해 필드로 더한다. 방향이
있는 비교 값(green.diff_pp)에는 절댓값·방향 필드를 더한다. insight API 응답(buildings/
insight.py)은 건드리지 않는다 — 이 파일에서만, 리포트 입력에만 추가한다."""
import copy

import pyproj
from shapely.geometry import shape
from shapely.ops import transform

from buildings.insight import TRADES_MONTHS, TRADES_RADIUS_M, get_insight_cached
from crime.radius_stats import HIGH_GRAD_THRESHOLD

# v4(계획 승인 메시지 2026-12-15 4번)가 "실거래 추세"를 내는 데 쓰는 상수. TREND_HALF_MONTHS는
# TRADES_MONTHS(24)를 그대로 반으로 나눈 값이라 새 매직넘버가 아니다.
TREND_HALF_MONTHS = TRADES_MONTHS // 2  # 12
TREND_MIN_MONTHS_WITH_TRADES = 3  # 각 구간에 거래 있는 달이 이보다 적으면 추세를 안 낸다
TREND_FLAT_THRESHOLD_PCT = 1.0  # |변화율|이 이보다 작으면 "보합"

# radius_geometry(버퍼 폴리곤, EPSG:4326)를 위성 COG와 같은 EPSG:32652로 재투영해 면적을
# 구한다 — PostGIS에 새 쿼리를 보내지 않고(데모 모드엔 실제 DB building row가 없어 쿼리를
# 보낼 수 없다) 이미 응답에 있는 geometry만으로 계산한다. UTM 평면 면적은 PostGIS의
# ::geography(타원체 기준)와 이 반경 크기에서 0.01% 미만으로만 다르다.
_TO_UTM52 = pyproj.Transformer.from_crs("EPSG:4326", "EPSG:32652", always_xy=True).transform


def _add_green_direction_fields(green: dict | None) -> None:
    diff_pp = (green or {}).get("diff_pp")
    if diff_pp is None:
        return
    green["diff_pp_abs"] = round(abs(diff_pp), 1)
    if diff_pp > 0:
        green["diff_direction"] = "높음"
    elif diff_pp < 0:
        green["diff_direction"] = "낮음"
    else:
        green["diff_direction"] = "같음"


def _weighted_avg_price_per_m2(months: list[dict]) -> float | None:
    traded = [m for m in months if m.get("median_price_per_m2") is not None]
    if len(traded) < TREND_MIN_MONTHS_WITH_TRADES:
        return None
    total_count = sum(m["count"] for m in traded)
    if total_count == 0:
        return None
    return sum(m["median_price_per_m2"] * m["count"] for m in traded) / total_count


def _add_trades_trend_fields(trades: dict) -> None:
    monthly = trades.get("monthly") or []
    prior_avg = _weighted_avg_price_per_m2(monthly[:TREND_HALF_MONTHS])
    recent_avg = _weighted_avg_price_per_m2(monthly[TREND_HALF_MONTHS:])
    if prior_avg is None or recent_avg is None or prior_avg == 0:
        return
    pct_change = (recent_avg - prior_avg) / prior_avg * 100
    trades["recent_window_avg_price_per_m2"] = round(recent_avg, 1)
    trades["prior_window_avg_price_per_m2"] = round(prior_avg, 1)
    trades["trend_diff_per_m2"] = round(abs(recent_avg - prior_avg), 1)
    trades["trend_diff_pct"] = round(abs(pct_change), 1)
    if abs(pct_change) < TREND_FLAT_THRESHOLD_PCT:
        trades["trend_direction"] = "보합"
    else:
        trades["trend_direction"] = "상승" if pct_change > 0 else "하락"


def _add_trades_derived_fields(trades: dict | None) -> None:
    if trades is None:
        return
    trades["radius_m"] = TRADES_RADIUS_M
    for monthly in reversed(trades.get("monthly") or []):
        if monthly.get("median_price_per_m2") is not None:
            trades["latest_ym"] = monthly["ym"]
            trades["latest_median_price_per_m2"] = monthly["median_price_per_m2"]
            trades["latest_count"] = monthly["count"]
            break
    _add_trades_trend_fields(trades)


def _radius_area_m2(radius_geometry: dict | None) -> float | None:
    if not radius_geometry:
        return None
    return transform(_TO_UTM52, shape(radius_geometry)).area


def _add_change_derived_fields(change: dict | None, radius_area_m2: float | None) -> None:
    if change is None:
        return
    total_area_m2 = change.get("total_area_m2")
    if total_area_m2 is not None and radius_area_m2:
        change["area_share_pct"] = round(total_area_m2 / radius_area_m2 * 100, 1)
    areas = change.get("areas") or []
    if not areas:
        return
    largest = areas[0]  # compute_change_stats가 area_within_radius_m2 내림차순으로 정렬해 둔다
    change["largest_area_m2"] = largest["area_m2"]
    change["largest_distance_m"] = largest["distance_m"]


def _grad_level(grad: int | None) -> str | None:
    """등급의 높낮음을 모델이 스스로 평가하지 않게, crime 앱의 고등급 기준(spec 5-6:
    GRAD>=HIGH_GRAD_THRESHOLD, 8~10등급 적색 계열)만 따라 두 단계로 나눈다. 그 밖의
    중간·저등급 구분 기준은 spec·코드 어디에도 없어 임의로 만들지 않는다(계획 승인 메시지
    2026-12-08 1번)."""
    if grad is None:
        return None
    return "고등급" if grad >= HIGH_GRAD_THRESHOLD else "고등급 아님"


def _add_crime_derived_fields(crime: dict | None) -> None:
    if crime is None:
        return
    max_level = _grad_level(crime.get("max_grad"))
    if max_level is not None:
        crime["max_grad_level"] = max_level
    near_level = _grad_level(crime.get("near_grad"))
    if near_level is not None:
        crime["near_grad_level"] = near_level


def _add_derived_fields(snapshot: dict, radius_geometry: dict | None) -> dict:
    _add_green_direction_fields(snapshot.get("green"))
    _add_trades_derived_fields(snapshot.get("trades"))
    _add_change_derived_fields(snapshot.get("change"), _radius_area_m2(radius_geometry))
    _add_crime_derived_fields(snapshot.get("crime"))
    return snapshot


def _strip_sensitive_sections(snapshot: dict) -> dict:
    snapshot.pop("my", None)
    snapshot.pop("radius_geometry", None)
    if snapshot.get("building"):
        snapshot["building"].pop("geometry", None)
    if snapshot.get("change"):
        snapshot["change"].pop("tiles", None)
    return snapshot


def build_report_input(building, radius_m: int) -> dict:
    snapshot = copy.deepcopy(get_insight_cached(building, radius_m))
    radius_geometry = snapshot.get("radius_geometry")
    return _add_derived_fields(_strip_sensitive_sections(snapshot), radius_geometry)


def build_demo_report_input(insight_response: dict) -> dict:
    """DEMO_MODE(13단계)용 — 이미 만들어진(데모) insight 응답에서 같은 섹션을 빼고 같은
    파생 필드를 더한다."""
    snapshot = copy.deepcopy(insight_response)
    radius_geometry = snapshot.get("radius_geometry")
    return _add_derived_fields(_strip_sensitive_sections(snapshot), radius_geometry)
