"""질문형(custom) 리포트의 "함수 고르기"(F10 1단계) — 계획 후 실행. 실패해도(LLM 호출,
JSON 파싱, 함수 실행 어느 단계든) 예외를 밖으로 내지 않는다. 결과를 리포트 글에 쓰는 건
2단계이고, 여기서는 report.input_snapshot["tools"]에 저장할 수 있는 모양만 만든다."""
import json
import time
from pathlib import Path

from django.conf import settings

from .llm_client import chat_completion
from .tools import TOOLS

TOOL_PLAN_REASONING_EFFORT = "medium"  # 실험 결론(docs/spec.md 7-7), 설정으로 안 뺌
_TOOL_LIST_MARKER = "<<TOOL_LIST>>"
_PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "tool_plan_v1.txt"


def _tool_list_text() -> str:
    lines = [f"{i}. {tool.name}\n   설명: {tool.description}\n   인자: 없음" for i, tool in enumerate(TOOLS, start=1)]
    return "\n\n".join(lines)


def _build_messages(question: str | None) -> list[dict]:
    system_content = _PROMPT_PATH.read_text(encoding="utf-8").replace(_TOOL_LIST_MARKER, _tool_list_text())
    return [
        {"role": "system", "content": system_content},
        {"role": "user", "content": question or ""},
    ]


def _parse_plan(content: str) -> list:
    data = json.loads(content)
    calls = data["tool_calls"]
    if not isinstance(calls, list):
        raise ValueError("tool_calls가 배열이 아님")
    names = []
    for call in calls:
        if not isinstance(call, dict) or "name" not in call:
            raise ValueError("tool_calls 항목에 name이 없음")
        names.append(call["name"])
    return names


def plan_and_run_tools(report) -> dict:
    """어떤 경우에도 예외를 밖으로 내지 않는다(한 번만 시도, 재시도 없음)."""
    start = time.monotonic()
    result = {"selected": [], "results": {}, "failed": {}, "plan_error": None}
    try:
        tools_by_name = {t.name: t for t in TOOLS}
        messages = _build_messages(report.user_prompt)
        try:
            completion = chat_completion(
                messages,
                report_id=report.id,
                reasoning_effort=TOOL_PLAN_REASONING_EFFORT,
                timeout=settings.LLM_TOOL_PLAN_TIMEOUT_SECONDS,
            )
        except Exception as exc:  # noqa: BLE001 — ExternalCallError(타임아웃·연결 실패)·
            # ValueError(4xx·설정 누락)·KeyError(응답 모양이 다름) 등 chat_completion이 낼 수
            # 있는 어떤 예외든 여기서 끝낸다. generate_report까지 올라가면 리포트가
            # generating에 갇힌다.
            result["plan_error"] = f"LLM 호출 실패: {exc!r}"
            return result

        if completion.finish_reason == "length":
            result["plan_error"] = "finish_reason=length(토큰 한도로 잘림)"
            return result

        try:
            names = _parse_plan(completion.content)
        except (json.JSONDecodeError, KeyError, ValueError, TypeError) as exc:
            result["plan_error"] = f"JSON 파싱/스키마 실패: {exc}"
            return result

        seen = set()
        for name in names:
            # isinstance 검사를 맨 앞에 둬 문자열이 아닌 이름(숫자·목록 등)이 "in
            # tools_by_name"·"in seen"에서 TypeError(목록은 해시 불가)를 내기 전에 버린다.
            if not isinstance(name, str) or name not in tools_by_name or name in seen:
                continue  # 목록에 없는 이름은 버리고, 같은 함수는 한 번만 실행한다.
            seen.add(name)
            result["selected"].append(name)
            try:
                value = tools_by_name[name].func(report)
            except Exception as exc:  # noqa: BLE001 — 함수 실행 실패도 리포트는 그대로 만든다
                result["failed"][name] = str(exc)
            else:
                # 날짜 등은 JSON에 못 넣으니 문자열로(기본 str 변환) 바꿔 저장한다.
                result["results"][name] = json.loads(json.dumps(value, default=str))

        return result
    except Exception as exc:  # noqa: BLE001 — 예상 못 한 오류도 여기서 끝내고 사유로 남긴다
        result["plan_error"] = f"예상하지 못한 오류: {exc!r}"
        return result
    finally:
        result["elapsed_s"] = round(time.monotonic() - start, 2)
