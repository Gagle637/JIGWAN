import importlib

import pytest
from django.apps import apps as django_apps

from buildings.models import Building

pytestmark = pytest.mark.django_db

_migration = importlib.import_module(
    "buildings.migrations.0005_null_implausible_floor_area_and_bcr"
)


def _square_wkt(lon, lat, size=0.001):
    return (
        f"POLYGON(({lon} {lat}, {lon + size} {lat}, "
        f"{lon + size} {lat + size}, {lon} {lat + size}, {lon} {lat}))"
    )


def _make_building(**overrides):
    defaults = dict(
        building_key="IGM1",
        gis_bldg_id="IGM1",
        pnu="3011010300101530099",
        bjd_code="3011010300",
        use_code="01000",
        use_name="업무시설",
        name="테스트건물",
        dong_name="1동",
        source_date="2026-10-06",
        geom=_square_wkt(127.385, 36.351),
    )
    defaults.update(overrides)
    return Building.objects.create(**defaults)


def test_finance_building_shape_total_floor_area_becomes_none():
    building = _make_building(
        building_area_m2=1556.64, total_floor_area_m2=36207549, floors_above=17, floors_below=8,
    )

    _migration.null_implausible_floor_area_and_bcr(django_apps, None)

    building.refresh_from_db()
    assert building.total_floor_area_m2 is None


def test_zero_building_area_total_floor_area_becomes_none():
    building = _make_building(
        building_area_m2=0, total_floor_area_m2=9168608, floors_above=15, floors_below=2,
    )

    _migration.null_implausible_floor_area_and_bcr(django_apps, None)

    building.refresh_from_db()
    assert building.total_floor_area_m2 is None


def test_plausible_large_buildings_are_kept():
    tall = _make_building(
        building_key="IGM2", gis_bldg_id="IGM2", pnu="3011010300101530100",
        building_area_m2=93655, total_floor_area_m2=125402, floors_above=5, floors_below=0,
    )
    wide = _make_building(
        building_key="IGM3", gis_bldg_id="IGM3", pnu="3011010300101530101",
        building_area_m2=10477, total_floor_area_m2=140888, floors_above=2, floors_below=0,
    )

    _migration.null_implausible_floor_area_and_bcr(django_apps, None)

    tall.refresh_from_db()
    wide.refresh_from_db()
    assert tall.total_floor_area_m2 == 125402
    assert wide.total_floor_area_m2 == 140888


def test_underground_parking_shape_is_kept():
    building = _make_building(
        building_area_m2=15.3, total_floor_area_m2=14236, floors_above=3, floors_below=0,
    )

    _migration.null_implausible_floor_area_and_bcr(django_apps, None)

    building.refresh_from_db()
    assert building.total_floor_area_m2 == 14236


def test_bcr_pct_at_100_is_kept_and_over_100_becomes_none():
    at_limit = _make_building(building_key="IGM4", gis_bldg_id="IGM4", pnu="3011010300101530102", bcr_pct=100)
    over_limit = _make_building(building_key="IGM5", gis_bldg_id="IGM5", pnu="3011010300101530103", bcr_pct=100.1)

    _migration.null_implausible_floor_area_and_bcr(django_apps, None)

    at_limit.refresh_from_db()
    over_limit.refresh_from_db()
    assert at_limit.bcr_pct == 100
    assert over_limit.bcr_pct is None


def test_migration_only_changes_the_flagged_column():
    building = _make_building(
        building_area_m2=1556.64, total_floor_area_m2=36207549, floors_above=17, floors_below=8,
        bcr_pct=44.58,
    )

    _migration.null_implausible_floor_area_and_bcr(django_apps, None)

    building.refresh_from_db()
    assert building.total_floor_area_m2 is None
    assert building.building_area_m2 == 1556.64
    assert building.floors_above == 17
    assert building.floors_below == 8
    assert building.bcr_pct == 44.58
    assert building.name == "테스트건물"
    assert building.dong_name == "1동"
