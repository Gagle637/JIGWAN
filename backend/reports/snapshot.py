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

# v5 설계(design/plans/report-v5.md §2, 대전 건물 표본 실측 근거) — interp 섹션 전용
# 기준값. 전부 version == "v5"일 때만 쓰인다.
GREEN_YOY_MIN_DIFF_PP = 5.0  # 작년 같은 계절 대비 |증감|이 이보다 작으면 노이즈로 본다
NEAREST_CHANGE_MAX_M = 100.0  # 이보다 가까운 개발 징후 구역만 "가깝다"로 본다
CHANGE_SHARE_RISK_PCT = 10.0  # risks에서 "확인해 볼 만큼 넓다"의 기준
CRIME_HIGH_SHARE_NOTABLE_PCT = 10.0  # 주의구간 중 고등급 비중이 "적지 않다"의 기준
VOLUME_FLAT_THRESHOLD_PCT = 15.0  # 거래량 |변화율|이 이보다 작으면 "보합"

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


def _add_green_yoy_fields(green: dict | None) -> None:
    """v5 전용(§1-5) — green.series(spec 5-2: 최신 계절 + 최근 3년 13계절, 연도·계절
    오름차순 정렬)에서 최신 항목과 "계절이 같고 연도가 1 작은" 항목을 찾아 ratio_pct를
    비교한다(계획 승인 메시지 2026-12-18 4번 — 비교 기준은 ratio_pct다)."""
    series = (green or {}).get("series") or []
    if len(series) < 2:
        return
    latest = series[-1]
    prior = next(
        (
            item
            for item in series[:-1]
            if item["season"] == latest["season"] and item["year"] == latest["year"] - 1
        ),
        None,
    )
    if prior is None or latest["ratio_pct"] is None or prior["ratio_pct"] is None:
        return
    diff_pp = latest["ratio_pct"] - prior["ratio_pct"]
    green["yoy_diff_pp"] = round(diff_pp, 1)
    green["yoy_diff_pp_abs"] = round(abs(diff_pp), 1)
    green["yoy_diff_direction"] = "증가" if diff_pp > 0 else ("감소" if diff_pp < 0 else "같음")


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


def _summed_count(months: list[dict]) -> int | None:
    traded = [m for m in months if m.get("median_price_per_m2") is not None]
    if len(traded) < TREND_MIN_MONTHS_WITH_TRADES:
        return None
    return sum(m["count"] for m in traded)


def _add_trades_volume_fields(trades: dict) -> None:
    """v5 전용(§1-5) — 가격 추세(_add_trades_trend_fields)와 같은 24개월 반반 분할·
    최소 거래 월수 게이트를 재사용해, 중위가 대신 거래 건수 합으로 추세를 낸다."""
    monthly = trades.get("monthly") or []
    prior_count = _summed_count(monthly[:TREND_HALF_MONTHS])
    recent_count = _summed_count(monthly[TREND_HALF_MONTHS:])
    if prior_count is None or recent_count is None or prior_count == 0:
        return
    pct_change = (recent_count - prior_count) / prior_count * 100
    trades["volume_prior_count"] = prior_count
    trades["volume_recent_count"] = recent_count
    trades["volume_trend_diff_count"] = abs(recent_count - prior_count)
    trades["volume_trend_diff_pct"] = round(abs(pct_change), 1)
    if abs(pct_change) < VOLUME_FLAT_THRESHOLD_PCT:
        trades["volume_trend_direction"] = "보합"
    else:
        trades["volume_trend_direction"] = "증가" if pct_change > 0 else "감소"


def _add_trades_derived_fields(trades: dict | None, version: str | None = None) -> None:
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
    if version == "v5":
        _add_trades_volume_fields(trades)


def _radius_area_m2(radius_geometry: dict | None) -> float | None:
    if not radius_geometry:
        return None
    return transform(_TO_UTM52, shape(radius_geometry)).area


