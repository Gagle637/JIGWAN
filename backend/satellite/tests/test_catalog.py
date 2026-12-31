import numpy as np
import pytest
import rasterio
from django.contrib.gis.geos import Polygon
from rasterio.transform import Affine

from core.models import ServiceArea
from satellite.catalog import VALID_RATIO_MIN, run_catalog_publish, validate_and_publish
from satellite.change_detection import CHANGE_ALGO_VERSION
from satellite.cog import grid_transform
from satellite.composite import ALGO_VERSION
from satellite.index_scaling import INDEX_NODATA, MASK_NODATA
from satellite.models import RasterProduct

pytestmark = pytest.mark.django_db

_GRID = {
    "crs": "EPSG:32652",
    "resolution_m": 10,
    "minx": 341700,
    "miny": 4004820,
    "maxx": 371040,
    "maxy": 4040880,
    "width": 2934,
    "height": 3606,
}
_BBOX = (127.24, 36.18, 127.56, 36.50)


@pytest.fixture(autouse=True)
def _service_area_grid(db):
    """migration 0004가 service_area "30" 행을 만들어 두지만 grid는 비어 있다 — 테스트
    래스터와 같은 _GRID를 넣어 get_grid("30")이 쓰게 한다(다지역 지원 2단계)."""
    ServiceArea.objects.filter(sido_code="30").update(grid=_GRID)


def _write_raster(path, array, dtype, nodata, crs=None, transform=None):
    grid = _GRID
    profile = {
        "driver": "GTiff",
        "dtype": dtype,
        "count": 1,
        "width": array.shape[1],
        "height": array.shape[0],
        "crs": crs or grid["crs"],
        "transform": transform or grid_transform(grid),
        "nodata": nodata,
    }
    with rasterio.open(path, "w", **profile) as dst:
        dst.write(array, 1)


def _make_product(tmp_path, product_type, array, dtype, nodata, name, **raster_kwargs):
    path = tmp_path / f"{name}.tif"
    _write_raster(path, array, dtype, nodata, **raster_kwargs)
    bbox = Polygon.from_bbox(_BBOX)
    return RasterProduct.objects.create(
        product_type=product_type,
        year=2026,
        season="summer",
        period_start="2026-06-01",
        period_end="2026-08-31",
        bbox=bbox,
        cog_path=str(path),
        algo_version=ALGO_VERSION,
        scene_ids=[],
        is_published=False,
    )


def _grid_full(value, dtype=np.int16):
    grid = _GRID
    return np.full((grid["height"], grid["width"]), value, dtype=dtype)


def test_publishes_when_valid_ratio_above_threshold(tmp_path):
    grid = _GRID
    array = _grid_full(INDEX_NODATA)
    valid_count = int(grid["width"] * grid["height"] * 0.2)  # 20% >= 10% 기준
    flat = array.reshape(-1)
    flat[:valid_count] = 3000  # ndvi=0.3, 정상 범위
    array = flat.reshape(array.shape)

    product = _make_product(tmp_path, "ndvi", array, "int16", INDEX_NODATA, "ndvi_ok")

    result = validate_and_publish(product, "30")

    product.refresh_from_db()
    assert result is True
    assert product.is_published is True
    assert product.valid_ratio == pytest.approx(0.2, abs=0.01)


def test_rejects_when_valid_ratio_below_threshold(tmp_path):
    grid = _GRID
    array = _grid_full(INDEX_NODATA)
    valid_count = int(grid["width"] * grid["height"] * 0.05)  # 5% < 10% 기준
    flat = array.reshape(-1)
    flat[:valid_count] = 3000
    array = flat.reshape(array.shape)

    product = _make_product(tmp_path, "ndvi", array, "int16", INDEX_NODATA, "ndvi_low")

    result = validate_and_publish(product, "30")

    product.refresh_from_db()
    assert result is False
    assert product.is_published is False
    assert product.valid_ratio == pytest.approx(0.05, abs=0.01)  # 실패해도 측정값은 기록


def test_rejects_value_out_of_range_for_ndvi(tmp_path):
    grid = _GRID
    array = _grid_full(INDEX_NODATA)
    valid_count = int(grid["width"] * grid["height"] * 0.5)
    flat = array.reshape(-1)
    flat[:valid_count] = 15000  # ndvi=1.5, 정상 범위 [-1,1] 밖(계산 버그 신호)
    array = flat.reshape(array.shape)

    product = _make_product(tmp_path, "ndvi", array, "int16", INDEX_NODATA, "ndvi_bad_range")

    result = validate_and_publish(product, "30")

    product.refresh_from_db()
    assert result is False
    assert product.is_published is False


