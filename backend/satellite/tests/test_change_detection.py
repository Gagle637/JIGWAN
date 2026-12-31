import numpy as np
from rasterio.transform import Affine

from satellite.change_detection import (
    MIN_CHANGE_AREA_M2,
    ChangeArea,
    _nearest_offset,
    _region_mode_period,
    _vectorize_region,
    cleared_candidate,
    detect_change_v2,
    encode_change_mask_v2,
    filled_candidate,
)

_TRANSFORM = Affine(10, 0, 300000, 0, -10, 4000000)  # 10m 화소 -> 100㎡/화소


def _arrays(brightness, ndvi, soil_tone):
    return {
        "brightness": np.asarray(brightness, dtype=np.float32),
        "ndvi": np.asarray(ndvi, dtype=np.float32),
        "soil_tone": np.asarray(soil_tone, dtype=np.float32),
        "transform": _TRANSFORM,
    }


def test_cleared_candidate_fires_when_all_conditions_met():
    current = _arrays(brightness=np.full((3, 3), 0.2), ndvi=np.full((3, 3), 0.1), soil_tone=np.zeros((3, 3)))
    past = _arrays(brightness=np.full((3, 3), 0.1), ndvi=np.full((3, 3), 0.5), soil_tone=np.zeros((3, 3)))

    assert cleared_candidate(current, past).all()


def test_cleared_candidate_requires_current_ndvi_below_threshold():
    current = _arrays(brightness=np.full((3, 3), 0.2), ndvi=np.full((3, 3), 0.4), soil_tone=np.zeros((3, 3)))
    past = _arrays(brightness=np.full((3, 3), 0.1), ndvi=np.full((3, 3), 0.5), soil_tone=np.zeros((3, 3)))

    assert not cleared_candidate(current, past).any()


def test_cleared_candidate_excludes_nan_pixels():
    current = _arrays(brightness=np.full((2, 2), 0.2), ndvi=np.full((2, 2), 0.1), soil_tone=np.zeros((2, 2)))
    past = _arrays(brightness=np.full((2, 2), 0.1), ndvi=np.full((2, 2), 0.5), soil_tone=np.zeros((2, 2)))
    current["brightness"][0, 0] = np.nan

    mask = cleared_candidate(current, past)

    assert not mask[0, 0]
    assert mask[0, 1] and mask[1, 0] and mask[1, 1]


def test_filled_candidate_fires_when_all_conditions_met():
    current = _arrays(brightness=np.full((3, 3), 0.1), ndvi=np.full((3, 3), 0.5), soil_tone=np.zeros((3, 3)))
    past = _arrays(brightness=np.full((3, 3), 0.2), ndvi=np.full((3, 3), 0.1), soil_tone=np.full((3, 3), 0.1))

    assert filled_candidate(current, past).all()


def test_filled_candidate_requires_past_brightness_above_threshold():
    current = _arrays(brightness=np.full((3, 3), 0.1), ndvi=np.full((3, 3), 0.5), soil_tone=np.zeros((3, 3)))
    past = _arrays(brightness=np.full((3, 3), 0.15), ndvi=np.full((3, 3), 0.1), soil_tone=np.full((3, 3), 0.1))

    assert not filled_candidate(current, past).any()


def test_nearest_offset_picks_closest_firing_year():
    # 1y엔 안 걸리고 2y·3y에 걸리면 2y(더 가까운 쪽)가 대표가 된다.
    offset_1 = np.array([[False, True]])
    offset_2 = np.array([[True, True]])
    offset_3 = np.array([[True, False]])

    nearest = _nearest_offset({1: offset_1, 2: offset_2, 3: offset_3})

    assert nearest.tolist() == [[2, 1]]


def test_region_mode_period_ties_favor_nearest_offset():
    nearest = np.array([[1, 2, 2]])
    region_mask = np.array([[True, True, True]])

    assert _region_mode_period(nearest, region_mask) == "2y"  # 2y가 더 많이 걸림


