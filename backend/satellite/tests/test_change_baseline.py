import pytest
from django.contrib.gis.geos import Polygon

from buildings.models import Building, Region
from core.jobs import SkipJob
from satellite.change_baseline import RADII_M, run_change_baseline
from satellite.change_detection import CHANGE_ALGO_VERSION
from satellite.models import ChangeActivityBaseline, ChangeArea, RasterProduct

pytestmark = pytest.mark.django_db

_BBOX = (127.0, 36.0, 127.5, 36.5)


def _region_multipolygon_wkt(minx, miny, maxx, maxy):
    return f"MULTIPOLYGON((({minx} {miny}, {maxx} {miny}, {maxx} {maxy}, {minx} {maxy}, {minx} {miny})))"


def _square_wkt(lon, lat, size=0.0005):
    return (
        f"POLYGON(({lon} {lat}, {lon + size} {lat}, "
        f"{lon + size} {lat + size}, {lon} {lat + size}, {lon} {lat}))"
    )


def _multi_square_wkt(lon, lat, size=0.0005):
    return (
        f"MULTIPOLYGON((({lon} {lat}, {lon + size} {lat}, "
        f"{lon + size} {lat + size}, {lon} {lat + size}, {lon} {lat})))"
    )


def _make_region(sido_code="30"):
    return Region.objects.get_or_create(
        region_code=sido_code,
        defaults={
            "level": "sido",
            "name": "대전광역시",
            "geom": _region_multipolygon_wkt(*_BBOX),
        },
    )[0]


def _make_building(**overrides):
    defaults = dict(
        building_key=f"B{overrides.get('pnu', 'X')}",
        gis_bldg_id=f"B{overrides.get('pnu', 'X')}",
        pnu="30000000000000000001",
        bjd_code="3011010300",
        use_code="01000",
        use_name="공동주택",
        source_date="2026-10-06",
        geom=_square_wkt(127.30, 36.30),
    )
    defaults.update(overrides)
    return Building.objects.create(**defaults)


def _make_change_mask_product(sido_code="30", year=2026, published=True):
    return RasterProduct.objects.create(
        region_code=sido_code, product_type="change_mask", year=year, season="summer",
        period_start=f"{year}-06-01", period_end=f"{year}-08-31", compare_period=None,
        bbox=Polygon.from_bbox(_BBOX), cog_path="/tmp/fake_change_mask_v2.tif",
        algo_version=CHANGE_ALGO_VERSION, scene_ids=[], is_published=published,
    )


def test_skips_when_no_published_change_mask_v2():
    _make_region()

    with pytest.raises(SkipJob):
        run_change_baseline("30")


def test_dedupes_same_pnu_and_excludes_non_apartment_and_inactive():
    _make_region()
    product = _make_change_mask_product()

    # 같은 단지(PNU 하나)의 동 두 개 -> 표본에선 한 번만 세야 한다.
    _make_building(pnu="PNU_A", building_key="A1", gis_bldg_id="A1", geom=_square_wkt(127.30, 36.30))
    _make_building(pnu="PNU_A", building_key="A2", gis_bldg_id="A2", geom=_square_wkt(127.3002, 36.30))

    # 변화가 가까이 있는 두 번째 단지(PNU_B) — 500m 안에 ChangeArea가 걸리게 한다.
    _make_building(pnu="PNU_B", building_key="B1", gis_bldg_id="B1", geom=_square_wkt(127.31, 36.31))
    ChangeArea.objects.create(
        product=product, period="1y", area_m2=1234.0, delta_ndvi=-0.2, delta_ndbi=None,
        kind=ChangeArea.Kind.CLEARED, delta_brightness=0.1, soil_tone_median=0.1,
        geom=_multi_square_wkt(127.3101, 36.3101, size=0.0008),
    )

    # 공동주택이 아님 -> 표본에서 빠져야 한다.
    _make_building(
        pnu="PNU_C", building_key="C1", gis_bldg_id="C1", use_name="단독주택",
        geom=_square_wkt(127.32, 36.32),
    )
    # 비활성 건물 -> 표본에서 빠져야 한다.
    _make_building(
        pnu="PNU_D", building_key="D1", gis_bldg_id="D1", is_active=False,
        geom=_square_wkt(127.33, 36.33),
    )

    result = run_change_baseline("30")

    assert result["product_id"] == product.id
    assert sorted(result["radii"]) == sorted(RADII_M)

    for radius_m in RADII_M:
        baseline = ChangeActivityBaseline.objects.get(
            region__region_code="30", radius_m=radius_m, product=product
        )
        assert baseline.sample_count == 2  # PNU_A(동 2개 중 1개만) + PNU_B
        assert baseline.pct_zero == pytest.approx(0.5)
        assert 0 <= baseline.p25_area_m2 <= baseline.p50_area_m2
        assert baseline.p50_area_m2 <= baseline.p67_area_m2 <= baseline.p75_area_m2
        assert baseline.p75_area_m2 <= baseline.p90_area_m2
        assert baseline.p90_area_m2 > 0


def test_rerunning_updates_existing_row_instead_of_duplicating():
    _make_region()
    product = _make_change_mask_product()
    _make_building(pnu="PNU_A")

    run_change_baseline("30")
    run_change_baseline("30")

    assert ChangeActivityBaseline.objects.filter(product=product).count() == len(RADII_M)
