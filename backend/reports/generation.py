"""LLM 생성 + 검증 + 재시도 루프(spec 7-4): 실패하면 사유를 붙여 최대 2회 재생성(총 3회
시도), 그래도 실패하면 ReportGenerationFailed."""
import json
import logging
from typing import Callable

from django.conf import settings

from . import placeholders
from .llm_client import ChatCompletionResult, chat_completion
from .prompts import build_messages, version_for
from .validator import validate_report

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 3  # 최초 1회 + 최대 2회 재생성
MAX_FEEDBACK_REASONS = 10  # 재시도 피드백에 중복·과다한 사유를 그대로 넣으면 입력만 늘어난다.

OnAttempt = Callable[[int, ChatCompletionResult, list[str]], None]


class ReportGenerationFailed(Exception):
    """재생성까지 전부 실패했다. report.status=failed로 저장되고 한도에서 차감되지 않는다."""


def _dedup_capped(reasons: list[str]) -> list[str]:
    seen: set[str] = set()
    deduped = []
    for reason in reasons:
        if reason not in seen:
            seen.add(reason)
            deduped.append(reason)
    return deduped[:MAX_FEEDBACK_REASONS]


def run_generation(
    report,
    *,
    on_attempt: OnAttempt | None = None,
    prompt_version: str | None = None,
    reasoning_effort: str | None = None,
) -> tuple[dict, str]:
    # api(생성 시 version_for로 기록)와 worker(여기서 프롬프트·검증 버전을 고름)가 각자
    # 재시작 시점이 달라 기본값이 서로 어긋날 수 있다 — report에 기록된 버전을 최우선으로
    # 삼아야 "기록한 버전으로 만들고 검증했다"가 항상 보장된다. prompt_version 인자는
    # preview_report 같은 실험용 강제 지정에만 쓴다.
    recorded_version = getattr(
        report, "template_version" if report.report_type == "template" else "prompt_version", None
    )
    resolved_version = prompt_version or recorded_version or version_for(report.report_type)
    base_messages = build_messages(
        report.report_type, report.input_snapshot, report.user_prompt, version=resolved_version
    )
    effective_reasoning = reasoning_effort or settings.LLM_REASONING_EFFORT
    last_reasons: list[str] = []
    last_truncated = False

    for attempt in range(MAX_ATTEMPTS):
        messages = base_messages
        if last_reasons:
            feedback = "; ".join(last_reasons)
            instruction = (
                "이전 응답이 토큰 한도로 잘렸다. 추론을 짧게 하고 바로 JSON으로 답하라."
                if last_truncated
                else "위 사유를 고쳐서 같은 스키마로 다시 생성해줘."
            )
            messages = base_messages + [
                {"role": "user", "content": f"[이전 시도 실패 사유] {feedback}\n{instruction}"}
            ]

        result = chat_completion(
            messages, report_id=report.id, attempt=attempt + 1, reasoning_effort=effective_reasoning
        )
        raw = result.content
        last_truncated = result.finish_reason == "length"

        if last_truncated:
            # 끊긴 응답은 JSON이 아닐 게 뻔하므로 파싱을 시도하지 않고 바로 이 사유로 기록한다.
            errors = ["토큰 한도로 응답이 잘림"]
        else:
            try:
                payload = json.loads(raw)
            except (json.JSONDecodeError, TypeError) as exc:
                errors = [f"JSON 파싱 실패: {exc}"]
            else:
                if resolved_version == "v5":
                    # summary_3lines가 배열이 아니라 문자열 1개로 왔어도(문장이 정확히
                    # 3개면) 스키마 검사 전에 3개 줄로 나눈다(사용자 지시 2026-12-20 1번,
                    # 5차) — fix_interp_token_mistakes보다 먼저 불러야 한다(그 함수는
                    # summary_3lines가 이미 목록이라고 전제한다).
                    payload = placeholders.split_summary_if_single_string(payload, report.report_type)
                    # 검증보다 먼저 기계적 토큰 실수를 고친다(사용자 지시 2026-12-20 3번) —
                    # {{interp.X.text}}·{{interp.X.keys}}나 접두사 빠진 {{X}}는 뜻이 명백해
                    # 재시도로 돌려보내지 않고 바로 고친다.
                    payload = placeholders.fix_interp_token_mistakes(
                        payload, report.report_type, report.input_snapshot
                    )
                    # limitations에 입력 JSON 내부 필드 그룹 이름(spec·green·crime·
                    # trades·change)이 그대로 나오면(445 사례, 사용자 지시 2026-12-24
                    # 10차) 사람이 쓰는 말로 바꾼다.
                    payload = placeholders.fix_internal_field_names_in_limitations(payload)
                    # 모델이 조각 토큰 바로 앞에 해요체로 끝나지 않는 꼬리표(desc를
                    # 그대로 또는 바꿔 쓴 것, 445·59649 사례, 사용자 지시 2026-12-24
                    # 10차)를 붙이면 검증 전에 떼어 낸다 — fix_interp_token_mistakes
                    # 다음에 불러야 interp. 접두사가 바르게 붙은 토큰을 기준으로 찾을 수
                    # 있다.
                    payload = placeholders.fix_tag_before_interp_token(
                        payload, report.report_type, report.input_snapshot
                    )
                    # living_view·investment_view·answer에 쓸 수 있는 조각이 있는데 하나도
                    # 안 쓰면(사용자 지시 2026-12-20 4번, 5차) 재시도 대신 정해진 순서로 끝에
                    # 하나 덧붙인다 — 이미 쓴 조각을 정확히 세려면 토큰 오타가 먼저 고쳐져
                    # 있어야 하므로 fix_interp_token_mistakes 다음에 부른다.
                    payload = placeholders.auto_fill_missing_min_fragment(
                        payload, report.report_type, report.input_snapshot
                    )
                    # risks는 모델이 쓰지 않는다(사용자 지시 2026-12-20 3번, 5차) — 이 건물에서
                    # 켜진 risk_* 조각만 정해진 순서로 백엔드가 채운다. 모델이 낸 risks는 버린다.
                    payload = placeholders.backfill_risks(
                        payload, report.report_type, report.input_snapshot
                    )
                errors = validate_report(
                    payload, report.input_snapshot, report.report_type, version=resolved_version
                )

        if on_attempt:
            on_attempt(attempt + 1, result, errors)

        if not errors:
            if resolved_version in ("v3", "v4", "v5"):
                payload = placeholders.finalize_report_payload(
                    payload, report.input_snapshot, report.report_type, version=resolved_version
                )
            return payload, settings.LLM_MODEL

        logger.warning(
            "report#%s 생성 시도 %s 실패: %s (원문 앞부분: %r)",
            report.id,
            attempt + 1,
            "; ".join(errors),
            raw[:500],
        )
        last_reasons = _dedup_capped(errors)

    raise ReportGenerationFailed("; ".join(last_reasons) if last_reasons else "알 수 없는 오류")