def test_vectorize_region_collects_diagonal_pieces_into_multipolygon():
    """8방향 연결 레이블 하나가 대각선으로만 붙은 두 덩어리일 때, shapes()의 기본
    4방향 분류로는 폴리곤이 둘로 쪼개진다 — polygons[0]만 쓰면 하나를 잃는다(버그 수정 확인)."""
    region_mask = np.zeros((4, 4), dtype=bool)
    region_mask[0:2, 0:2] = True
    region_mask[2:4, 2:4] = True

    geom = _vectorize_region(region_mask, _TRANSFORM)

    assert geom["type"] == "MultiPolygon"
    assert len(geom["coordinates"]) == 2


def test_detect_change_v2_cleared_region_survives_filters():
    size = 10
    current = _arrays(
        brightness=np.full((size, size), 0.1),
        ndvi=np.full((size, size), 0.5),
        soil_tone=np.zeros((size, size)),
    )
    current["brightness"][0:6, 0:6] = 0.2
    current["ndvi"][0:6, 0:6] = 0.1
    current["soil_tone"][0:6, 0:6] = 0.1  # 구역 중앙값 > 0.06

    past = _arrays(
        brightness=np.full((size, size), 0.1),
        ndvi=np.full((size, size), 0.5),
        soil_tone=np.zeros((size, size)),
    )

    areas, encoded = detect_change_v2(current, {1: past})

    assert len(areas) == 1
    area = areas[0]
    assert area["kind"] == ChangeArea.Kind.CLEARED
    assert area["period"] == "1y"
    assert area["area_m2"] == 36 * 100.0
    assert area["geom"]["type"] == "MultiPolygon"
    assert encoded[0, 0] == 1
    assert encoded[9, 9] == 0


def test_detect_change_v2_drops_region_below_min_area():
    size = 10
    current = _arrays(
        brightness=np.full((size, size), 0.1),
        ndvi=np.full((size, size), 0.5),
        soil_tone=np.zeros((size, size)),
    )
    current["brightness"][0:2, 0:2] = 0.2  # 2x2=4화소=400㎡ < MIN_CHANGE_AREA_M2
    current["ndvi"][0:2, 0:2] = 0.1
    current["soil_tone"][0:2, 0:2] = 0.1

    past = _arrays(
        brightness=np.full((size, size), 0.1),
        ndvi=np.full((size, size), 0.5),
        soil_tone=np.zeros((size, size)),
    )

    areas, _ = detect_change_v2(current, {1: past})

    assert areas == []
    assert 4 * 100.0 < MIN_CHANGE_AREA_M2


def test_detect_change_v2_drops_thin_elongated_region():
    """가늘고 긴 조각(한 줄짜리)은 넓이 조건은 통과해도 3x3 열림에서 다 지워져야 한다."""
    rows, cols = 5, 45
    current = _arrays(
        brightness=np.full((rows, cols), 0.1),
        ndvi=np.full((rows, cols), 0.5),
        soil_tone=np.zeros((rows, cols)),
    )
    current["brightness"][2, 0:40] = 0.2  # 1x40=40화소=4000㎡ >= MIN_CHANGE_AREA_M2
    current["ndvi"][2, 0:40] = 0.1
    current["soil_tone"][2, 0:40] = 0.1

    past = _arrays(
        brightness=np.full((rows, cols), 0.1),
        ndvi=np.full((rows, cols), 0.5),
        soil_tone=np.zeros((rows, cols)),
    )

    areas, _ = detect_change_v2(current, {1: past})

    assert areas == []


def test_detect_change_v2_filled_region_alone():
    size = 10
    current = _arrays(
        brightness=np.full((size, size), 0.05),
        ndvi=np.full((size, size), 0.5),
        soil_tone=np.zeros((size, size)),
    )
    past = _arrays(
        brightness=np.full((size, size), 0.05),
        ndvi=np.full((size, size), 0.5),
        soil_tone=np.zeros((size, size)),
    )
    past["brightness"][0:6, 0:6] = 0.3
    past["ndvi"][0:6, 0:6] = 0.1
    past["soil_tone"][0:6, 0:6] = 0.1

    areas, encoded = detect_change_v2(current, {1: past})

    assert len(areas) == 1
    assert areas[0]["kind"] == ChangeArea.Kind.FILLED
    assert areas[0]["period"] == "1y"
    assert encoded[0, 0] == 2


