import copy

import pytest
from django.core.cache import cache

from crime.radius_stats import HIGH_GRAD_THRESHOLD

from reports import snapshot, validator
from reports.snapshot import _add_trades_derived_fields


def test_build_report_input_strips_geometry_tiles_my(monkeypatch):
    fake_response = {
        "status": "ready",
        "building": {
            "id": 1, "geometry": {"type": "Polygon", "coordinates": []}, "name": "x",
            "dong_name": "108동",
        },
        "radius_geometry": {"type": "Polygon", "coordinates": []},
        "change": {
            "total_area_m2": 10.0,
            "tiles": {"after": "...", "before": {}, "default_compare": None},
        },
        "my": {"is_favorite": True},
        "green": {"ratio_pct": 1.0},
    }
    monkeypatch.setattr(snapshot, "get_insight_cached", lambda building, radius_m: fake_response)

    result = snapshot.build_report_input(object(), 500)

    assert "my" not in result
    assert "radius_geometry" not in result
    assert "geometry" not in result["building"]
    assert "dong_name" not in result["building"]
    assert "tiles" not in result["change"]
    assert result["green"] == {"ratio_pct": 1.0}
    # 원본은 변형되지 않아야 한다(deepcopy)
    assert "geometry" in fake_response["building"]
    assert "tiles" in fake_response["change"]
    assert "radius_geometry" in fake_response


def test_build_report_input_strips_education_section(monkeypatch):
    fake_response = {
        "status": "ready",
        "building": {"id": 1},
        "as_of": {"building_source_date": "2026-10-06", "school_zone_date": "2026-09-20"},
        "education": {
            "assigned_elementary": {
                "zone_name": "한밭초통학구역",
                "is_shared": False,
                "schools": [
                    {"school_id": "S1", "name": "한밭초등학교", "is_branch": False, "distance_m": 406.3}
                ],
            }
        },
        "missing": [],
    }
    monkeypatch.setattr(snapshot, "get_insight_cached", lambda building, radius_m: fake_response)

    result = snapshot.build_report_input(object(), 500)

    assert "education" not in result
    assert "school_zone_date" not in result["as_of"]
    assert "education" in fake_response  # 원본은 변형되지 않음(deepcopy)


def test_build_report_input_restores_ready_when_only_education_missing(monkeypatch):
    fake_response = {
        "status": "partial",
        "building": {"id": 1},
        "as_of": {"school_zone_date": None},
        "education": None,
        "missing": [{"field": "education", "reason": "no_school_data"}],
    }
    monkeypatch.setattr(snapshot, "get_insight_cached", lambda building, radius_m: fake_response)

    result = snapshot.build_report_input(object(), 500)

    assert result["status"] == "ready"
    assert result["missing"] == []


def test_build_report_input_keeps_partial_when_other_section_also_missing(monkeypatch):
    fake_response = {
        "status": "partial",
        "building": {"id": 1},
        "as_of": {"school_zone_date": None},
        "education": None,
        "missing": [
            {"field": "education", "reason": "no_school_data"},
            {"field": "spec", "reason": "no_registry_data"},
        ],
    }
    monkeypatch.setattr(snapshot, "get_insight_cached", lambda building, radius_m: fake_response)

    result = snapshot.build_report_input(object(), 500)

    assert result["status"] == "partial"
    assert result["missing"] == [{"field": "spec", "reason": "no_registry_data"}]


def test_build_report_input_keeps_pending_even_with_education_missing(monkeypatch):
    fake_response = {
        "status": "pending",
        "building": {"id": 1},
        "as_of": {"school_zone_date": None},
        "education": None,
        "missing": [{"field": "education", "reason": "no_school_data"}],
    }
    monkeypatch.setattr(snapshot, "get_insight_cached", lambda building, radius_m: fake_response)

    result = snapshot.build_report_input(object(), 500)

    assert result["status"] == "pending"
    assert result["missing"] == []


def test_build_report_input_does_not_revert_status_when_missing_already_empty(monkeypatch):
    fake_response = {
        "status": "partial",
        "building": {"id": 1},
        "as_of": {"school_zone_date": None},
        "education": None,
        "missing": [],
    }
    monkeypatch.setattr(snapshot, "get_insight_cached", lambda building, radius_m: fake_response)

    result = snapshot.build_report_input(object(), 500)

    assert result["status"] == "partial"


