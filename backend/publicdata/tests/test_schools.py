import pytest

from buildings.models import Building
from publicdata.models import School, SchoolZone, SchoolZoneSchool
from publicdata.schools import find_assigned_elementary_school

pytestmark = pytest.mark.django_db

_LON, _LAT = 127.385, 36.351


def _square_wkt(lon, lat, size=0.01):
    return (
        f"POLYGON(({lon} {lat}, {lon + size} {lat}, "
        f"{lon + size} {lat + size}, {lon} {lat + size}, {lon} {lat}))"
    )


def _zone_wkt(lon, lat, size=0.01):
    return (
        f"MULTIPOLYGON((({lon} {lat}, {lon + size} {lat}, "
        f"{lon + size} {lat + size}, {lon} {lat + size}, {lon} {lat})))"
    )


def _make_building(**overrides):
    defaults = dict(
        building_key="SCB1",
        gis_bldg_id="SCB1",
        pnu="3011010300101530099",
        bjd_code="3011010300",
        source_date="2026-10-06",
        geom=_square_wkt(_LON, _LAT),
    )
    defaults.update(overrides)
    return Building.objects.create(**defaults)


def _make_zone(**overrides):
    defaults = dict(
        zone_id="Z1",
        name="테스트통학구역",
        is_shared=False,
        education_office="테스트교육지원청",
        geom=_zone_wkt(_LON, _LAT),
        source_date="2026-09-20",
    )
    defaults.update(overrides)
    return SchoolZone.objects.create(**defaults)


def _make_school(**overrides):
    defaults = dict(
        school_id="S1",
        name="테스트초등학교",
        level=School.Level.ELEMENTARY,
        is_branch=False,
        is_active=True,
        # 건물에서 약 500m 북쪽
        geom=f"POINT({_LON} {_LAT + 0.0045})",
        source_date="2026-10-01",
    )
    defaults.update(overrides)
    return School.objects.create(**defaults)


def test_returns_none_when_no_zone_contains_point():
    building = _make_building()
    _make_zone(geom=_zone_wkt(_LON + 1, _LAT + 1))  # 전혀 다른 곳

    assert find_assigned_elementary_school(building) is None


def test_single_zone_single_school():
    building = _make_building()
    zone = _make_zone(is_shared=False)
    school = _make_school()
    SchoolZoneSchool.objects.create(zone=zone, school=school)

    result = find_assigned_elementary_school(building)

    assert result["zone_name"] == "테스트통학구역"
    assert result["is_shared"] is False
    assert len(result["schools"]) == 1
    entry = result["schools"][0]
    assert entry["school_id"] == "S1"
    assert entry["name"] == "테스트초등학교"
    assert entry["is_branch"] is False
    assert entry["distance_m"] == pytest.approx(500, abs=50)


def test_shared_zone_returns_all_schools_sorted_by_distance():
    building = _make_building()
    zone = _make_zone(is_shared=True)
    far_school = _make_school(school_id="FAR", name="먼학교", geom=f"POINT({_LON} {_LAT + 0.02})")
    near_school = _make_school(school_id="NEAR", name="가까운학교", geom=f"POINT({_LON} {_LAT + 0.001})")
    SchoolZoneSchool.objects.create(zone=zone, school=far_school)
    SchoolZoneSchool.objects.create(zone=zone, school=near_school)

    result = find_assigned_elementary_school(building)

    assert result["is_shared"] is True
    names = [s["name"] for s in result["schools"]]
    assert names == ["가까운학교", "먼학교"]
    assert result["schools"][0]["distance_m"] < result["schools"][1]["distance_m"]


def test_zone_with_no_linked_schools_returns_empty_list():
    building = _make_building()
    _make_zone()  # 링크 없음

    result = find_assigned_elementary_school(building)

    assert result is not None
    assert result["schools"] == []


def test_school_with_no_location_is_excluded_not_errored():
    """연계는 있는데 학교 위치가 없는 경우(소프트 삭제된 학교) — 에러 없이 빠지고 나머지는 정상."""
    building = _make_building()
    zone = _make_zone()
    missing_school = _make_school(school_id="GONE", is_active=False)
    present_school = _make_school(school_id="HERE", name="남은학교")
    SchoolZoneSchool.objects.create(zone=zone, school=missing_school)
    SchoolZoneSchool.objects.create(zone=zone, school=present_school)

    result = find_assigned_elementary_school(building)

    assert len(result["schools"]) == 1
    assert result["schools"][0]["school_id"] == "HERE"


def test_branch_school_flag_is_passed_through():
    building = _make_building()
    zone = _make_zone()
    school = _make_school(is_branch=True)
    SchoolZoneSchool.objects.create(zone=zone, school=school)

    result = find_assigned_elementary_school(building)

    assert result["schools"][0]["is_branch"] is True
