import json
from types import SimpleNamespace

from core.exceptions import ExternalCallError
from reports import tool_planning, tools as tools_module
from reports.llm_client import ChatCompletionResult, LLMTimeoutError
from reports.tool_planning import plan_and_run_tools


def _report(user_prompt="학교가 궁금해요"):
    return SimpleNamespace(id=1, building=object(), user_prompt=user_prompt)


def _completion(tool_calls, finish_reason="stop"):
    return ChatCompletionResult(
        content=json.dumps({"tool_calls": tool_calls}, ensure_ascii=False),
        finish_reason=finish_reason,
        usage=None,
    )


def test_selects_and_runs_assigned_elementary_school(monkeypatch):
    monkeypatch.setattr(
        tool_planning,
        "chat_completion",
        lambda *a, **k: _completion([{"name": "assigned_elementary_school", "arguments": {}}]),
    )
    expected = {"zone_name": "한밭초통학구역", "schools": []}
    monkeypatch.setattr(tools_module, "find_assigned_elementary_school", lambda building: expected)

    result = plan_and_run_tools(_report())

    assert result["selected"] == ["assigned_elementary_school"]
    assert result["results"] == {"assigned_elementary_school": expected}
    assert result["failed"] == {}
    assert result["plan_error"] is None
    assert isinstance(result["elapsed_s"], float)


def test_selects_nothing(monkeypatch):
    monkeypatch.setattr(tool_planning, "chat_completion", lambda *a, **k: _completion([]))

    result = plan_and_run_tools(_report())

    assert result["selected"] == []
    assert result["results"] == {}
    assert result["plan_error"] is None


def test_unknown_tool_name_is_dropped(monkeypatch):
    monkeypatch.setattr(
        tool_planning, "chat_completion", lambda *a, **k: _completion([{"name": "web_search", "arguments": {}}])
    )

    result = plan_and_run_tools(_report())

    assert result["selected"] == []
    assert result["plan_error"] is None


def test_duplicate_tool_name_runs_once(monkeypatch):
    calls = []
    monkeypatch.setattr(
        tool_planning,
        "chat_completion",
        lambda *a, **k: _completion(
            [
                {"name": "assigned_elementary_school", "arguments": {}},
                {"name": "assigned_elementary_school", "arguments": {}},
            ]
        ),
    )

    def fake_find(building):
        calls.append(building)
        return {"schools": []}

    monkeypatch.setattr(tools_module, "find_assigned_elementary_school", fake_find)

    result = plan_and_run_tools(_report())

    assert result["selected"] == ["assigned_elementary_school"]
    assert len(calls) == 1


def test_broken_json_sets_plan_error_without_raising(monkeypatch):
    monkeypatch.setattr(
        tool_planning,
        "chat_completion",
        lambda *a, **k: ChatCompletionResult(content="{자유", finish_reason="stop", usage=None),
    )

    result = plan_and_run_tools(_report())

    assert result["selected"] == []
    assert result["plan_error"] is not None


def test_timeout_sets_plan_error_without_raising(monkeypatch):
    def raise_timeout(*a, **k):
        raise LLMTimeoutError("타임아웃")

    monkeypatch.setattr(tool_planning, "chat_completion", raise_timeout)

    result = plan_and_run_tools(_report())

    assert result["selected"] == []
    assert result["plan_error"] is not None


def test_connection_error_sets_plan_error_without_raising(monkeypatch):
    def raise_external(*a, **k):
        raise ExternalCallError("연결 실패")

    monkeypatch.setattr(tool_planning, "chat_completion", raise_external)

    result = plan_and_run_tools(_report())

    assert result["plan_error"] is not None


def test_http_400_sets_plan_error_without_raising(monkeypatch):
    def raise_value_error(*a, **k):
        raise ValueError("LLM HTTP 400: 잘못된 요청")

    monkeypatch.setattr(tool_planning, "chat_completion", raise_value_error)

    result = plan_and_run_tools(_report())

    assert result["plan_error"] is not None


def test_missing_choices_in_response_sets_plan_error_without_raising(monkeypatch):
    def raise_key_error(*a, **k):
        raise KeyError("choices")

    monkeypatch.setattr(tool_planning, "chat_completion", raise_key_error)

    result = plan_and_run_tools(_report())

    assert result["plan_error"] is not None


def test_tool_execution_error_is_recorded_without_raising(monkeypatch):
    monkeypatch.setattr(
        tool_planning,
        "chat_completion",
        lambda *a, **k: _completion([{"name": "assigned_elementary_school", "arguments": {}}]),
    )

    def raise_runtime_error(building):
        raise RuntimeError("DB 오류")

    monkeypatch.setattr(tools_module, "find_assigned_elementary_school", raise_runtime_error)

    result = plan_and_run_tools(_report())

    assert result["selected"] == ["assigned_elementary_school"]
    assert "assigned_elementary_school" in result["failed"]
    assert result["results"] == {}


def test_tool_name_as_number_is_dropped_without_raising(monkeypatch):
    monkeypatch.setattr(
        tool_planning, "chat_completion", lambda *a, **k: _completion([{"name": 123, "arguments": {}}])
    )

    result = plan_and_run_tools(_report())

    assert result["selected"] == []
    assert result["plan_error"] is None


def test_tool_name_as_list_is_dropped_without_raising(monkeypatch):
    monkeypatch.setattr(
        tool_planning,
        "chat_completion",
        lambda *a, **k: _completion([{"name": ["assigned_elementary_school"], "arguments": {}}]),
    )

    result = plan_and_run_tools(_report())

    assert result["selected"] == []
    assert result["plan_error"] is None


def test_finish_reason_length_sets_plan_error_without_raising(monkeypatch):
    monkeypatch.setattr(
        tool_planning,
        "chat_completion",
        lambda *a, **k: _completion(
            [{"name": "assigned_elementary_school", "arguments": {}}], finish_reason="length"
        ),
    )

    result = plan_and_run_tools(_report())

    assert result["selected"] == []
    assert result["plan_error"] is not None
