"""변화 감지 v2: 밝기·NDVI·흙빛 기준으로 헐린 땅·채워진 땅을 구분해 찾는다. 밝기·흙빛은
이미 게시된 truecolor(B04·B03·B02 반사율 원본)와 ndvi만으로 계산되므로 ndbi·장면 COG는
쓰지 않는다."""
import logging

import numpy as np
import rasterio
from django.contrib.gis.geos import GEOSGeometry
from django.db import transaction
from django.utils import timezone
from rasterio.features import shapes
from rasterio.warp import transform_geom
from scipy import ndimage

from core.areas import get_grid
from core.jobs import SkipJob

from .cog import open_cog_writer
from .composite import ALGO_VERSION
from .index_scaling import MASK_NODATA, int16_to_index
from .models import ChangeArea, RasterProduct
from .reflectance import uint16_to_reflectance

logger = logging.getLogger(__name__)

CHANGE_ALGO_VERSION = "change_v2"
CHANGE_SEASON = "summer"  # 다른 계절은 잎이 나는 시기 차이로 비교가 틀어진다
COMPARE_OFFSETS = (1, 2, 3)  # 1·2·3년 전 여름
CONNECTIVITY_8 = np.ones((3, 3), dtype=int)
OPENING_STRUCTURE = np.ones((3, 3), dtype=bool)  # 8방향 레이블링과 맞춘 3x3 전체 1 구조 요소

# 헐린 땅: 밝기 증가 + 지금 밝고 + 지금 식생 낮음(흙빛은 화소 조건이 아니라 구역 단위 필터)
BRIGHTNESS_INCREASE_THRESHOLD = 0.06
CURRENT_BRIGHTNESS_THRESHOLD = 0.16
CURRENT_NDVI_THRESHOLD = 0.3
CURRENT_SOIL_TONE_THRESHOLD = 0.06  # 구역 안 "지금" 흙빛 중앙값

# 채워진 땅: 밝기 감소 + 과거가 밝고 + 과거 식생 낮음
BRIGHTNESS_DECREASE_THRESHOLD = 0.05
PAST_BRIGHTNESS_THRESHOLD = 0.16
PAST_NDVI_THRESHOLD = 0.25
PAST_SOIL_TONE_THRESHOLD = 0.06  # 구역 안 "과거에 맨땅이던 해"(화소별 최댓값) 흙빛 중앙값

MIN_CHANGE_AREA_M2 = 3000  # 10m 해상도에서 30화소
OPENING_SURVIVAL_RATIO_THRESHOLD = 0.35  # 3x3 열림 뒤 남는 화소 비율 미만이면 가늘고 긴 조각으로 버림

_PERIOD_LABELS = {1: "1y", 2: "2y", 3: "3y"}
_OFFSET_BY_LABEL = {label: offset for offset, label in _PERIOD_LABELS.items()}


def _brightness(b04: np.ndarray, b03: np.ndarray, b02: np.ndarray) -> np.ndarray:
    return ((b04.astype(np.float32) + b03 + b02) / 3.0).astype(np.float32)


def _soil_tone(b04: np.ndarray, b02: np.ndarray) -> np.ndarray:
    with np.errstate(invalid="ignore", divide="ignore"):
        tone = (b04 - b02) / (b04 + b02)
    return tone.astype(np.float32)


