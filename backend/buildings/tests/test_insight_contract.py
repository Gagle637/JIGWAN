"""insight 응답 계약(JSON 스키마) 테스트 — spec 6-2 pending/partial 모양을 그대로 지키는지 확인한다."""
import jsonschema
import pytest
from rest_framework.test import APIClient

from .test_insight_green_change import _make_building

pytestmark = pytest.mark.django_db

_MISSING_ENTRY_SCHEMA = {
    "type": "object",
    "required": ["field", "reason"],
    "properties": {
        "field": {"type": "string"},
        "reason": {"type": "string"},
    },
    "additionalProperties": False,
}

_GREEN_SCHEMA = {
    "type": ["object", "null"],
    "required": ["ratio_pct", "region_avg_pct", "diff_pp", "coverage_pct", "series"],
    "properties": {
        "ratio_pct": {"type": ["number", "null"]},
        "region_avg_pct": {"type": ["number", "null"]},
        "diff_pp": {"type": ["number", "null"]},
        "coverage_pct": {"type": "number"},
        "series": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["year", "season", "ratio_pct", "coverage_pct"],
                "properties": {
                    "year": {"type": "integer"},
                    "season": {"enum": ["spring", "summer", "fall", "winter"]},
                    "ratio_pct": {"type": ["number", "null"]},
                    "coverage_pct": {"type": "number"},
                },
            },
        },
    },
}

_CHANGE_SCHEMA = {
    "type": ["object", "null"],
    "required": ["total_area_m2", "area_count", "areas", "nearest_distance_m", "nearest_area_m2", "tiles"],
    "properties": {
        "total_area_m2": {"type": "number"},
        "area_count": {"type": "integer"},
        "nearest_distance_m": {"type": ["number", "null"]},
        "nearest_area_m2": {"type": ["number", "null"]},
        "areas": {
            "type": "array",
            "maxItems": 3,
            "items": {
                "type": "object",
                "required": ["id", "area_m2", "distance_m", "period", "geometry"],
                "properties": {
                    "id": {"type": "integer"},
                    "area_m2": {"type": "number"},
                    "distance_m": {"type": "number"},
                    "period": {"enum": ["1y", "2y", "3y"]},
                    "geometry": {"type": "object"},
                },
            },
        },
        "tiles": {
            "type": "object",
            "required": ["after", "before", "default_compare"],
            "properties": {
                "after": {"type": ["string", "null"]},
                "before": {
                    "type": "object",
                    "additionalProperties": {"type": "string"},
                },
                "default_compare": {"type": ["string", "null"]},
            },
        },
    },
}

_CRIME_SCHEMA = {
    "type": ["object", "null"],
    "required": ["max_grad", "near_grad", "flagged_area_m2", "high_share_pct"],
    "properties": {
        "max_grad": {"type": "integer"},
        "near_grad": {"type": ["integer", "null"]},
        "flagged_area_m2": {"type": "number"},
        "high_share_pct": {"type": "number"},
    },
}

_EDUCATION_SCHEMA = {
    "type": ["object", "null"],
    "required": ["assigned_elementary"],
    "properties": {
        "assigned_elementary": {
            "type": "object",
            "required": ["zone_name", "is_shared", "schools"],
            "properties": {
                "zone_name": {"type": "string"},
                "is_shared": {"type": "boolean"},
                "schools": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "required": ["school_id", "name", "is_branch", "distance_m"],
                        "properties": {
                            "school_id": {"type": "string"},
                            "name": {"type": "string"},
                            "is_branch": {"type": "boolean"},
                            "distance_m": {"type": "number"},
                        },
                    },
                },
            },
        },
    },
}

