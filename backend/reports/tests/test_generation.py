import json

import pytest

from reports import generation
from reports.generation import ReportGenerationFailed, run_generation
from reports.llm_client import ChatCompletionResult


class FakeReport:
    # template_version="v2"로 고정해 둔다 — 이 파일의 기존 테스트들은 run_generation의
    # 재시도·on_attempt 메커니즘 자체를 보는 것이라, reports.prompts의 기본 버전이 나중에
    # 또 바뀌어도(v3 → v4 등) 영향을 안 받게 버전을 명시한다. v3 전용 동작은 아래
    # TestV3Rendering에서 따로 본다.
    def __init__(
        self,
        report_type="template",
        input_snapshot=None,
        user_prompt=None,
        template_version="v2",
        prompt_version="v2",
    ):
        self.id = 1
        self.report_type = report_type
        self.input_snapshot = input_snapshot or {"green": {"ratio_pct": 23.4}}
        self.user_prompt = user_prompt
        self.template_version = template_version
        self.prompt_version = prompt_version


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

    def fake_validate(payload, input_snapshot, report_type, version=None):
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


def _v3_payload_json(**overrides):
    payload = {
        "summary_3lines": [
            "녹지율은 {{green.ratio_pct}}입니다.",
            "거래는 {{trades.count}}입니다.",
            "세 번째 문장입니다.",
        ],
        "living_view": "녹지율은 {{green.ratio_pct}}입니다.",
        "investment_view": "거래는 {{trades.count}}입니다.",
        "risks": [],
    }
    payload.update(overrides)
    return json.dumps(payload)


_V3_INPUT = {"green": {"ratio_pct": 23.4}, "trades": {"count": 87}}


def test_run_generation_uses_report_recorded_version_over_module_default(monkeypatch):
    """api가 기록한 template_version이 worker의 기본값(reports.prompts)과 달라도, 그
    리포트는 기록된 버전의 프롬프트·검증 규칙을 써야 한다(계획 승인 메시지 5번 — api·worker
    재시작 시점이 어긋나도 기록·생성·검증 버전이 서로 같아야 함)."""
    captured_messages = []

    def fake_chat(messages, **kwargs):
        captured_messages.append(messages)
        return _ok(_v3_payload_json())

    monkeypatch.setattr(generation, "chat_completion", fake_chat)

    payload, _model = run_generation(
        FakeReport(input_snapshot=_V3_INPUT, template_version="v3", prompt_version=None)
    )

    assert "자리 표시" in captured_messages[0][0]["content"]  # v3 프롬프트가 쓰였다
    assert payload["living_view"] == "녹지율은 23.4%입니다."
    assert payload["evidence"] == [
        {"section": "summary", "index": 0, "keys": ["green.ratio_pct"]},
        {"section": "summary", "index": 1, "keys": ["trades.count"]},
        {"section": "living", "index": 0, "keys": ["green.ratio_pct"]},
        {"section": "investment", "index": 0, "keys": ["trades.count"]},
    ]
    assert payload["raw_template"]["living_view"] == "녹지율은 {{green.ratio_pct}}입니다."


def test_run_generation_v3_discards_model_authored_evidence(monkeypatch):
    monkeypatch.setattr(
        generation, "chat_completion", lambda messages, **kwargs: _ok(_v3_payload_json(evidence=[{"keys": ["x"]}]))
    )

    payload, _model = run_generation(FakeReport(input_snapshot=_V3_INPUT, template_version="v3"))

    assert all(item["keys"] != ["x"] for item in payload["evidence"])


def test_run_generation_v3_rejects_list_index_placeholder_and_feeds_back(monkeypatch):
    calls = []

    def fake_chat(messages, **kwargs):
        calls.append(messages)
        if len(calls) == 1:
            return _ok(_v3_payload_json(investment_view="거래는 {{trades.monthly.0.count}}입니다."))
        return _ok(_v3_payload_json())

    monkeypatch.setattr(generation, "chat_completion", fake_chat)

    payload, _model = run_generation(
        FakeReport(input_snapshot={**_V3_INPUT, "trades": {"count": 87, "monthly": [{"count": 1}]}}, template_version="v3")
    )

    assert len(calls) == 2
    feedback = calls[1][-1]["content"]
    assert "목록 칸 번호" in feedback
    assert "미리 계산된 필드를 써라" in feedback
    assert payload["living_view"] == "녹지율은 23.4%입니다."


