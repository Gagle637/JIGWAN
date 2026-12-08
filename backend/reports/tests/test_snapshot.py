from crime.radius_stats import HIGH_GRAD_THRESHOLD

from reports import snapshot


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
