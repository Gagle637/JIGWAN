import numpy as np
import pytest
import rasterio
from django.contrib.gis.geos import Polygon
from rasterio.transform import Affine
from rasterio.warp import transform_bounds

from buildings.models import Building, Region
from satellite.change_detection import CHANGE_ALGO_VERSION
from satellite.composite import ALGO_VERSION
from satellite.index_scaling import MASK_NODATA
from satellite.models import ChangeArea, RasterProduct, RegionStat
from satellite.radius_stats import (
    CHANGE_ACTIVE_AREA_RATIO_PCT,
    CHANGE_LITTLE_AREA_RATIO_PCT,
    _activity_level,
    catalog_product_ids,
    compute_change_stats,
    compute_green_stats,
)

_BBOX = (127.24, 36.18, 127.56, 36.50)

pytestmark = pytest.mark.django_db

_BUILDING_LON = 127.385
_BUILDING_LAT = 36.351
_MARGIN_DEG = 0.02
_RESOLUTION_M = 10


def _square_wkt(lon, lat, size=0.001):
    """(lon, lat)를 중심으로 한 정사각형. 모서리를 (lon,lat)에 두면 건물 중심(重心)이
    (lon,lat)에서 size/2만큼 동북쪽으로 밀려, 반경 버퍼 중심도 그만큼 어긋난다(이 테스트
    파일에서 쓰는 margin bbox·코그 경계는 모두 (lon,lat)를 중심으로 깔아서, 실제 PostgreSQL로
    돌려보니 50% 테스트가 ~45m 어긋나 있었다 — 감사에서 발견)."""
    half = size / 2
    return (
        f"POLYGON(({lon - half} {lat - half}, {lon + half} {lat - half}, "
        f"{lon + half} {lat + half}, {lon - half} {lat + half}, {lon - half} {lat - half}))"
    )


def _make_building(**overrides):
    defaults = dict(
        building_key="RB1",
        gis_bldg_id="RB1",
        pnu="3011010300101530099",
        bjd_code="3011010300",
        use_code="01000",
        use_name="공동주택",
        source_date="2026-10-06",
        geom=_square_wkt(_BUILDING_LON, _BUILDING_LAT),
    )
    defaults.update(overrides)
    return Building.objects.create(**defaults)


def _margin_bounds_32652():
    """건물 주변 500m 반경을 넉넉히 덮는 32652 bbox(여유 margin=0.02도 ≈ 2km)."""
    return transform_bounds(
        "EPSG:4326",
        "EPSG:32652",
        _BUILDING_LON - _MARGIN_DEG,
        _BUILDING_LAT - _MARGIN_DEG,
        _BUILDING_LON + _MARGIN_DEG,
        _BUILDING_LAT + _MARGIN_DEG,
    )


def _write_tile(path, left, bottom, right, top, array):
    width = array.shape[1]
    height = array.shape[0]
    transform = Affine(_RESOLUTION_M, 0, left, 0, -_RESOLUTION_M, top)
    profile = {
        "driver": "GTiff",
        "dtype": "uint8",
        "count": 1,
        "width": width,
        "height": height,
        "crs": "EPSG:32652",
        "transform": transform,
        "nodata": MASK_NODATA,
    }
    with rasterio.open(path, "w", **profile) as dst:
        dst.write(array, 1)


def _tile_shape(left, bottom, right, top):
    width = max(int((right - left) / _RESOLUTION_M), 1)
    height = max(int((top - bottom) / _RESOLUTION_M), 1)
    return height, width