def test_run_generation_v3_fails_length_after_render_and_feeds_back_line_and_length(monkeypatch):
    long_input = {"green": {"ratio_pct": 23.4}, "trades": {"count": 87}}
    calls = []

    def fake_chat(messages, **kwargs):
        calls.append(messages)
        if len(calls) == 1:
            return _ok(_v3_payload_json(summary_3lines=["가" * 90, "b", "c"]))
        return _ok(_v3_payload_json())

    monkeypatch.setattr(generation, "chat_completion", fake_chat)

    run_generation(FakeReport(input_snapshot=long_input, template_version="v3"))

    feedback = calls[1][-1]["content"]
    assert "summary_3lines의 1번째 줄" in feedback
    assert "90자" in feedback
    assert "80자 제한" in feedback


def _v4_payload_json(**overrides):
    """living_view·investment_view는 summary_3lines와 다른 문장을 써야 한다(2026-12-15
    5차 2번 — 같은 문장이 여러 필드에 반복되면 실패한다)."""
    payload = {
        "summary_3lines": [
            "녹지율은 {{green.ratio_pct}}예요.",
            "거래는 {{trades.count}}예요.",
            "세 번째 문장이에요.",
        ],
        "living_view": "건물 특성상 녹지율이 {{green.ratio_pct}}로 나타나요.",
        "investment_view": "최근 거래 건수는 {{trades.count}}로 집계돼요.",
        "risks": [],
    }
    payload.update(overrides)
    return json.dumps(payload)


def test_run_generation_v4_renders_placeholders_like_v3(monkeypatch):
    """v4(계획 승인 메시지 2026-12-15)는 스키마·치환 로직이 v3와 같아 같은 finalize
    경로를 타야 한다."""
    captured_messages = []

    def fake_chat(messages, **kwargs):
        captured_messages.append(messages)
        return _ok(_v4_payload_json())

    monkeypatch.setattr(generation, "chat_completion", fake_chat)

    payload, _model = run_generation(
        FakeReport(input_snapshot=_V3_INPUT, template_version="v4", prompt_version=None)
    )

    assert "해요체" in captured_messages[0][0]["content"]  # v4 프롬프트가 쓰였다
    assert payload["living_view"] == "건물 특성상 녹지율이 23.4%로 나타나요."
    assert payload["raw_template"]["living_view"] == "건물 특성상 녹지율이 {{green.ratio_pct}}로 나타나요."


def test_run_generation_v4_rejects_interpretive_sentence_without_placeholder_and_feeds_back(monkeypatch):
    calls = []

    def fake_chat(messages, **kwargs):
        calls.append(messages)
        if len(calls) == 1:
            return _ok(_v4_payload_json(living_view="녹지율은 {{green.ratio_pct}}예요. 살기에 무난해요."))
        return _ok(_v4_payload_json())

    monkeypatch.setattr(generation, "chat_completion", fake_chat)

    run_generation(FakeReport(input_snapshot=_V3_INPUT, template_version="v4"))

    feedback = calls[1][-1]["content"]
    assert "living_view" in feedback


_V5_INPUT = {
    "green": {"ratio_pct": 23.4, "region_avg_pct": 30.1, "diff_pp_abs": 6.7},
    "trades": {"count": 87},
    "interp": {
        "green_vs_region": {
            "text": "녹지율이 {{green.ratio_pct}}로 지역 평균보다 {{green.diff_pp_abs}} 낮아요.",
            "keys": ["green.ratio_pct", "green.region_avg_pct", "green.diff_pp_abs"],
            "desc": "녹지율이 지역 평균보다 낮다는 설명",
        }
    },
}


def _v5_payload_json(**overrides):
    payload = {
        "summary_3lines": [
            "녹지율은 {{green.ratio_pct}}예요.",
            "거래는 {{trades.count}}예요.",
            "세 번째 문장이에요.",
        ],
        "living_view": "{{interp.green_vs_region}}",
        "investment_view": "거래는 {{trades.count}}예요.",
        "risks": [],
    }
    payload.update(overrides)
    return json.dumps(payload)


