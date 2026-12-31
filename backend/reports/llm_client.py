"""OpenAI 호환 /v1/chat/completions 클라이언트(vLLM·Ollama 둘 다 동작, spec 7-1).

response_format은 {"type":"json_object"}만 쓴다(vLLM의 완전한 json_schema 구조화 출력 대신) —
Ollama의 OpenAI 호환 레이어가 json_schema strict 모드까지 지원하는지 확인할 수 없고, 실제
스키마 강제는 reports/validator.py가 하므로 이쪽이 둘 다에서 안전하다(플랜 리뷰에서 결정).
"""
import logging
from typing import NamedTuple

import httpx
from django.conf import settings

from core.exceptions import ExternalCallError

logger = logging.getLogger(__name__)


class LLMTimeoutError(ExternalCallError):
    """LLM_TIMEOUT_SECONDS를 넘겨 타임아웃된 경우만 가리킨다 — tasks.py가 다른 연결 실패와
    구분되는 안내 문구를 고르는 데 쓴다."""


class ChatCompletionResult(NamedTuple):
    content: str
    finish_reason: str | None
    usage: dict | None


# gpt-oss는 reasoning_effort를 낮춰도 reasoning 채널만으로 수백~2000+ 토큰을 쓴다(실측
# 확인: 반경 500m 리포트 프롬프트에서 reasoning 2835자 쓰고 max_tokens=1200에 걸려 최종
# JSON(content)은 한 글자도 못 내고 finish_reason=length로 끊겼다). content는 reasoning과
# 토큰을 공유하므로 reasoning 분량까지 감안해 넉넉히 잡는다.
TEMPERATURE = 0.3
MAX_TOKENS = 4000


def chat_completion(
    messages: list[dict],
    *,
    report_id: int | None = None,
    attempt: int | None = None,
    reasoning_effort: str | None = None,
    timeout: int | None = None,
) -> ChatCompletionResult:
    if not settings.LLM_BASE_URL:
        raise ValueError("LLM_BASE_URL이 설정되지 않았습니다.")

    url = f"{settings.LLM_BASE_URL.rstrip('/')}/chat/completions"
    body = {
        "model": settings.LLM_MODEL,
        "messages": messages,
        "temperature": TEMPERATURE,
        "max_tokens": MAX_TOKENS,
        "response_format": {"type": "json_object"},
    }
    # Ollama의 OpenAI 호환 레이어가 받는 최상위 요청 필드(실측 확인: /v1/chat/completions에
    # reasoning_effort="low"를 보내면 응답의 reasoning이 짧아짐) — gpt-oss는 low/medium/high만
    # 받고 true/false는 무시한다.
    if reasoning_effort:
        body["reasoning_effort"] = reasoning_effort
    try:
        response = httpx.post(url, json=body, timeout=timeout if timeout is not None else settings.LLM_TIMEOUT_SECONDS)
    except httpx.TimeoutException as exc:
        raise LLMTimeoutError(f"LLM 타임아웃: {exc}") from exc
    except httpx.HTTPError as exc:
        raise ExternalCallError(f"LLM 요청 오류: {exc}") from exc

    if response.status_code in (429, 503) or response.status_code >= 500:
        raise ExternalCallError(f"LLM HTTP {response.status_code}")
    if response.status_code >= 400:
        raise ValueError(f"LLM HTTP {response.status_code}: {response.text[:300]}")

    data = response.json()
    choice = data["choices"][0]
    finish_reason = choice.get("finish_reason")
    # Ollama 컨텍스트가 4096이라, 입력+출력이 넘치는지 숫자로 확인하려고 남긴다. finish_reason을
    # 같은 줄에 남겨 토큰 초과(length)로 잘렸는지 한눈에 보이게 한다.
    usage = data.get("usage")
    if usage:
        logger.info(
            "report#%s 시도 %s LLM 토큰 사용량: prompt=%s completion=%s total=%s finish_reason=%s",
            report_id,
            attempt,
            usage.get("prompt_tokens"),
            usage.get("completion_tokens"),
            usage.get("total_tokens"),
            finish_reason,
        )
    return ChatCompletionResult(content=choice["message"]["content"], finish_reason=finish_reason, usage=usage)
