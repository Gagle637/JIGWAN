import importlib

import pytest
from django.apps import apps as django_apps

from accounts.models import User
from buildings.models import Building
from favorites.models import FavoriteFolder, UserBuilding

pytestmark = pytest.mark.django_db

_migration = importlib.import_module("favorites.migrations.0003_remap_palette_colors")


def _square_wkt(lon, lat, size=0.001):
    return (
        f"POLYGON(({lon} {lat}, {lon + size} {lat}, "
        f"{lon + size} {lat + size}, {lon} {lat + size}, {lon} {lat}))"
    )


def _make_building(**overrides):
    defaults = dict(
        building_key="CMB1",
        gis_bldg_id="CMB1",
        pnu="3011010300101530091",
        bjd_code="3011010300",
        use_code="01000",
        use_name="공동주택",
        source_date="2026-10-06",
        geom=_square_wkt(127.385, 36.351),
    )
    defaults.update(overrides)
    return Building.objects.create(**defaults)


def _make_user(email="colormigrate@example.com"):
    return User.objects.create_user(email=email, password="correct-horse-battery")


def test_remap_forward_merges_old_colors_and_keeps_null():
    user = _make_user()
    orange = FavoriteFolder.objects.create(user=user, name="주황", color="#e8590c")
    red = FavoriteFolder.objects.create(user=user, name="빨강", color="#e03131")
    no_color = FavoriteFolder.objects.create(user=user, name="무색", color=None)

    _migration.remap_forward(django_apps, None)

    orange.refresh_from_db()
    red.refresh_from_db()
    no_color.refresh_from_db()
    assert orange.color == "#b4584a"
    assert red.color == "#b4584a"
    assert no_color.color is None


def test_remap_forward_applies_to_marks_too():
    user = _make_user()
    building = _make_building()
    mark = UserBuilding.objects.create(user=user, building=building, color="#1971c2")

    _migration.remap_forward(django_apps, None)

    mark.refresh_from_db()
    assert mark.color == "#4f6d8a"


def test_remap_backward_restores_a_representative_old_color():
    user = _make_user()
    folder = FavoriteFolder.objects.create(user=user, name="적색", color="#b4584a")

    _migration.remap_backward(django_apps, None)

    folder.refresh_from_db()
    assert folder.color == "#e8590c"
