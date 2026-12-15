import copy

from crime.radius_stats import HIGH_GRAD_THRESHOLD

from reports import snapshot
from reports.snapshot import _add_trades_derived_fields


def test_build_report_input_strips_geometry_tiles_my(monkeypatch):
    fake_response = {
        "status": "ready",
        "building": {"id": 1, "geometry": {"type": "Polygon", "coordinates": []}, "name": "x"},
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
    assert "tiles" not in result["change"]
    assert result["green"] == {"ratio_pct": 1.0}
    # 원본은 변형되지 않아야 한다(deepcopy)
    assert "geometry" in fake_response["building"]
    assert "tiles" in fake_response["change"]
    assert "radius_geometry" in fake_response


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
