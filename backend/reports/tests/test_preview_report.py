"""preview_report 관리 명령(DB 미저장 미리보기, spec 7-4 재시도 루프를 그대로 탄다)."""
import json
from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from buildings.models import Building
from reports import generation
from reports.llm_client import ChatCompletionResult
from reports.models import Report

pytestmark = pytest.mark.django_db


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


def _valid_payload_json():
    return json.dumps(
        {
            "summary_3lines": ["a예요.", "b예요.", "c예요."],
            "living_view": "정보 없음",
            "investment_view": "정보 없음",
            "risks": [],
            "evidence": [],
        }
    )


def _run(*args, chat_result=None, monkeypatch):
    def fake_chat(messages, **kwargs):
        return chat_result or ChatCompletionResult(
            content=_valid_payload_json(), finish_reason="stop", usage={
                "prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15,
            },
        )

    monkeypatch.setattr(generation, "chat_completion", fake_chat)
    out = StringIO()
    call_command("preview_report", *args, stdout=out)
    return out.getvalue()


def test_preview_report_does_not_create_report_row(monkeypatch):
    building = _make_building()

    _run(str(building.id), monkeypatch=monkeypatch)

    assert Report.objects.count() == 0


def test_preview_report_missing_building_raises_command_error(monkeypatch):
    with pytest.raises(CommandError):
        _run("999999", monkeypatch=monkeypatch)


def test_preview_report_custom_without_prompt_raises_command_error(monkeypatch):
    building = _make_building()

    with pytest.raises(CommandError):
        _run(str(building.id), "--type", "custom", monkeypatch=monkeypatch)


def test_preview_report_prints_final_result_on_success(monkeypatch):
    building = _make_building()

    output = _run(str(building.id), monkeypatch=monkeypatch)

    assert "최종 결과" in output
    assert "summary_3lines" in output


def test_preview_report_repeat_prints_summary(monkeypatch):
    building = _make_building()

    output = _run(str(building.id), "--repeat", "3", monkeypatch=monkeypatch)

    assert "요약(N=3)" in output
    assert "성공: 3/3" in output
    assert "finish_reason=length 횟수: 0/3시도" in output


def test_preview_report_summary_counts_truncation_failures(monkeypatch):
    building = _make_building()
    truncated = ChatCompletionResult(content="{", finish_reason="length", usage=None)

    output = _run(str(building.id), "--repeat", "2", chat_result=truncated, monkeypatch=monkeypatch)

    assert "성공: 0/2" in output
    assert "토큰 한도 잘림=2" in output


def _v3_payload_json():
    # green·trades는 테스트 건물에 위성·실거래 데이터가 없어 null이라, 항상 값이 있는
    # 최상위 radius_m으로 자리 표시 치환을 확인한다.
    return json.dumps(
        {
            "summary_3lines": ["반경은 {{radius_m}}입니다.", "b", "c"],
            "living_view": "정보 없음",
            "investment_view": "정보 없음",
            "risks": [],
        }
    )


def test_preview_report_prompt_version_v3_renders_placeholders(monkeypatch):
    building = _make_building()
    chat_result = ChatCompletionResult(content=_v3_payload_json(), finish_reason="stop", usage=None)

    output = _run(
        str(building.id), "--prompt-version", "v3", chat_result=chat_result, monkeypatch=monkeypatch
    )

    assert "최종 결과" in output
    assert "반경은 500m입니다." in output