@pytest.mark.django_db
def test_build_report_input_identical_across_education_states():
    """같은 건물에 대해 학교 데이터가 있을 때·구역이 없을 때·적재 전일 때의
    build_report_input 결과가 똑같아야 한다(리포트 입력은 학교 정보로 안 바뀜).
    가짜 응답이 아니라 실제 school/school_zone 행으로 확인한다."""
    from publicdata.models import School, SchoolZone, SchoolZoneSchool

    from buildings.tests.test_insight_green_change import _make_building

    building = _make_building(
        building_key="RPT1", gis_bldg_id="RPT1", pnu="3011010300101530099"
    )

    cache.clear()
    before_load = snapshot.build_report_input(building, 500)

    cache.clear()
    SchoolZone.objects.create(
        zone_id="RPTZ_FAR",
        name="다른곳통학구역",
        is_shared=False,
        geom="MULTIPOLYGON(((127.1 36.1, 127.11 36.1, 127.11 36.11, 127.1 36.11, 127.1 36.1)))",
        source_date="2026-09-20",
    )
    no_zone = snapshot.build_report_input(building, 500)

    cache.clear()
    zone = SchoolZone.objects.create(
        zone_id="RPTZ",
        name="테스트통학구역",
        is_shared=False,
        geom="MULTIPOLYGON(((127.385 36.351, 127.395 36.351, 127.395 36.361, 127.385 36.361, 127.385 36.351)))",
        source_date="2026-09-20",
    )
    school = School.objects.create(
        school_id="RPTS",
        name="테스트초등학교",
        level=School.Level.ELEMENTARY,
        is_branch=False,
        is_active=True,
        geom="POINT(127.385 36.3545)",
        source_date="2026-10-01",
    )
    SchoolZoneSchool.objects.create(zone=zone, school=school)
    with_school = snapshot.build_report_input(building, 500)

    assert before_load == no_zone == with_school


def test_build_report_input_handles_pending_status_without_change_section(monkeypatch):
    fake_response = {
        "status": "pending",
        "building": {"id": 1, "geometry": {"type": "Polygon", "coordinates": []}},
        "change": None,
        "green": None,
        "my": None,
    }
    monkeypatch.setattr(snapshot, "get_insight_cached", lambda building, radius_m: fake_response)

    result = snapshot.build_report_input(object(), 500)

    assert result["change"] is None
    assert "geometry" not in result["building"]
    assert "my" not in result


def test_build_report_input_marks_high_grade_level(monkeypatch):
    fake_response = {
        "crime": {"max_grad": HIGH_GRAD_THRESHOLD, "near_grad": HIGH_GRAD_THRESHOLD - 1},
    }
    monkeypatch.setattr(snapshot, "get_insight_cached", lambda building, radius_m: fake_response)

    result = snapshot.build_report_input(object(), 500)

    assert result["crime"]["max_grad_level"] == "고등급"
    assert result["crime"]["near_grad_level"] == "고등급 아님"


def test_build_report_input_omits_grad_level_when_crime_is_none(monkeypatch):
    fake_response = {"crime": None}
    monkeypatch.setattr(snapshot, "get_insight_cached", lambda building, radius_m: fake_response)

    result = snapshot.build_report_input(object(), 500)

    assert result["crime"] is None


def test_build_report_input_omits_grad_level_when_grad_missing(monkeypatch):
    fake_response = {"crime": {"flagged_area_m2": 10.0}}
    monkeypatch.setattr(snapshot, "get_insight_cached", lambda building, radius_m: fake_response)

    result = snapshot.build_report_input(object(), 500)

    assert "max_grad_level" not in result["crime"]
    assert "near_grad_level" not in result["crime"]


# ---- v4(계획 승인 메시지 2026-12-15 3·4번): 실거래 추세 + 개발 징후 비중 ----

# 반경 500m 버퍼를 대전 시내 좌표 근방에 둔 정사각형으로 근사한 테스트용 GeoJSON. 실제
# ST_Buffer가 만드는 원에 가까운 다각형은 아니지만, 면적 계산 로직(재투영 후 .area)만
# 확인하면 되므로 정확한 원일 필요는 없다.
_FAKE_RADIUS_GEOMETRY = {
    "type": "Polygon",
    "coordinates": [[
        [127.380, 36.345],
        [127.390, 36.345],
        [127.390, 36.355],
        [127.380, 36.355],
        [127.380, 36.345],
    ]],
}


