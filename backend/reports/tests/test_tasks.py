from datetime import timedelta

import pytest
from django.utils import timezone

from buildings.models import Building
from accounts.models import User
from core.exceptions import ExternalCallError
from reports import tasks as tasks_module
from reports.generation import ReportGenerationFailed
from reports.llm_client import LLMTimeoutError
from reports.models import Report
from reports.stale import STALE_GENERATING_MESSAGE, stale_generating_threshold_seconds

pytestmark = pytest.mark.django_db

_READY_PAYLOAD = {
    "summary_3lines": ["a", "b", "c"],
    "living_view": "x",
    "investment_view": "y",
    "risks": [],
    "evidence": [],
}


def _square_wkt(lon, lat, size=0.001):
    return (
        f"POLYGON(({lon} {lat}, {lon + size} {lat}, "
        f"{lon + size} {lat + size}, {lon} {lat + size}, {lon} {lat}))"
    )


def _make_report(**overrides):
    user = User.objects.create_user(email="task@example.com", password="correct-horse-battery")
    building = Building.objects.create(
        building_key="TASKB1",
        gis_bldg_id="TASKB1",
        pnu="3011010300101530011",
        bjd_code="3011010300",
        use_code="01000",
        use_name="공동주택",
        source_date="2026-10-06",
        geom=_square_wkt(127.385, 36.351),
    )
    defaults = dict(
        user=user,
        building=building,
        radius_m=500,
        report_type=Report.ReportType.TEMPLATE,
        input_snapshot={"green": {"ratio_pct": 1.0}},
        status=Report.Status.GENERATING,
    )
    defaults.update(overrides)
    return Report.objects.create(**defaults)


def test_generate_report_saves_status_model_payload_on_success(monkeypatch):
    report = _make_report()
    payload = {
        "summary_3lines": ["a", "b", "c"],
        "living_view": "x",
        "investment_view": "y",
        "risks": [],
        "evidence": [],
    }
    monkeypatch.setattr(
        tasks_module, "run_generation", lambda r: (payload, "gpt-oss-20b")
    )

    tasks_module.generate_report(report.id)

    report.refresh_from_db()
    assert report.status == Report.Status.READY
    assert report.model == "gpt-oss-20b"
    assert report.payload == payload


def test_generate_report_saves_failed_status_and_error_on_generation_failure(monkeypatch):
    report = _make_report()

    def fake_run_generation(r):
        raise ReportGenerationFailed("검증 3회 실패: 금지어 포함")

    monkeypatch.setattr(tasks_module, "run_generation", fake_run_generation)

    tasks_module.generate_report(report.id)

    report.refresh_from_db()
    assert report.status == Report.Status.FAILED
    assert report.model is None
    assert report.payload["error"] == tasks_module.VALIDATION_FAILED_MESSAGE
    assert report.payload["error_detail"] == "검증 3회 실패: 금지어 포함"


def test_generate_report_saves_failed_with_connection_message_on_unexpected_exception(monkeypatch):
    report = _make_report()

    def fake_run_generation(r):
        raise ExternalCallError("LLM 연결 거부")

    monkeypatch.setattr(tasks_module, "run_generation", fake_run_generation)

    tasks_module.generate_report(report.id)

    report.refresh_from_db()
    assert report.status == Report.Status.FAILED
    assert report.payload["error"] == tasks_module.CONNECTION_FAILED_MESSAGE
    assert "LLM 연결 거부" in report.payload["error_detail"]


def test_generate_report_saves_failed_with_timeout_message_on_llm_timeout(monkeypatch):
    report = _make_report()

    def fake_run_generation(r):
        raise LLMTimeoutError("LLM 타임아웃: timed out")

    monkeypatch.setattr(tasks_module, "run_generation", fake_run_generation)

    tasks_module.generate_report(report.id)

    report.refresh_from_db()
    assert report.status == Report.Status.FAILED
    assert report.payload["error"] == tasks_module.TIMEOUT_FAILED_MESSAGE
    assert "LLM 타임아웃" in report.payload["error_detail"]


def test_generate_report_ends_quietly_when_report_already_deleted():
    tasks_module.generate_report(999999)  # 예외 없이 끝나야 한다


def test_generate_report_ends_without_overwriting_when_report_deleted_during_generation(monkeypatch):
    report = _make_report()
    report_id = report.id

    def fake_run_generation(r):
        Report.objects.filter(id=r.id).delete()
        return _READY_PAYLOAD, "gpt-oss-20b"

    monkeypatch.setattr(tasks_module, "run_generation", fake_run_generation)

    tasks_module.generate_report(report_id)  # 예외 없이 끝나야 한다

    assert not Report.objects.filter(id=report_id).exists()