def _load_truecolor(cog_path: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    with rasterio.open(cog_path) as ds:
        b04 = uint16_to_reflectance(ds.read(1))
        b03 = uint16_to_reflectance(ds.read(2))
        b02 = uint16_to_reflectance(ds.read(3))
    return b04, b03, b02


def _load_ndvi(cog_path: str) -> tuple[np.ndarray, object]:
    with rasterio.open(cog_path) as ds:
        return int16_to_index(ds.read(1)), ds.transform


def load_year_arrays(ndvi_product: RasterProduct, truecolor_product: RasterProduct) -> dict:
    """한 해(여름)의 밝기·흙빛·NDVI 배열. ndvi_product의 transform을 기준으로 쓴다(두
    산출물은 같은 격자이므로 truecolor의 transform과 같다)."""
    ndvi, transform = _load_ndvi(ndvi_product.cog_path)
    b04, b03, b02 = _load_truecolor(truecolor_product.cog_path)
    return {
        "ndvi": ndvi,
        "brightness": _brightness(b04, b03, b02),
        "soil_tone": _soil_tone(b04, b02),
        "transform": transform,
    }


def cleared_candidate(current: dict, past: dict) -> np.ndarray:
    """헐린 땅 화소 1차 후보 — 흙빛은 뺀다(구역 단위 필터는 finalize에서 적용)."""
    delta_brightness = current["brightness"] - past["brightness"]
    valid = ~(
        np.isnan(current["ndvi"]) | np.isnan(current["brightness"]) | np.isnan(past["brightness"])
    )
    return (
        valid
        & (delta_brightness > BRIGHTNESS_INCREASE_THRESHOLD)
        & (current["brightness"] > CURRENT_BRIGHTNESS_THRESHOLD)
        & (current["ndvi"] < CURRENT_NDVI_THRESHOLD)
    )


def filled_candidate(current: dict, past: dict) -> np.ndarray:
    """채워진 땅 화소 1차 후보 — 흙빛은 뺀다."""
    delta_brightness = past["brightness"] - current["brightness"]
    valid = ~(
        np.isnan(past["ndvi"]) | np.isnan(past["brightness"]) | np.isnan(current["brightness"])
    )
    return (
        valid
        & (delta_brightness > BRIGHTNESS_DECREASE_THRESHOLD)
        & (past["brightness"] > PAST_BRIGHTNESS_THRESHOLD)
        & (past["ndvi"] < PAST_NDVI_THRESHOLD)
    )


def _nearest_offset(per_offset_masks: dict[int, np.ndarray]) -> np.ndarray:
    """화소마다 걸린 것 중 가장 가까운(작은) 연 수. 0이면 그 종류 후보가 아니다 — "바뀌기
    바로 전 여름"을 구하려고 가장 오래전이 아니라 가장 가까운 해를 쓴다."""
    shape = next(iter(per_offset_masks.values())).shape
    nearest = np.zeros(shape, dtype=np.uint8)
    for offset in sorted(per_offset_masks):
        still_unset = nearest == 0
        nearest = np.where(per_offset_masks[offset] & still_unset, offset, nearest)
    return nearest


def _filled_soil_tone_per_pixel(
    pasts: dict[int, dict], per_offset_masks: dict[int, np.ndarray]
) -> np.ndarray:
    """채워진 땅의 흙빛: '과거에 맨땅이던 해'(그 offset의 filled 후보가 걸린 해) 중 화소마다
    가장 큰 흙빛 값. 어느 offset도 안 걸린 화소는 NaN."""
    shape = next(iter(per_offset_masks.values())).shape
    best = np.full(shape, np.nan, dtype=np.float32)
    for offset, mask in per_offset_masks.items():
        candidate_value = np.where(mask, pasts[offset]["soil_tone"], np.nan)
        best = np.fmax(best, candidate_value)
    return best


def _region_mode_period(nearest_offset: np.ndarray, region_mask: np.ndarray) -> str:
    """구역 안에서 가장 많은 화소가 걸린(가장 가까운) 연 수 -> "1y"/"2y"/"3y". 동점이면
    더 가까운(작은 offset) 쪽을 쓴다."""
    counts = np.bincount(nearest_offset[region_mask].astype(np.int64), minlength=4)[1:4]
    offset = int(np.argmax(counts)) + 1
    return _PERIOD_LABELS[offset]


def _mean_delta(delta: np.ndarray, region_mask: np.ndarray) -> float:
    values = delta[region_mask]
    values = values[~np.isnan(values)]
    return float(np.mean(values)) if values.size else 0.0


def _opening_survival_ratio(region_mask: np.ndarray, opened_mask: np.ndarray) -> float:
    total = int(region_mask.sum())
    if total == 0:
        return 0.0
    return int((region_mask & opened_mask).sum()) / total


def _vectorize_region(region_mask: np.ndarray, transform, src_crs="EPSG:32652") -> dict | None:
    """레이블 하나의 모든 폴리곤 조각을 MultiPolygon GeoJSON으로 묶는다 — polygons[0]만
    쓰면 8방향 연결(대각선 연결 포함)이 여러 폴리곤으로 쪼개질 때 면적·모양이 잘린다."""
    polygons = [
        geom
        for geom, value in shapes(
            region_mask.astype(np.uint8), mask=region_mask, transform=transform
        )
        if value == 1
    ]
    if not polygons:
        return None
    coordinates = [p["coordinates"] for p in polygons]
    return transform_geom(
        src_crs, "EPSG:4326", {"type": "MultiPolygon", "coordinates": coordinates}
    )


def _finalize_kind(
    kind: str,
    nearest_offset: np.ndarray,
    soil_tone_for_region: np.ndarray,
    soil_tone_threshold: float,
    current: dict,
    pasts: dict[int, dict],
    transform,
    pixel_area_m2: float,
) -> tuple[list[dict], np.ndarray]:
    """구역(8방향 연결)으로 묶고, 구역 단위 필터를 적용해 ChangeArea 생성용 dict 목록과
    "필터를 다 통과해 확정된" 화소 마스크를 같이 돌려준다(겹침 처리에서 원시 후보가 아니라
    이 확정 마스크를 써야 한다). 최소 면적을 흙빛 중앙값보다 먼저 걸러 작은 조각(화소
    대부분)에서 중앙값 계산을 건너뛴다. delta_ndvi·delta_brightness는 그 구역의 대표
    period(과거 해) 기준 "현재-과거"를 그대로 쓴다(채워진 땅은 음수로 나온다 — kind로
    방향을 구분)."""
    union_mask = nearest_offset > 0
    labeled, num_features = ndimage.label(union_mask, structure=CONNECTIVITY_8)
    confirmed = np.zeros(union_mask.shape, dtype=bool)
    if num_features == 0:
        return [], confirmed

    opened = ndimage.binary_opening(union_mask, structure=OPENING_STRUCTURE)
    results = []
    for feature_id in range(1, num_features + 1):
        region_mask = labeled == feature_id
        if not region_mask.any():
            continue

        area_m2 = float(region_mask.sum()) * pixel_area_m2
        if area_m2 < MIN_CHANGE_AREA_M2:
            continue

        soil_tone_median = float(np.nanmedian(soil_tone_for_region[region_mask]))
        if not (soil_tone_median > soil_tone_threshold):
            continue

        if _opening_survival_ratio(region_mask, opened) < OPENING_SURVIVAL_RATIO_THRESHOLD:
            continue

        geom_4326 = _vectorize_region(region_mask, transform)
        if geom_4326 is None:
            continue

        period = _region_mode_period(nearest_offset, region_mask)
        past = pasts[_OFFSET_BY_LABEL[period]]
        delta_brightness = current["brightness"] - past["brightness"]
        delta_ndvi = current["ndvi"] - past["ndvi"]

        results.append(
            {
                "kind": kind,
                "period": period,
                "area_m2": area_m2,
                "delta_ndvi": _mean_delta(delta_ndvi, region_mask),
                "delta_brightness": _mean_delta(delta_brightness, region_mask),
                "soil_tone_median": soil_tone_median,
                "geom": geom_4326,
            }
        )
        confirmed |= region_mask

    return results, confirmed


def encode_change_mask_v2(
    cleared_mask: np.ndarray, filled_mask: np.ndarray, valid: np.ndarray
) -> np.ndarray:
    """디버깅용 보기 — 0=후보 아님, 1=헐린 땅, 2=채워진 땅, MASK_NODATA=무효 화소. 실제
    구역·면적·종류 판정은 이 COG를 다시 읽지 않고 배열에서 바로 한다. 두 인자는 필터를
    다 통과한 확정 마스크여야 한다(원시 후보가 아님)."""
    encoded = np.zeros(cleared_mask.shape, dtype=np.uint8)
    encoded = np.where(filled_mask, 2, encoded)
    encoded = np.where(cleared_mask, 1, encoded)
    encoded = np.where(valid, encoded, MASK_NODATA)
    return encoded.astype(np.uint8)


def detect_change_v2(current: dict, pasts: dict[int, dict]) -> tuple[list[dict], np.ndarray]:
    """(구역 목록, 디버깅용 인코딩 마스크)를 돌려준다. pasts는 사용 가능한 과거 연도만
    담는다(1~3년 전 중 없는 해는 키 자체가 없음).

    헐린 땅을 흙빛·크기·모양까지 전부 걸러 확정한 뒤에야 그 화소를 채워진 땅 후보에서
    뺀다 — 필터 전 원시 후보로 겹침을 해소하면, 나중에 버려질 헐린 땅 후보(예: 밝고
    흙빛 낮은 지붕)가 그 자리의 진짜 채워진 땅까지 지워 버린다."""
    valid = ~(np.isnan(current["ndvi"]) | np.isnan(current["brightness"]))
    if not pasts:
        empty = np.zeros(current["ndvi"].shape, dtype=bool)
        return [], encode_change_mask_v2(empty, empty, valid)

    cleared_masks = {offset: cleared_candidate(current, past) for offset, past in pasts.items()}
    filled_masks = {offset: filled_candidate(current, past) for offset, past in pasts.items()}

    cleared_nearest = _nearest_offset(cleared_masks)
    filled_nearest = _nearest_offset(filled_masks)
    pixel_area_m2 = abs(current["transform"].a * current["transform"].e)

    cleared_results, cleared_confirmed = _finalize_kind(
        ChangeArea.Kind.CLEARED,
        cleared_nearest,
        current["soil_tone"],
        CURRENT_SOIL_TONE_THRESHOLD,
        current,
        pasts,
        current["transform"],
        pixel_area_m2,
    )

    filled_nearest = np.where(cleared_confirmed, 0, filled_nearest)
    filled_soil_tone = _filled_soil_tone_per_pixel(pasts, filled_masks)
    filled_results, filled_confirmed = _finalize_kind(
        ChangeArea.Kind.FILLED,
        filled_nearest,
        filled_soil_tone,
        PAST_SOIL_TONE_THRESHOLD,
        current,
        pasts,
        current["transform"],
        pixel_area_m2,
    )

    encoded = encode_change_mask_v2(cleared_confirmed, filled_confirmed, valid)
    return cleared_results + filled_results, encoded


def _to_wkt(geojson_geom: dict) -> str:
    from shapely.geometry import shape

    return shape(geojson_geom).wkt


def run_change_analysis_v2(year: int, season: str, sido_code: str) -> dict:
    """가장 최근 여름(year, season) 하나를 1~3년 전 여름과 비교해 change_mask 한 장
    (compare_period 없음 — 같은 땅은 비교 기간이 달라도 한 번만 센다) + ChangeArea 여러
    행을 만든다. 과거가 하나도 없으면(전부 미게시) SkipJob으로 건너뜀 처리한다 — 일부만
    있으면 있는 것만 쓰고 반환값의 skipped_offsets에 빠진 기간을 남긴다. season이 여름이
    아니면 바로 SkipJob(변화 계산은 여름에만 돈다)."""
    if season != CHANGE_SEASON:
        raise SkipJob(f"{season} — 변화 계산(v2)은 여름 계절에서만 돈다")

    current_ndvi_product = RasterProduct.objects.filter(
        region_code=sido_code, product_type="ndvi", year=year, season=season,
        algo_version=ALGO_VERSION,
    ).first()
    current_truecolor_product = RasterProduct.objects.filter(
        region_code=sido_code, product_type="truecolor", year=year, season=season,
        algo_version=ALGO_VERSION,
    ).first()
    if current_ndvi_product is None or current_truecolor_product is None:
        raise ValueError(
            f"{year} {season} ndvi/truecolor가 아직 없습니다(season_composite 먼저 필요)."
        )

    current = load_year_arrays(current_ndvi_product, current_truecolor_product)

    pasts: dict[int, dict] = {}
    skipped_offsets: list[str] = []
    for offset in COMPARE_OFFSETS:
        past_year = year - offset
        past_ndvi_product = RasterProduct.objects.filter(
            region_code=sido_code, product_type="ndvi", year=past_year, season=season,
            algo_version=ALGO_VERSION, is_published=True,
        ).first()
        past_truecolor_product = RasterProduct.objects.filter(
            region_code=sido_code, product_type="truecolor", year=past_year, season=season,
            algo_version=ALGO_VERSION, is_published=True,
        ).first()
        if past_ndvi_product is None or past_truecolor_product is None:
            skipped_offsets.append(_PERIOD_LABELS[offset])
            continue
        pasts[offset] = load_year_arrays(past_ndvi_product, past_truecolor_product)

    if not pasts:
        raise SkipJob(f"{year} {season} — 과거 1~3년 전 여름 산출물이 전혀 없음")

    areas, encoded = detect_change_v2(current, pasts)

    grid = get_grid(sido_code)
    out_path = current_ndvi_product.cog_path.rsplit("_ndvi.tif", 1)[0] + "_change_mask_v2.tif"
    with open_cog_writer(out_path, 1, "uint8", MASK_NODATA, grid=grid) as dst:
        dst.write(encoded, 1)

    valid = encoded != MASK_NODATA
    valid_ratio = float(valid.sum() / valid.size) if valid.size else 0.0

    with transaction.atomic():
        RasterProduct.objects.filter(
            region_code=sido_code, product_type="change_mask", year=year, season=season,
            algo_version=CHANGE_ALGO_VERSION,
        ).delete()

        product = RasterProduct.objects.create(
            region_code=sido_code,
            product_type="change_mask",
            year=year,
            season=season,
            period_start=current_ndvi_product.period_start,
            period_end=current_ndvi_product.period_end,
            compare_period=None,
            bbox=current_ndvi_product.bbox,
            cog_path=str(out_path),
            algo_version=CHANGE_ALGO_VERSION,
            scene_ids=current_ndvi_product.scene_ids,
            valid_ratio=valid_ratio,
            is_published=False,
            composited_at=timezone.now(),
        )
        for area in areas:
            ChangeArea.objects.create(
                product=product,
                period=area["period"],
                area_m2=area["area_m2"],
                delta_ndvi=area["delta_ndvi"],
                delta_ndbi=None,
                kind=area["kind"],
                delta_brightness=area["delta_brightness"],
                soil_tone_median=area["soil_tone_median"],
                geom=GEOSGeometry(_to_wkt(area["geom"]), srid=4326),
            )

    logger.info(
        "change_analysis(v2) year=%s season=%s areas=%s skipped_offsets=%s",
        year, season, len(areas), skipped_offsets,
    )
    return {"areas": len(areas), "skipped_offsets": skipped_offsets}