def test_run_generation_v5_renders_placeholders_and_interp_fragment(monkeypatch):
    """generation.py의 성공 분기가 resolved_version in ("v3","v4")만 보고 "v5"를 빠뜨리면,
    검증을 통과한 v5 리포트가 치환 전 원문({{...}} 토큰이 그대로 남은 채) 반환된다 — 그
    버그가 고쳐졌는지 확인한다(design/plans/report-v5.md §7-3)."""
    captured_messages = []

    def fake_chat(messages, **kwargs):
        captured_messages.append(messages)
        return _ok(_v5_payload_json())

    monkeypatch.setattr(generation, "chat_completion", fake_chat)

    payload, _model = run_generation(
        FakeReport(input_snapshot=_V5_INPUT, template_version="v5", prompt_version=None)
    )

    assert "{{" not in payload["living_view"]
    assert payload["living_view"] == "녹지율이 23.4%로 지역 평균보다 6.7%p 낮아요."
    assert payload["raw_template"]["living_view"] == "{{interp.green_vs_region}}"


def test_run_generation_v5_fixes_mechanical_interp_token_mistake_without_retry(monkeypatch):
    """모델이 {{interp.green_vs_region.text}}처럼 입력 모양을 베끼는 기계적 실수를 하면
    재시도 대신 검증 전에 고친다(사용자 지시 2026-12-20 3번) — 그래서 1회 호출만으로
    성공해야 한다."""
    calls = []

    def fake_chat(messages, **kwargs):
        calls.append(messages)
        return _ok(_v5_payload_json(living_view="{{interp.green_vs_region.text}}"))

    monkeypatch.setattr(generation, "chat_completion", fake_chat)

    payload, _model = run_generation(
        FakeReport(input_snapshot=_V5_INPUT, template_version="v5", prompt_version=None)
    )

    assert len(calls) == 1


def test_run_generation_v5_splits_single_string_summary_without_retry(monkeypatch):
    """모델이 summary_3lines를 배열이 아니라 문장 3개가 든 문자열 하나로 내도(사용자 지시
    2026-12-20 1번, 5차 — 120441 사례), 스키마 검사 전에 3개 줄로 나눠 1회 호출만으로
    성공한다."""
    calls = []

    def fake_chat(messages, **kwargs):
        calls.append(messages)
        return _ok(
            _v5_payload_json(
                summary_3lines=(
                    "녹지율은 {{green.ratio_pct}}예요. 거래는 {{trades.count}}예요. 세 번째 문장이에요."
                )
            )
        )

    monkeypatch.setattr(generation, "chat_completion", fake_chat)

    payload, _model = run_generation(
        FakeReport(input_snapshot=_V5_INPUT, template_version="v5", prompt_version=None)
    )

    assert len(calls) == 1
    assert payload["summary_3lines"] == ["녹지율은 23.4%예요.", "거래는 87건이에요.", "세 번째 문장이에요."]


_V5_INPUT_WITH_RISK = {
    **_V5_INPUT,
    "crime": {"near_grad": 9, "near_grad_level": "고등급"},
    "interp": {
        **_V5_INPUT["interp"],
        "risk_high_crime_grade": {
            "text": "건물 50m 이내 최고 등급이 {{crime.near_grad}}로 확인해 볼 만한 수준이에요.",
            "keys": ["crime.near_grad", "crime.near_grad_level"],
            "desc": "설명",
        },
    },
}


def test_run_generation_v5_backfills_risks_ignoring_model_output(monkeypatch):
    """risks는 모델이 쓰지 않는다(사용자 지시 2026-12-20 3번, 5차) — 모델이 뭘 내든
    백엔드가 켜진 risk_* 조각으로 다시 채운 결과가 1회 호출만으로 통과한다."""
    calls = []

    def fake_chat(messages, **kwargs):
        calls.append(messages)
        return _ok(_v5_payload_json(risks=["모델이 지어낸 줄"]))

    monkeypatch.setattr(generation, "chat_completion", fake_chat)

    payload, _model = run_generation(
        FakeReport(input_snapshot=_V5_INPUT_WITH_RISK, template_version="v5", prompt_version=None)
    )

    assert len(calls) == 1
    assert payload["risks"] == ["건물 50m 이내 최고 등급이 9등급으로 확인해 볼 만한 수준이에요."]


