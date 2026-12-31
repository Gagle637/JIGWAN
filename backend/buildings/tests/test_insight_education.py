import pytest
from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APIClient

from core.models import IndexRun
from publicdata.models import School, SchoolZone, SchoolZoneSchool

from .test_insight_green_change import _BUILDING_LAT, _BUILDING_LON, _make_building

pytestmark = pytest.mark.django_db


def _zone_wkt(lon=_BUILDING_LON, lat=_BUILDING_LAT, size=0.01):
    return (
        f"MULTIPOLYGON((({lon} {lat}, {lon + size} {lat}, "
        f"{lon + size} {lat + size}, {lon} {lat + size}, {lon} {lat})))"
    )


def _make_zone(**overrides):
    defaults = dict(
        zone_id="EDZ1",
        name="테스트통학구역",
        is_shared=False,
        education_office="테스트교육지원청",
        geom=_zone_wkt(),
        source_date="2026-09-20",
    )
    defaults.update(overrides)
    return SchoolZone.objects.create(**defaults)


def _make_school(**overrides):
    defaults = dict(
        school_id="EDS1",
        name="테스트초등학교",
        level=School.Level.ELEMENTARY,
        is_branch=False,
        is_active=True,
        geom=f"POINT({_BUILDING_LON} {_BUILDING_LAT + 0.0045})",
        source_date="2026-10-01",
    )
    defaults.update(overrides)
    return School.objects.create(**defaults)


def test_education_null_before_load_schools():
    """school_zone에 활성 행이 하나도 없으면(적재 전) no_school_data."""
    cache.clear()
    building = _make_building(building_key="EDB1", gis_bldg_id="EDB1", pnu="3011010300101530080")

    client = APIClient()
    body = client.get(f"/api/buildings/{building.id}/insight", {"radius": 500}).json()

    assert body["education"] is None
    assert body["as_of"]["school_zone_date"] is None
    assert {"field": "education", "reason": "no_school_data"} in body["missing"]


def test_education_null_when_building_outside_any_zone():
    cache.clear()
    building = _make_building(building_key="EDB2", gis_bldg_id="EDB2", pnu="3011010300101530081")
    _make_zone(geom=_zone_wkt(lon=_BUILDING_LON + 1, lat=_BUILDING_LAT + 1))  # 다른 곳

    client = APIClient()
    body = client.get(f"/api/buildings/{building.id}/insight", {"radius": 500}).json()

    assert body["education"] is None
    assert body["as_of"]["school_zone_date"] is None
    assert {"field": "education", "reason": "no_school_zone"} in body["missing"]


def test_education_null_when_zone_has_no_linked_school():
    cache.clear()
    building = _make_building(building_key="EDB3", gis_bldg_id="EDB3", pnu="3011010300101530082")
    _make_zone()  # 링크 없음

    client = APIClient()
    body = client.get(f"/api/buildings/{building.id}/insight", {"radius": 500}).json()

    assert body["education"] is None
    assert body["as_of"]["school_zone_date"] == "2026-09-20"  # 구역은 있으니 채워짐
    assert {"field": "education", "reason": "no_linked_school"} in body["missing"]


def test_education_single_zone_single_school():
    cache.clear()
    building = _make_building(building_key="EDB4", gis_bldg_id="EDB4", pnu="3011010300101530083")
    zone = _make_zone(is_shared=False)
    school = _make_school()
    SchoolZoneSchool.objects.create(zone=zone, school=school)

    client = APIClient()
    body = client.get(f"/api/buildings/{building.id}/insight", {"radius": 500}).json()

    assigned = body["education"]["assigned_elementary"]
    assert assigned["zone_name"] == "테스트통학구역"
    assert assigned["is_shared"] is False
    assert len(assigned["schools"]) == 1
    assert assigned["schools"][0]["school_id"] == "EDS1"
    assert body["as_of"]["school_zone_date"] == "2026-09-20"
    assert not any(m["field"] == "education" for m in body["missing"])