def test_detect_change_v2_overlap_resolves_to_cleared_only():
    """같은 화소가 1y 비교로는 헐린 땅, 2y 비교로는 채워진 땅 조건을 둘 다 만족해도
    결과엔 헐린 땅만 남아야 한다 — 둘 다 끝까지 필터를 통과해 확정된 경우."""
    size = 10
    current = _arrays(
        brightness=np.full((size, size), 0.1),
        ndvi=np.full((size, size), 0.5),
        soil_tone=np.zeros((size, size)),
    )
    current["brightness"][0:6, 0:6] = 0.2
    current["ndvi"][0:6, 0:6] = 0.1
    current["soil_tone"][0:6, 0:6] = 0.1

    past_1y = _arrays(
        brightness=np.full((size, size), 0.1),
        ndvi=np.full((size, size), 0.5),
        soil_tone=np.zeros((size, size)),
    )  # delta=0.1 -> cleared 조건 충족

    past_2y = _arrays(
        brightness=np.full((size, size), 0.1),
        ndvi=np.full((size, size), 0.5),
        soil_tone=np.zeros((size, size)),
    )
    past_2y["brightness"][0:6, 0:6] = 0.4  # past-current=0.2 -> filled 조건도 충족
    past_2y["ndvi"][0:6, 0:6] = 0.1

    areas, _ = detect_change_v2(current, {1: past_1y, 2: past_2y})

    assert len(areas) == 1
    assert areas[0]["kind"] == ChangeArea.Kind.CLEARED


def test_discarded_cleared_candidate_does_not_shrink_overlapping_filled_region():
    """최소 면적 미달로 버려지는 헐린 땅 후보와 겹친 채워진 땅은 그대로 남아야 한다 —
    겹침 해소는 원시 후보가 아니라 필터를 다 통과해 확정된 헐린 땅 기준으로 해야 한다."""
    size = 10
    current = _arrays(
        brightness=np.full((size, size), 0.1),
        ndvi=np.full((size, size), 0.5),
        soil_tone=np.zeros((size, size)),
    )
    current["brightness"][0:6, 0:6] = 0.2
    current["ndvi"][0:6, 0:6] = 0.1

    past_1y = _arrays(
        brightness=np.full((size, size), 0.1),
        ndvi=np.full((size, size), 0.5),
        soil_tone=np.zeros((size, size)),
    )
    past_1y["brightness"][0:6, 0:6] = 0.3
    past_1y["ndvi"][0:6, 0:6] = 0.1
    past_1y["soil_tone"][0:6, 0:6] = 0.1  # 채워진 땅 흙빛 중앙값 필터 통과용

    past_2y = _arrays(
        brightness=np.full((size, size), 0.1),
        ndvi=np.full((size, size), 0.5),
        soil_tone=np.zeros((size, size)),
    )
    past_2y["brightness"][0:6, 0:6] = 0.2
    past_2y["brightness"][0:2, 0:2] = 0.1  # 이 2x2만 헐린 땅 1차 후보 충족(400㎡, 기준 미달)

    areas, encoded = detect_change_v2(current, {1: past_1y, 2: past_2y})

    assert len(areas) == 1
    assert areas[0]["kind"] == ChangeArea.Kind.FILLED
    assert areas[0]["area_m2"] == 36 * 100.0  # 2x2가 빠지지 않고 6x6 전체가 남는다
    assert encoded[0, 0] == 2  # 버려진 헐린 땅 후보와 겹쳤던 화소도 채워진 땅으로 남음


def test_detect_change_v2_no_pasts_returns_empty():
    size = 5
    current = _arrays(
        brightness=np.full((size, size), 0.2),
        ndvi=np.full((size, size), 0.1),
        soil_tone=np.full((size, size), 0.1),
    )

    areas, encoded = detect_change_v2(current, {})

    assert areas == []
    assert not (encoded == 1).any()
    assert not (encoded == 2).any()


def test_encode_change_mask_v2_marks_nodata_outside_valid():
    cleared = np.array([[1, 0]], dtype=np.uint8)
    filled = np.array([[0, 1]], dtype=np.uint8)
    valid = np.array([[True, False]])

    encoded = encode_change_mask_v2(cleared, filled, valid)

    assert encoded[0, 0] == 1
    assert encoded[0, 1] == 255  # MASK_NODATA
