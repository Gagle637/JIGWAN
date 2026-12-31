from datetime import date

import pytest

from buildings.models import Building
from reports import materials

pytestmark = pytest.mark.django_db


def _square_wkt(lon, lat, size=0.001):
    return (
        f"POLYGON(({lon} {lat}, {lon + size} {lat}, "
        f"{lon + size} {lat + size}, {lon} {lat + size}, {lon} {lat}))"
    )


def _make_building(**overrides):
    defaults = dict(
        building_key="TB-MAT1",
        gis_bldg_id="TB-MAT1",
        pnu="PNU_MAT1",
        bjd_code="3011010300",
        use_code="01000",
        use_name="공동주택",
        source_date=date(2026, 10, 6),
        geom=_square_wkt(127.385, 36.351),
    )
    defaults.update(overrides)
    return Building.objects.create(**defaults)


def _fake_jeonse_ratio():
    return {
        "months": 24,
        "from_ym": "2024-12",
        "to_ym": "2026-11",
        "by_area": [
            {
                "area_m2_rounded": 85,
                "ratio_pct": 63.5,
                "sale_median_price": 63000.0,
                "jeonse_median_deposit": 40000.0,
                "sale_count": 61,
                "jeonse_count": 31,
            }
        ],
    }


def test_combines_all_materials_and_attaches_region_level(monkeypatch):
    building = _make_building()
    monkeypatch.setattr(materials, "jeonse_ratio_by_area", lambda b, **k: (_fake_jeonse_ratio(), None))
    monkeypatch.setattr(
        materials, "region_apartment_percentiles",
        lambda b, **k: ({"p25": 66.3, "p50": 73.5, "p75": 80.6, "sample_size": 961}, None),
    )
    monkeypatch.setattr(
        materials, "price_by_area_same_complex",
        lambda b, **k: ({"months": 12, "from_ym": "2025-12", "to_ym": "2026-11", "by_area": []}, None),
    )
    monkeypatch.setattr(materials, "find_assigned_elementary_school", lambda b: {"zone_name": "x"})
    monkeypatch.setattr(
        materials, "get_insight_cached",
        lambda b, radius_m: {"change": {"periods": ["p"], "activity_level": "little", "tiles": {"after": "x"}}},
    )

    result = materials.build_question_materials(building, 500)

    area = result["jeonse_ratio"]["by_area"][0]
    assert area["region_p25"] == 66.3
    assert area["region_p50"] == 73.5
    assert area["region_p75"] == 80.6
    assert area["region_sample_size"] == 961
    assert area["level"] == "낮은 편"  # 63.5 < 66.3
    assert result["change"] == {"periods": ["p"], "activity_level": "little"}
    assert "tiles" not in result["change"]
    assert result["assigned_elementary_school"] == {"zone_name": "x"}
    assert result["missing"] == []


def test_region_reason_is_recorded_without_dropping_jeonse_ratio(monkeypatch):
    building = _make_building(use_name="단독주택")  # 아파트가 아님
    monkeypatch.setattr(materials, "jeonse_ratio_by_area", lambda b, **k: (_fake_jeonse_ratio(), None))
    monkeypatch.setattr(materials, "region_apartment_percentiles", lambda b, **k: (None, "not_apartment"))
    monkeypatch.setattr(materials, "price_by_area_same_complex", lambda b, **k: (None, "detached_not_linkable"))
    monkeypatch.setattr(materials, "find_assigned_elementary_school", lambda b: None)
    monkeypatch.setattr(materials, "get_insight_cached", lambda b, radius_m: {"change": None})

    result = materials.build_question_materials(building, 500)

    area = result["jeonse_ratio"]["by_area"][0]
    assert "level" not in area
    assert "region_p25" not in area
    assert {"field": "jeonse_ratio_region_comparison", "reason": "not_apartment"} in result["missing"]


def test_jeonse_ratio_reason_propagates_and_skips_region_lookup(monkeypatch):
    building = _make_building(use_name="단독주택")
    monkeypatch.setattr(materials, "jeonse_ratio_by_area", lambda b, **k: (None, "detached_not_linkable"))
    region_calls = []
    monkeypatch.setattr(
        materials, "region_apartment_percentiles",
        lambda b, **k: region_calls.append(1) or (None, "not_apartment"),
    )
    monkeypatch.setattr(materials, "price_by_area_same_complex", lambda b, **k: (None, "detached_not_linkable"))
    monkeypatch.setattr(materials, "find_assigned_elementary_school", lambda b: None)
    monkeypatch.setattr(materials, "get_insight_cached", lambda b, radius_m: {"change": None})

    result = materials.build_question_materials(building, 500)

    assert result["jeonse_ratio"] is None
    assert region_calls == []
    assert {"field": "jeonse_ratio", "reason": "detached_not_linkable"} in result["missing"]