def test_generate_report_skips_generation_when_already_failed_by_staleness(monkeypatch):
    report = _make_report()
    stale_created_at = timezone.now() - timedelta(seconds=stale_generating_threshold_seconds() + 10)
    Report.objects.filter(id=report.id).update(created_at=stale_created_at)

    called = False

    def fake_run_generation(r):
        nonlocal called
        called = True
        return _READY_PAYLOAD, "gpt-oss-20b"

    monkeypatch.setattr(tasks_module, "run_generation", fake_run_generation)

    tasks_module.generate_report(report.id)

    assert called is False  # gpu 큐에서 기다리는 동안 이미 오래됨으로 끝났으니 생성 자체를 건너뛴다
    report.refresh_from_db()
    assert report.status == Report.Status.FAILED
    assert report.payload == {"error": STALE_GENERATING_MESSAGE}


def test_generate_report_does_not_overwrite_if_status_changed_during_generation(monkeypatch):
    report = _make_report()

    def fake_run_generation(r):
        # 생성 도중 다른 경로(동시 정리 등)로 이미 failed가 된 상황을 흉내낸다.
        Report.objects.filter(id=r.id).update(
            status=Report.Status.FAILED, payload={"error": "다른 경로에서 실패 처리됨"}
        )
        return _READY_PAYLOAD, "gpt-oss-20b"

    monkeypatch.setattr(tasks_module, "run_generation", fake_run_generation)

    tasks_module.generate_report(report.id)

    report.refresh_from_db()
    assert report.status == Report.Status.FAILED
    assert report.payload == {"error": "다른 경로에서 실패 처리됨"}


def test_generate_report_custom_report_saves_tools_before_run_generation(monkeypatch):
    report = _make_report(report_type=Report.ReportType.CUSTOM, user_prompt="학교가 궁금해요")
    tools_result = {
        "selected": ["assigned_elementary_school"],
        "results": {"assigned_elementary_school": {"schools": []}},
        "failed": {},
        "plan_error": None,
        "elapsed_s": 1.2,
    }
    monkeypatch.setattr(tasks_module, "plan_and_run_tools", lambda r: tools_result)
    seen_snapshot = {}

    def fake_run_generation(r):
        seen_snapshot.update(r.input_snapshot)
        return _READY_PAYLOAD, "gpt-oss-20b"

    monkeypatch.setattr(tasks_module, "run_generation", fake_run_generation)

    tasks_module.generate_report(report.id)

    assert seen_snapshot["tools"] == tools_result
    report.refresh_from_db()
    assert report.input_snapshot["tools"] == tools_result
    assert report.status == Report.Status.READY


def test_generate_report_template_report_does_not_call_plan_and_run_tools(monkeypatch):
    report = _make_report(report_type=Report.ReportType.TEMPLATE)
    called = False

    def fake_plan_and_run_tools(r):
        nonlocal called
        called = True
        return {}

    monkeypatch.setattr(tasks_module, "plan_and_run_tools", fake_plan_and_run_tools)
    monkeypatch.setattr(tasks_module, "run_generation", lambda r: (_READY_PAYLOAD, "gpt-oss-20b"))

    tasks_module.generate_report(report.id)

    assert called is False
    report.refresh_from_db()
    assert "tools" not in report.input_snapshot


def test_generate_report_skips_tools_save_if_report_deleted_before_save(monkeypatch):
    report = _make_report(report_type=Report.ReportType.CUSTOM, user_prompt="학교가 궁금해요")
    report_id = report.id

    def fake_plan_and_run_tools(r):
        Report.objects.filter(id=r.id).delete()
        return {"selected": [], "results": {}, "failed": {}, "plan_error": None, "elapsed_s": 0.1}

    monkeypatch.setattr(tasks_module, "plan_and_run_tools", fake_plan_and_run_tools)

    run_generation_called = False

    def fake_run_generation(r):
        nonlocal run_generation_called
        run_generation_called = True
        return _READY_PAYLOAD, "gpt-oss-20b"

    monkeypatch.setattr(tasks_module, "run_generation", fake_run_generation)

    tasks_module.generate_report(report_id)  # 예외 없이 끝나야 한다

    assert run_generation_called is False
    assert not Report.objects.filter(id=report_id).exists()
