import pytest
from django.contrib.gis.geos import Polygon

from core.models import ServiceArea
from layers.models import MapLayer
from layers.registry import serialize_layer, sync_cog_layer
from satellite.composite import ALGO_VERSION
from satellite.models import RasterProduct

_BBOX_30 = (127.24, 36.18, 127.56, 36.50)
_BBOX_36 = (127.0, 36.0, 127.3, 36.3)

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _service_areas():
    ServiceArea.objects.update_or_create(
        sido_code="30",
        defaults={"name": "대전", "bbox_minx": _BBOX_30[0], "bbox_miny": _BBOX_30[1],
                  "bbox_maxx": _BBOX_30[2], "bbox_maxy": _BBOX_30[3]},
    )
    ServiceArea.objects.update_or_create(
        sido_code="36",
        defaults={"name": "세종", "bbox_minx": _BBOX_36[0], "bbox_miny": _BBOX_36[1],
                  "bbox_maxx": _BBOX_36[2], "bbox_maxy": _BBOX_36[3]},
    )


def _make_product(
    product_type, period_start, period_end, cog_path, year=2026, season="summer", region_code="30",
    **overrides,
):
    defaults = dict(
        region_code=region_code,
        product_type=product_type,
        year=year,
        season=season,
        period_start=period_start,
        period_end=period_end,
        bbox=Polygon.from_bbox(_BBOX_30),
        cog_path=cog_path,
        algo_version=ALGO_VERSION,
        scene_ids=[],
        is_published=True,
    )
    defaults.update(overrides)
    return RasterProduct.objects.create(**defaults)


def _make_layer(slug, **overrides):
    defaults = dict(
        slug=slug, name=slug, group="satellite", source_type=MapLayer.SourceType.TITILER,
        source_params={},
    )
    defaults.update(overrides)
    return MapLayer.objects.create(**defaults)


def test_sync_cog_layer_adds_region_entry_with_year_in_attribution():
    layer = _make_layer("green_mask")
    product = _make_product(
        RasterProduct.ProductType.GREEN_MASK, "2026-06-01", "2026-08-31", "/new/path.tif"
    )

    updated = sync_cog_layer(product)

    layer.refresh_from_db()
    assert updated is True
    region = layer.source_params["regions"]["30"]
    assert region["region_code"] == "30"
    assert region["bbox"] == list(_BBOX_30)
    assert region["season"] == "2026-summer"
    assert region["attribution"] == "Contains modified Copernicus Sentinel data 2026"
    assert "tile_url" not in region  # 저장하지 않고 조회할 때 만든다
    assert layer.synced_at is not None


def test_sync_cog_layer_skips_when_period_start_is_older_for_that_region():
    layer = _make_layer(
        "green_mask",
        source_params={"regions": {"30": {
            "region_code": "30", "bbox": list(_BBOX_30), "tile_url": "/current.png",
            "season": "2026-summer", "period_start": "2026-06-01",
            "attribution": "Contains modified Copernicus Sentinel data 2026",
        }}},
    )
    product = _make_product(
        RasterProduct.ProductType.GREEN_MASK, "2026-03-01", "2026-05-31", "/backfill/path.tif",
        season="spring",
    )

    updated = sync_cog_layer(product)

    layer.refresh_from_db()
    assert updated is False
    assert layer.source_params["regions"]["30"]["tile_url"] == "/current.png"


def test_sync_cog_layer_skips_when_no_matching_layer_registered():
    product = _make_product(
        RasterProduct.ProductType.NDVI, "2026-06-01", "2026-08-31", "/ndvi/path.tif"
    )

    assert sync_cog_layer(product) is False


def test_sync_cog_layer_handles_truecolor_product_type_via_before_after_slug():
    layer = _make_layer("before_after")
    product = _make_product(
        RasterProduct.ProductType.TRUECOLOR, "2026-06-01", "2026-08-31", "/truecolor/path.tif"
    )

    updated = sync_cog_layer(product)

    layer.refresh_from_db()
    assert updated is True
    assert layer.source_params["regions"]["30"]["season"] == "2026-summer"