def test_run_generation_v5_strips_desc_copied_before_token_without_retry(monkeypatch):
    """445 사례(사용자 지시 2026-12-24, 9·10차) — 모델이 조각의 desc 설명을 토큰 바로
    앞에 그대로 베껴 붙여도(해요체로 끝나지 않는 꼬리표라) 검증 전에 떼어내 1회 호출만
    으로 성공한다."""
    calls = []

    def fake_chat(messages, **kwargs):
        calls.append(messages)
        return _ok(_v5_payload_json(living_view="녹지율이 지역 평균보다 낮다는 설명{{interp.green_vs_region}}"))

    monkeypatch.setattr(generation, "chat_completion", fake_chat)

    payload, _model = run_generation(
        FakeReport(input_snapshot=_V5_INPUT, template_version="v5", prompt_version=None)
    )

    assert len(calls) == 1
    assert payload["living_view"] == "녹지율이 23.4%로 지역 평균보다 6.7%p 낮아요."


def test_run_generation_v5_strips_desc_paraphrased_before_token_without_retry(monkeypatch):
    """59649 사례(사용자 지시 2026-12-24, 10차) — desc를 글자 그대로가 아니라 바꿔 써도
    (해요체로 끝나지 않는 꼬리표이기만 하면) 같은 교정이 떼어내 1회 호출만으로 성공한다."""
    calls = []

    def fake_chat(messages, **kwargs):
        calls.append(messages)
        return _ok(_v5_payload_json(living_view="녹지율과 그 동네 평균을 견줌{{interp.green_vs_region}}"))

    monkeypatch.setattr(generation, "chat_completion", fake_chat)

    payload, _model = run_generation(
        FakeReport(input_snapshot=_V5_INPUT, template_version="v5", prompt_version=None)
    )

    assert len(calls) == 1
    assert payload["living_view"] == "녹지율이 23.4%로 지역 평균보다 6.7%p 낮아요."


def test_run_generation_v5_auto_fills_missing_min_fragment_without_retry(monkeypatch):
    """쓸 수 있는 조각이 있는데 모델이 하나도 안 쓰면(사용자 지시 2026-12-20 4번, 5차)
    재시도 대신 검증 전에 끝에 하나 덧붙여 1회 호출만으로 성공한다."""
    calls = []

    def fake_chat(messages, **kwargs):
        calls.append(messages)
        return _ok(_v5_payload_json(living_view="이 건물은 업무시설이에요."))

    monkeypatch.setattr(generation, "chat_completion", fake_chat)

    payload, _model = run_generation(
        FakeReport(input_snapshot=_V5_INPUT, template_version="v5", prompt_version=None)
    )

    assert len(calls) == 1
    assert payload["living_view"] == "이 건물은 업무시설이에요. 녹지율이 23.4%로 지역 평균보다 6.7%p 낮아요."


_V5_INPUT_WITH_TWO_LIVING_FRAGMENTS = {
    **_V5_INPUT,
    "interp": {
        **_V5_INPUT["interp"],
        "crime_grade_compare": {
            "text": "반경 안 등급이 더 높아요.",
            "keys": [],
            "desc": "설명",
        },
    },
}


def test_run_generation_v5_auto_fill_uses_field_priority_order_not_alphabetical(monkeypatch):
    """living_view에 쓸 수 있는 조각이 둘(crime_grade_compare·green_vs_region)이면,
    알파벳 순(crime_grade_compare가 먼저)이 아니라 사용자 지시 2026-12-21 1번(6차)의
    우선순위(green_vs_region이 먼저)로 붙인다."""
    calls = []

    def fake_chat(messages, **kwargs):
        calls.append(messages)
        return _ok(_v5_payload_json(living_view="이 건물은 업무시설이에요."))

    monkeypatch.setattr(generation, "chat_completion", fake_chat)

    payload, _model = run_generation(
        FakeReport(input_snapshot=_V5_INPUT_WITH_TWO_LIVING_FRAGMENTS, template_version="v5", prompt_version=None)
    )

    assert len(calls) == 1
    assert payload["living_view"] == "이 건물은 업무시설이에요. 녹지율이 23.4%로 지역 평균보다 6.7%p 낮아요."