def test_education_shared_zone_returns_all_schools_sorted_by_distance():
    cache.clear()
    building = _make_building(building_key="EDB5", gis_bldg_id="EDB5", pnu="3011010300101530084")
    zone = _make_zone(is_shared=True)
    far_school = _make_school(
        school_id="FAR", name="먼학교", geom=f"POINT({_BUILDING_LON} {_BUILDING_LAT + 0.02})"
    )
    near_school = _make_school(
        school_id="NEAR", name="가까운학교", geom=f"POINT({_BUILDING_LON} {_BUILDING_LAT + 0.001})"
    )
    SchoolZoneSchool.objects.create(zone=zone, school=far_school)
    SchoolZoneSchool.objects.create(zone=zone, school=near_school)

    client = APIClient()
    body = client.get(f"/api/buildings/{building.id}/insight", {"radius": 500}).json()

    assigned = body["education"]["assigned_elementary"]
    assert assigned["is_shared"] is True
    names = [s["name"] for s in assigned["schools"]]
    assert names == ["가까운학교", "먼학교"]
    assert assigned["schools"][0]["distance_m"] < assigned["schools"][1]["distance_m"]


def test_education_same_for_500m_and_1000m():
    """배정 학교는 반경과 무관하다(spec 8-8) — 500m·1000m 요청 결과가 같아야 한다."""
    cache.clear()
    building = _make_building(building_key="EDB6", gis_bldg_id="EDB6", pnu="3011010300101530085")
    zone = _make_zone(is_shared=True)
    school_a = _make_school(school_id="A", name="A초등학교")
    school_b = _make_school(
        school_id="B", name="B초등학교", geom=f"POINT({_BUILDING_LON} {_BUILDING_LAT + 0.002})"
    )
    SchoolZoneSchool.objects.create(zone=zone, school=school_a)
    SchoolZoneSchool.objects.create(zone=zone, school=school_b)

    client = APIClient()
    body_500 = client.get(f"/api/buildings/{building.id}/insight", {"radius": 500}).json()
    body_1000 = client.get(f"/api/buildings/{building.id}/insight", {"radius": 1000}).json()

    assert body_500["education"] == body_1000["education"]
    assert body_500["as_of"]["school_zone_date"] == body_1000["as_of"]["school_zone_date"]


def test_insight_cache_invalidates_after_new_load_schools_success():
    cache.clear()
    building = _make_building(building_key="EDB7", gis_bldg_id="EDB7", pnu="3011010300101530086")

    client = APIClient()
    first = client.get(f"/api/buildings/{building.id}/insight", {"radius": 500}).json()
    assert first["education"] is None

    zone = _make_zone()
    school = _make_school()
    SchoolZoneSchool.objects.create(zone=zone, school=school)
    IndexRun.objects.create(
        job="load_schools",
        region_code="KR",
        status=IndexRun.Status.SUCCEEDED,
        finished_at=timezone.now(),
    )

    second = client.get(f"/api/buildings/{building.id}/insight", {"radius": 500}).json()
    assert second["education"] is not None
    assert second["education"]["assigned_elementary"]["schools"][0]["school_id"] == "EDS1"


def test_insight_cache_does_not_invalidate_on_dry_run_skip():
    cache.clear()
    building = _make_building(building_key="EDB8", gis_bldg_id="EDB8", pnu="3011010300101530087")

    client = APIClient()
    first = client.get(f"/api/buildings/{building.id}/insight", {"radius": 500}).json()
    assert first["education"] is None

    zone = _make_zone()
    school = _make_school()
    SchoolZoneSchool.objects.create(zone=zone, school=school)
    IndexRun.objects.create(
        job="load_schools",
        region_code="KR",
        status=IndexRun.Status.SKIPPED,
        error="dry-run",
        finished_at=timezone.now(),
    )

    second = client.get(f"/api/buildings/{building.id}/insight", {"radius": 500}).json()
    assert second["education"] is None  # 캐시가 그대로라 새 학교 데이터가 반영 안 됨