def test_sync_cog_layer_updates_only_that_regions_entry_leaving_others_untouched():
    """대전(30)이 새로 게시돼도 세종(36)의 기존 항목은 그대로 남아야 한다(지역별 적용)."""
    layer = _make_layer(
        "green_mask",
        source_params={"regions": {"36": {
            "region_code": "36", "bbox": list(_BBOX_36), "tile_url": "/sejong.png",
            "season": "2026-summer", "period_start": "2026-06-01",
            "attribution": "Contains modified Copernicus Sentinel data 2026",
        }}},
    )
    product = _make_product(
        RasterProduct.ProductType.GREEN_MASK, "2026-06-01", "2026-08-31", "/daejeon.tif",
        region_code="30",
    )

    updated = sync_cog_layer(product)

    layer.refresh_from_db()
    assert updated is True
    regions = layer.source_params["regions"]
    assert set(regions.keys()) == {"30", "36"}
    assert regions["36"]["tile_url"] == "/sejong.png"  # 안 건드려짐
    assert regions["30"]["region_code"] == "30"


# ---- serialize_layer: regions 리스트 변환 + 레이어 전체 attribution 연도 범위 ----


def test_serialize_layer_converts_regions_dict_to_sorted_list():
    layer = _make_layer(
        "before_after",
        source_params={"regions": {
            "36": {"region_code": "36", "bbox": list(_BBOX_36),
                   "season": "2026-summer", "period_start": "2026-06-01",
                   "attribution": "Contains modified Copernicus Sentinel data 2026"},
            "30": {"region_code": "30", "bbox": list(_BBOX_30),
                   "season": "2025-summer", "period_start": "2025-06-01",
                   "attribution": "Contains modified Copernicus Sentinel data 2025"},
        }},
    )
    _make_product(
        RasterProduct.ProductType.TRUECOLOR, "2026-06-01", "2026-08-31", "/36-current.tif",
        year=2026, season="summer", region_code="36",
    )
    _make_product(
        RasterProduct.ProductType.TRUECOLOR, "2025-06-01", "2025-08-31", "/30-current.tif",
        year=2025, season="summer", region_code="30",
    )

    data = serialize_layer(layer)

    regions = data["source_params"]["regions"]
    assert [r["region_code"] for r in regions] == ["30", "36"]  # 정렬됨
    assert "period_start" not in regions[0]  # 내부 전용 필드는 응답에서 빠진다
    assert regions[0]["compare"] == []  # 과거 RasterProduct가 DB에 없으므로 빈 리스트


def test_serialize_layer_computes_attribution_year_range_from_current_regions():
    layer = _make_layer(
        "before_after",
        attribution="Contains modified Copernicus Sentinel data",  # regions 없을 때의 대체값
        source_params={"regions": {
            "30": {"region_code": "30", "bbox": list(_BBOX_30),
                   "season": "2025-summer", "period_start": "2025-06-01",
                   "attribution": "Contains modified Copernicus Sentinel data 2025"},
            "36": {"region_code": "36", "bbox": list(_BBOX_36),
                   "season": "2026-summer", "period_start": "2026-06-01",
                   "attribution": "Contains modified Copernicus Sentinel data 2026"},
        }},
    )
    _make_product(
        RasterProduct.ProductType.TRUECOLOR, "2025-06-01", "2025-08-31", "/30-current.tif",
        year=2025, season="summer", region_code="30",
    )
    _make_product(
        RasterProduct.ProductType.TRUECOLOR, "2026-06-01", "2026-08-31", "/36-current.tif",
        year=2026, season="summer", region_code="36",
    )

    data = serialize_layer(layer)

    assert data["attribution"] == "Contains modified Copernicus Sentinel data 2025–2026"


def test_serialize_layer_attribution_single_year_has_no_range_dash():
    layer = _make_layer(
        "before_after",
        source_params={"regions": {
            "30": {"region_code": "30", "bbox": list(_BBOX_30),
                   "season": "2026-summer", "period_start": "2026-06-01",
                   "attribution": "Contains modified Copernicus Sentinel data 2026"},
        }},
    )
    _make_product(
        RasterProduct.ProductType.TRUECOLOR, "2026-06-01", "2026-08-31", "/30-current.tif",
        year=2026, season="summer", region_code="30",
    )

    data = serialize_layer(layer)

    assert data["attribution"] == "Contains modified Copernicus Sentinel data 2026"


