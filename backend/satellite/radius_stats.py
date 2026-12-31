"""조회 시 반경 통계(spec 3-2) — insight.green·insight.change의 백엔드."""
import json
import logging

import numpy as np
import rasterio
import rasterio.mask
from django.contrib.gis.geos import GEOSGeometry
from django.db import connection
from rasterio.features import geometry_mask

from buildings.radius_sql import building_radius_buffers
from layers.tile_params import TRUECOLOR_TILE_PARAMS, build_titiler_url

from .change_detection import CHANGE_ALGO_VERSION
from .composite import ALGO_VERSION
from .index_scaling import MASK_NODATA
from .models import RasterProduct, RegionStat

logger = logging.getLogger(__name__)

MIN_VALID_RATIO_FOR_RATIO = 0.5  # spec 5-3: 유효 픽셀<50%면 insufficient_data
MAX_SERIES_LENGTH = 13  # spec 5-2: 최신 계절 + 최근 3년 13개 계절
COMPARE_PERIODS = ["1y", "2y", "3y"]
COMPARE_YEAR_OFFSETS = (1, 2, 3)  # COMPARE_PERIODS와 같은 순서 — insight·map_layer 공용 기준
_PERIOD_TO_OFFSET = dict(zip(COMPARE_PERIODS, COMPARE_YEAR_OFFSETS))
_SEASON_ORDER = {"spring": 0, "summer": 1, "fall": 2, "winter": 3}
CHANGE_LITTLE_AREA_RATIO_PCT = 1.0  # 최근 1년 변화가 반경의 이 비율(%) 미만이면 activity_level="little"
CHANGE_ACTIVE_AREA_RATIO_PCT = 5.0  # 이 비율(%) 이상이면 "active"
CHANGE_AREA_MERGE_DISTANCE_M = 1  # 같은 기간 안에서 이 거리(m) 이내로 맞닿은 구역은 하나로 합친다

# GEOS 3.9.0(PostGIS 3.4.3이 쓰는 버전)의 OverlayNG가 한 지오메트리가 다른 지오메트리에
# 완전히 포함되는(경계를 안 건너는) 경우 ST_Intersection을 빈 지오메트리로 돌리는 버그가 있다
# (crime/radius_stats.py에서 실측 확인됨). 3번째 인자로 gridSize를 주면 안정적인
# FixedPrecision 오버레이 경로를 타 정확한 결과가 나온다.
_OVERLAY_GRID_SIZE_DEG = 0.0000001  # 약 1cm — 면적(㎡) 계산에 영향 없는 정밀도

_CHANGE_AREA_SQL = """
SELECT
    ca.id,
    ca.period,
    ST_Area(
        ST_Intersection(
            ca.geom, ST_SetSRID(ST_GeomFromGeoJSON(%(buffer)s), 4326), %(grid_size)s
        )::geography
    ) AS area_within_radius_m2,
    ST_Distance(b.geom::geography, ca.geom::geography) AS distance_m,
    ST_AsGeoJSON(ca.geom) AS geometry
FROM change_area ca
JOIN building b ON b.id = %(building_id)s
WHERE ca.product_id = ANY(%(product_ids)s)
  AND ST_Intersects(ca.geom, ST_SetSRID(ST_GeomFromGeoJSON(%(buffer)s), 4326))
"""

_BUFFER_AREA_SQL = "SELECT ST_Area(ST_SetSRID(ST_GeomFromGeoJSON(%(buffer)s), 4326)::geography)"

_CHANGE_AREA_ADJACENCY_SQL = """
SELECT a.id, b.id
FROM change_area a
JOIN change_area b ON a.period = b.period AND a.id < b.id
WHERE a.id = ANY(%(ids)s) AND b.id = ANY(%(ids)s)
  AND ST_DWithin(a.geom::geography, b.geom::geography, %(merge_distance_m)s)
"""


def _sido_code(building) -> str:
    return (building.bjd_code or "")[:2]


def _latest_change_v2_product(sido_code: str) -> RasterProduct | None:
    """그 지역 change_v2의 가장 최근 여름 결과 한 벌. 다른 해의 v2·v1과 섞지 않는다."""
    return (
        RasterProduct.objects.filter(
            region_code=sido_code, product_type="change_mask", season="summer",
            algo_version=CHANGE_ALGO_VERSION, is_published=True,
        )
        .order_by("-year")
        .first()
    )