def _write_half_green(path, left, bottom, right, top):
    """왼쪽 절반=녹지(1), 오른쪽 절반=유효하지만 녹지 아님(0) — ratio 50% 테스트용."""
    height, width = _tile_shape(left, bottom, right, top)
    array = np.zeros((height, width), dtype=np.uint8)
    array[:, : width // 2] = 1
    _write_tile(path, left, bottom, right, top, array)


def _write_all_green(path, left, bottom, right, top):
    height, width = _tile_shape(left, bottom, right, top)
    array = np.ones((height, width), dtype=np.uint8)
    _write_tile(path, left, bottom, right, top, array)


def _write_partial_valid_band(path, left, bottom, right, top, valid_half_width_m):
    """중심(=건물·반경 중심)에서 좌우로 valid_half_width_m씩, 폭 2*valid_half_width_m인
    세로띠만 유효(녹지)하고 나머지는 MASK_NODATA — insufficient_data 테스트용.

    예전엔 "전체 여유 bbox(margin=0.02도≈2.2km) 폭의 30%"를 왼쪽 끝부터 잘랐는데, 여유
    bbox가 반경(500m)보다 훨씬 커서 그 30%가 반경 원과 전혀 안 겹쳤다(실제 PostgreSQL로
    돌려보니 반경 시작 전 ~230m에서 끝나 coverage_pct=0으로 나옴, 감사에서 발견). 이제는
    반경 중심 기준 미터 단위로 띠를 둬서 실제로 겹치게 한다.
    """
    height, width = _tile_shape(left, bottom, right, top)
    array = np.full((height, width), MASK_NODATA, dtype=np.uint8)
    center_col = width // 2
    half_cols = max(int(valid_half_width_m / _RESOLUTION_M), 1)
    start = max(center_col - half_cols, 0)
    end = min(center_col + half_cols, width)
    array[:, start:end] = 1
    _write_tile(path, left, bottom, right, top, array)


def _make_green_product(tmp_path, name, year=2026, season="summer", **overrides):
    defaults = dict(
        product_type=RasterProduct.ProductType.GREEN_MASK,
        year=year,
        season=season,
        period_start=f"{year}-06-01",
        period_end=f"{year}-08-31",
        bbox=Polygon.from_bbox(_BBOX),
        cog_path=str(tmp_path / f"{name}.tif"),
        algo_version=ALGO_VERSION,
        scene_ids=[],
        is_published=True,
    )
    defaults.update(overrides)
    return RasterProduct.objects.create(**defaults)


def _make_truecolor_product(tmp_path, name, year, season, **overrides):
    defaults = dict(
        product_type=RasterProduct.ProductType.TRUECOLOR,
        year=year,
        season=season,
        period_start=f"{year}-06-01",
        period_end=f"{year}-08-31",
        bbox=Polygon.from_bbox(_BBOX),
        cog_path=str(tmp_path / f"{name}.tif"),
        algo_version=ALGO_VERSION,
        scene_ids=[],
        is_published=True,
    )
    defaults.update(overrides)
    return RasterProduct.objects.create(**defaults)


def _make_change_v2_product(tmp_path, name, year=2026, season="summer", region_code="30", **overrides):
    defaults = dict(
        product_type=RasterProduct.ProductType.CHANGE_MASK,
        year=year,
        season=season,
        period_start=f"{year}-06-01",
        period_end=f"{year}-08-31",
        compare_period=None,
        region_code=region_code,
        bbox=Polygon.from_bbox(_BBOX),
        cog_path=str(tmp_path / f"{name}.tif"),
        algo_version=CHANGE_ALGO_VERSION,
        scene_ids=[],
        is_published=True,
    )
    defaults.update(overrides)
    return RasterProduct.objects.create(**defaults)


def _change_square_wkt(lon, lat, size):
    # change_area.geom은 0009 마이그레이션으로 MultiPolygon이 됐다 — Polygon 문자열을
    # 그대로 넣으면 SpatialProxy가 타입 불일치로 TypeError를 낸다.
    return (
        f"MULTIPOLYGON((({lon} {lat}, {lon + size} {lat}, "
        f"{lon + size} {lat + size}, {lon} {lat + size}, {lon} {lat})))"
    )


# ---- compute_green_stats -------------------------------------------------


def test_compute_green_stats_empty_catalog_returns_none():
    building = _make_building()

    assert compute_green_stats(building, 500) is None


def test_compute_green_stats_single_cog_ratio(tmp_path):
    building = _make_building()
    left, bottom, right, top = _margin_bounds_32652()
    path = tmp_path / "green_half.tif"
    _write_half_green(path, left, bottom, right, top)
    _make_green_product(tmp_path, "green_half")

    stats = compute_green_stats(building, 500)

    assert stats is not None
    assert stats["ratio_pct"] == pytest.approx(50.0, abs=5.0)
    assert stats["coverage_pct"] == pytest.approx(100.0, abs=1.0)
    assert stats["series"] == [
        {
            "year": 2026,
            "season": "summer",
            "ratio_pct": stats["ratio_pct"],
            "coverage_pct": stats["coverage_pct"],
        }
    ]
    assert stats["product_ids"]


def test_compute_green_stats_multi_season_series(tmp_path):
    building = _make_building()
    left, bottom, right, top = _margin_bounds_32652()

    path_summer = tmp_path / "green_summer.tif"
    _write_all_green(path_summer, left, bottom, right, top)
    _make_green_product(tmp_path, "green_summer", year=2026, season="summer")

    path_spring = tmp_path / "green_spring.tif"
    _write_all_green(path_spring, left, bottom, right, top)
    _make_green_product(
        tmp_path,
        "green_spring",
        year=2026,
        season="spring",
        period_start="2026-03-01",
        period_end="2026-05-31",
    )

    stats = compute_green_stats(building, 500)

    assert [item["season"] for item in stats["series"]] == ["spring", "summer"]
    # 최신 계절(summer)이 series의 마지막 항목이고, ratio_pct도 그 값을 쓴다.
    assert stats["ratio_pct"] == pytest.approx(100.0, abs=1.0)


def test_compute_green_stats_sums_pixels_across_multiple_cogs_same_period(tmp_path):
    building = _make_building()
    left, bottom, right, top = _margin_bounds_32652()
    mid = (left + right) / 2

    path_a = tmp_path / "tile_a.tif"
    height_a, width_a = _tile_shape(left, bottom, mid, top)
    _write_tile(path_a, left, bottom, mid, top, np.ones((height_a, width_a), dtype=np.uint8))
    _make_green_product(tmp_path, "tile_a")

    path_b = tmp_path / "tile_b.tif"
    height_b, width_b = _tile_shape(mid, bottom, right, top)
    _write_tile(path_b, mid, bottom, right, top, np.ones((height_b, width_b), dtype=np.uint8))
    _make_green_product(tmp_path, "tile_b")

    stats = compute_green_stats(building, 500)

    assert len(stats["series"]) == 1  # 같은 (year, season)이라 한 항목으로 합산
    assert len(stats["product_ids"]) == 2
    assert stats["ratio_pct"] == pytest.approx(100.0, abs=1.0)


def test_compute_green_stats_insufficient_valid_ratio_is_null(tmp_path):
    building = _make_building()
    left, bottom, right, top = _margin_bounds_32652()
    path = tmp_path / "mostly_nodata.tif"
    # 반경(500m) 중심 기준 ±110m 띠만 유효 -> 원 면적의 대략 28%와 겹친다(원-현 면적 공식:
    # 1 - 2*(acos(d/R) - (d/R)*sqrt(1-(d/R)^2))/pi, d=110, R=500 -> ~0.278). 좌표계·픽셀
    # 격자 보정 때문에 실제 값은 이 근처에서 조금 움직일 수 있어 허용폭을 넓게 둔다.
    _write_partial_valid_band(path, left, bottom, right, top, valid_half_width_m=110)
    _make_green_product(tmp_path, "mostly_nodata")

    stats = compute_green_stats(building, 500)

    assert stats["ratio_pct"] is None  # spec 5-3: 유효 비율<50% -> insufficient_data
    assert stats["coverage_pct"] == pytest.approx(28.0, abs=8.0)


def test_compute_green_stats_includes_region_avg_and_diff(tmp_path):
    building = _make_building()
    region = Region.objects.create(
        region_code="30110",
        level="sigungu",
        name="테스트구",
        geom=(
            "MULTIPOLYGON(((127.0 36.0, 127.8 36.0, 127.8 36.7, "
            "127.0 36.7, 127.0 36.0)))"
        ),
    )
    left, bottom, right, top = _margin_bounds_32652()
    path = tmp_path / "green_half2.tif"
    _write_half_green(path, left, bottom, right, top)
    product = _make_green_product(tmp_path, "green_half2")
    RegionStat.objects.create(region=region, product=product, green_ratio=0.6)

    stats = compute_green_stats(building, 500)

    assert stats["region_avg_pct"] == 60.0
    assert stats["diff_pp"] == pytest.approx(stats["ratio_pct"] - 60.0, abs=0.01)


# ---- compute_change_stats --------------------------------------------------


def _make_v2_area(product, lon_offset=0.0, lat_offset=0.0, size=0.0012, period="1y", **overrides):
    defaults = dict(
        product=product, period=period, area_m2=1.0, delta_ndvi=-0.2, delta_ndbi=None,
        kind=ChangeArea.Kind.CLEARED, delta_brightness=0.1, soil_tone_median=0.1,
        geom=_change_square_wkt(_BUILDING_LON + lon_offset, _BUILDING_LAT + lat_offset, size),
    )
    defaults.update(overrides)
    return ChangeArea.objects.create(**defaults)


def test_compute_change_stats_empty_catalog_returns_none():
    building = _make_building()

    stats, reason = compute_change_stats(building, 500)

    assert stats is None
    assert reason == "no_satellite_data"


def test_compute_change_stats_truecolor_without_change_v2_returns_null_with_reason(tmp_path):
    """truecolor는 있어도 이 지역에 게시된 change_v2 결과가 없으면 변화 0이 아니라 change
    전체를 null로 둬야 한다."""
    building = _make_building()
    _make_truecolor_product(tmp_path, "cur", 2026, "summer")

    stats, reason = compute_change_stats(building, 500)

    assert stats is None
    assert reason == "no_change_v2_data"


def test_compute_change_stats_uses_only_latest_summer_v2_product(tmp_path):
    """같은 지역에 v2 결과가 두 해 있으면 가장 최근 여름 것만 쓰고 더하지 않는다."""
    building = _make_building()
    old_product = _make_change_v2_product(tmp_path, "chg_2025", year=2025)
    new_product = _make_change_v2_product(tmp_path, "chg_2026", year=2026)
    _make_v2_area(old_product)
    _make_v2_area(new_product, lon_offset=0.0002)

    stats, reason = compute_change_stats(building, 500)

    assert reason is None
    assert stats["area_count"] == 1
    assert stats["compare_year"] == 2026


def test_compute_change_stats_tiles_before_only_has_published_periods(tmp_path):
    building = _make_building()
    _make_truecolor_product(tmp_path, "cur", 2026, "summer")
    _make_truecolor_product(tmp_path, "y1", 2025, "summer")
    _make_truecolor_product(tmp_path, "y3", 2023, "summer")  # 2y(2024)는 없음
    _make_change_v2_product(tmp_path, "chg_v2")

    stats, reason = compute_change_stats(building, 500)

    assert reason is None
    assert stats["tiles"]["after"] is not None
    assert set(stats["tiles"]["before"].keys()) == {"1y", "3y"}
    assert stats["tiles"]["default_compare"] == "1y"
    assert stats["total_area_m2"] == 0.0
    assert stats["areas"] == []
    assert stats["compare_year"] == 2026


def test_compute_change_stats_default_compare_falls_back_when_1y_missing(tmp_path):
    building = _make_building()
    _make_truecolor_product(tmp_path, "cur", 2026, "summer")
    _make_truecolor_product(tmp_path, "y2", 2024, "summer")  # 1y(2025) 없음
    _make_change_v2_product(tmp_path, "chg_v2")

    stats, _ = compute_change_stats(building, 500)

    assert set(stats["tiles"]["before"].keys()) == {"2y"}
    assert stats["tiles"]["default_compare"] == "2y"


def test_compute_change_stats_aggregates_change_areas_in_radius(tmp_path):
    building = _make_building()
    product = _make_change_v2_product(tmp_path, "chg1")

    # 반경(500m) 안 — 거리·면적이 서로 다른 4개
    for lon_offset, lat_offset, size in (
        (0.0, 0.0, 0.0012),
        (0.001, 0.0, 0.0009),
        (-0.001, 0.0, 0.0006),
        (0.0, 0.001, 0.0003),
    ):
        _make_v2_area(product, lon_offset=lon_offset, lat_offset=lat_offset, size=size)
    # 반경 밖(수 km) — 제외돼야 함
    _make_v2_area(product, lon_offset=0.1, size=0.001)

    stats, reason = compute_change_stats(building, 500)

    assert reason is None
    assert len(stats["areas"]) == 3  # 최대 3개(spec 3-2-5)
    assert stats["area_count"] == 4  # areas는 상위 3개로 잘리지만 전체 구역 수는 4
    sizes = [area["area_m2"] for area in stats["areas"]]
    assert sizes == sorted(sizes, reverse=True)
    for area in stats["areas"]:
        assert {"id", "area_m2", "distance_m", "period", "geometry"} <= area.keys()
        assert "kind" not in area
        assert "changed_from_year" not in area
        assert "changed_to_year" not in area


def test_compute_change_stats_nearest_distance_catches_small_area_outside_top3(tmp_path):
    """리포트 v5 설계(§1-5): 면적 상위 3개(areas)에 못 들어가는 작은 구역이 실제로는
    가장 가까울 수 있다 — nearest_distance_m은 areas와 별개로 전체 구역을 거리 기준으로
    다시 봐야 한다."""
    building = _make_building()
    product = _make_change_v2_product(tmp_path, "chg1")

    # _change_square_wkt(lon, lat, size)는 (lon, lat)를 정사각형의 남서쪽 모서리로 보고
    # 북동쪽으로 size만큼 늘린다(정사각형 중심이 아니다) — 그래서 건물에서부터의 실제
    # 거리는 각 모서리 좌표로 직접 계산해 뒀다(건물은 (lon,lat) 중심 ±0.0005도 정사각형).
    # 크고 먼 구역 3개(변 길이 ~134m, 건물에서 ~134~167m) — area 상위 3개를 채운다.
    for lon_offset, lat_offset in ((0.002, 0.0), (-0.0035, 0.0), (0.0, 0.002)):
        _make_v2_area(product, lon_offset=lon_offset, lat_offset=lat_offset, size=0.0015)
    # 작고 건물에 훨씬 가까움(변 길이 ~9m, 건물에서 ~18m) — 위 3개보다 작아 areas 상위
    # 3개에서 잘려야 하지만 거리는 가장 가깝다.
    _make_v2_area(product, lon_offset=0.0007, size=0.0001)

    stats, reason = compute_change_stats(building, 500)

    assert reason is None
    assert len(stats["areas"]) == 3
    nearest_in_areas = min(area["distance_m"] for area in stats["areas"])
    assert stats["nearest_distance_m"] < nearest_in_areas
    assert stats["nearest_area_m2"] not in [area["area_m2"] for area in stats["areas"]]


def test_compute_change_stats_nearest_distance_is_none_without_change_areas(tmp_path):
    building = _make_building()
    _make_truecolor_product(tmp_path, "cur", 2026, "summer")
    _make_change_v2_product(tmp_path, "chg_v2")

    stats, reason = compute_change_stats(building, 500)

    assert reason is None
    assert stats["areas"] == []
    assert stats["area_count"] == 0
    assert stats["nearest_distance_m"] is None
    assert stats["nearest_area_m2"] is None


def test_compute_change_stats_periods_always_three_with_correct_year_ranges(tmp_path):
    """periods는 최신부터 항상 3개(1y/2y/3y)이고, 변화가 없는 기간도 빈 채로 들어간다."""
    building = _make_building()
    _make_change_v2_product(tmp_path, "chg1", year=2026)

    stats, reason = compute_change_stats(building, 500)

    assert reason is None
    periods_by_name = {p["period"]: p for p in stats["periods"]}
    assert set(periods_by_name) == {"1y", "2y", "3y"}
    assert periods_by_name["1y"]["from_year"] == 2025
    assert periods_by_name["1y"]["to_year"] == 2026
    assert periods_by_name["2y"]["from_year"] == 2024
    assert periods_by_name["2y"]["to_year"] == 2025
    assert periods_by_name["3y"]["from_year"] == 2023
    assert periods_by_name["3y"]["to_year"] == 2024
    for period in periods_by_name.values():
        assert period["total_area_m2"] == 0.0
        assert period["area_ratio_pct"] == 0.0
        assert period["area_count"] == 0
        assert period["areas"] == []


def test_compute_change_stats_merges_adjacent_areas_in_same_period(tmp_path):
    """1m 이내로 맞닿은 같은 기간의 구역은(헐린 땅·채워진 땅이 섞여도) 하나로 합친다."""
    import math

    building = _make_building()
    product = _make_change_v2_product(tmp_path, "chg1")
    size_a, size_b = 0.0003, 0.0006
    area_a = _make_v2_area(
        product, lon_offset=0.0, lat_offset=0.0, size=size_a,
        kind=ChangeArea.Kind.CLEARED, period="1y",
    )
    area_b = _make_v2_area(
        product, lon_offset=size_a, lat_offset=0.0, size=size_b,
        kind=ChangeArea.Kind.FILLED, period="1y",
    )

    stats, reason = compute_change_stats(building, 500)

    assert reason is None
    period_1y = next(p for p in stats["periods"] if p["period"] == "1y")
    assert period_1y["area_count"] == 1
    assert len(period_1y["areas"]) == 1
    merged = period_1y["areas"][0]
    assert merged["id"] == area_b.id  # b가 더 큼

    m_per_deg_lat = 111320.0
    m_per_deg_lon = 111320.0 * math.cos(math.radians(_BUILDING_LAT))
    expected_area_m2 = (size_a * size_a + size_b * size_b) * m_per_deg_lat * m_per_deg_lon
    assert merged["area_m2"] == pytest.approx(expected_area_m2, rel=0.05)
    assert merged["distance_m"] < 10.0  # area_a가 건물 바로 옆이라 거의 0에 가까움


def test_compute_change_stats_activity_level_little_without_any_baseline(tmp_path):
    """ChangeActivityBaseline을 아예 만들지 않아도 activity_level이 나온다."""
    building = _make_building()
    product = _make_change_v2_product(tmp_path, "chg1")
    _make_v2_area(product, area_m2=1.0, size=0.0001, period="1y")

    stats, _ = compute_change_stats(building, 500)

    assert stats["activity_level"] == "little"


def test_compute_change_stats_activity_level_active_with_large_1y_area(tmp_path):
    building = _make_building()
    product = _make_change_v2_product(tmp_path, "chg1")
    # 500m 반경 넓이(≈785,398㎡)의 5%(≈39,270㎡)를 넉넉히 넘는 큰 변화.
    _make_v2_area(product, area_m2=50000.0, size=0.01, period="1y")

    stats, _ = compute_change_stats(building, 500)

    assert stats["activity_level"] == "active"


def test_activity_level_boundary_values_directly():
    assert _activity_level(0.0) == "little"
    assert _activity_level(CHANGE_LITTLE_AREA_RATIO_PCT - 0.001) == "little"
    assert _activity_level(CHANGE_LITTLE_AREA_RATIO_PCT) == "normal"
    assert _activity_level(CHANGE_ACTIVE_AREA_RATIO_PCT - 0.001) == "normal"
    assert _activity_level(CHANGE_ACTIVE_AREA_RATIO_PCT) == "active"


def test_catalog_product_ids_only_includes_latest_change_v2_product(tmp_path):
    building = _make_building()
    old_product = _make_change_v2_product(tmp_path, "chg_2025", year=2025)
    new_product = _make_change_v2_product(tmp_path, "chg_2026", year=2026)

    ids = catalog_product_ids(building, 500)

    assert new_product.id in ids
    assert old_product.id not in ids
