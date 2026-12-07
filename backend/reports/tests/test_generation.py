import json

import pytest

from reports import generation
from reports.generation import ReportGenerationFailed, run_generation
from reports.llm_client import ChatCompletionResult


class FakeReport:
    def __init__(self, report_type="template", input_snapshot=None, user_prompt=None):
        self.id = 1
        self.report_type = report_type
        self.input_snapshot = input_snapshot or {"green": {"ratio_pct": 23.4}}
        self.user_prompt = user_prompt


def _valid_payload_json():
    return json.dumps(
        {
            "summary_3lines": ["a", "b", "c"],
            "living_view": "녹지율은 23.4%입니다.",
            "investment_view": "정보 없음",
            "risks": [],
            "evidence": [{"section": "summary", "index": 0, "keys": ["green.ratio_pct"]}],
        }
    )


def _ok(content, finish_reason="stop"):
    return ChatCompletionResult(content=content, finish_reason=finish_reason, usage=None)


def test_run_generation_succeeds_on_first_try(monkeypatch):
    calls = []

    def fake_chat(messages, **kwargs):
        calls.append(messages)
        return _ok(_valid_payload_json())

    monkeypatch.setattr(generation, "chat_completion", fake_chat)

    payload, _model = run_generation(FakeReport())

    assert len(calls) == 1
    assert payload["living_view"].startswith("녹지율")


def test_run_generation_retries_once_then_succeeds(monkeypatch):
    responses = [_ok('{"invalid": true}'), _ok(_valid_payload_json())]
    calls = []

    def fake_chat(messages, **kwargs):
        calls.append(messages)
        return responses[len(calls) - 1]

    monkeypatch.setattr(generation, "chat_completion", fake_chat)

    payload, _model = run_generation(FakeReport())

    assert len(calls) == 2
    assert "이전 시도 실패 사유" in calls[1][-1]["content"]
    assert payload["living_view"].startswith("녹지율")


def test_run_generation_raises_after_max_attempts(monkeypatch):
    monkeypatch.setattr(generation, "chat_completion", lambda messages, **kwargs: _ok('{"invalid": true}'))

    with pytest.raises(ReportGenerationFailed):
        run_generation(FakeReport())


def test_run_generation_handles_unparseable_json(monkeypatch):
    calls = []

    def fake_chat(messages, **kwargs):
        calls.append(messages)
        if len(calls) == 1:
            return _ok("이건 JSON이 아닙니다")
        return _ok(_valid_payload_json())

    monkeypatch.setattr(generation, "chat_completion", fake_chat)

    payload, _model = run_generation(FakeReport())

    assert len(calls) == 2
    assert "JSON 파싱 실패" in calls[1][-1]["content"]


def test_run_generation_treats_length_finish_reason_as_truncated_before_parsing(monkeypatch):
    calls = []

    def fake_chat(messages, **kwargs):
        calls.append(messages)
        if len(calls) == 1:
            # 파싱하면 성공할 유효한 JSON이라도, finish_reason=length면 파싱을 시도하지 않고
            # 잘림으로 처리해야 한다.
            return _ok(_valid_payload_json(), finish_reason="length")
        return _ok(_valid_payload_json())

    monkeypatch.setattr(generation, "chat_completion", fake_chat)

    payload, _model = run_generation(FakeReport())

    assert len(calls) == 2
    feedback = calls[1][-1]["content"]
    assert "토큰 한도로 응답이 잘림" in feedback
    assert "추론을 짧게 하고 바로 JSON으로 답하라" in feedback
    assert payload["living_view"].startswith("녹지율")


def test_run_generation_caps_and_dedups_feedback_reasons(monkeypatch):
    unique_errors = [f"본문의 숫자 '{i}'가 입력값과 일치하지 않습니다." for i in range(15)]
    duplicated_errors = unique_errors + unique_errors[:5]  # 고유 15개 + 중복 5개 = 20개
    calls = []

    def fake_chat(messages, **kwargs):
        calls.append(messages)
        return _ok(_valid_payload_json())

    def fake_validate(payload, input_snapshot, report_type):
        return duplicated_errors if len(calls) == 1 else []

    monkeypatch.setattr(generation, "chat_completion", fake_chat)
    monkeypatch.setattr(generation, "validate_report", fake_validate)

    run_generation(FakeReport())

    feedback = calls[1][-1]["content"]
    reasons_sent = feedback.split("[이전 시도 실패 사유] ")[1].split("\n")[0].split("; ")
    assert len(reasons_sent) == 10
    assert len(set(reasons_sent)) == 10


def test_run_generation_passes_reasoning_effort_through(monkeypatch):
    captured = {}

    def fake_chat(messages, **kwargs):
        captured.update(kwargs)
        return _ok(_valid_payload_json())

    monkeypatch.setattr(generation, "chat_completion", fake_chat)

    run_generation(FakeReport(), reasoning_effort="high")

    assert captured["reasoning_effort"] == "high"


def test_run_generation_defaults_reasoning_effort_to_settings(monkeypatch, settings):
    settings.LLM_REASONING_EFFORT = "medium"
    captured = {}

    def fake_chat(messages, **kwargs):
        captured.update(kwargs)
        return _ok(_valid_payload_json())

    monkeypatch.setattr(generation, "chat_completion", fake_chat)

    run_generation(FakeReport())

    assert captured["reasoning_effort"] == "medium"


def test_run_generation_calls_on_attempt_for_every_attempt(monkeypatch):
    responses = [_ok('{"invalid": true}'), _ok(_valid_payload_json())]
    calls = []

    def fake_chat(messages, **kwargs):
        return responses[len(calls)] if len(calls) < len(responses) else responses[-1]

    monkeypatch.setattr(generation, "chat_completion", fake_chat)

    seen = []

    def on_attempt(attempt, result, errors):
        seen.append((attempt, errors))
        calls.append(None)

    run_generation(FakeReport(), on_attempt=on_attempt)

    assert [attempt for attempt, _errors in seen] == [1, 2]
    assert seen[0][1]  # 1차는 실패 사유가 있음
    assert seen[1][1] == []  # 2차는 성공(빈 리스트)
