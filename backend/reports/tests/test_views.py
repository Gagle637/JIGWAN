from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from buildings.models import Building
from reports import views as reports_views
from reports.models import Report
from reports.stale import STALE_GENERATING_MESSAGE, stale_generating_threshold_seconds

pytestmark = pytest.mark.django_db


def _make_stale_generating_report(user, building, **overrides):
    report = Report.objects.create(
        user=user,
        building=building,
        radius_m=500,
        report_type=Report.ReportType.TEMPLATE,
        input_snapshot={},
        status=Report.Status.GENERATING,
        **overrides,
    )
    stale_created_at = timezone.now() - timedelta(seconds=stale_generating_threshold_seconds() + 10)
    Report.objects.filter(id=report.id).update(created_at=stale_created_at)
    report.refresh_from_db()
    return report


def _square_wkt(lon, lat, size=0.001):
    return (
        f"POLYGON(({lon} {lat}, {lon + size} {lat}, "
        f"{lon + size} {lat + size}, {lon} {lat + size}, {lon} {lat}))"
    )


def _make_building(**overrides):
    defaults = dict(
        building_key="RVB1",
        gis_bldg_id="RVB1",
        pnu="3011010300101530040",
        bjd_code="3011010300",
        use_code="01000",
        use_name="공동주택",
        source_date="2026-10-06",
        geom=_square_wkt(127.385, 36.351),
    )
    defaults.update(overrides)
    return Building.objects.create(**defaults)


def _make_user(email="reports@example.com"):
    return User.objects.create_user(email=email, password="correct-horse-battery")