def _trend_half(entries):
    """entries: (price, count) 목록. TREND_HALF_MONTHS(12)개가 될 때까지 거래 없는 달
    (median_price_per_m2=None)로 채운다 — monthly[:12]/monthly[12:] 슬라이스가 실제
    24개월 구조를 반영하게 하려는 것(그냥 짧은 목록을 쓰면 슬라이스가 한쪽에 다 몰린다)."""
    months = [{"ym": "2024-01", "median_price_per_m2": price, "count": count} for price, count in entries]
    while len(months) < 12:
        months.append({"ym": "2024-01", "median_price_per_m2": None, "count": 0})
    return months[:12]


def _trend_monthly(prior_prices, recent_prices):
    return _trend_half([(p, 1) for p in prior_prices]) + _trend_half([(p, 1) for p in recent_prices])


def test_trades_trend_fields_added_when_enough_months_with_trades(monkeypatch):
    monthly = _trend_monthly([400.0] * 12, [500.0] * 12)
    fake_response = {"trades": {"count": 24, "monthly": monthly}}
    monkeypatch.setattr(snapshot, "get_insight_cached", lambda building, radius_m: fake_response)

    result = snapshot.build_report_input(object(), 500)

    trades = result["trades"]
    assert trades["prior_window_avg_price_per_m2"] == 400.0
    assert trades["recent_window_avg_price_per_m2"] == 500.0
    assert trades["trend_diff_per_m2"] == 100.0
    assert trades["trend_diff_pct"] == 25.0
    assert trades["trend_direction"] == "상승"


def test_trades_trend_direction_down_when_recent_lower():
    monthly = _trend_monthly([500.0] * 12, [400.0] * 12)
    trades = copy.deepcopy({"count": 24, "monthly": monthly})
    _add_trades_derived_fields(trades)

    assert trades["trend_direction"] == "하락"


def test_trades_trend_direction_flat_when_change_under_threshold():
    monthly = _trend_monthly([500.0] * 12, [503.0] * 12)  # 변화율 0.6% < 1%
    trades = {"count": 24, "monthly": monthly}
    _add_trades_derived_fields(trades)

    assert trades["trend_direction"] == "보합"


def test_trades_trend_fields_omitted_when_too_few_months_with_trades():
    """각 구간에 거래 있는 달이 3개월 미만이면 추세 필드를 전부 안 낸다(사용자 결정)."""
    monthly = _trend_monthly([400.0, 400.0], [500.0, 500.0])  # 구간마다 2개월뿐
    trades = {"count": 4, "monthly": monthly}
    _add_trades_derived_fields(trades)

    assert "trend_direction" not in trades
    assert "trend_diff_per_m2" not in trades


def test_trades_trend_uses_count_weighted_average():
    prior = _trend_half([(100.0, 1), (200.0, 9), (300.0, 1)])
    recent = _trend_half([(500.0, 1), (500.0, 1), (500.0, 1)])
    trades = {"count": 15, "monthly": prior + recent}
    _add_trades_derived_fields(trades)

    # 가중 평균: (100*1 + 200*9 + 300*1) / 11 = 200.0
    assert trades["prior_window_avg_price_per_m2"] == 200.0


def test_change_area_share_pct_added_from_real_radius_geometry(monkeypatch):
    fake_response = {
        "radius_geometry": _FAKE_RADIUS_GEOMETRY,
        "change": {"total_area_m2": 1000.0, "areas": []},
    }
    monkeypatch.setattr(snapshot, "get_insight_cached", lambda building, radius_m: fake_response)

    result = snapshot.build_report_input(object(), 500)

    assert result["change"]["area_share_pct"] is not None
    assert 0.0 <= result["change"]["area_share_pct"] <= 100.0


def test_change_area_share_pct_is_zero_when_no_change_areas(monkeypatch):
    fake_response = {
        "radius_geometry": _FAKE_RADIUS_GEOMETRY,
        "change": {"total_area_m2": 0.0, "areas": []},
    }
    monkeypatch.setattr(snapshot, "get_insight_cached", lambda building, radius_m: fake_response)

    result = snapshot.build_report_input(object(), 500)

    assert result["change"]["area_share_pct"] == 0.0


def test_change_area_share_pct_omitted_when_radius_geometry_missing(monkeypatch):
    fake_response = {"change": {"total_area_m2": 1000.0, "areas": []}}
    monkeypatch.setattr(snapshot, "get_insight_cached", lambda building, radius_m: fake_response)

    result = snapshot.build_report_input(object(), 500)

    assert "area_share_pct" not in result["change"]