def test_run_generation_template_default_version_is_v5_but_recorded_v4_report_still_uses_v4(monkeypatch):
    """reports.prompts.TEMPLATE_VERSION 기본값을 v5로 올려도(사용자 지시 2026-12-21 2번,
    6차) 이미 template_version="v4"로 기록된 리포트는 재시도 때도 그대로 v4 프롬프트·검증을
    쓴다(recorded_version이 module 기본값보다 우선)."""
    from reports import prompts as prompts_module

    assert prompts_module.TEMPLATE_VERSION == "v5"
    captured_messages = []

    def fake_chat(messages, **kwargs):
        captured_messages.append(messages)
        return _ok(_v4_payload_json())

    monkeypatch.setattr(generation, "chat_completion", fake_chat)

    payload, _model = run_generation(
        FakeReport(input_snapshot=_V3_INPUT, template_version="v4", prompt_version=None)
    )

    assert "해요체" in captured_messages[0][0]["content"]  # v4 프롬프트가 쓰였다(v5 아님)
    assert payload["living_view"] == "건물 특성상 녹지율이 23.4%로 나타나요."


def test_run_generation_v5_custom_fixes_internal_field_names_in_limitations_without_retry(monkeypatch):
    """445 사례(사용자 지시 2026-12-24, 10차) — limitations에 "spec"·"trades" 같은 입력
    JSON 내부 필드 그룹 이름이 그대로 나와도 검증 전에 사람이 쓰는 말로 바뀌어 1회
    호출만으로 성공한다."""
    calls = []

    def fake_chat(messages, **kwargs):
        calls.append(messages)
        return _ok(
            json.dumps(
                {
                    "title": "아이 키우기에 주변 환경",
                    "answer": "녹지율이 {{green.ratio_pct}}예요.",
                    "limitations": [
                        "제공된 데이터에는 spec 정보가 없어요",
                        "제공된 데이터에는 trades 정보가 없어요",
                    ],
                }
            )
        )

    monkeypatch.setattr(generation, "chat_completion", fake_chat)

    payload, _model = run_generation(
        FakeReport(
            report_type="custom",
            input_snapshot={"green": {"ratio_pct": 30.0}},
            user_prompt="아이 키우기에 주변 환경은 어떤가요?",
            template_version=None,
            prompt_version="v5",
        )
    )

    assert len(calls) == 1
    assert payload["limitations"] == [
        "제공된 데이터에는 건물 정보가 없어요",
        "제공된 데이터에는 실거래 정보가 없어요",
    ]


_V5_CUSTOM_INPUT_WITH_THREE_FRAGMENTS = {
    "green": {"ratio_pct": 51.0, "region_avg_pct": 69.7, "diff_pp_abs": 18.7},
    "crime": {"max_grad": 9, "near_grad": 8},
    "change": {"nearest_distance_m": 61.7},
    "interp": {
        "green_vs_region": {
            "text": "녹지율이 {{green.ratio_pct}}로 산림을 포함한 시·구 전체 평균 {{green.region_avg_pct}}보다 {{green.diff_pp_abs}} 낮아요.",
            "keys": ["green.ratio_pct", "green.region_avg_pct", "green.diff_pp_abs"],
            "desc": "설명",
        },
        "crime_grade_compare": {
            "text": "반경 전체 최고 등급은 {{crime.max_grad}}이지만 건물 50m 이내 최고 등급은 {{crime.near_grad}}으로 더 낮아요.",
            "keys": ["crime.max_grad", "crime.near_grad"],
            "desc": "설명",
        },
        "change_nearest": {
            "text": "가장 가까운 개발 징후 구역은 건물에서 {{change.nearest_distance_m}} 거리로 가까이 있어요.",
            "keys": ["change.nearest_distance_m"],
            "desc": "설명",
        },
    },
}


def test_run_generation_v5_custom_drops_facts_covered_by_fragment_right_before_token(monkeypatch):
    """81527 질문형 사례(사용자 지시 2026-12-21 1번, 7차) — 모델이 조각 토큰 뒤에 마침표
    없이 중복 사실 문장을 바로 이어 써도(answer 필드) 최종 렌더에서 지워진다."""
    calls = []

    def fake_chat(messages, **kwargs):
        calls.append(messages)
        return _ok(
            json.dumps(
                {
                    "title": "아이 키우기 관점의 주변 환경",
                    "answer": (
                        "녹지율이 {{green.ratio_pct}}예요. {{interp.green_vs_region}} 반경 안 "
                        "최고 등급은 {{crime.max_grad}}예요. {{interp.crime_grade_compare}} "
                        "가장 가까운 개발 징후 구역까지 거리는 "
                        "{{change.nearest_distance_m}}예요. {{interp.change_nearest}}"
                    ),
                    "limitations": [],
                }
            )
        )

    monkeypatch.setattr(generation, "chat_completion", fake_chat)

    payload, _model = run_generation(
        FakeReport(
            report_type="custom",
            input_snapshot=_V5_CUSTOM_INPUT_WITH_THREE_FRAGMENTS,
            user_prompt="주변 환경은 어떤가요?",
            template_version=None,
            prompt_version="v5",
        )
    )

    assert len(calls) == 1
    assert payload["answer"] == (
        "녹지율이 51.0%로 산림을 포함한 시·구 전체 평균 69.7%보다 18.7%p 낮아요. "
        "반경 전체 최고 등급은 9등급이지만 건물 50m 이내 최고 등급은 8등급으로 더 낮아요. "
        "가장 가까운 개발 징후 구역은 건물에서 61.7m 거리로 가까이 있어요."
    )