def test_truecolor_skips_value_range_check(tmp_path):
    grid = _GRID
    array = np.full((grid["height"], grid["width"]), 5000, dtype=np.uint16)  # 전부 유효(100%)

    product = _make_product(tmp_path, "truecolor", array, "uint16", 0, "truecolor_ok")

    result = validate_and_publish(product, "30")

    assert result is True  # 값범위 검사는 ndvi/ndbi만(결정 사항 11)


def test_grid_mismatch_rejected(tmp_path):
    # _GRID와 다른 transform(해상도 20m)의 작은 래스터
    small_transform = Affine(20, 0, 300000, 0, -20, 4000000)
    array = np.full((50, 50), 3000, dtype=np.int16)
    path = tmp_path / "mismatch.tif"
    _write_raster(path, array, "int16", INDEX_NODATA, transform=small_transform)

    bbox = Polygon.from_bbox(_BBOX)
    product = RasterProduct.objects.create(
        product_type="ndvi",
        year=2026,
        season="summer",
        period_start="2026-06-01",
        period_end="2026-08-31",
        bbox=bbox,
        cog_path=str(path),
        algo_version=ALGO_VERSION,
        scene_ids=[],
        is_published=False,
    )

    result = validate_and_publish(product, "30")

    product.refresh_from_db()
    assert result is False
    assert product.is_published is False


def test_valid_ratio_min_constant():
    assert VALID_RATIO_MIN == 0.10


# ---- run_catalog_publish: algo_version 필터·늦은 게시 뒤처리 ----


def _make_published_ndvi(sido_code, year):
    bbox = Polygon.from_bbox(_BBOX)
    return RasterProduct.objects.create(
        region_code=sido_code, product_type="ndvi", year=year, season="summer",
        period_start=f"{year}-06-01", period_end=f"{year}-08-31",
        bbox=bbox, cog_path="/tmp/fake_ndvi.tif", algo_version=ALGO_VERSION,
        scene_ids=[], is_published=True,
    )


def test_run_catalog_publish_finds_change_mask_v2_candidates(tmp_path):
    """algo_version 필터가 공용 ALGO_VERSION 하나뿐이면 change_mask(v2, CHANGE_ALGO_VERSION)가
    영원히 안 걸려 게시되지 않는다 — Q(ALGO_VERSION)|Q(CHANGE_ALGO_VERSION)로 고친 뒤 실제로
    게시되는지 확인한다."""
    array = np.full((_GRID["height"], _GRID["width"]), 1, dtype=np.uint8)
    path = tmp_path / "change_mask_v2.tif"
    _write_raster(path, array, "uint8", MASK_NODATA)

    bbox = Polygon.from_bbox(_BBOX)
    product = RasterProduct.objects.create(
        region_code="30", product_type="change_mask", year=2026, season="summer",
        period_start="2026-06-01", period_end="2026-08-31", compare_period=None,
        bbox=bbox, cog_path=str(path), algo_version=CHANGE_ALGO_VERSION, scene_ids=[],
        is_published=False,
    )

    run_catalog_publish(2026, "summer", "30")

    product.refresh_from_db()
    assert product.is_published is True


def test_catch_up_recomputes_and_republishes_latest_summer_once(monkeypatch):
    """늦게 게시된 과거 여름(2024)을 게시해도, 이미 있는 "가장 최근 여름"(2026)의 변화
    계산을 다시 하고 다시 게시해야 한다 — 그리고 딱 한 번만, 끝없이 반복되지 않아야
    한다(catalog_publish가 자기 자신을 다시 부르는 구조라 감사가 필요했음)."""
    _make_published_ndvi("30", 2024)
    _make_published_ndvi("30", 2026)

    calls = []
    monkeypatch.setattr(
        "satellite.catalog.run_change_analysis_v2",
        lambda year, season, sido: calls.append((year, season, sido)),
    )

    run_catalog_publish(2024, "summer", "30")

    assert calls == [(2026, "summer", "30")]


def test_catch_up_does_nothing_when_just_published_year_is_already_latest(monkeypatch):
    _make_published_ndvi("30", 2026)

    calls = []
    monkeypatch.setattr(
        "satellite.catalog.run_change_analysis_v2",
        lambda year, season, sido: calls.append((year, season, sido)),
    )

    run_catalog_publish(2026, "summer", "30")

    assert calls == []