def catalog_product_ids(building, radius_m: int, buffers: dict | None = None) -> list[int]:
    """캐시 키 계산용 가벼운 조회 — rasterio를 건드리지 않고 카탈로그 id만 모은다
    (buildings.insight.get_insight_cached가 쓴다, 결정 사항 7).

    buffers를 넘기면(이미 계산된 버퍼 재사용) 버퍼 쿼리를 다시 실행하지 않는다."""
    if buffers is None:
        buffers = building_radius_buffers(building.id, radius_m)
    ids = set()
    for product_type in ("green_mask", "truecolor"):
        ids.update(p.id for p in _search_catalog(product_type, buffers["buffer_4326"]))
    change_product = _latest_change_v2_product(_sido_code(building))
    if change_product is not None:
        ids.add(change_product.id)
    return sorted(ids)


def _search_catalog(product_type: str, buffer_4326_geojson: dict, limit: int = MAX_SERIES_LENGTH):
    buffer_geom = GEOSGeometry(json.dumps(buffer_4326_geojson), srid=4326)
    return list(
        RasterProduct.objects.filter(
            product_type=product_type,
            is_published=True,
            algo_version=ALGO_VERSION,
            bbox__intersects=buffer_geom,
        ).order_by("-period_start")[:limit]
    )


def _mask_counts(cog_path: str, buffer_32652_geojson: dict) -> tuple[int, int, int] | None:
    """(usable_count, valid_count, within_buffer_count), COG를 못 읽으면 None.

    spec 3-2: "반경 밖·nodata 픽셀을 빼고 통계를 낸다" — geometry_mask로 반경 안쪽 여부를,
    COG 자체 nodata로 유효 여부를 따로 구분해야 "반경 안 전체 화소"(coverage_pct 분모)를
    정확히 셀 수 있다(rasterio.mask.mask만 쓰면 반경 밖도 nodata로 채워져 구분이 안 됨).
    """
    try:
        with rasterio.open(cog_path) as ds:
            out_image, out_transform = rasterio.mask.mask(
                ds, [buffer_32652_geojson], crop=True, all_touched=False
            )
    except Exception as exc:  # noqa: BLE001 — 실데이터 없는 환경에서도 전체가 죽지 않게
        logger.warning("radius_stats: COG 읽기 실패 path=%s err=%s", cog_path, exc)
        return None

    band = out_image[0]
    inside = geometry_mask(
        [buffer_32652_geojson],
        out_shape=band.shape,
        transform=out_transform,
        invert=True,
        all_touched=False,
    )
    valid = inside & (band != MASK_NODATA)
    usable = inside & (band == 1)
    return (
        int(np.count_nonzero(usable)),
        int(np.count_nonzero(valid)),
        int(np.count_nonzero(inside)),
    )


def _lookup_region_avg(building, year: int, season: str) -> float | None:
    sigungu_code = (building.bjd_code or "")[:5]
    if not sigungu_code:
        return None
    stat = RegionStat.objects.filter(
        region_id=sigungu_code,
        product__year=year,
        product__season=season,
        product__product_type="green_mask",
        product__algo_version=ALGO_VERSION,
    ).first()
    return round(stat.green_ratio * 100, 1) if stat else None


def compute_green_stats(building, radius_m: int) -> dict | None:
    """spec 3-2·5-3. None이면 카탈로그에 게시된 green_mask가 전혀 없다는 뜻(= pending)."""
    buffers = building_radius_buffers(building.id, radius_m)
    products = _search_catalog("green_mask", buffers["buffer_4326"])
    if not products:
        return None

    by_period: dict[tuple[int, str], list[RasterProduct]] = {}
    for product in products:
        by_period.setdefault((product.year, product.season), []).append(product)

    series = []
    for (year, season), group in by_period.items():
        total_usable = total_valid = total_within = 0
        for product in group:
            counts = _mask_counts(product.cog_path, buffers["buffer_32652"])
            if counts is None:
                continue
            usable, valid, within = counts
            total_usable += usable
            total_valid += valid
            total_within += within

        coverage_pct = round(total_valid / total_within * 100, 1) if total_within else 0.0
        if total_within == 0 or (total_valid / total_within) < MIN_VALID_RATIO_FOR_RATIO:
            ratio_pct = None  # insufficient_data(spec 5-3)
        else:
            ratio_pct = round(total_usable / total_valid * 100, 1)

        series.append(
            {"year": year, "season": season, "ratio_pct": ratio_pct, "coverage_pct": coverage_pct}
        )

    series.sort(key=lambda item: (item["year"], _SEASON_ORDER[item["season"]]))
    latest = series[-1]

    region_avg_pct = _lookup_region_avg(building, latest["year"], latest["season"])
    ratio_pct = latest["ratio_pct"]
    diff_pp = (
        round(ratio_pct - region_avg_pct, 1)
        if ratio_pct is not None and region_avg_pct is not None
        else None
    )

    return {
        "ratio_pct": ratio_pct,
        "region_avg_pct": region_avg_pct,
        "diff_pp": diff_pp,
        "coverage_pct": latest["coverage_pct"],
        "series": series,
        "product_ids": [p.id for p in products],
    }