def test_demo_report_input_also_gets_area_share_pct_without_db_access():
    """build_demo_report_input은 building·radius_m 없이 insight 응답만으로 동작해야 한다
    (데모 스냅샷엔 실제 DB building row가 없다, 계획 승인 메시지 2026-12-15 3번)."""
    fake_insight = {
        "radius_geometry": _FAKE_RADIUS_GEOMETRY,
        "change": {"total_area_m2": 500.0, "areas": []},
    }

    result = snapshot.build_demo_report_input(fake_insight)

    assert 0.0 <= result["change"]["area_share_pct"] <= 100.0


# ---- v5(계획 승인 메시지 2026-12-18): interp 섹션 + 신규 real 필드는 version == "v5"일 때만 ----


def _v5_fake_response(**overrides):
    defaults = {
        "radius_geometry": _FAKE_RADIUS_GEOMETRY,
        "green": {"ratio_pct": 10.0, "region_avg_pct": 20.0, "diff_pp": -10.0},
        "change": {"total_area_m2": 0.0, "areas": []},
        "crime": {"max_grad": 3, "near_grad": 3},
        "trades": None,
    }
    defaults.update(overrides)
    return defaults


def test_v3_v4_report_input_key_lists_match_current_v4_shape(monkeypatch):
    """v3·v4 입력엔 interp·신규 real 필드가 전혀 없어야 한다 — 바이트 단위 동일성이
    아니라 각 섹션의 키 목록이 v4 기준과 같은지로 본다(계획 승인 메시지 2026-12-18 1번)."""
    fake_response = _v5_fake_response(
        green={"ratio_pct": 10.0, "region_avg_pct": 20.0, "diff_pp": -10.0},
        change={
            "total_area_m2": 0.0,
            "areas": [],
            "area_count": 3,
            "nearest_distance_m": 42.0,
            "nearest_area_m2": 5.0,
        },
        trades={"count": 24, "monthly": _trend_monthly([400.0] * 12, [500.0] * 12)},
    )
    monkeypatch.setattr(snapshot, "get_insight_cached", lambda building, radius_m: fake_response)

    for version in (None, "v3", "v4", "demo"):
        result = snapshot.build_report_input(object(), 500, version=version)

        assert "interp" not in result
        assert set(result["green"].keys()) == {
            "ratio_pct",
            "region_avg_pct",
            "diff_pp",
            "diff_pp_abs",
            "diff_direction",
        }
        assert set(result["change"].keys()) == {"total_area_m2", "areas", "area_share_pct"}
        trades_keys = set(result["trades"].keys())
        assert trades_keys == {
            "count",
            "monthly",
            "radius_m",
            "latest_ym",
            "latest_median_price_per_m2",
            "latest_count",
            "prior_window_avg_price_per_m2",
            "recent_window_avg_price_per_m2",
            "trend_diff_per_m2",
            "trend_diff_pct",
            "trend_direction",
        }


def test_v5_report_input_adds_interp_section(monkeypatch):
    fake_response = _v5_fake_response()
    monkeypatch.setattr(snapshot, "get_insight_cached", lambda building, radius_m: fake_response)

    result = snapshot.build_report_input(object(), 500, version="v5")

    assert "interp" in result
    assert "green_vs_region" in result["interp"]


def test_v5_change_keeps_nearest_fields_non_v5_strips_them(monkeypatch):
    fake_response = _v5_fake_response(
        change={
            "total_area_m2": 0.0,
            "areas": [],
            "area_count": 3,
            "nearest_distance_m": 42.0,
            "nearest_area_m2": 5.0,
        }
    )
    monkeypatch.setattr(snapshot, "get_insight_cached", lambda building, radius_m: fake_response)

    v5_result = snapshot.build_report_input(object(), 500, version="v5")
    v4_result = snapshot.build_report_input(object(), 500, version="v4")

    assert v5_result["change"]["area_count"] == 3
    assert v5_result["change"]["nearest_distance_m"] == 42.0
    assert v5_result["change"]["nearest_area_m2"] == 5.0
    assert "area_count" not in v4_result["change"]
    assert "nearest_distance_m" not in v4_result["change"]
    assert "nearest_area_m2" not in v4_result["change"]


def test_green_yoy_fields_use_same_season_year_minus_1_entry():
    """작년 "같은 계절"을 정확히 찾아 그 ratio_pct로 diff를 낸다(계획 승인 메시지
    2026-12-18 4번) — 연도만 다르고 계절이 다른 항목은 무시해야 한다."""
    green = {
        "series": [
            {"year": 2023, "season": "summer", "ratio_pct": 30.0},
            {"year": 2024, "season": "winter", "ratio_pct": 5.0},  # 계절 다름(함정)
            {"year": 2024, "season": "summer", "ratio_pct": 20.0},
            {"year": 2025, "season": "summer", "ratio_pct": 10.0},
        ]
    }

    snapshot._add_green_yoy_fields(green)

    assert green["yoy_diff_pp"] == -10.0
    assert green["yoy_diff_pp_abs"] == 10.0
    assert green["yoy_diff_direction"] == "감소"


