import pytest
from django.contrib.gis.geos import Polygon
from django.utils import timezone

from buildings.models import Region
from satellite.models import ChangeActivityBaseline, RasterProduct, RegionStat

pytestmark = pytest.mark.django_db

_BBOX = (127.0, 36.0, 127.5, 36.5)


def _make_region(sido_code="30"):
    return Region.objects.get_or_create(
        region_code=sido_code,
        defaults={
            "level": "sido",
            "name": "대전광역시",
            "geom": (
                "MULTIPOLYGON((("
                f"{_BBOX[0]} {_BBOX[1]}, {_BBOX[2]} {_BBOX[1]}, "
                f"{_BBOX[2]} {_BBOX[3]}, {_BBOX[0]} {_BBOX[3]}, {_BBOX[0]} {_BBOX[1]}"
                ")))"
            ),
        },
    )[0]


def _make_product(algo_version="green_v1", product_type="ndvi"):
    return RasterProduct.objects.create(
        region_code="30", product_type=product_type, year=2026, season="summer",
        period_start="2026-06-01", period_end="2026-08-31", bbox=Polygon.from_bbox(_BBOX),
        cog_path="/tmp/fake.tif", algo_version=algo_version, scene_ids=[],
    )


def test_region_stat_str_shows_green_ratio():
    region = _make_region()
    product = _make_product()
    stat = RegionStat.objects.create(region=region, product=product, green_ratio=0.42)

    assert str(stat) == f"{region.region_code} / {product.id}: 0.42"


def test_change_activity_baseline_str_shows_radius_and_product():
    region = _make_region()
    product = _make_product(algo_version="change_v2", product_type="change_mask")
    baseline = ChangeActivityBaseline.objects.create(
        region=region, radius_m=500, product=product, sample_count=10, pct_zero=0.5,
        p25_area_m2=0.0, p50_area_m2=0.0, p67_area_m2=0.0, p75_area_m2=100.0,
        p90_area_m2=200.0, computed_at=timezone.now(),
    )

    assert str(baseline) == (
        f"change_activity_baseline({region.region_code}, 500m, product={product.id})"
    )