_V5_CUSTOM_INPUT_WITH_REDUNDANT_FRAGMENTS = {
    "change": {"total_area_m2": 601.0, "area_share_pct": 12.0},
    "interp": {
        "change_share": {
            "text": "개발 징후 면적이 반경 전체 면적의 {{change.area_share_pct}}를 차지해요.",
            "keys": ["change.total_area_m2", "change.area_share_pct"],
            "desc": "설명",
        },
        "risk_change_present": {
            "text": "개발 징후 면적이 반경 전체 면적의 {{change.area_share_pct}}를 차지하고 있어, 확인해 볼 만해요.",
            "keys": ["change.area_share_pct"],
            "desc": "설명",
        },
    },
}


def test_run_generation_v5_custom_drops_redundant_fragment_with_subset_keys(monkeypatch):
    """59649 질문형 "주변 개발 상황" 사례(사용자 지시 2026-12-24 1번, 8차) — 모델이 같은
    answer에 change_share·risk_change_present를 둘 다 써서 같은 값(12.0%)을 두 번 말해도,
    keys가 부분집합인 risk_change_present가 지워진 최종 결과가 1회 호출만으로 성공한다."""
    calls = []

    def fake_chat(messages, **kwargs):
        calls.append(messages)
        return _ok(
            json.dumps(
                {
                    "title": "주변 개발 상황",
                    "answer": (
                        "개발 징후 면적은 {{change.total_area_m2}}이고, 반경 전체 면적에서 "
                        "차지하는 비중은 {{change.area_share_pct}}예요. {{interp.change_share}} "
                        "{{interp.risk_change_present}}"
                    ),
                    "limitations": [],
                }
            )
        )

    monkeypatch.setattr(generation, "chat_completion", fake_chat)

    payload, _model = run_generation(
        FakeReport(
            report_type="custom",
            input_snapshot=_V5_CUSTOM_INPUT_WITH_REDUNDANT_FRAGMENTS,
            user_prompt="주변 개발 상황은 어떤가요?",
            template_version=None,
            prompt_version="v5",
        )
    )

    assert len(calls) == 1
    assert payload["answer"] == "개발 징후 면적이 반경 전체 면적의 12.0%를 차지해요."


def test_run_generation_custom_default_version_is_v5_but_recorded_v4_report_still_uses_v4(monkeypatch):
    """reports.prompts.PROMPT_VERSION 기본값을 v5로 올려도(사용자 지시 2026-12-24 5번, 8차)
    이미 prompt_version="v4"로 기록된 리포트는 재시도 때도 그대로 v4 프롬프트·검증을
    쓴다(recorded_version이 module 기본값보다 우선)."""
    from reports import prompts as prompts_module

    assert prompts_module.PROMPT_VERSION == "v5"
    captured_messages = []

    def fake_chat(messages, **kwargs):
        captured_messages.append(messages)
        return _ok(
            json.dumps(
                {
                    "title": "주변 환경",
                    "answer": "녹지율은 {{green.ratio_pct}}예요.",
                    "limitations": [],
                }
            )
        )

    monkeypatch.setattr(generation, "chat_completion", fake_chat)

    payload, _model = run_generation(
        FakeReport(
            report_type="custom",
            input_snapshot=_V3_INPUT,
            user_prompt="주변 환경은 어떤가요?",
            template_version=None,
            prompt_version="v4",
        )
    )

    assert "해요체" in captured_messages[0][0]["content"]  # v4 프롬프트가 쓰였다(v5 아님)
    assert payload["answer"] == "녹지율은 23.4%예요."