def _add_change_derived_fields(
    change: dict | None, radius_area_m2: float | None, version: str | None = None
) -> None:
    if change is None:
        return
    total_area_m2 = change.get("total_area_m2")
    if total_area_m2 is not None and radius_area_m2:
        change["area_share_pct"] = round(total_area_m2 / radius_area_m2 * 100, 1)
    areas = change.get("areas") or []
    if areas:
        largest = areas[0]  # compute_change_stats가 area_within_radius_m2 내림차순 정렬
        change["largest_area_m2"] = largest["area_m2"]
        change["largest_distance_m"] = largest["distance_m"]

    # nearest_distance_m·nearest_area_m2·area_count는 compute_change_stats(satellite 쪽)가
    # 내는 값이라 insight API 응답에는 버전과 상관없이 이미 들어 있다 — 리포트 입력에서만
    # v5가 아니면 뺀다(계획 승인 메시지 2026-12-18 1번, area_count는 D-6b-1+2 승인 메시지
    # 2026-12-25 반영).
    if version != "v5":
        change.pop("nearest_distance_m", None)
        change.pop("nearest_area_m2", None)
        change.pop("area_count", None)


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


def _build_interp_section(snapshot: dict) -> dict:
    """v5 전용(design/plans/report-v5.md §1-3·§1-4) — 조건이 맞는 해석 조각만 담는다.
    조건이 안 맞으면 그 이름 자체가 없다. 각 조각은
    {"text": 완성 문장(안에 real 자리 표시를 그대로 둘 수 있음), "keys": 근거로 쓸
    real 키 목록, "desc": 그 문장이 무슨 뜻인지 숫자·자리 표시·완성 문장 없이 한 줄로
    설명(사용자 지시 2026-12-20 1번 — <<INTERP_CATALOG>>가 "text"를 그대로 보여주면
    모델이 그 문장틀에 입력 JSON 값을 채워 넣어 숫자를 자리 표시 없이 직접 쓰는 실패로
    이어졌다. "desc"만 보여주면 모델이 베낄 문장 자체가 없다)}이다 — keys는 evidence가
    그대로 가져다 쓴다(§4, 정적 매핑 없음).

    "desc"는 끝에 "(값: 이름1, 이름2 포함)"으로 그 조각이 말하는 값의 이름을 사람이 읽는
    말로 적는다(사용자 지시 2026-12-20 3번) — 모델이 그 조각을 쓸 때, 같은 필드 안
    사실 문장에서 같은 값을 또 따로 쓰는 중복을 피하게 하려는 안내다(실제 중복 검사는
    prompts.py·validator.py가 아니라 프롬프트 지시로만 막는다)."""
    fragments: dict[str, dict] = {}
    green = snapshot.get("green") or {}
    change = snapshot.get("change") or {}
    crime = snapshot.get("crime") or {}
    trades = snapshot.get("trades") or {}

    # region_avg_pct는 산림을 포함한 시·구 전체 평균이라 "같은 지역의 다른 곳보다"라고
    # 하면 비교 대상을 틀리게 말하게 된다 — 비교 기준을 "산림을 포함한 시·구 전체 평균"
    # 으로 그대로 밝힌다(사용자 지시 2026-12-18, 빈도와 무관하게 고침).
    diff_direction = green.get("diff_direction")
    if diff_direction == "낮음" and green.get("diff_pp_abs") is not None:
        fragments["green_vs_region"] = {
            "text": (
                "녹지율이 {{green.ratio_pct}}로 산림을 포함한 시·구 전체 평균 "
                "{{green.region_avg_pct}}보다 {{green.diff_pp_abs}} 낮아요."
            ),
            "keys": ["green.ratio_pct", "green.region_avg_pct", "green.diff_pp_abs"],
            "desc": "녹지율과 산림을 포함한 시·구 전체 평균의 비교(값: 녹지율, 지역 평균 포함)",
        }
    elif diff_direction == "높음" and green.get("diff_pp_abs") is not None:
        fragments["green_vs_region"] = {
            "text": (
                "녹지율이 {{green.ratio_pct}}로 산림을 포함한 시·구 전체 평균 "
                "{{green.region_avg_pct}}보다도 {{green.diff_pp_abs}} 높아, 녹지가 많은 "
                "편이에요."
            ),
            "keys": ["green.ratio_pct", "green.region_avg_pct", "green.diff_pp_abs"],
            "desc": "녹지율과 산림을 포함한 시·구 전체 평균의 비교(값: 녹지율, 지역 평균 포함)",
        }

    yoy_direction = green.get("yoy_diff_direction")
    yoy_diff_pp = green.get("yoy_diff_pp")
    if (
        yoy_direction in ("증가", "감소")
        and yoy_diff_pp is not None
        and abs(yoy_diff_pp) >= GREEN_YOY_MIN_DIFF_PP
    ):
        verb = "늘었어요" if yoy_direction == "증가" else "줄었어요"
        fragments["green_yoy"] = {
            "text": "녹지율이 1년 전 같은 계절보다 {{green.yoy_diff_pp_abs}} " + verb + ".",
            "keys": ["green.ratio_pct", "green.yoy_diff_pp_abs"],
            "desc": "녹지율의 1년 전 같은 계절 대비 변화(값: 녹지율, 1년 전 같은 계절 녹지율 포함)",
        }

    # area_share_pct가 반올림으로 0.0%가 되면(개발 징후 구역 자체가 없는 건물도 change
    # 섹션은 항상 있다 — compute_change_stats가 total_area_m2=0으로 채워 둔다) 조각을
    # 끈다(사용자 지시 2026-12-18 3번 — "0.0%를 차지해요"는 아무 뜻도 전달하지 않는다).
    area_share_pct = change.get("area_share_pct")
    if area_share_pct is not None and area_share_pct > 0.0:
        fragments["change_share"] = {
            "text": "개발 징후 면적이 반경 전체 면적의 {{change.area_share_pct}}를 차지해요.",
            "keys": ["change.total_area_m2", "change.area_share_pct"],
            "desc": "개발 징후 면적이 반경 전체 면적에서 차지하는 비중(값: 개발 징후 면적, 반경 전체 면적 포함)",
        }

    nearest_distance_m = change.get("nearest_distance_m")
    if nearest_distance_m is not None and nearest_distance_m <= NEAREST_CHANGE_MAX_M:
        fragments["change_nearest"] = {
            "text": (
                "가장 가까운 개발 징후 구역은 건물에서 {{change.nearest_distance_m}} "
                "거리로 가까이 있어요."
            ),
            "keys": ["change.nearest_distance_m"],
            "desc": "가장 가까운 개발 징후 구역까지 거리(값: 가장 가까운 개발 징후 구역까지 거리 포함)",
        }

    max_grad = crime.get("max_grad")
    near_grad = crime.get("near_grad")
    if max_grad is not None and near_grad is not None:
        if max_grad == near_grad:
            fragments["crime_grade_compare"] = {
                "text": (
                    "반경 전체 최고 등급과 건물 50m 이내 최고 등급이 {{crime.max_grad}}으로 "
                    "같아요."
                ),
                "keys": ["crime.max_grad", "crime.near_grad"],
                "desc": "반경 전체 최고 등급과 건물 50m 이내 최고 등급의 비교(값: 반경 전체 최고 등급, 건물 50m 이내 최고 등급 포함)",
            }
        else:
            fragments["crime_grade_compare"] = {
                "text": (
                    "반경 전체 최고 등급은 {{crime.max_grad}}이지만 건물 50m 이내 최고 "
                    "등급은 {{crime.near_grad}}으로 더 낮아요."
                ),
                "keys": ["crime.max_grad", "crime.near_grad"],
                "desc": "반경 전체 최고 등급과 건물 50m 이내 최고 등급의 비교(값: 반경 전체 최고 등급, 건물 50m 이내 최고 등급 포함)",
            }

    high_share_pct = crime.get("high_share_pct")
    if high_share_pct is not None and high_share_pct >= CRIME_HIGH_SHARE_NOTABLE_PCT:
        fragments["crime_high_share"] = {
            "text": (
                "주의구간 중 고등급 구간이 차지하는 비중이 {{crime.high_share_pct}}로, "
                "적지 않은 편이에요."
            ),
            "keys": ["crime.flagged_area_m2", "crime.high_share_pct"],
            "desc": "주의구간 중 고등급 구간이 차지하는 비중(값: 고등급 구간 비중 포함)",
        }

    price_direction = trades.get("trend_direction")
    if price_direction == "상승":
        price_text = (
            "실거래가가 최근 12개월 {{trades.recent_window_avg_price_per_m2}}로 그 전 "
            "12개월 {{trades.prior_window_avg_price_per_m2}}보다 {{trades.trend_diff_per_m2}} "
            "올랐어요."
        )
        price_desc = "실거래가의 최근 12개월과 그 전 12개월 비교(값: 최근 12개월 실거래가, 그 전 12개월 실거래가 포함)"
    elif price_direction == "하락":
        price_text = (
            "실거래가가 최근 12개월 {{trades.recent_window_avg_price_per_m2}}로 그 전 "
            "12개월 {{trades.prior_window_avg_price_per_m2}}보다 {{trades.trend_diff_per_m2}} "
            "내렸어요."
        )
        price_desc = "실거래가의 최근 12개월과 그 전 12개월 비교(값: 최근 12개월 실거래가, 그 전 12개월 실거래가 포함)"
    elif price_direction == "보합":
        price_text = (
            "실거래가가 최근 12개월 {{trades.recent_window_avg_price_per_m2}}로 그 전 "
            "12개월 {{trades.prior_window_avg_price_per_m2}}와 거의 같아요."
        )
        price_desc = "실거래가의 최근 12개월과 그 전 12개월 비교(값: 최근 12개월 실거래가, 그 전 12개월 실거래가 포함)"
    else:
        price_text = None
        price_desc = None
    if price_text is not None:
        fragments["trades_price_trend"] = {
            "text": price_text,
            "keys": [
                "trades.recent_window_avg_price_per_m2",
                "trades.prior_window_avg_price_per_m2",
                "trades.trend_diff_per_m2",
            ],
            "desc": price_desc,
        }

    volume_direction = trades.get("volume_trend_direction")
    if volume_direction == "증가":
        volume_text = (
            "거래 건수는 그 전 12개월 {{trades.volume_prior_count}}에서 최근 12개월 "
            "{{trades.volume_recent_count}}으로 늘었어요."
        )
        volume_desc = "거래 건수의 최근 12개월과 그 전 12개월 비교(값: 최근 12개월 거래 건수, 그 전 12개월 거래 건수 포함)"
    elif volume_direction == "감소":
        volume_text = (
            "거래 건수는 그 전 12개월 {{trades.volume_prior_count}}에서 최근 12개월 "
            "{{trades.volume_recent_count}}으로 줄었어요."
        )
        volume_desc = "거래 건수의 최근 12개월과 그 전 12개월 비교(값: 최근 12개월 거래 건수, 그 전 12개월 거래 건수 포함)"
    elif volume_direction == "보합":
        volume_text = (
            "거래 건수는 그 전 12개월 {{trades.volume_prior_count}}, 최근 12개월 "
            "{{trades.volume_recent_count}}로 비슷한 수준이에요."
        )
        volume_desc = "거래 건수의 최근 12개월과 그 전 12개월 비교(값: 최근 12개월 거래 건수, 그 전 12개월 거래 건수 포함)"
    else:
        volume_text = None
        volume_desc = None
    if volume_text is not None:
        fragments["trades_volume_trend"] = {
            "text": volume_text,
            "keys": ["trades.volume_prior_count", "trades.volume_recent_count"],
            "desc": volume_desc,
        }

    if "green_yoy" in fragments and yoy_direction == "감소":
        areas = change.get("areas") or []
        if any(area.get("period") == "1y" for area in areas):
            fragments["green_change_timing"] = {
                "text": (
                    "녹지율이 1년 전보다 뚜렷하게 줄었고, 비슷한 시기(최근 1년 비교 기준)에 "
                    "개발 징후도 나타났어요. 두 가지가 같은 시기에 함께 관측됐다는 뜻일 뿐, "
                    "한쪽이 다른 쪽의 원인이라는 뜻은 아니에요."
                ),
                "keys": ["green.yoy_diff_pp_abs", "change.total_area_m2"],
                "desc": (
                    "녹지율 감소 시점과 개발 징후 관측 시점의 비교(인과관계 아님)"
                    "(값: 녹지율 감소 시점, 개발 징후 관측 시점 포함)"
                ),
            }

    if crime.get("near_grad_level") == "고등급":
        fragments["risk_high_crime_grade"] = {
            "text": (
                "건물 50m 이내 최고 등급이 {{crime.near_grad}}으로, 확인해 볼 만한 "
                "수준이에요."
            ),
            "keys": ["crime.near_grad", "crime.near_grad_level"],
            "desc": "건물 50m 이내 최고 등급이 유의할 점에 해당하는지(값: 건물 50m 이내 최고 등급 포함)",
        }

    if area_share_pct is not None and area_share_pct >= CHANGE_SHARE_RISK_PCT:
        fragments["risk_change_present"] = {
            "text": (
                "개발 징후 면적이 반경 전체 면적의 {{change.area_share_pct}}를 차지하고 "
                "있어, 확인해 볼 만해요."
            ),
            "keys": ["change.area_share_pct"],
            "desc": "개발 징후 면적 비중이 유의할 점에 해당하는지(값: 개발 징후 면적 비중 포함)",
        }

    return fragments