@pytest.mark.parametrize(
    "is_violation,expected_status",
    [(None, "정보 없음"), (True, "예"), (False, "아니오")],
)
def test_violation_status(monkeypatch, is_violation, expected_status):
    building = _make_building(is_violation=is_violation)
    monkeypatch.setattr(materials, "jeonse_ratio_by_area", lambda b, **k: (None, "insufficient_trades"))
    monkeypatch.setattr(materials, "region_apartment_percentiles", lambda b, **k: (None, "not_apartment"))
    monkeypatch.setattr(materials, "price_by_area_same_complex", lambda b, **k: (None, "insufficient_trades"))
    monkeypatch.setattr(materials, "find_assigned_elementary_school", lambda b: None)
    monkeypatch.setattr(materials, "get_insight_cached", lambda b, radius_m: {"change": None})

    result = materials.build_question_materials(building, 500)

    assert result["violation"]["status"] == expected_status


def test_violation_counts_other_buildings_same_pnu_excluding_self_and_inactive(monkeypatch):
    building = _make_building(pnu="PNU_SHARED", is_violation=False)
    _make_building(
        building_key="TB-MAT2", gis_bldg_id="TB-MAT2", pnu="PNU_SHARED", is_violation=True,
        geom=_square_wkt(127.386, 36.351),
    )
    _make_building(  # 비활성 — 세면 안 됨
        building_key="TB-MAT3", gis_bldg_id="TB-MAT3", pnu="PNU_SHARED", is_violation=True,
        is_active=False, geom=_square_wkt(127.387, 36.351),
    )
    monkeypatch.setattr(materials, "jeonse_ratio_by_area", lambda b, **k: (None, "insufficient_trades"))
    monkeypatch.setattr(materials, "region_apartment_percentiles", lambda b, **k: (None, "not_apartment"))
    monkeypatch.setattr(materials, "price_by_area_same_complex", lambda b, **k: (None, "insufficient_trades"))
    monkeypatch.setattr(materials, "find_assigned_elementary_school", lambda b: None)
    monkeypatch.setattr(materials, "get_insight_cached", lambda b, radius_m: {"change": None})

    result = materials.build_question_materials(building, 500)

    assert result["violation"]["same_pnu_other_violation_count"] == 1


def test_no_assigned_zone_adds_missing_reason(monkeypatch):
    building = _make_building()
    monkeypatch.setattr(materials, "jeonse_ratio_by_area", lambda b, **k: (None, "insufficient_trades"))
    monkeypatch.setattr(materials, "region_apartment_percentiles", lambda b, **k: (None, "not_apartment"))
    monkeypatch.setattr(materials, "price_by_area_same_complex", lambda b, **k: (None, "insufficient_trades"))
    monkeypatch.setattr(materials, "find_assigned_elementary_school", lambda b: None)
    monkeypatch.setattr(materials, "get_insight_cached", lambda b, radius_m: {"change": None})

    result = materials.build_question_materials(building, 500)

    assert result["assigned_elementary_school"] is None
    assert {"field": "assigned_elementary_school", "reason": "no_assigned_zone"} in result["missing"]


def test_no_satellite_data_adds_missing_reason(monkeypatch):
    building = _make_building()
    monkeypatch.setattr(materials, "jeonse_ratio_by_area", lambda b, **k: (None, "insufficient_trades"))
    monkeypatch.setattr(materials, "region_apartment_percentiles", lambda b, **k: (None, "not_apartment"))
    monkeypatch.setattr(materials, "price_by_area_same_complex", lambda b, **k: (None, "insufficient_trades"))
    monkeypatch.setattr(materials, "find_assigned_elementary_school", lambda b: None)
    monkeypatch.setattr(materials, "get_insight_cached", lambda b, radius_m: {"change": None})

    result = materials.build_question_materials(building, 500)

    assert result["change"] is None
    assert {"field": "change", "reason": "no_satellite_data"} in result["missing"]


def test_change_material_does_not_mutate_shared_insight_dict(monkeypatch):
    building = _make_building()
    shared_change = {"periods": ["p"], "activity_level": "little", "tiles": {"after": "x"}}
    shared_insight = {"change": shared_change}
    monkeypatch.setattr(materials, "jeonse_ratio_by_area", lambda b, **k: (None, "insufficient_trades"))
    monkeypatch.setattr(materials, "region_apartment_percentiles", lambda b, **k: (None, "not_apartment"))
    monkeypatch.setattr(materials, "price_by_area_same_complex", lambda b, **k: (None, "insufficient_trades"))
    monkeypatch.setattr(materials, "find_assigned_elementary_school", lambda b: None)
    monkeypatch.setattr(materials, "get_insight_cached", lambda b, radius_m: shared_insight)

    materials.build_question_materials(building, 500)

    assert shared_change == {"periods": ["p"], "activity_level": "little", "tiles": {"after": "x"}}