def test_serialize_layer_returns_empty_regions_list_for_non_cog_layers():
    layer = _make_layer(
        "trade_location", source_type=MapLayer.SourceType.GEOJSON, source_params={"url": "/api/me"},
        attribution="국토교통부 실거래가 공개시스템(공공데이터포털)",
    )

    data = serialize_layer(layer)

    assert data["source_params"]["regions"] == []
    assert data["source_params"]["url"] == "/api/me"  # 기존 필드는 안 건드려짐
    assert data["attribution"] == "국토교통부 실거래가 공개시스템(공공데이터포털)"  # 저장값 유지


# ---- serialize_layer: before_after regions[].compare(조회 시 계산, DB 미저장) ------------


def _before_after_layer(**region_overrides):
    region = {
        "region_code": "30", "bbox": list(_BBOX_30),
        "season": "2026-summer", "period_start": "2026-06-01",
        "attribution": "Contains modified Copernicus Sentinel data 2026",
    }
    region.update(region_overrides)
    layer = _make_layer("before_after", source_params={"regions": {region["region_code"]: region}})
    year_str, season = region["season"].split("-", 1)
    _make_product(
        RasterProduct.ProductType.TRUECOLOR, region["period_start"], region["period_start"],
        f"/{region['region_code']}-current.tif", year=int(year_str), season=season,
        region_code=region["region_code"],
    )
    return layer


def test_region_compare_only_matches_same_season():
    layer = _before_after_layer()
    _make_product(  # 1년 전이지만 계절이 다름 -> compare에 안 들어감
        RasterProduct.ProductType.TRUECOLOR, "2025-03-01", "2025-05-31", "/2025-spring.tif",
        year=2025, season="spring",
    )

    data = serialize_layer(layer)

    assert data["source_params"]["regions"][0]["compare"] == []


def test_region_compare_excludes_unpublished():
    layer = _before_after_layer()
    _make_product(
        RasterProduct.ProductType.TRUECOLOR, "2025-06-01", "2025-08-31", "/2025-summer.tif",
        year=2025, season="summer", is_published=False,
    )

    data = serialize_layer(layer)

    assert data["source_params"]["regions"][0]["compare"] == []


def test_region_compare_empty_when_no_past_truecolor():
    layer = _before_after_layer()

    data = serialize_layer(layer)

    assert data["source_params"]["regions"][0]["compare"] == []


def test_region_compare_two_regions_each_with_own_history():
    layer = _make_layer(
        "before_after",
        source_params={"regions": {
            "30": {"region_code": "30", "bbox": list(_BBOX_30),
                   "season": "2026-summer", "period_start": "2026-06-01",
                   "attribution": "Contains modified Copernicus Sentinel data 2026"},
            "36": {"region_code": "36", "bbox": list(_BBOX_36),
                   "season": "2026-summer", "period_start": "2026-06-01",
                   "attribution": "Contains modified Copernicus Sentinel data 2026"},
        }},
    )
    _make_product(
        RasterProduct.ProductType.TRUECOLOR, "2026-06-01", "2026-08-31", "/30-current.tif",
        year=2026, season="summer", region_code="30",
    )
    _make_product(
        RasterProduct.ProductType.TRUECOLOR, "2026-06-01", "2026-08-31", "/36-current.tif",
        year=2026, season="summer", region_code="36",
    )
    _make_product(  # region 30만 과거 결과가 있음
        RasterProduct.ProductType.TRUECOLOR, "2025-06-01", "2025-08-31", "/30-2025.tif",
        year=2025, season="summer", region_code="30",
    )

    data = serialize_layer(layer)

    regions = {r["region_code"]: r for r in data["source_params"]["regions"]}
    assert regions["30"]["compare"] == [
        {"year": 2025, "season": "summer", "tile_url": regions["30"]["compare"][0]["tile_url"],
         "attribution": "Contains modified Copernicus Sentinel data 2025"},
    ]
    assert regions["36"]["compare"] == []