def _add_derived_fields(snapshot: dict, radius_geometry: dict | None, version: str | None = None) -> dict:
    _add_green_direction_fields(snapshot.get("green"))
    if version == "v5":
        _add_green_yoy_fields(snapshot.get("green"))
    _add_trades_derived_fields(snapshot.get("trades"), version)
    _add_change_derived_fields(snapshot.get("change"), _radius_area_m2(radius_geometry), version)
    _add_crime_derived_fields(snapshot.get("crime"))
    if version == "v5":
        snapshot["interp"] = _build_interp_section(snapshot)
    return snapshot


def _strip_sensitive_sections(snapshot: dict) -> dict:
    snapshot.pop("my", None)
    snapshot.pop("radius_geometry", None)
    if snapshot.get("building"):
        snapshot["building"].pop("geometry", None)
        snapshot["building"].pop("dong_name", None)
    if snapshot.get("change"):
        snapshot["change"].pop("tiles", None)

    snapshot.pop("education", None)
    if snapshot.get("as_of"):
        snapshot["as_of"].pop("school_zone_date", None)
    missing = snapshot.get("missing")
    if missing is not None:
        remaining = [m for m in missing if m.get("field") != "education"]
        snapshot["missing"] = remaining
        # education 하나만 빠져서 partial이 됐던 거라면(진짜로 뭔가 빠졌을 때만) ready로
        # 되돌린다 — 원래부터 missing이 비어 있던 partial(있을 수 없지만 방어적으로)까지
        # 건드리지 않으려고 len 비교로 "실제로 education을 뺐는지"를 확인한다. pending은
        # 이 조건에 안 걸려 그대로 남는다.
        if (
            snapshot.get("status") == "partial"
            and not remaining
            and len(remaining) < len(missing)
        ):
            snapshot["status"] = "ready"
    return snapshot


def build_report_input(building, radius_m: int, version: str | None = None) -> dict:
    snapshot = copy.deepcopy(get_insight_cached(building, radius_m))
    radius_geometry = snapshot.get("radius_geometry")
    return _add_derived_fields(_strip_sensitive_sections(snapshot), radius_geometry, version)


def build_demo_report_input(insight_response: dict, version: str | None = None) -> dict:
    """DEMO_MODE(13단계)용 — 이미 만들어진(데모) insight 응답에서 같은 섹션을 빼고 같은
    파생 필드를 더한다."""
    snapshot = copy.deepcopy(insight_response)
    radius_geometry = snapshot.get("radius_geometry")
    return _add_derived_fields(_strip_sensitive_sections(snapshot), radius_geometry, version)