def find_compare_products(
    candidates: list[RasterProduct], current_year: int, current_season: str
) -> dict[str, RasterProduct]:
    """같은 계절, 1~3년 전 과거 결과(insight.change.tiles·
    map_layer.source_params.regions[].compare 공용 기준)."""
    result = {}
    for offset, period in zip(COMPARE_YEAR_OFFSETS, COMPARE_PERIODS):
        past = next(
            (p for p in candidates if p.year == current_year - offset and p.season == current_season),
            None,
        )
        if past:
            result[period] = past
    return result


def region_truecolor_compare(region_code: str, current_year: int, current_season: str) -> list[dict]:
    """그 지역의 과거(1~3년 전, 같은 계절) 게시된 truecolor 결과. 최신 연도부터.
    map_layer.source_params에는 저장하지 않고 조회 시 계산한다(layers.registry.serialize_layer)."""
    target_years = [current_year - offset for offset in COMPARE_YEAR_OFFSETS]
    products = {
        p.year: p
        for p in RasterProduct.objects.filter(
            product_type=RasterProduct.ProductType.TRUECOLOR,
            is_published=True,
            algo_version=ALGO_VERSION,
            region_code=region_code,
            season=current_season,
            year__in=target_years,
        )
    }
    return [
        {
            "year": year,
            "season": current_season,
            "tile_url": build_titiler_url(products[year].cog_path, TRUECOLOR_TILE_PARAMS),
        }
        for year in target_years
        if year in products
    ]


def _build_tiles(truecolor_products: list[RasterProduct]) -> dict:
    tiles = {"after": None, "before": {}, "default_compare": None}
    if not truecolor_products:
        return tiles

    current = truecolor_products[0]  # _search_catalog가 period_start DESC로 주므로 최신
    tiles["after"] = build_titiler_url(current.cog_path, TRUECOLOR_TILE_PARAMS)

    compare = find_compare_products(truecolor_products, current.year, current.season)
    for period in COMPARE_PERIODS:
        if period in compare:
            tiles["before"][period] = build_titiler_url(compare[period].cog_path, TRUECOLOR_TILE_PARAMS)

    for period in COMPARE_PERIODS:
        if period in tiles["before"]:
            tiles["default_compare"] = period
            break

    return tiles


def _change_areas_in_radius(building_id: int, buffer_4326_geojson: dict, product_ids: list[int]):
    if not product_ids:
        return []
    with connection.cursor() as cur:
        cur.execute(
            _CHANGE_AREA_SQL,
            {
                "buffer": json.dumps(buffer_4326_geojson),
                "building_id": building_id,
                "product_ids": product_ids,
                "grid_size": _OVERLAY_GRID_SIZE_DEG,
            },
        )
        columns = [col[0] for col in cur.description]
        return [dict(zip(columns, row)) for row in cur.fetchall()]


def _change_area_adjacency_edges(ids: list[int], merge_distance_m: float) -> list[tuple[int, int]]:
    if len(ids) < 2:
        return []
    with connection.cursor() as cur:
        cur.execute(_CHANGE_AREA_ADJACENCY_SQL, {"ids": ids, "merge_distance_m": merge_distance_m})
        return [(row[0], row[1]) for row in cur.fetchall()]


def _merge_adjacent_rows(rows: list[dict], merge_distance_m: float) -> dict[str, list[dict]]:
    """period별로 merge_distance_m 이내로 맞닿은 ChangeArea를 하나로 합친다(Union-Find).
    반환은 {period: [{id, area_m2, distance_m, geometry}, ...]}(면적 desc, 빈 period도 포함)."""
    by_period: dict[str, list[dict]] = {period: [] for period in COMPARE_PERIODS}
    for row in rows:
        by_period.setdefault(row["period"], []).append(row)

    parent = {row["id"]: row["id"] for row in rows}

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for id_a, id_b in _change_area_adjacency_edges([row["id"] for row in rows], merge_distance_m):
        root_a, root_b = find(id_a), find(id_b)
        if root_a != root_b:
            parent[root_a] = root_b

    result: dict[str, list[dict]] = {}
    for period, period_rows in by_period.items():
        groups: dict[int, list[dict]] = {}
        for row in period_rows:
            groups.setdefault(find(row["id"]), []).append(row)

        merged = []
        for members in groups.values():
            largest = max(members, key=lambda r: r["area_within_radius_m2"] or 0.0)
            coordinates = []
            for member in members:
                coordinates.extend(json.loads(member["geometry"])["coordinates"])
            merged.append(
                {
                    "id": largest["id"],
                    "area_m2": sum(member["area_within_radius_m2"] or 0.0 for member in members),
                    "distance_m": min(member["distance_m"] for member in members),
                    "geometry": {"type": "MultiPolygon", "coordinates": coordinates},
                }
            )
        merged.sort(key=lambda area: area["area_m2"], reverse=True)
        result[period] = merged

    return result


