import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from .test_insight_green_change import _make_building

pytestmark = pytest.mark.django_db


def test_insight_response_includes_dong_name_when_present():
    cache.clear()
    building = _make_building(
        building_key="IGD1", gis_bldg_id="IGD1", pnu="3011010300101530080",
        dong_name="108동",
    )
    client = APIClient()

    response = client.get(f"/api/buildings/{building.id}/insight", {"radius": 500})
    body = response.json()

    assert body["building"]["dong_name"] == "108동"


def test_insight_response_dong_name_is_null_when_missing():
    cache.clear()
    building = _make_building(
        building_key="IGD2", gis_bldg_id="IGD2", pnu="3011010300101530081",
        dong_name=None,
    )
    client = APIClient()

    response = client.get(f"/api/buildings/{building.id}/insight", {"radius": 500})
    body = response.json()

    assert body["building"]["dong_name"] is None