def _authed(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


@pytest.fixture(autouse=True)
def _no_real_celery_dispatch(monkeypatch):
    """generate_report.delay가 실제 Celery/Redis로 안 나가게 막는다 — 각 테스트는 필요하면
    직접 다시 monkeypatch해서 호출 여부를 확인한다."""
    monkeypatch.setattr(reports_views.generate_report, "delay", lambda report_id: None)


def test_post_creates_report_and_dispatches_task(monkeypatch):
    dispatched = []
    monkeypatch.setattr(
        reports_views.generate_report, "delay", lambda report_id: dispatched.append(report_id)
    )
    user = _make_user()
    building = _make_building()
    client = _authed(user)

    response = client.post(
        f"/api/buildings/{building.id}/reports",
        {"radius_m": 500, "report_type": "template"},
        format="json",
    )

    assert response.status_code == 202
    body = response.json()
    assert body["status"] == "generating"
    assert dispatched == [body["report_id"]]
    report = Report.objects.get(id=body["report_id"])
    assert report.template_version == "v5"  # 템플릿 기본 버전(사용자 지시 2026-12-21 2번, 6차)
    assert "my" not in report.input_snapshot
    assert "radius_geometry" not in report.input_snapshot


def test_post_custom_requires_prompt():
    user = _make_user()
    building = _make_building(building_key="RVB2", gis_bldg_id="RVB2", pnu="3011010300101530041")
    client = _authed(user)

    response = client.post(
        f"/api/buildings/{building.id}/reports",
        {"radius_m": 500, "report_type": "custom"},
        format="json",
    )

    assert response.status_code == 400


def test_post_custom_prompt_too_long_rejected():
    user = _make_user()
    building = _make_building(building_key="RVB3", gis_bldg_id="RVB3", pnu="3011010300101530042")
    client = _authed(user)

    response = client.post(
        f"/api/buildings/{building.id}/reports",
        {"radius_m": 500, "report_type": "custom", "prompt": "가" * 501},
        format="json",
    )

    assert response.status_code == 400


def test_post_rejects_invalid_radius():
    user = _make_user()
    building = _make_building(building_key="RVB4", gis_bldg_id="RVB4", pnu="3011010300101530043")
    client = _authed(user)

    response = client.post(
        f"/api/buildings/{building.id}/reports",
        {"radius_m": 700, "report_type": "template"},
        format="json",
    )

    assert response.status_code == 400


def test_post_rejected_when_already_generating():
    user = _make_user()
    building = _make_building(building_key="RVB5", gis_bldg_id="RVB5", pnu="3011010300101530044")
    Report.objects.create(
        user=user,
        building=building,
        radius_m=500,
        report_type=Report.ReportType.TEMPLATE,
        input_snapshot={},
        status=Report.Status.GENERATING,
    )
    client = _authed(user)

    response = client.post(
        f"/api/buildings/{building.id}/reports",
        {"radius_m": 500, "report_type": "template"},
        format="json",
    )

    assert response.status_code == 429


def test_post_rejected_after_daily_limit():
    user = _make_user()
    building = _make_building(building_key="RVB6", gis_bldg_id="RVB6", pnu="3011010300101530045")
    for _ in range(20):
        Report.objects.create(
            user=user,
            building=building,
            radius_m=500,
            report_type=Report.ReportType.TEMPLATE,
            input_snapshot={},
            status=Report.Status.READY,
        )
    client = _authed(user)

    response = client.post(
        f"/api/buildings/{building.id}/reports",
        {"radius_m": 500, "report_type": "template"},
        format="json",
    )

    assert response.status_code == 429


def test_post_allowed_when_only_generating_report_is_stale():
    user = _make_user()
    building = _make_building(building_key="RVB7S", gis_bldg_id="RVB7S", pnu="3011010300101530060")
    stale_report = _make_stale_generating_report(user, building)
    client = _authed(user)

    response = client.post(
        f"/api/buildings/{building.id}/reports",
        {"radius_m": 500, "report_type": "template"},
        format="json",
    )

    assert response.status_code == 202
    stale_report.refresh_from_db()
    assert stale_report.status == Report.Status.FAILED
    assert stale_report.payload == {"error": STALE_GENERATING_MESSAGE}


def test_post_still_rejected_when_generating_report_is_recent():
    user = _make_user()
    building = _make_building(building_key="RVB7R", gis_bldg_id="RVB7R", pnu="3011010300101530061")
    Report.objects.create(
        user=user,
        building=building,
        radius_m=500,
        report_type=Report.ReportType.TEMPLATE,
        input_snapshot={},
        status=Report.Status.GENERATING,
    )
    client = _authed(user)

    response = client.post(
        f"/api/buildings/{building.id}/reports",
        {"radius_m": 500, "report_type": "template"},
        format="json",
    )

    assert response.status_code == 429


def test_failed_reports_do_not_count_toward_daily_limit():
    user = _make_user()
    building = _make_building(building_key="RVB7", gis_bldg_id="RVB7", pnu="3011010300101530046")
    for _ in range(20):
        Report.objects.create(
            user=user,
            building=building,
            radius_m=500,
            report_type=Report.ReportType.TEMPLATE,
            input_snapshot={},
            status=Report.Status.FAILED,
        )
    client = _authed(user)

    response = client.post(
        f"/api/buildings/{building.id}/reports",
        {"radius_m": 500, "report_type": "template"},
        format="json",
    )

    assert response.status_code == 202


def test_get_building_reports_lists_only_own_reports_newest_first():
    user = _make_user()
    other = _make_user(email="other@example.com")
    building = _make_building(building_key="RVB8", gis_bldg_id="RVB8", pnu="3011010300101530047")
    older = Report.objects.create(
        user=user,
        building=building,
        radius_m=500,
        report_type=Report.ReportType.TEMPLATE,
        input_snapshot={},
        status=Report.Status.READY,
    )
    newer = Report.objects.create(
        user=user,
        building=building,
        radius_m=500,
        report_type=Report.ReportType.CUSTOM,
        user_prompt="질문",
        input_snapshot={},
        status=Report.Status.GENERATING,
    )
    Report.objects.create(
        user=other,
        building=building,
        radius_m=500,
        report_type=Report.ReportType.TEMPLATE,
        input_snapshot={},
        status=Report.Status.READY,
    )
    client = _authed(user)

    response = client.get(f"/api/buildings/{building.id}/reports")
    ids = [item["id"] for item in response.json()]

    assert ids == [newer.id, older.id]


def test_get_report_detail_ready_includes_result_and_data_as_of():
    user = _make_user()
    building = _make_building(building_key="RVB9", gis_bldg_id="RVB9", pnu="3011010300101530048")
    report = Report.objects.create(
        user=user,
        building=building,
        radius_m=500,
        report_type=Report.ReportType.TEMPLATE,
        template_version="v1",
        input_snapshot={
            "as_of": {
                "satellite_period": "2026-06-01/2026-08-31",
                "trade_synced_at": "2026-10-16T04:12:00+09:00",
            }
        },
        model="gpt-oss-20b",
        payload={
            "summary_3lines": ["a", "b", "c"],
            "living_view": "x",
            "investment_view": "y",
            "risks": [],
            "evidence": [],
        },
        status=Report.Status.READY,
    )
    client = _authed(user)

    response = client.get(f"/api/reports/{report.id}")
    body = response.json()

    assert body["status"] == "ready"
    assert body["data_as_of"]["satellite_period"] == "2026-06-01/2026-08-31"
    # 예전 리포트의 input_snapshot엔 crime_data_period·trades.from_ym·to_ym·
    # building_source_date가 없다 — 각주가 깨지지 않게 None으로 빠져야 한다.
    assert body["data_as_of"]["crime_data_period"] is None
    assert body["data_as_of"]["trades_from_ym"] is None
    assert body["data_as_of"]["trades_to_ym"] is None
    assert body["data_as_of"]["building_source_date"] is None
    assert body["result"]["living_view"] == "x"


def test_get_report_detail_data_as_of_includes_crime_trades_and_building_source_date():
    user = _make_user()
    building = _make_building(building_key="RVBAS", gis_bldg_id="RVBAS", pnu="3011010300101530049")
    report = Report.objects.create(
        user=user,
        building=building,
        radius_m=500,
        report_type=Report.ReportType.TEMPLATE,
        template_version="v5",
        input_snapshot={
            "as_of": {
                "satellite_period": "2026-06-01/2026-08-31",
                "trade_synced_at": "2026-10-16T04:12:00+09:00",
                "crime_data_period": "2025-01/2025-12",
                "building_source_date": "2026-10-06",
            },
            "trades": {"from_ym": "2024-12", "to_ym": "2026-11"},
        },
        model="gpt-oss-20b",
        payload={
            "summary_3lines": ["a", "b", "c"],
            "living_view": "x",
            "investment_view": "y",
            "risks": [],
            "evidence": [],
        },
        status=Report.Status.READY,
    )
    client = _authed(user)

    response = client.get(f"/api/reports/{report.id}")
    body = response.json()

    assert body["data_as_of"]["crime_data_period"] == "2025-01/2025-12"
    assert body["data_as_of"]["trades_from_ym"] == "2024-12"
    assert body["data_as_of"]["trades_to_ym"] == "2026-11"
    assert body["data_as_of"]["building_source_date"] == "2026-10-06"


def test_get_report_detail_v3_result_excludes_raw_template():
    """v3 payload는 raw_template(자리 표시 원문)도 같이 저장하지만, 상세 API는 치환된
    결과만 내보내야 한다(spec 7-3)."""
    user = _make_user()
    building = _make_building(building_key="RVBV3", gis_bldg_id="RVBV3", pnu="3011010300101530090")
    report = Report.objects.create(
        user=user,
        building=building,
        radius_m=500,
        report_type=Report.ReportType.TEMPLATE,
        template_version="v3",
        input_snapshot={},
        model="gpt-oss-20b",
        payload={
            "summary_3lines": ["a", "b", "c"],
            "living_view": "녹지율은 23.4%입니다.",
            "investment_view": "y",
            "risks": [],
            "evidence": [{"section": "living", "index": 0, "keys": ["green.ratio_pct"]}],
            "raw_template": {
                "summary_3lines": ["a", "b", "c"],
                "living_view": "녹지율은 {{green.ratio_pct}}입니다.",
                "investment_view": "y",
                "risks": [],
            },
        },
        status=Report.Status.READY,
    )
    client = _authed(user)

    response = client.get(f"/api/reports/{report.id}")
    body = response.json()

    assert body["result"]["living_view"] == "녹지율은 23.4%입니다."
    assert "raw_template" not in body["result"]


def test_get_report_detail_generating_has_no_result():
    user = _make_user()
    building = _make_building(
        building_key="RVBA", gis_bldg_id="RVBA", pnu="3011010300101530049"
    )
    report = Report.objects.create(
        user=user,
        building=building,
        radius_m=500,
        report_type=Report.ReportType.TEMPLATE,
        input_snapshot={},
        status=Report.Status.GENERATING,
    )
    client = _authed(user)

    response = client.get(f"/api/reports/{report.id}")
    body = response.json()

    assert body["status"] == "generating"
    assert "result" not in body
    assert body["user_prompt"] is None


def test_get_report_detail_includes_user_prompt_for_custom_report():
    user = _make_user()
    building = _make_building(
        building_key="RVBC", gis_bldg_id="RVBC", pnu="3011010300101530050"
    )
    report = Report.objects.create(
        user=user,
        building=building,
        radius_m=500,
        report_type=Report.ReportType.CUSTOM,
        prompt_version="v1",
        user_prompt="전세가 대비 월세 수익률이 궁금해요",
        input_snapshot={},
        status=Report.Status.GENERATING,
    )
    client = _authed(user)

    response = client.get(f"/api/reports/{report.id}")
    body = response.json()

    assert body["user_prompt"] == "전세가 대비 월세 수익률이 궁금해요"


def test_get_report_detail_user_prompt_is_null_for_template_report():
    user = _make_user()
    building = _make_building(
        building_key="RVBD", gis_bldg_id="RVBD", pnu="3011010300101530051"
    )
    report = Report.objects.create(
        user=user,
        building=building,
        radius_m=500,
        report_type=Report.ReportType.TEMPLATE,
        template_version="v1",
        input_snapshot={},
        status=Report.Status.GENERATING,
    )
    client = _authed(user)

    response = client.get(f"/api/reports/{report.id}")
    body = response.json()

    assert body["report_type"] == "template"
    assert body["user_prompt"] is None


def test_get_report_on_another_users_report_returns_403():
    user = _make_user()
    other = _make_user(email="other2@example.com")
    building = _make_building(
        building_key="RVBB", gis_bldg_id="RVBB", pnu="3011010300101530030"
    )
    report = Report.objects.create(
        user=other,
        building=building,
        radius_m=500,
        report_type=Report.ReportType.TEMPLATE,
        input_snapshot={},
        status=Report.Status.READY,
    )
    client = _authed(user)

    response = client.get(f"/api/reports/{report.id}")

    assert response.status_code == 403


def test_get_nonexistent_report_returns_404():
    user = _make_user()
    client = _authed(user)

    response = client.get("/api/reports/999999")

    assert response.status_code == 404


def test_get_building_reports_shows_stale_generating_as_failed():
    user = _make_user()
    building = _make_building(
        building_key="RVBE", gis_bldg_id="RVBE", pnu="3011010300101530052"
    )
    stale_report = _make_stale_generating_report(user, building)
    client = _authed(user)

    response = client.get(f"/api/buildings/{building.id}/reports")
    item = next(r for r in response.json() if r["id"] == stale_report.id)

    assert item["status"] == "failed"
    stale_report.refresh_from_db()
    assert stale_report.status == Report.Status.FAILED


def test_get_report_detail_marks_stale_generating_as_failed():
    user = _make_user()
    building = _make_building(
        building_key="RVBF", gis_bldg_id="RVBF", pnu="3011010300101530053"
    )
    report = _make_stale_generating_report(user, building)
    client = _authed(user)

    response = client.get(f"/api/reports/{report.id}")
    body = response.json()

    assert body["status"] == "failed"
    assert body["error"] == STALE_GENERATING_MESSAGE
    report.refresh_from_db()
    assert report.status == Report.Status.FAILED
    assert report.payload == {"error": STALE_GENERATING_MESSAGE}


def test_get_report_detail_leaves_recent_generating_as_is():
    user = _make_user()
    building = _make_building(
        building_key="RVBG", gis_bldg_id="RVBG", pnu="3011010300101530054"
    )
    report = Report.objects.create(
        user=user,
        building=building,
        radius_m=500,
        report_type=Report.ReportType.TEMPLATE,
        input_snapshot={},
        status=Report.Status.GENERATING,
    )
    client = _authed(user)

    response = client.get(f"/api/reports/{report.id}")
    body = response.json()

    assert body["status"] == "generating"
    report.refresh_from_db()
    assert report.status == Report.Status.GENERATING


def test_delete_report_removes_it():
    user = _make_user()
    building = _make_building(
        building_key="RVBC", gis_bldg_id="RVBC", pnu="3011010300101530031"
    )
    report = Report.objects.create(
        user=user,
        building=building,
        radius_m=500,
        report_type=Report.ReportType.TEMPLATE,
        input_snapshot={},
        status=Report.Status.READY,
    )
    client = _authed(user)

    response = client.delete(f"/api/reports/{report.id}")

    assert response.status_code == 204
    assert not Report.objects.filter(id=report.id).exists()


def test_get_me_reports_returns_only_my_generating_reports():
    user = _make_user(email="tracker1@example.com")
    other_user = _make_user(email="tracker2@example.com")
    building = _make_building(building_key="RVBM1", gis_bldg_id="RVBM1", pnu="3011010300101530080")
    mine = Report.objects.create(
        user=user,
        building=building,
        radius_m=500,
        report_type=Report.ReportType.TEMPLATE,
        input_snapshot={},
        status=Report.Status.GENERATING,
    )
    Report.objects.create(
        user=other_user,
        building=building,
        radius_m=500,
        report_type=Report.ReportType.TEMPLATE,
        input_snapshot={},
        status=Report.Status.GENERATING,
    )
    client = _authed(user)

    response = client.get("/api/me/reports", {"status": "generating"})

    assert response.status_code == 200
    body = response.json()
    assert [item["id"] for item in body] == [mine.id]
    assert body[0]["building_id"] == building.id
    assert body[0]["status"] == "generating"


def test_get_me_reports_excludes_stale_generating():
    user = _make_user(email="tracker3@example.com")
    building = _make_building(building_key="RVBM2", gis_bldg_id="RVBM2", pnu="3011010300101530081")
    _make_stale_generating_report(user, building)
    client = _authed(user)

    response = client.get("/api/me/reports", {"status": "generating"})

    assert response.status_code == 200
    assert response.json() == []


def test_get_me_reports_requires_authentication():
    client = APIClient()

    response = client.get("/api/me/reports", {"status": "generating"})

    assert response.status_code == 401


def test_get_me_reports_rejects_non_generating_status():
    user = _make_user(email="tracker4@example.com")
    client = _authed(user)

    response = client.get("/api/me/reports", {"status": "ready"})
    assert response.status_code == 400

    response = client.get("/api/me/reports")
    assert response.status_code == 400