def _activity_level(ratio_pct_raw: float) -> str:
    if ratio_pct_raw < CHANGE_LITTLE_AREA_RATIO_PCT:
        return "little"
    if ratio_pct_raw >= CHANGE_ACTIVE_AREA_RATIO_PCT:
        return "active"
    return "normal"


def compute_change_stats(building, radius_m: int) -> tuple[dict | None, str | None]:
    """(change, missing_reason). change가 None이 아니면 missing_reason도 None이다.
    "no_satellite_data": truecolor·change_v2 둘 다 카탈로그에 없음(= pending 신호).
    "no_change_v2_data": truecolor는 있지만 이 지역에 게시된 change_v2 결과가 아직 없음 —
    이 경우 변화 0으로 보여주지 않고 change 전체를 null로 둔다."""
    buffers = building_radius_buffers(building.id, radius_m)

    truecolor_products = _search_catalog("truecolor", buffers["buffer_4326"])
    change_product = _latest_change_v2_product(_sido_code(building))

    if not truecolor_products and change_product is None:
        return None, "no_satellite_data"
    if change_product is None:
        return None, "no_change_v2_data"

    tiles = _build_tiles(truecolor_products)

    rows = _change_areas_in_radius(building.id, buffers["buffer_4326"], [change_product.id])

    total_area_m2 = sum(row["area_within_radius_m2"] or 0.0 for row in rows)
    top_rows = sorted(rows, key=lambda r: r["area_within_radius_m2"] or 0.0, reverse=True)[:3]
    areas = [
        {
            "id": row["id"],
            "area_m2": round(row["area_within_radius_m2"], 1),
            "distance_m": round(row["distance_m"], 1),
            "period": row["period"],
            "geometry": json.loads(row["geometry"]),
        }
        for row in top_rows
    ]

    # areas(면적 상위 3개, 지도 마커용)와 별개로 "가장 가까운 구역"은 거리 기준으로 전체
    # rows를 다시 본다 — 면적이 작아 top_rows에서 잘린 구역이 실제로는 가장 가까울 수 있다
    # (리포트 v5 설계: 400곳 표본에서 top-3-by-area 안에 진짜 최근접이 있던 경우는 절반뿐).
    # 새 DB 쿼리가 아니라 이미 받아 둔 rows를 한 번 더 훑을 뿐이다.
    nearest_row = min(rows, key=lambda r: r["distance_m"]) if rows else None

    with connection.cursor() as cur:
        cur.execute(_BUFFER_AREA_SQL, {"buffer": json.dumps(buffers["buffer_4326"])})
        buffer_area_m2 = float(cur.fetchone()[0])

    merged_by_period = _merge_adjacent_rows(rows, CHANGE_AREA_MERGE_DISTANCE_M)
    periods = []
    activity_level_1y_ratio_raw = 0.0
    for period in COMPARE_PERIODS:
        merged_groups = merged_by_period[period]
        period_total_raw = sum(group["area_m2"] for group in merged_groups)
        from_year = change_product.year - _PERIOD_TO_OFFSET[period]
        ratio_raw = (period_total_raw / buffer_area_m2 * 100) if buffer_area_m2 > 0 else 0.0
        if period == "1y":
            activity_level_1y_ratio_raw = ratio_raw
        periods.append(
            {
                "period": period,
                "from_year": from_year,
                "to_year": from_year + 1,
                "total_area_m2": round(period_total_raw, 1),
                "area_ratio_pct": round(ratio_raw, 1),
                "area_count": len(merged_groups),
                "areas": [
                    {
                        "id": group["id"],
                        "area_m2": round(group["area_m2"], 1),
                        "distance_m": round(group["distance_m"], 1),
                        "geometry": group["geometry"],
                    }
                    for group in merged_groups
                ],
            }
        )

    product_ids = [p.id for p in truecolor_products] + [change_product.id]
    return {
        "total_area_m2": round(total_area_m2, 1),
        "area_count": len(rows),
        "areas": areas,
        "nearest_distance_m": round(nearest_row["distance_m"], 1) if nearest_row else None,
        "nearest_area_m2": round(nearest_row["area_within_radius_m2"], 1) if nearest_row else None,
        "periods": periods,
        "activity_level": _activity_level(activity_level_1y_ratio_raw),
        "compare_year": change_product.year,
        "tiles": tiles,
        "product_ids": product_ids,
    }, None