def test_region_compare_is_always_empty_for_other_cog_layers():
    """green_mask 등 다른 레이어의 regions는 compare를 전혀 조회하지 않고 항상 빈 리스트다."""
    layer = _make_layer(
        "green_mask",
        source_params={"regions": {"30": {
            "region_code": "30", "bbox": list(_BBOX_30),
            "season": "2026-summer", "period_start": "2026-06-01",
            "attribution": "Contains modified Copernicus Sentinel data 2026",
        }}},
    )
    _make_product(
        RasterProduct.ProductType.GREEN_MASK, "2026-06-01", "2026-08-31", "/30-current.tif",
        year=2026, season="summer", region_code="30",
    )
    _make_product(  # truecolor 과거 결과가 있어도 green_mask는 안 봄
        RasterProduct.ProductType.TRUECOLOR, "2025-06-01", "2025-08-31", "/2025.tif",
        year=2025, season="summer",
    )

    data = serialize_layer(layer)

    assert data["source_params"]["regions"][0]["compare"] == []


# ---- serialize_layer: regions[].tile_url은 조회 시 만든다(DB 미저장) ----------------------


def test_region_tile_url_is_not_read_from_stored_source_params():
    """저장된 entry에 tile_url이 있어도(과거 버전이 남긴 값) 무시하고 RasterProduct로 다시
    만든다 — 이미 동기화된 레이어를 재마이그레이션 없이 바로 고치는지 확인."""
    layer = _before_after_layer(tile_url="/stale-stored-value.png")

    data = serialize_layer(layer)

    tile_url = data["source_params"]["regions"][0]["tile_url"]
    assert "stale-stored-value" not in tile_url
    assert "30-current" in tile_url


def test_region_tile_url_reflects_titiler_public_url_changed_after_sync(settings):
    settings.TITILER_PUBLIC_URL = "http://localhost:8001"
    layer = _before_after_layer()

    settings.TITILER_PUBLIC_URL = "http://titiler.example.com"
    data = serialize_layer(layer)

    assert data["source_params"]["regions"][0]["tile_url"].startswith("http://titiler.example.com/")


def test_region_tile_url_supports_relative_titiler_public_url(settings):
    settings.TITILER_PUBLIC_URL = "/titiler"
    layer = _before_after_layer()

    data = serialize_layer(layer)

    assert data["source_params"]["regions"][0]["tile_url"].startswith("/titiler/cog/tiles/")


def test_region_tile_url_picks_most_recently_created_when_period_start_ties():
    """같은 지역·연도·계절로 재실행된 결과가 둘 있고 period_start까지 같으면(흔치 않지만
    가능) id가 더 큰(나중에 만들어진) 쪽을 고른다."""
    layer = _make_layer(
        "before_after",
        source_params={"regions": {"30": {
            "region_code": "30", "bbox": list(_BBOX_30),
            "season": "2026-summer", "period_start": "2026-06-01",
            "attribution": "Contains modified Copernicus Sentinel data 2026",
        }}},
    )
    _make_product(
        RasterProduct.ProductType.TRUECOLOR, "2026-06-01", "2026-08-31", "/first-run.tif",
        year=2026, season="summer", region_code="30",
    )
    newer = _make_product(
        RasterProduct.ProductType.TRUECOLOR, "2026-06-01", "2026-08-31", "/second-run.tif",
        year=2026, season="summer", region_code="30",
    )
    assert newer.id > 0  # 뒤에 만든 쪽이 id가 더 큼(autoincrement)

    data = serialize_layer(layer)

    assert "second-run" in data["source_params"]["regions"][0]["tile_url"]


def test_region_dropped_when_no_published_raster_product_matches():
    """동기화된 지역이라도 그 결과가 나중에 비공개로 바뀌거나 지워지면, tile_url 없는 반쪽
    entry 대신 그 지역을 응답에서 통째로 뺀다."""
    layer = _make_layer(
        "before_after",
        source_params={"regions": {"30": {
            "region_code": "30", "bbox": list(_BBOX_30),
            "season": "2026-summer", "period_start": "2026-06-01",
            "attribution": "Contains modified Copernicus Sentinel data 2026",
        }}},
    )
    # 매치되는 RasterProduct를 아예 만들지 않음(지워졌거나 비공개로 바뀐 상황을 흉내)

    data = serialize_layer(layer)

    assert data["source_params"]["regions"] == []
