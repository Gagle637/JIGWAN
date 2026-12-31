import io
from datetime import datetime, timezone

import pytest
from django.contrib.gis.geos import Polygon
from django.core.management import call_command

from buildings.models import Region
from satellite.change_detection import CHANGE_ALGO_VERSION
from satellite.models import ChangeActivityBaseline, RasterProduct

pytestmark = pytest.mark.django_db


def _make_region(sido_code="30"):
    return Region.objects.get_or_create(
        region_code=sido_code,
        defaults={
            "level": "sido",
            "name": "대전광역시",
            "geom": (
                "MULTIPOLYGON(((127.0 36.0, 127.5 36.0, 127.5 36.5, 127.0 36.5, 127.0 36.0)))"
            ),
        },
    )[0]


def test_reports_no_distribution_yet():
    out = io.StringIO()
    call_command("show_change_baseline", "--sido", "30", stdout=out)
    assert "아직 계산된 분포가 없음" in out.getvalue()


def test_reports_stored_distribution():
    region = _make_region()
    product = RasterProduct.objects.create(
        region_code="30", product_type="change_mask", year=2026, season="summer",
        period_start="2026-06-01", period_end="2026-08-31", compare_period=None,
        bbox=Polygon.from_bbox((127.0, 36.0, 127.5, 36.5)), cog_path="/tmp/x.tif",
        algo_version=CHANGE_ALGO_VERSION, scene_ids=[], is_published=True,
    )
    ChangeActivityBaseline.objects.create(
        region=region, radius_m=500, product=product, sample_count=42, pct_zero=0.3,
        p25_area_m2=0, p50_area_m2=100, p67_area_m2=200, p75_area_m2=300, p90_area_m2=900,
        computed_at=datetime(2026, 12, 31, tzinfo=timezone.utc),
    )

    out = io.StringIO()
    call_command("show_change_baseline", "--sido", "30", stdout=out)

    output = out.getvalue()
    assert "표본 42개" in output
    assert "30.0%" in output
    assert "900" in output
    assert "1000m: 아직 계산된 분포가 없음" in output