def test_green_yoy_fields_omitted_when_no_matching_prior_season():
    green = {
        "series": [
            {"year": 2024, "season": "winter", "ratio_pct": 5.0},
            {"year": 2025, "season": "summer", "ratio_pct": 10.0},
        ]
    }

    snapshot._add_green_yoy_fields(green)

    assert "yoy_diff_pp" not in green


def test_trades_volume_fields_added_only_for_v5():
    monthly = _trend_monthly([400.0] * 12, [500.0] * 12)
    trades_v5 = {"count": 24, "monthly": copy.deepcopy(monthly)}
    trades_v4 = {"count": 24, "monthly": copy.deepcopy(monthly)}

    snapshot._add_trades_derived_fields(trades_v5, "v5")
    snapshot._add_trades_derived_fields(trades_v4, "v4")

    assert "volume_trend_direction" not in trades_v4
    assert trades_v5["volume_trend_direction"] in ("증가", "감소", "보합")
    assert trades_v5["volume_prior_count"] == 12
    assert trades_v5["volume_recent_count"] == 12


def test_trades_volume_direction_flat_under_threshold():
    prior = _trend_half([(100.0, 10), (100.0, 10), (100.0, 10)])  # 합계 30
    recent = _trend_half([(100.0, 11), (100.0, 11), (100.0, 11)])  # 합계 33
    trades = {"count": 63, "monthly": prior + recent}

    snapshot._add_trades_volume_fields(trades)

    # (33-30)/30 = 10% < VOLUME_FLAT_THRESHOLD_PCT(15%)
    assert trades["volume_trend_direction"] == "보합"


def test_interp_green_vs_region_fragment_text_and_keys():
    fragments = snapshot._build_interp_section(
        {"green": {"diff_direction": "낮음", "diff_pp_abs": 10.0}}
    )

    assert fragments["green_vs_region"]["keys"] == [
        "green.ratio_pct",
        "green.region_avg_pct",
        "green.diff_pp_abs",
    ]
    assert "{{green.ratio_pct}}" in fragments["green_vs_region"]["text"]


def test_interp_green_vs_region_text_names_region_avg_as_forest_included():
    """region_avg_pct는 산림 포함 시·구 전체 평균이라 "같은 지역의 다른 곳보다"라고
    하면 비교 대상을 틀리게 말한다 — 비교 기준을 그대로 밝힌다(사용자 지시
    2026-12-18, 빈도와 무관하게 고침)."""
    low = snapshot._build_interp_section({"green": {"diff_direction": "낮음", "diff_pp_abs": 10.0}})
    high = snapshot._build_interp_section({"green": {"diff_direction": "높음", "diff_pp_abs": 10.0}})

    assert low["green_vs_region"]["text"] == (
        "녹지율이 {{green.ratio_pct}}로 산림을 포함한 시·구 전체 평균 "
        "{{green.region_avg_pct}}보다 {{green.diff_pp_abs}} 낮아요."
    )
    assert high["green_vs_region"]["text"] == (
        "녹지율이 {{green.ratio_pct}}로 산림을 포함한 시·구 전체 평균 "
        "{{green.region_avg_pct}}보다도 {{green.diff_pp_abs}} 높아, 녹지가 많은 편이에요."
    )
    assert "같은 지역의 다른 곳보다" not in low["green_vs_region"]["text"]


def test_interp_green_yoy_fragment_requires_min_diff():
    below_threshold = snapshot._build_interp_section(
        {"green": {"yoy_diff_direction": "감소", "yoy_diff_pp": -2.0}}
    )
    above_threshold = snapshot._build_interp_section(
        {"green": {"yoy_diff_direction": "감소", "yoy_diff_pp": -10.0}}
    )

    assert "green_yoy" not in below_threshold
    assert "green_yoy" in above_threshold


def test_interp_change_nearest_fragment_requires_within_max_distance():
    near = snapshot._build_interp_section({"change": {"nearest_distance_m": 50.0}})
    far = snapshot._build_interp_section({"change": {"nearest_distance_m": 450.0}})

    assert "change_nearest" in near
    assert "change_nearest" not in far


