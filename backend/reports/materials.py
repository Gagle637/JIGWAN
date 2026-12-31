"""질문형 답에 쓸 재료를 한 건물·반경에 대해 모은다(design/plans 6단계 1번). 계산만 하고
저장하지 않는다 — insight API 응답·input_snapshot·프롬프트·검증기는 이 모듈을 쓰지 않고,
그대로 둔다."""
from buildings.insight import get_insight_cached
from buildings.models import Building
from publicdata.schools import find_assigned_elementary_school
from publicdata.trade_stats import (
    jeonse_ratio_by_area,
    judge_percentile_level,
    neighborhood_detached_rent_stats,
    price_by_area_same_complex,
    region_apartment_percentiles,
    rent_recent_by_area,
)


def _build_violation_material(building) -> dict:
    if building.is_violation is None:
        status = "정보 없음"
    elif building.is_violation:
        status = "예"
    else:
        status = "아니오"
    other_violation_count = (
        Building.objects.filter(pnu=building.pnu, is_active=True, is_violation=True)
        .exclude(id=building.id)
        .count()
    )
    return {
        "status": status,
        "same_pnu_other_violation_count": other_violation_count,
        "source_date": building.source_date.isoformat(),
    }


def _attach_region_comparison(jeonse_ratio: dict, building, missing: list[dict]) -> None:
    region, reason = region_apartment_percentiles(building)
    if reason:
        missing.append({"field": "jeonse_ratio_region_comparison", "reason": reason})
        return
    for area in jeonse_ratio["by_area"]:
        area["region_p25"] = region["p25"]
        area["region_p50"] = region["p50"]
        area["region_p75"] = region["p75"]
        area["region_sample_size"] = region["sample_size"]
        area["level"] = judge_percentile_level(area["ratio_pct"], region["p25"], region["p75"])


def build_question_materials(building, radius_m: int) -> dict:
    """계산만 — 저장도, insight 응답 변경도 하지 않는다. 낼 수 없는 재료는 missing에
    사유 코드와 함께 담는다(조용히 생략하지 않음)."""
    missing: list[dict] = []

    jeonse_ratio, jeonse_reason = jeonse_ratio_by_area(building)
    if jeonse_reason:
        missing.append({"field": "jeonse_ratio", "reason": jeonse_reason})
    elif jeonse_ratio is not None:
        _attach_region_comparison(jeonse_ratio, building, missing)

    price_by_area, price_reason = price_by_area_same_complex(building)
    if price_reason:
        missing.append({"field": "price_by_area", "reason": price_reason})

    rent_recent, rent_reason = rent_recent_by_area(building)
    if rent_reason:
        missing.append({"field": "rent_recent", "reason": rent_reason})

    neighborhood_rent, neighborhood_reason = neighborhood_detached_rent_stats(building)
    if neighborhood_reason:
        missing.append({"field": "neighborhood_detached_rent", "reason": neighborhood_reason})

    violation = _build_violation_material(building)

    school = find_assigned_elementary_school(building)
    if school is None:
        missing.append({"field": "assigned_elementary_school", "reason": "no_assigned_zone"})

    # get_insight_cached는 Redis에 공유되는 객체를 돌려준다 — periods·activity_level은 읽기만
    # 하고 그 dict를 제자리에서 바꾸지 않는다(바꾸면 insight API·리포트 양쪽이 오염된다).
    insight = get_insight_cached(building, radius_m)
    change = insight.get("change")
    if change is None:
        change_material = None
        change_reason = next(
            (entry["reason"] for entry in insight.get("missing") or [] if entry.get("field") == "change"),
            None,
        )
        missing.append({"field": "change", "reason": change_reason})
    else:
        change_material = {
            "periods": change.get("periods"),
            "activity_level": change.get("activity_level"),
        }

    return {
        "building_id": building.id,
        "radius_m": radius_m,
        "jeonse_ratio": jeonse_ratio,
        "price_by_area": price_by_area,
        "rent_recent": rent_recent,
        "neighborhood_detached_rent": neighborhood_rent,
        "violation": violation,
        "assigned_elementary_school": school,
        "change": change_material,
        "missing": missing,
    }