INSIGHT_RESPONSE_SCHEMA = {
    "type": "object",
    "required": [
        "status",
        "building",
        "radius_m",
        "radius_geometry",
        "as_of",
        "green",
        "change",
        "spec",
        "trades",
        "crime",
        "education",
        "my",
        "missing",
    ],
    "properties": {
        "status": {"enum": ["pending", "partial", "ready"]},
        "building": {
            "type": "object",
            "required": ["id", "pnu", "name", "dong_name", "address", "use_type", "geometry"],
        },
        "radius_m": {"enum": [500, 1000]},
        "radius_geometry": {
            "type": "object",
            "required": ["type", "coordinates"],
            "properties": {"type": {"const": "Polygon"}},
        },
        "as_of": {
            "type": "object",
            "required": [
                "satellite_period",
                "trade_synced_at",
                "register_synced_at",
                "crime_data_period",
                "building_source_date",
                "school_zone_date",
            ],
        },
        "green": _GREEN_SCHEMA,
        "change": _CHANGE_SCHEMA,
        "spec": {"type": ["object", "null"]},
        "trades": {"type": ["object", "null"]},
        "crime": _CRIME_SCHEMA,
        "education": _EDUCATION_SCHEMA,
        "my": {"type": ["object", "null"]},
        "missing": {"type": "array", "items": _MISSING_ENTRY_SCHEMA},
    },
    "additionalProperties": False,
}


def test_pending_response_matches_contract():
    building = _make_building(building_key="CTB1", gis_bldg_id="CTB1", pnu="3011010300101530097")
    client = APIClient()

    response = client.get(f"/api/buildings/{building.id}/insight", {"radius": 500})
    body = response.json()

    assert body["status"] == "pending"
    jsonschema.validate(body, INSIGHT_RESPONSE_SCHEMA)


def test_partial_response_matches_contract(tmp_path):
    from django.core.cache import cache

    from .test_insight_green_change import _make_green_product, _write_all_green_covering_building

    cache.clear()
    building = _make_building(building_key="CTB2", gis_bldg_id="CTB2", pnu="3011010300101530096")
    _write_all_green_covering_building(tmp_path / "green.tif")
    _make_green_product(tmp_path, "green")

    client = APIClient()
    response = client.get(f"/api/buildings/{building.id}/insight", {"radius": 500})
    body = response.json()

    assert body["status"] == "partial"
    jsonschema.validate(body, INSIGHT_RESPONSE_SCHEMA)


def test_ready_response_matches_contract(tmp_path):
    from django.core.cache import cache

    from crime.models import CrimeSegment
    from publicdata.models import School, SchoolZone, SchoolZoneSchool, Trade

    from .test_insight_green_change import (
        _make_green_product,
        _make_truecolor_product,
        _write_all_green_covering_building,
    )

    cache.clear()
    building = _make_building(
        building_key="CTB3",
        gis_bldg_id="CTB3",
        pnu="3011010300101530088",
        use_code="01000",
        use_name="공동주택",
    )
    Trade.objects.create(
        sgg_code="30110",
        pnu="OTHER_PNU",
        house_type=Trade.HouseType.APARTMENT,
        deal_type=Trade.DealType.SALE,
        deal_ym="2026-09",
        area_m2=100.0,
        price=50000,
        is_canceled=False,
        geom="SRID=4326;POINT(127.3851 36.3511)",
    )
    _write_all_green_covering_building(tmp_path / "green.tif")
    _make_green_product(tmp_path, "green")
    _make_truecolor_product(tmp_path, "cur", 2026, "summer")
    CrimeSegment.objects.create(
        objt_id="CTB3SEG",
        grad=5,
        data_period="2023-07/2024-06",
        geom="MULTIPOLYGON(((127.385 36.351, 127.3852 36.351, 127.3852 36.3512, 127.385 36.3512, 127.385 36.351)))",
    )
    zone = SchoolZone.objects.create(
        zone_id="CTB3Z",
        name="테스트통학구역",
        is_shared=False,
        education_office="테스트교육지원청",
        geom="MULTIPOLYGON(((127.385 36.351, 127.395 36.351, 127.395 36.361, 127.385 36.361, 127.385 36.351)))",
        source_date="2026-09-20",
    )
    school = School.objects.create(
        school_id="CTB3S",
        name="테스트초등학교",
        level=School.Level.ELEMENTARY,
        is_branch=False,
        is_active=True,
        geom="POINT(127.385 36.3545)",
        source_date="2026-10-01",
    )
    SchoolZoneSchool.objects.create(zone=zone, school=school)

    client = APIClient()
    response = client.get(f"/api/buildings/{building.id}/insight", {"radius": 500})
    body = response.json()

    assert body["status"] == "ready"
    jsonschema.validate(body, INSIGHT_RESPONSE_SCHEMA)