def test_interp_risk_high_crime_grade_uses_near_grad_level():
    fragments = snapshot._build_interp_section(
        {"crime": {"near_grad_level": "고등급"}}
    )

    assert "risk_high_crime_grade" in fragments


def test_interp_risk_change_present_requires_share_threshold():
    below = snapshot._build_interp_section({"change": {"area_share_pct": 5.0}})
    above = snapshot._build_interp_section({"change": {"area_share_pct": 15.0}})

    assert "risk_change_present" not in below
    assert "risk_change_present" in above


def test_interp_green_change_timing_requires_yoy_decrease_and_recent_change_area():
    fragments = snapshot._build_interp_section(
        {
            "green": {"yoy_diff_direction": "감소", "yoy_diff_pp": -10.0},
            "change": {"areas": [{"period": "1y"}]},
        }
    )

    assert "green_change_timing" in fragments
    assert "green_yoy" in fragments


def test_interp_green_change_timing_absent_when_no_recent_change_area():
    fragments = snapshot._build_interp_section(
        {
            "green": {"yoy_diff_direction": "감소", "yoy_diff_pp": -10.0},
            "change": {"areas": [{"period": "3y"}]},
        }
    )

    assert "green_change_timing" not in fragments


def test_interp_change_share_off_when_rounds_to_zero():
    """area_share_pct가 0.0%로 반올림되면(개발 징후 구역 자체가 없어도 change 섹션은
    항상 있다) "0.0%를 차지해요"라는 무의미한 문장을 안 만든다(사용자 지시
    2026-12-18 3번)."""
    zero = snapshot._build_interp_section({"change": {"area_share_pct": 0.0}})
    nonzero = snapshot._build_interp_section({"change": {"area_share_pct": 1.6}})

    assert "change_share" not in zero
    assert "change_share" in nonzero


def test_interp_trades_volume_trend_flat_text():
    fragments = snapshot._build_interp_section(
        {"trades": {"volume_trend_direction": "보합"}}
    )

    assert fragments["trades_volume_trend"]["text"] == (
        "거래 건수는 그 전 12개월 {{trades.volume_prior_count}}, 최근 12개월 "
        "{{trades.volume_recent_count}}로 비슷한 수준이에요."
    )


def test_interp_fragment_descriptions_have_no_judgment_vocabulary():
    """desc는 <<INTERP_CATALOG>>로 모델에게 그대로 보여주는 설명이다 — 비교·판단
    어휘("…보다 낮다는 설명" 등)가 있으면 모델이 토큰 바로 앞에 그 문구를 그대로
    베껴 붙이는 실패로 이어진다(445 사례, 사용자 지시 2026-12-24 2번, 9차). 모든
    조각(모든 방향 분기 포함)의 desc가 방향 없는 명사구인지 확인한다."""
    inputs = [
        {"green": {"diff_direction": "낮음", "diff_pp_abs": 10.0}},
        {"green": {"diff_direction": "높음", "diff_pp_abs": 10.0}},
        {"green": {"yoy_diff_direction": "증가", "yoy_diff_pp": 10.0}},
        {"green": {"yoy_diff_direction": "감소", "yoy_diff_pp": -10.0}},
        {"change": {"area_share_pct": 15.0}},
        {"change": {"nearest_distance_m": 50.0}},
        {"crime": {"max_grad": 5, "near_grad": 5}},
        {"crime": {"max_grad": 5, "near_grad": 3}},
        {"crime": {"high_share_pct": 50.0}},
        {"trades": {"trend_direction": "상승"}},
        {"trades": {"trend_direction": "하락"}},
        {"trades": {"trend_direction": "보합"}},
        {"trades": {"volume_trend_direction": "증가"}},
        {"trades": {"volume_trend_direction": "감소"}},
        {"trades": {"volume_trend_direction": "보합"}},
        {
            "green": {"yoy_diff_direction": "감소", "yoy_diff_pp": -10.0},
            "change": {"areas": [{"period": "1y"}]},
        },
        {"crime": {"near_grad_level": "고등급"}},
    ]

    checked = 0
    for payload in inputs:
        fragments = snapshot._build_interp_section(payload)
        for name, fragment in fragments.items():
            checked += 1
            match = validator._JUDGMENT_VOCAB_PATTERN.search(fragment["desc"])
            assert match is None, f"{name}.desc에 비교·판단 어휘 '{match.group() if match else ''}'가 있습니다: {fragment['desc']}"
    assert checked >= len(inputs)
