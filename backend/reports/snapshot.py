"""리포트 입력 스냅샷(spec 7-2: "insight 응답에서 geometry·tiles·my를 뺀 JSON").

v3 자리 표시(spec 5-7·7-3)는 목록 칸 번호(trades.monthly.0 등)를 금지하므로, 모델이 써야
할 "최근 달"·"가장 큰 변화 구역" 같은 목록 값은 여기서 미리 계산해 필드로 더한다. 방향이
있는 비교 값(green.diff_pp)에는 절댓값·방향 필드를 더한다. insight API 응답(buildings/
insight.py)은 건드리지 않는다 — 이 파일에서만, 리포트 입력에만 추가한다."""
import copy

from buildings.insight import TRADES_RADIUS_M, get_insight_cached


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


def _add_change_derived_fields(change: dict | None) -> None:
    areas = (change or {}).get("areas") or []
    if not areas:
        return
    largest = areas[0]  # compute_change_stats가 area_within_radius_m2 내림차순으로 정렬해 둔다
    change["largest_area_m2"] = largest["area_m2"]
    change["largest_distance_m"] = largest["distance_m"]


def _add_derived_fields(snapshot: dict) -> dict:
    _add_green_direction_fields(snapshot.get("green"))
    _add_trades_derived_fields(snapshot.get("trades"))
    _add_change_derived_fields(snapshot.get("change"))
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
    return _add_derived_fields(_strip_sensitive_sections(snapshot))


def build_demo_report_input(insight_response: dict) -> dict:
    """DEMO_MODE(13단계)용 — 이미 만들어진(데모) insight 응답에서 같은 섹션을 빼고 같은
    파생 필드를 더한다."""
    return _add_derived_fields(_strip_sensitive_sections(copy.deepcopy(insight_response)))
