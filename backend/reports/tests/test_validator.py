import pytest

from reports import placeholders
from reports.validator import validate_report

_INPUT = {
    "green": {"ratio_pct": 23.4},
    "trades": {"count": 87},
    "spec": {"approval_date": "2009-11-20"},
    "crime": None,
}


def _valid_template_payload():
    return {
        "summary_3lines": ["녹지율은 23.4%입니다.", "거래는 87건입니다.", "세 번째 문장입니다."],
        "living_view": "녹지율은 23.4%입니다.",
        "investment_view": "거래는 87건입니다.",
        "risks": [],
        "evidence": [
            {"section": "summary", "index": 0, "keys": ["green.ratio_pct"]},
            {"section": "investment", "index": 0, "keys": ["trades.count"]},
        ],
    }


def test_valid_template_payload_passes():
    errors = validate_report(_valid_template_payload(), _INPUT, "template")

    assert errors == []


def test_schema_violation_wrong_summary_count_fails():
    payload = _valid_template_payload()
    payload["summary_3lines"] = ["한 줄만"]

    errors = validate_report(payload, _INPUT, "template")

    assert errors
    assert "스키마" in errors[0]


def test_evidence_key_missing_from_input_fails():
    payload = _valid_template_payload()
    payload["evidence"].append({"section": "risks", "index": 0, "keys": ["no.such.key"]})

    errors = validate_report(payload, _INPUT, "template")

    assert any("no.such.key" in e for e in errors)


def test_evidence_key_with_null_value_fails():
    payload = _valid_template_payload()
    payload["evidence"].append({"section": "risks", "index": 0, "keys": ["crime"]})

    errors = validate_report(payload, _INPUT, "template")

    assert any("crime" in e and "null" in e for e in errors)


def test_number_not_matching_input_fails():
    payload = _valid_template_payload()
    payload["living_view"] = "녹지율은 99.9%입니다."

    errors = validate_report(payload, _INPUT, "template")

    assert any("99.9" in e for e in errors)


def test_number_embedded_in_date_string_does_not_false_positive():
    """입력 문자열("2009-11-20") 안의 숫자를 본문에 그대로 인용해도 틀렸다고 하면 안 된다."""
    payload = _valid_template_payload()
    payload["living_view"] = "이 건물은 2009년에 사용승인됐습니다."

    errors = validate_report(payload, _INPUT, "template")

    assert errors == []


def test_fixed_spec_constants_in_text_do_not_false_positive():
    """50(근접 반경 m)·1("최근 1년")은 입력 JSON 값이 아니라 spec이 고정한 상수라 허용된다."""
    payload = _valid_template_payload()
    payload["living_view"] = "최근 1년 범죄 발생 밀도는 건물 50m 이내에서도 확인됩니다."

    errors = validate_report(payload, _INPUT, "template")

    assert errors == []


def test_forbidden_word_fails():
    payload = _valid_template_payload()
    payload["living_view"] = "이 지역은 위험합니다."

    errors = validate_report(payload, _INPUT, "template")

    assert any("위험" in e for e in errors)


def test_forbidden_phrase_buy_recommendation_fails():
    payload = _valid_template_payload()
    payload["investment_view"] = "지금이 매수 추천 시점입니다."

    errors = validate_report(payload, _INPUT, "template")

    assert any("매수 추천" in e for e in errors)


def test_valid_custom_payload_passes():
    payload = {
        "title": "요약 제목",
        "answer": "녹지율은 23.4%이고 거래는 87건입니다.",
        "evidence": [
            {"section": "녹지", "index": 0, "keys": ["green.ratio_pct"]},
            {"section": "시세", "index": 0, "keys": ["trades.count"]},
        ],
        "limitations": [],
    }

    errors = validate_report(payload, _INPUT, "custom")

    assert errors == []


def test_custom_schema_rejects_unexpected_field():
    payload = {
        "title": "제목",
        "answer": "답변",
        "evidence": [],
        "limitations": [],
        "extra_field": "허용 안 됨",
    }

    errors = validate_report(payload, _INPUT, "custom")

    assert errors


def test_comma_formatted_number_matches_input_without_comma():
    payload = _valid_template_payload()
    payload["investment_view"] = "개발 징후 면적은 66,087.9㎡입니다."
    input_with_change = {**_INPUT, "change": {"total_area_m2": 66087.9}}

    errors = validate_report(payload, input_with_change, "template")

    assert errors == []


def test_comma_formatted_number_is_not_split_so_mismatch_still_fails():
    """"14,811.4"를 "14"·"811.4"로 쪼개 읽으면 "14"가 다른 값과 우연히 같을 때 틀린 숫자를
    놓친다 — 쪼개지 않고 통째로 읽어 입력(14811.5)과 다르면 반드시 걸려야 한다."""
    payload = _valid_template_payload()
    payload["investment_view"] = "개발 징후 면적은 14,811.4㎡입니다."
    input_with_change = {**_INPUT, "change": {"total_area_m2": 14811.5}}

    errors = validate_report(payload, input_with_change, "template")

    assert len(errors) == 1
    assert "14,811.4" in errors[0]


def test_comma_and_plain_number_are_treated_as_same_value():
    # trades.count(87)는 건드리지 않고 별도 필드로 둬야, summary_3lines의 기존 "87건" 문장이
    # 함께 틀어지지 않는다.
    input_with_change = {**_INPUT, "change": {"total_area_m2": 1000}}

    payload_comma = _valid_template_payload()
    payload_comma["investment_view"] = "개발 징후 면적은 1,000㎡입니다."
    payload_plain = _valid_template_payload()
    payload_plain["investment_view"] = "개발 징후 면적은 1000㎡입니다."

    assert validate_report(payload_comma, input_with_change, "template") == []
    assert validate_report(payload_plain, input_with_change, "template") == []


def test_schema_violation_names_field_and_line_and_length():
    payload = _valid_template_payload()
    payload["summary_3lines"][1] = "가" * 95

    errors = validate_report(payload, _INPUT, "template")

    assert len(errors) == 1
    assert "summary_3lines" in errors[0]
    assert "2번째 줄" in errors[0]
    assert "95자" in errors[0]
    assert "80자 제한" in errors[0]


def test_trades_months_constant_in_text_does_not_false_positive():
    """24(실거래 조회 기간, buildings.insight.TRADES_MONTHS)는 trades가 null이어도 본문에
    "최근 24개월간"처럼 등장할 수 있는 고정 상수라 허용된다."""
    payload = _valid_template_payload()
    payload["investment_view"] = "최근 24개월간 거래는 87건입니다."

    errors = validate_report(payload, _INPUT, "template")

    assert errors == []


def test_duplicate_errors_are_reported_once():
    payload = _valid_template_payload()
    payload["living_view"] = "99.9% 99.9% 99.9%"

    errors = validate_report(payload, _INPUT, "template")

    number_mismatch_errors = [e for e in errors if "99.9" in e]
    assert len(number_mismatch_errors) == 1


def _v3_valid_template_payload():
    return {
        "summary_3lines": [
            "녹지율은 {{green.ratio_pct}}입니다.",
            "거래는 {{trades.count}}입니다.",
            "세 번째 문장입니다.",
        ],
        "living_view": "녹지율은 {{green.ratio_pct}}입니다.",
        "investment_view": "거래는 {{trades.count}}입니다.",
        "risks": [],
    }


def test_v3_valid_payload_passes():
    errors = validate_report(_v3_valid_template_payload(), _INPUT, "template", version="v3")

    assert errors == []


def test_v3_placeholder_key_missing_from_input_fails():
    payload = _v3_valid_template_payload()
    payload["risks"] = ["{{no.such.key}}"]

    errors = validate_report(payload, _INPUT, "template", version="v3")

    assert any("no.such.key" in e for e in errors)


def test_v3_placeholder_key_with_null_value_fails():
    payload = _v3_valid_template_payload()
    payload["risks"] = ["{{crime}}"]

    errors = validate_report(payload, _INPUT, "template", version="v3")

    assert any("crime" in e and "null" in e for e in errors)


def test_v3_placeholder_with_list_index_fails_with_retry_hint():
    payload = _v3_valid_template_payload()
    payload["risks"] = ["{{trades.monthly.0.count}}"]
    input_with_monthly = {**_INPUT, "trades": {"count": 87, "monthly": [{"count": 1}]}}

    errors = validate_report(payload, input_with_monthly, "template", version="v3")

    assert len(errors) == 1
    assert "목록 칸 번호" in errors[0]
    assert "미리 계산된 필드를 써라" in errors[0]


def test_v3_stray_number_outside_placeholder_fails():
    payload = _v3_valid_template_payload()
    payload["living_view"] = "녹지율은 23.4%입니다."  # 자리 표시 없이 직접 씀

    errors = validate_report(payload, _INPUT, "template", version="v3")

    assert any("23.4" in e and "자리 표시" in e for e in errors)


def test_v3_fixed_spec_constants_do_not_need_placeholder():
    payload = _v3_valid_template_payload()
    payload["living_view"] = "최근 1년 범죄 발생 밀도는 건물 50m 이내에서도 확인됩니다."

    errors = validate_report(payload, _INPUT, "template", version="v3")

    assert errors == []


def test_v3_forbidden_word_safe_fails():
    payload = _v3_valid_template_payload()
    payload["living_view"] = "이 지역은 안전합니다."

    errors = validate_report(payload, _INPUT, "template", version="v3")

    assert any("안전" in e for e in errors)


def test_v3_model_authored_evidence_is_ignored_not_rejected():
    payload = _v3_valid_template_payload()
    payload["evidence"] = [{"section": "summary", "index": 0, "keys": ["green.ratio_pct"]}]

    errors = validate_report(payload, _INPUT, "template", version="v3")

    assert errors == []


def test_v3_unknown_field_still_fails():
    payload = _v3_valid_template_payload()
    payload["extra_field"] = "모르는 필드"

    errors = validate_report(payload, _INPUT, "template", version="v3")

    assert errors


def test_v3_length_limit_checked_after_substitution_not_before():
    """자리 표시 문자열 자체는 80자보다 짧아도, 치환한 실제 값이 길면 실패해야 한다."""
    payload = _v3_valid_template_payload()
    payload["summary_3lines"][1] = "{{long_text}}"
    input_with_long_text = {**_INPUT, "long_text": "가" * 90}

    errors = validate_report(payload, input_with_long_text, "template", version="v3")

    assert len(errors) == 1
    assert "summary_3lines" in errors[0]
    assert "2번째 줄" in errors[0]
    assert "90자" in errors[0]
    assert "80자 제한" in errors[0]
    assert "치환 후" in errors[0]


def test_v3_valid_custom_payload_passes():
    payload = {
        "title": "요약 제목",
        "answer": "녹지율은 {{green.ratio_pct}}이고 거래는 {{trades.count}}입니다.",
        "limitations": [],
    }

    errors = validate_report(payload, _INPUT, "custom", version="v3")

    assert errors == []


def test_v3_symbol_unit_duplicated_after_placeholder_no_longer_fails():
    """"㎡" 같은 기호 단위 중복은 검증 실패가 아니라 render_text가 렌더 단계에서 조용히
    지운다(계획 승인 메시지 2026-12-17 1번 — 띄어쓰기가 섞인 중복까지 포함해 렌더러가
    처리하는 쪽으로 되살렸다. placeholders.py의 render_text 테스트 참고)."""
    payload = _v3_valid_template_payload()
    payload["risks"] = ["개발 징후 면적은 {{change.total_area_m2}}㎡입니다."]
    input_with_change = {**_INPUT, "change": {"total_area_m2": 41200.0}}

    errors = validate_report(payload, input_with_change, "template", version="v3")

    assert errors == []


def test_v3_symbol_unit_duplicated_with_whitespace_mixed_in_no_longer_fails():
    """"만 원/㎡"처럼 단위 글자 사이에 공백이 끼어도(실제 v4 리포트에서 발견된
    "307.1만원/㎡만 원/㎡" 사례) 검증 실패가 아니라 렌더 단계에서 지운다."""
    payload = _v3_valid_template_payload()
    payload["investment_view"] = "실거래가 중앙값은 {{trades.latest_median_price_per_m2}}만 원/㎡입니다."
    input_with_trade = {**_INPUT, "trades": {**_INPUT["trades"], "latest_median_price_per_m2": 307.1}}

    errors = validate_report(payload, input_with_trade, "template", version="v3")

    assert errors == []


def test_v3_unit_not_duplicated_passes():
    payload = _v3_valid_template_payload()
    payload["risks"] = ["개발 징후 면적은 {{change.total_area_m2}}입니다."]
    input_with_change = {**_INPUT, "change": {"total_area_m2": 41200.0}}

    errors = validate_report(payload, input_with_change, "template", version="v3")

    assert errors == []


def test_v3_word_unit_after_placeholder_fails():
    payload = _v3_valid_template_payload()
    payload["risks"] = ["개발 징후 면적은 {{change.total_area_m2}}제곱미터입니다."]
    input_with_change = {**_INPUT, "change": {"total_area_m2": 41200.0}}

    errors = validate_report(payload, input_with_change, "template", version="v3")

    assert len(errors) == 1
    assert "제곱미터" in errors[0]
    assert "단위를 쓰지 마라" in errors[0]


_INPUT_WITH_DIRECTION = {
    **_INPUT,
    "green": {
        "ratio_pct": 23.4,
        "region_avg_pct": 36.1,
        "diff_pp_abs": 12.7,
        "diff_direction": "낮음",
    },
}


def test_v3_direction_placeholder_itself_is_rejected():
    payload = _v3_valid_template_payload()
    payload["risks"] = ["녹지율은 평균보다 {{green.diff_direction}} 편입니다."]

    errors = validate_report(payload, _INPUT_WITH_DIRECTION, "template", version="v3")

    assert len(errors) == 1
    assert "diff_direction" in errors[0]
    assert "자리 표시로 쓸 수 없습니다" in errors[0]


def test_v3_direction_consistency_passes_when_natural_word_matches_direction():
    payload = _v3_valid_template_payload()
    payload["risks"] = [
        "녹지율은 {{green.ratio_pct}}로 평균 {{green.region_avg_pct}}보다 {{green.diff_pp_abs}} 낮습니다."
    ]

    errors = validate_report(payload, _INPUT_WITH_DIRECTION, "template", version="v3")

    assert errors == []


def test_v3_direction_consistency_fails_when_natural_word_contradicts_direction():
    payload = _v3_valid_template_payload()
    payload["risks"] = [
        "녹지율은 {{green.ratio_pct}}로 평균 {{green.region_avg_pct}}보다 {{green.diff_pp_abs}} 높습니다."
    ]  # 실제는 "낮음"

    errors = validate_report(payload, _INPUT_WITH_DIRECTION, "template", version="v3")

    assert len(errors) == 1
    assert "낮음" in errors[0]
    assert "green.diff_pp_abs" in errors[0]


def test_v3_direction_consistency_same_fails_when_high_or_low_word_present():
    payload = _v3_valid_template_payload()
    payload["risks"] = [
        "녹지율은 {{green.ratio_pct}}로 평균 {{green.region_avg_pct}}과 비슷하지만 "
        "{{green.diff_pp_abs}} 낮습니다."
    ]
    input_with_same_direction = {
        **_INPUT,
        "green": {
            "ratio_pct": 23.4,
            "region_avg_pct": 23.4,
            "diff_pp_abs": 0.0,
            "diff_direction": "같음",
        },
    }

    errors = validate_report(payload, input_with_same_direction, "template", version="v3")

    assert len(errors) == 1
    assert "같음" in errors[0]


def test_v3_comparison_sentence_fails_when_abs_value_alone_in_sentence():
    payload = _v3_valid_template_payload()
    payload["risks"] = ["녹지율은 {{green.diff_pp_abs}} 낮습니다."]

    errors = validate_report(payload, _INPUT_WITH_DIRECTION, "template", version="v3")

    assert len(errors) == 1
    assert "green.ratio_pct" in errors[0]
    assert "green.region_avg_pct" in errors[0]


def test_v3_comparison_sentence_passes_when_base_and_target_present():
    payload = _v3_valid_template_payload()
    payload["risks"] = [
        "녹지율은 {{green.ratio_pct}}로 평균 {{green.region_avg_pct}}보다 {{green.diff_pp_abs}} 낮습니다."
    ]

    errors = validate_report(payload, _INPUT_WITH_DIRECTION, "template", version="v3")

    assert errors == []


def test_v3_comparison_sentence_passes_when_base_and_target_in_different_sentence_still_fails():
    """같은 문장이 아니면 안 된다 — 두 문장에 나눠 쓰면 차이 값이 든 문장만으로는
    여전히 본래 값이 무엇인지 알 수 없다."""
    payload = _v3_valid_template_payload()
    payload["risks"] = [
        "녹지율은 {{green.ratio_pct}}이고 평균은 {{green.region_avg_pct}}입니다.",
        "차이는 {{green.diff_pp_abs}} 낮습니다.",
    ]

    errors = validate_report(payload, _INPUT_WITH_DIRECTION, "template", version="v3")

    assert len(errors) == 1
    assert "green.ratio_pct" in errors[0]
    assert "green.region_avg_pct" in errors[0]


_INPUT_WITH_GRAD_LEVEL = {
    **_INPUT,
    "crime": {"max_grad": 9, "max_grad_level": "고등급", "near_grad": 3, "near_grad_level": "고등급 아님"},
}


def test_v3_grad_level_placeholder_is_rejected():
    """*_grad_level은 *_direction과 같이 자리 표시로 못 쓴다(계획 승인 메시지 2026-12-08
    1번) — 그대로 끼우면 "고등급 아님으로 판단됩니다"처럼 어색해진다."""
    payload = _v3_valid_template_payload()
    payload["risks"] = ["반경 안 최고 등급은 {{crime.max_grad_level}}입니다."]

    errors = validate_report(payload, _INPUT_WITH_GRAD_LEVEL, "template", version="v3")

    assert len(errors) == 1
    assert "crime.max_grad_level" in errors[0]
    assert "자리 표시로 쓸 수 없습니다" in errors[0]


def test_v3_field_grade_evaluation_passes_when_no_contradicting_phrase():
    payload = _v3_valid_template_payload()
    payload["risks"] = ["반경 안 최고 등급은 {{crime.max_grad}}로 고등급입니다."]

    errors = validate_report(payload, _INPUT_WITH_GRAD_LEVEL, "template", version="v3")

    assert errors == []


def test_v3_field_grade_evaluation_fails_when_eval_phrase_in_different_sentence_of_same_field():
    """166047에서 실제로 빠져나간 경우를 재현 — 등급을 적은 문장과 스스로 평가하는 문장이
    나뉘어도, 같은 필드(risks[0])에 crime.* 자리 표시가 있으면 잡아야 한다."""
    payload = _v3_valid_template_payload()
    payload["risks"] = [
        "반경 안 최고 등급은 {{crime.max_grad}}이며 건물 50m 이내 최고 등급은 {{crime.near_grad}}입니다. "
        "밀도가 높은 곳이 포함되어 있으므로 주의가 필요합니다."
    ]
    input_not_high = {
        **_INPUT,
        "crime": {
            "max_grad": 7,
            "max_grad_level": "고등급 아님",
            "near_grad": 3,
            "near_grad_level": "고등급 아님",
        },
    }

    errors = validate_report(payload, input_not_high, "template", version="v3")

    assert len(errors) == 1
    assert "밀도가 높" in errors[0]
    assert "고등급 아님" in errors[0]


def test_v3_field_grade_evaluation_fails_when_high_grade_called_low_in_same_field():
    payload = _v3_valid_template_payload()
    payload["risks"] = [
        "반경 안 최고 등급은 {{crime.max_grad}}입니다. 다만 낮은 편이라 유의할 점은 적습니다."
    ]

    errors = validate_report(payload, _INPUT_WITH_GRAD_LEVEL, "template", version="v3")

    assert len(errors) == 1
    assert "낮은 편" in errors[0]


def test_v3_field_grade_evaluation_ignores_phrase_in_field_without_crime_keys():
    """crime.* 자리 표시가 없는 필드의 "낮다"(예: 녹지율 비교)는 건드리지 않는다."""
    payload = _v3_valid_template_payload()
    payload["risks"] = ["녹지율은 {{green.ratio_pct}}로 지역 평균보다 낮은 편입니다."]

    errors = validate_report(payload, _INPUT_WITH_GRAD_LEVEL, "template", version="v3")

    assert errors == []


def test_v3_crime_level_assertion_fails_when_high_grade_called_not_high():
    """실제 112947 리포트에서 나온 사실 오류를 재현한다 — max_grad=9는
    HIGH_GRAD_THRESHOLD(8등급) 이상이라 고등급인데 "고등급이 아니에요"라고 써도
    _field_grade_evaluation_errors의 "밀도가 높/낮"류 어구 목록만으론 안 잡혔다
    (계획 승인 메시지 2026-12-15 1번)."""
    payload = _v3_valid_template_payload()
    payload["risks"] = ["반경 안 최고 등급이 {{crime.max_grad}}로 고등급이 아니에요."]

    errors = validate_report(payload, _INPUT_WITH_GRAD_LEVEL, "template", version="v3")

    assert len(errors) == 1
    assert "고등급" in errors[0]


def test_v3_crime_level_assertion_fails_when_low_grade_called_high():
    payload = _v3_valid_template_payload()
    payload["risks"] = ["반경 안 최고 등급이 {{crime.near_grad}}로 고등급이에요."]  # 실제는 "고등급 아님"

    errors = validate_report(payload, _INPUT_WITH_GRAD_LEVEL, "template", version="v3")

    assert len(errors) == 1
    assert "고등급" in errors[0]


def test_v3_crime_level_assertion_uses_only_the_grade_referenced_in_this_sentence():
    """같은 문장에 max_grad·near_grad 등급이 섞여 있지 않으면, 이 문장이 쓰지 않은 쪽
    등급(여기서는 max_grad=9=고등급)을 기준으로 엉뚱하게 오탐하지 않는다 — near_grad=3은
    실제로 "고등급 아님"이 맞으므로 "고등급이 아니에요"라고 써도 통과해야 한다."""
    payload = _v3_valid_template_payload()
    payload["risks"] = ["건물 50m 이내 최고 등급이 {{crime.near_grad}}로 고등급이 아니에요."]

    errors = validate_report(payload, _INPUT_WITH_GRAD_LEVEL, "template", version="v3")

    assert errors == []


def test_forbidden_phrase_error_names_field_and_suggests_replacement():
    payload = _valid_template_payload()
    payload["living_view"] = "이 지역은 위험합니다."

    errors = validate_report(payload, _INPUT, "template")

    assert len(errors) == 1
    assert "living_view" in errors[0]
    assert "위험" in errors[0]
    assert "주의가 필요" in errors[0]


# ---- v4(계획 승인 메시지 2026-12-15): 해석 추가 + 근거 없는 판단 문구 검증기 ----


def _v4_valid_template_payload():
    """living_view·investment_view는 summary_3lines와 같은 문장을 쓰지 않는다(2026-12-15
    5차 2번 — 같은 문장이 여러 필드에 반복되면 실패한다)."""
    return {
        "summary_3lines": [
            "녹지율은 {{green.ratio_pct}}예요.",
            "거래는 {{trades.count}}예요.",
            "세 번째 문장이에요.",
        ],
        "living_view": "건물 특성상 녹지율이 {{green.ratio_pct}}로 나타나요.",
        "investment_view": "최근 거래 건수는 {{trades.count}}로 집계돼요.",
        "risks": [],
    }


def test_v4_valid_payload_passes():
    errors = validate_report(_v4_valid_template_payload(), _INPUT, "template", version="v4")

    assert errors == []


def test_v4_judgment_phrase_fails():
    """예전 점검에서 실제로 나온 근거 없는 종합 판정("실거주에 적합")을 재현한다. 금지어
    자체는 "적합"으로 바뀌었다(사용자 지시 2026-12-21 4번, 7차 — "아이 키우기에 적합한
    주변 환경"처럼 title에 쓴 "적합"도 결론처럼 읽혀 더 넓게 막는다)."""
    payload = _v4_valid_template_payload()
    payload["living_view"] = "녹지율은 {{green.ratio_pct}}로 실거주에 적합해요."

    errors = validate_report(payload, _INPUT, "template", version="v4")

    assert any("금지어 '적합'" in e for e in errors)


def test_v4_prediction_phrase_fails():
    payload = _v4_valid_template_payload()
    payload["investment_view"] = "거래는 {{trades.count}}예요. 앞으로 가격이 오를 것으로 보여요."

    errors = validate_report(payload, _INPUT, "template", version="v4")

    assert any("오를 것" in e for e in errors)


_INPUT_WITH_TREND = {
    **_INPUT,
    "trades": {
        "count": 87,
        "recent_window_avg_price_per_m2": 500.0,
        "prior_window_avg_price_per_m2": 450.0,
        "trend_diff_per_m2": 50.0,
        "trend_diff_pct": 11.1,
        "trend_direction": "상승",
    },
}


def test_v4_observed_trend_wording_does_not_false_positive():
    """"올랐어요"·"오르는 흐름이에요"처럼 이미 관측된 추세를 서술하는 문장은 예측 금지어로
    걸리지 않아야 한다(계획 승인 메시지 2026-12-15 1번)."""
    payload = _v4_valid_template_payload()
    payload["investment_view"] = (
        "최근 거래가는 {{trades.recent_window_avg_price_per_m2}}로 그 전 "
        "{{trades.prior_window_avg_price_per_m2}}보다 {{trades.trend_diff_per_m2}} 올랐어요."
    )

    errors = validate_report(payload, _INPUT_WITH_TREND, "template", version="v4")

    assert errors == []


def test_v4_observed_trend_wording_with_oreuneun_does_not_false_positive():
    payload = _v4_valid_template_payload()
    payload["investment_view"] = (
        "최근 거래가는 {{trades.recent_window_avg_price_per_m2}}로 그 전 "
        "{{trades.prior_window_avg_price_per_m2}}보다 {{trades.trend_diff_pct}} 오르는 흐름이에요."
    )

    errors = validate_report(payload, _INPUT_WITH_TREND, "template", version="v4")

    assert errors == []


def test_v4_trend_direction_contradiction_fails():
    payload = _v4_valid_template_payload()
    payload["investment_view"] = (
        "최근 거래가는 {{trades.recent_window_avg_price_per_m2}}로 그 전 "
        "{{trades.prior_window_avg_price_per_m2}}보다 {{trades.trend_diff_per_m2}} 떨어졌어요."
    )  # 실제는 "상승"

    errors = validate_report(payload, _INPUT_WITH_TREND, "template", version="v4")

    assert any("trades.trend_diff_per_m2" in e and "상승" in e for e in errors)


def test_v4_trend_comparison_sentence_fails_when_abs_value_alone_in_sentence():
    payload = _v4_valid_template_payload()
    payload["investment_view"] = "최근 거래가는 그 전보다 {{trades.trend_diff_per_m2}} 올랐어요."

    errors = validate_report(payload, _INPUT_WITH_TREND, "template", version="v4")

    assert any(
        "trades.recent_window_avg_price_per_m2" in e and "trades.prior_window_avg_price_per_m2" in e
        for e in errors
    )


def test_v4_interpretive_sentence_without_placeholder_fails_in_living_view():
    payload = _v4_valid_template_payload()
    payload["living_view"] = "녹지율은 {{green.ratio_pct}}예요. 그래서 살기에 무난해요."

    errors = validate_report(payload, _INPUT, "template", version="v4")

    assert any("living_view" in e and "자리 표시가 없습니다" in e for e in errors)


def test_v4_interpretive_sentence_without_placeholder_fails_in_investment_view():
    payload = _v4_valid_template_payload()
    payload["investment_view"] = "거래는 {{trades.count}}예요. 시세가 괜찮은 편이에요."

    errors = validate_report(payload, _INPUT, "template", version="v4")

    assert any("investment_view" in e and "자리 표시가 없습니다" in e for e in errors)


def test_v4_interpretive_check_does_not_apply_to_summary_or_risks():
    payload = _v4_valid_template_payload()
    payload["summary_3lines"][2] = "전반적으로 무난한 편이에요."
    payload["risks"] = ["주의할 점이 있는 편이에요."]

    errors = validate_report(payload, _INPUT, "template", version="v4")

    assert errors == []


def test_v4_no_data_boilerplate_in_hae_yo_style_is_exempt_from_placeholder_check():
    payload = _v4_valid_template_payload()
    payload["living_view"] = "제공된 데이터에는 이 정보가 없어요."

    errors = validate_report(payload, _INPUT, "template", version="v4")

    assert errors == []


def test_v4_no_data_boilerplate_in_formal_style_is_also_exempt_from_placeholder_check():
    """v3 문구("없습니다")가 섞여 나와도 상용구로 인정한다(v3 호환, 계획 승인 메시지
    2026-12-15)."""
    payload = _v4_valid_template_payload()
    payload["living_view"] = "제공된 데이터에는 이 정보가 없습니다."

    errors = validate_report(payload, _INPUT, "template", version="v4")

    assert errors == []


def _v4_valid_custom_payload():
    """두 문장으로 나눠, 서로 다른 주제(green·trades)가 한 문장에 섞이지 않게 한다
    (계획 승인 메시지 2026-12-16 1번 — 주제 혼합 금지)."""
    return {
        "title": "요약 제목",
        "answer": "녹지율은 {{green.ratio_pct}}예요. 거래는 {{trades.count}}예요.",
        "limitations": [],
    }


def test_v4_valid_custom_payload_passes():
    errors = validate_report(_v4_valid_custom_payload(), _INPUT, "custom", version="v4")

    assert errors == []


def test_v4_custom_answer_judgment_phrase_fails():
    payload = _v4_valid_custom_payload()
    payload["answer"] = "녹지율은 {{green.ratio_pct}}예요. 그래서 실거주에 적합해요."

    errors = validate_report(payload, _INPUT, "custom", version="v4")

    assert any("금지어 '적합'" in e for e in errors)


def test_v4_custom_title_judgment_phrase_fails():
    """'적합'은 title에도 적용된다(사용자 지시 2026-12-21 4번, 7차) — "아이 키우기에
    적합한 주변 환경"처럼 제목이 결론처럼 읽히는 사례를 막는다."""
    payload = _v4_valid_custom_payload()
    payload["title"] = "아이 키우기에 적합한 주변 환경"

    errors = validate_report(payload, _INPUT, "custom", version="v4")

    assert any("title" in e and "금지어 '적합'" in e for e in errors)


def test_v4_custom_answer_without_placeholder_fails_with_grounding_hint():
    payload = _v4_valid_custom_payload()
    payload["answer"] = "녹지율은 {{green.ratio_pct}}예요. 전반적으로 무난한 편이에요."

    errors = validate_report(payload, _INPUT, "custom", version="v4")

    assert any("answer" in e and "자리 표시가 없습니다" in e for e in errors)


def test_v4_custom_title_and_limitations_not_checked_for_placeholder():
    payload = _v4_valid_custom_payload()
    payload["title"] = "전반적으로 무난한 동네"
    payload["limitations"] = ["교통 정보는 제공되지 않아요."]

    errors = validate_report(payload, _INPUT, "custom", version="v4")

    assert errors == []


# ---- v4 품질 수정 4건(계획 승인 메시지 2026-12-15 5차) ----

_INPUT_WITH_CHANGE = {**_INPUT, "change": {"area_share_pct": 1.6}}


def test_v4_repeated_sentence_across_fields_no_longer_fails_validation():
    """investment_view 문장을 그대로 summary_3lines에도 복사해 붙인 실제 112947 리포트의
    사례(예전엔 5차 2번에서 검증 실패) — 기계적으로 고칠 수 있는 문제라 검증 실패 대신
    렌더 단계의 자동 교정(placeholders.drop_repeated_sentences)으로 옮겼다(계획 승인
    메시지 2026-12-17 1번). 공백·문장부호만 다른 경우도 마찬가지로 통과한다."""
    payload = _v4_valid_template_payload()
    payload["summary_3lines"][2] = "개발 징후 면적이 반경 전체 면적의 {{change.area_share_pct}}를 차지해요."
    payload["investment_view"] = "개발  징후 면적이 반경 전체 면적의 {{change.area_share_pct}}를  차지해요!"

    errors = validate_report(payload, _INPUT_WITH_CHANGE, "template", version="v4")

    assert errors == []


def test_v4_repeated_no_data_boilerplate_does_not_false_positive():
    """"정보 없음"은 여러 필드에 똑같이 나와도 당연하므로 반복 금지에서 예외다."""
    payload = _v4_valid_template_payload()
    payload["living_view"] = "정보 없음"
    payload["investment_view"] = "정보 없음"

    errors = validate_report(payload, _INPUT, "template", version="v4")

    assert errors == []


def test_v4_risks_no_concern_statement_fails():
    """"고등급이 아니에요"처럼 문제없다는 사실만 말하는 risks 문장은 실패한다(5차 3번)."""
    payload = _v4_valid_template_payload()
    payload["risks"] = ["건물 50m 이내 최고 등급이 {{crime.near_grad}}로 고등급이 아니에요."]

    errors = validate_report(payload, _INPUT_WITH_GRAD_LEVEL, "template", version="v4")

    assert any("risks[0]" in e and "문제없다" in e for e in errors)


def test_v4_risks_with_genuine_concern_passes():
    payload = _v4_valid_template_payload()
    payload["risks"] = ["반경 안 최고 등급이 {{crime.max_grad}}로 고등급이에요."]

    errors = validate_report(payload, _INPUT_WITH_GRAD_LEVEL, "template", version="v4")

    assert errors == []


def test_v4_risks_without_crime_keys_is_not_affected_by_no_concern_check():
    payload = _v4_valid_template_payload()
    payload["risks"] = ["개발 징후 면적이 반경 전체 면적의 {{change.area_share_pct}}를 차지해요."]

    errors = validate_report(payload, _INPUT_WITH_CHANGE, "template", version="v4")

    assert errors == []


def test_v4_hae_yo_ending_required_fails_for_formal_ending():
    """자리 표시 뒤 말끝이 해요체가 아니면(격식체가 섞이면) 재시도시킨다(5차 5번)."""
    payload = _v4_valid_template_payload()
    payload["summary_3lines"][2] = "세 번째 문장입니다."

    errors = validate_report(payload, _INPUT, "template", version="v4")

    assert any("summary_3lines[2]" in e and "해요체" in e for e in errors)


def test_v4_hae_yo_ending_required_fails_for_risks():
    payload = _v4_valid_template_payload()
    payload["risks"] = ["개발 징후 면적이 반경 전체 면적의 {{change.area_share_pct}}를 차지합니다."]

    errors = validate_report(payload, _INPUT_WITH_CHANGE, "template", version="v4")

    assert any("risks[0]" in e and "해요체" in e for e in errors)


def test_v4_custom_answer_hae_yo_ending_required_fails():
    payload = _v4_valid_custom_payload()
    payload["answer"] = "녹지율은 {{green.ratio_pct}}입니다."

    errors = validate_report(payload, _INPUT, "custom", version="v4")

    assert any("answer" in e and "해요체" in e for e in errors)


def test_v4_custom_title_hae_yo_ending_not_checked():
    """title·limitations은 해석 허용 필드가 아니라 해요체 검사 대상도 아니다."""
    payload = _v4_valid_custom_payload()
    payload["title"] = "전반적으로 무난한 동네입니다"
    payload["limitations"] = ["교통 정보는 제공되지 않습니다."]

    errors = validate_report(payload, _INPUT, "custom", version="v4")

    assert errors == []


# ---- v4 품질 수정 3건(계획 승인 메시지 2026-12-16 4차) ----


def test_v4_cross_topic_causal_link_fails_for_reported_sentence():
    """112947 living_view의 실제 사례 — 녹지율이 낮다는 설명 뒤 "~아,"로 바로 범죄 등급
    얘기를 이어, 녹지율 때문에 범죄 등급이 높은 것처럼 읽혔다(계획 승인 메시지 2026-12-16
    1번)."""
    payload = _v4_valid_template_payload()
    payload["living_view"] = (
        "녹지율이 {{green.ratio_pct}}로 낮아, 반경 안 최고 범죄 발생 밀도는 "
        "{{crime.max_grad}}로 고등급이에요."
    )

    errors = validate_report(payload, _INPUT_WITH_GRAD_LEVEL, "template", version="v4")

    assert any("living_view" in e and "green" in e and "crime" in e for e in errors)


def test_v4_cross_topic_causal_link_passes_when_split_into_separate_sentences():
    payload = _v4_valid_template_payload()
    payload["living_view"] = (
        "녹지율이 {{green.ratio_pct}}로 낮아요. 반경 안 최고 범죄 발생 밀도는 "
        "{{crime.max_grad}}로 고등급이에요."
    )

    errors = validate_report(payload, _INPUT_WITH_GRAD_LEVEL, "template", version="v4")

    assert errors == []


def test_v4_cross_topic_causal_link_does_not_flag_spec_as_a_topic():
    payload = _v4_valid_template_payload()
    payload["living_view"] = "{{spec.use}}이며 녹지율이 {{green.ratio_pct}}로 지역 평균보다 낮은 편이에요."
    input_with_spec = {**_INPUT_WITH_GRAD_LEVEL, "spec": {"use": "업무시설"}}

    errors = validate_report(payload, input_with_spec, "template", version="v4")

    assert errors == []


def test_v4_cross_topic_causal_link_check_does_not_apply_to_summary_or_risks():
    """해석 허용 필드(living_view·investment_view·answer)만 대상이다 — summary_3lines·
    risks는 사실 요약이라 이 검사가 적용되지 않는다."""
    payload = _v4_valid_template_payload()
    payload["risks"] = [
        "녹지율이 {{green.ratio_pct}}로 낮고, 반경 안 최고 범죄 발생 밀도는 "
        "{{crime.max_grad}}로 고등급이에요."
    ]

    errors = validate_report(payload, _INPUT_WITH_GRAD_LEVEL, "template", version="v4")

    assert errors == []


_INPUT_WITH_FLAT_TREND = {
    **_INPUT,
    "trades": {
        "count": 87,
        "recent_window_avg_price_per_m2": 212.8,
        "prior_window_avg_price_per_m2": 212.5,
        "trend_diff_per_m2": 0.3,
        "trend_diff_pct": 0.1,
        "trend_direction": "보합",
    },
}


def test_v4_trend_flat_direction_word_fails_for_reported_sentence():
    """112947 investment_view의 실제 사실 오류를 재현 — trend_direction은 "보합"인데
    "높아"를 써서 모순이지만, 기존 방향 일치 검사의 trades 낱말 목록(상승/하락 계열)에는
    "높/낮"이 없어 못 잡았다(계획 승인 메시지 2026-12-16 2번)."""
    payload = _v4_valid_template_payload()
    payload["investment_view"] = (
        "실거래 평균 가격이 최근 구간 {{trades.recent_window_avg_price_per_m2}}와 그 전 구간 "
        "{{trades.prior_window_avg_price_per_m2}}에 비해 {{trades.trend_diff_per_m2}} 높아, "
        "가격이 보합이에요."
    )

    errors = validate_report(payload, _INPUT_WITH_FLAT_TREND, "template", version="v4")

    assert any("보합" in e and "높" in e for e in errors)


def test_v4_trend_flat_direction_word_passes_when_wording_matches_prompt_example():
    payload = _v4_valid_template_payload()
    payload["investment_view"] = (
        "최근 구간 {{trades.recent_window_avg_price_per_m2}}과 그 전 구간 "
        "{{trades.prior_window_avg_price_per_m2}}이 거의 같아, 가격 변동이 거의 없는 흐름이에요."
    )

    errors = validate_report(payload, _INPUT_WITH_FLAT_TREND, "template", version="v4")

    assert errors == []


def test_v4_trend_up_direction_still_allows_high_word():
    """이번 수정은 보합 사례로 한정된다 — 상승 방향에서는 "높아"를 써도 그대로 통과한다
    (회귀 확인, 기존 _direction_consistency_errors의 "오르" 낱말로 이미 일관됨)."""
    payload = _v4_valid_template_payload()
    payload["investment_view"] = (
        "실거래 평균 가격이 최근 구간 {{trades.recent_window_avg_price_per_m2}}로 그 전 구간 "
        "{{trades.prior_window_avg_price_per_m2}}보다 {{trades.trend_diff_per_m2}} 높아, "
        "가격이 오르는 편이에요."
    )

    errors = validate_report(payload, _INPUT_WITH_TREND, "template", version="v4")

    assert errors == []


# ---- v5(design/plans/report-v5.md §7, 사용자 지시 2026-12-19) ----

_V5_INPUT = {
    "radius_m": 500,
    "spec": {"approval_date": "2009-11-20"},
    "green": {
        "ratio_pct": 19.4,
        "region_avg_pct": 69.7,
        "diff_pp": -50.3,
        "diff_pp_abs": 50.3,
        "diff_direction": "낮음",
        "yoy_diff_pp": -6.0,
        "yoy_diff_pp_abs": 6.0,
        "yoy_diff_direction": "감소",
    },
    "crime": {
        "max_grad": 9,
        "max_grad_level": "고등급",
        "near_grad": 9,
        "near_grad_level": "고등급",
        "flagged_area_m2": 1000.0,
        "high_share_pct": 12.0,
    },
    "trades": {
        "count": 10,
        "recent_window_avg_price_per_m2": 500.0,
        "prior_window_avg_price_per_m2": 450.0,
        "trend_diff_per_m2": 50.0,
        "trend_diff_pct": 11.1,
        "trend_direction": "상승",
        "volume_recent_count": 8,
        "volume_prior_count": 5,
        "volume_trend_diff_count": 3,
        "volume_trend_diff_pct": 60.0,
        "volume_trend_direction": "증가",
    },
    "change": {
        "total_area_m2": 100.0,
        "area_share_pct": 12.0,
        "nearest_distance_m": 50.0,
    },
    "interp": {
        "green_vs_region": {
            "text": (
                "녹지율이 {{green.ratio_pct}}로 지역 평균 {{green.region_avg_pct}}보다 "
                "{{green.diff_pp_abs}} 낮아요."
            ),
            "keys": ["green.ratio_pct", "green.region_avg_pct", "green.diff_pp_abs"],
        },
        "crime_high_share": {
            "text": "주의구간 중 고등급 구간이 차지하는 비중이 {{crime.high_share_pct}}예요.",
            "keys": ["crime.flagged_area_m2", "crime.high_share_pct"],
        },
        "trades_price_trend": {
            "text": (
                "실거래가가 최근 구간 {{trades.recent_window_avg_price_per_m2}}로 그 전 구간 "
                "{{trades.prior_window_avg_price_per_m2}}보다 {{trades.trend_diff_per_m2}} 올랐어요."
            ),
            "keys": [
                "trades.recent_window_avg_price_per_m2",
                "trades.prior_window_avg_price_per_m2",
                "trades.trend_diff_per_m2",
            ],
        },
        "change_share": {
            "text": "개발 징후 면적이 반경 전체 면적의 {{change.area_share_pct}}를 차지해요.",
            "keys": ["change.total_area_m2", "change.area_share_pct"],
        },
        "change_nearest": {
            "text": "가장 가까운 개발 징후 구역은 건물에서 {{change.nearest_distance_m}} 거리로 가까이 있어요.",
            "keys": ["change.nearest_distance_m"],
        },
        "risk_high_crime_grade": {
            "text": "건물 50m 이내 최고 등급이 {{crime.near_grad}}로 확인해 볼 만한 수준이에요.",
            "keys": ["crime.near_grad", "crime.near_grad_level"],
        },
    },
}


def _v5_valid_template_payload():
    return {
        "summary_3lines": [
            "녹지율은 {{green.ratio_pct}}예요.",
            "거래는 {{trades.count}}예요.",
            "개발 징후 면적은 {{change.total_area_m2}}예요.",
        ],
        "living_view": "녹지율은 {{green.ratio_pct}}예요. {{interp.green_vs_region}}",
        "investment_view": "거래는 {{trades.count}}예요. {{interp.trades_price_trend}}",
        "risks": ["{{interp.risk_high_crime_grade}}"],
    }


def test_v5_valid_template_payload_passes():
    errors = validate_report(_v5_valid_template_payload(), _V5_INPUT, "template", version="v5")

    assert errors == []


def test_v5_trend_half_months_constant_in_text_does_not_false_positive():
    """TREND_HALF_MONTHS(12, snapshot.py)는 실거래 추세를 "최근 12개월"처럼 설명할 때 본문에
    등장할 수 있는 서비스 고정 상수다(사용자 지시 2026-12-20 1번 — 112947·120441·60988에서
    모델이 이렇게 쓰다 "본문에 숫자 '12'" 실패가 났다)."""
    payload = _v5_valid_template_payload()
    payload["investment_view"] = "최근 12개월 거래는 {{trades.count}}예요. {{interp.trades_price_trend}}"

    errors = validate_report(payload, _V5_INPUT, "template", version="v5")

    assert errors == []


_V5_BANNED_INTERP_ONLY_KEYS = [
    "green.diff_pp",
    "green.diff_pp_abs",
    "green.yoy_diff_pp",
    "green.yoy_diff_pp_abs",
    "trades.trend_diff_per_m2",
    "trades.trend_diff_pct",
    "trades.volume_trend_diff_count",
    "trades.volume_trend_diff_pct",
]


@pytest.mark.parametrize("key", _V5_BANNED_INTERP_ONLY_KEYS)
def test_v5_interp_only_key_is_rejected_as_direct_placeholder(key):
    """leaf.endswith 접미사가 아니라 명시적 키 집합으로 막는다(사용자 지시 2026-12-19
    1번) — 8개 키 전부 개별로 막히는지 확인한다."""
    payload = _v5_valid_template_payload()
    payload["living_view"] = "녹지율은 {{green.ratio_pct}}예요. {{" + key + "}}예요."

    errors = validate_report(payload, _V5_INPUT, "template", version="v5")

    assert any(key in e and "interp 조각 안에서만" in e for e in errors)


@pytest.mark.parametrize(
    "key", ["green.ratio_pct", "green.region_avg_pct", "change.area_share_pct", "trades.volume_recent_count"]
)
def test_v5_similar_but_not_banned_key_is_allowed(key):
    """leaf가 비슷하게 생긴 키(예: green.ratio_pct)는 접미사 매치처럼 잘못 걸리지 않아야
    한다."""
    payload = _v5_valid_template_payload()
    payload["living_view"] = "{{" + key + "}}을 그대로 썼어요. {{interp.green_vs_region}}"

    errors = validate_report(payload, _V5_INPUT, "template", version="v5")

    assert not any("interp 조각 안에서만" in e for e in errors)


def test_v5_fragment_standalone_adjacent_tokens_passes():
    """조각 토큰 두 개를 공백만 두고 이어 쓰는 것은 허용한다(사용자 지시 2026-12-19
    2번) — 조각 자신의 마침표가 각 조각 text 안에 있어 원문엔 마침표가 없어도 된다."""
    payload = _v5_valid_template_payload()
    payload["living_view"] = "{{interp.green_vs_region}} {{interp.crime_high_share}}"

    errors = validate_report(payload, _V5_INPUT, "template", version="v5")

    assert errors == []


def test_v5_fragment_with_text_before_fails():
    payload = _v5_valid_template_payload()
    payload["living_view"] = "참고로 {{interp.green_vs_region}}"

    errors = validate_report(payload, _V5_INPUT, "template", version="v5")

    assert any("앞뒤에 다른 말이" in e for e in errors)


def test_v5_fragment_with_text_glued_after_fails():
    """토큰 바로 뒤에 공백 없이 말이 붙으면(토큰을 문장 일부 단어처럼 쓴 것) 여전히
    실패한다(사용자 지시 2026-12-20 2번, 5차 — 단독 문장 검사 오탐 수정은 토큰 뒤에
    "공백"이 있을 때만 문장을 나눈다)."""
    payload = _v5_valid_template_payload()
    payload["living_view"] = "{{interp.green_vs_region}}은 그렇다는 뜻이에요."

    errors = validate_report(payload, _V5_INPUT, "template", version="v5")

    assert any("앞뒤에 다른 말이" in e for e in errors)


def test_v5_fragment_followed_by_space_and_new_sentence_passes():
    """토큰 뒤에 공백만 두고 새 문장을 그대로 이어 쓰면(마침표 생략) 그 토큰 끝도 문장
    경계로 봐서, 뒤 문장이 평범한 사실 문장이면 통과한다(445 반복2, 사용자 지시
    2026-12-20 2번, 5차 — 조각 자신의 글은 이미 마침표로 끝나 있다는 전제)."""
    payload = _v5_valid_template_payload()
    payload["living_view"] = (
        "{{interp.green_vs_region}} 건물 50m 이내 최고 등급은 {{crime.near_grad}}예요."
    )

    errors = validate_report(payload, _V5_INPUT, "template", version="v5")

    assert errors == []


def test_v5_fragment_not_allowed_for_field_fails():
    """조각마다 쓸 필드를 하나로 정했다(사용자 지시 2026-12-19 3번) — investment_view
    전용 조각(change_share)을 living_view에 쓰면 실패한다."""
    payload = _v5_valid_template_payload()
    payload["living_view"] = "녹지율은 {{green.ratio_pct}}예요. {{interp.change_share}}"

    errors = validate_report(payload, _V5_INPUT, "template", version="v5")

    assert any("change_share" in e and "쓸 수 없는 조각" in e for e in errors)


def test_v5_min_one_fragment_fails_when_usable_fragment_unused():
    payload = _v5_valid_template_payload()
    payload["living_view"] = "녹지율은 {{green.ratio_pct}}예요."

    errors = validate_report(payload, _V5_INPUT, "template", version="v5")

    assert any("living_view" in e and "하나도 안 썼습니다" in e for e in errors)


def test_v5_min_one_fragment_not_required_when_no_fragment_available_for_field():
    """실거래가 없는 건물처럼, 그 필드가 쓸 수 있는 조각이 이 건물엔 하나도 없으면
    최소 1개 요구 자체가 성립하지 않는다(사용자 지시 2026-12-19 3번 — 같은 조각이 두
    필드 모두의 유일한 선택지가 되는 문제를 필드 분리로 없앴으므로, 이제는 그 필드에 쓸
    조각이 이 건물에 아예 없을 때만 면제된다)."""
    payload = _v5_valid_template_payload()
    payload["living_view"] = "녹지율은 {{green.ratio_pct}}예요."
    payload["investment_view"] = "거래는 {{trades.count}}예요. {{interp.trades_price_trend}}"
    payload["risks"] = []
    sparse_input = {**_V5_INPUT, "interp": {"trades_price_trend": _V5_INPUT["interp"]["trades_price_trend"]}}

    errors = validate_report(payload, sparse_input, "template", version="v5")

    assert errors == []


# ---- v5(사용자 지시 2026-12-20 3번, 5차) — risks는 더 이상 모델이 쓰는 필드가 아니다.
# validate_report가 risks에는 허용 조각·최소 1개·단독 문장 검사를 걸지 않는지 본다(실제
# risks 내용은 generation.py의 placeholders.backfill_risks가 채운다) ----


def test_v5_risks_is_not_checked_for_disallowed_fragment():
    """risks에 다른 필드 전용 조각(change_share)을 써도 "허용 조각" 검사는 risks를 더
    이상 안 봐서 실패하지 않는다."""
    payload = _v5_valid_template_payload()
    payload["risks"] = ["{{interp.change_share}}"]

    errors = validate_report(payload, _V5_INPUT, "template", version="v5")

    assert not any("risks" in e and "쓸 수 없는 조각" in e for e in errors)


def test_v5_risks_is_not_checked_for_min_one_fragment():
    """risks를 빈 배열로 둬도(모델이 쓰지 않는 게 정상이므로) "최소 1개" 검사가 risks에는
    더 이상 안 걸린다."""
    payload = _v5_valid_template_payload()
    payload["risks"] = []

    errors = validate_report(payload, _V5_INPUT, "template", version="v5")

    assert not any("risks" in e and "하나도 안 썼습니다" in e for e in errors)


def test_v5_risks_is_not_checked_for_fragment_standalone():
    """risks 줄에 조각 토큰 앞뒤로 다른 말이 붙어도 "단독 문장" 검사가 risks에는 더 이상
    걸리지 않는다(백엔드가 risks를 통째로 다시 채우므로 모델이 뭘 썼든 상관없다)."""
    payload = _v5_valid_template_payload()
    payload["risks"] = ["참고로 {{interp.risk_high_crime_grade}} 확인하세요."]

    errors = validate_report(payload, _V5_INPUT, "template", version="v5")

    assert not any("risks" in e and "앞뒤에 다른 말이" in e for e in errors)


def test_v5_judgment_vocabulary_in_direct_sentence_fails():
    payload = _v5_valid_template_payload()
    payload["living_view"] = (
        "녹지율이 {{green.ratio_pct}}로 지역 평균보다 낮아요. {{interp.green_vs_region}}"
    )

    errors = validate_report(payload, _V5_INPUT, "template", version="v5")

    assert any("비교·판단 표현" in e for e in errors)


def test_v5_judgment_vocabulary_in_summary_gives_side_by_side_retry_hint():
    """summary_3lines는 조각을 못 쓰는 필드라(ALLOWED_FRAGMENTS_BY_FIELD가 빈 set) 일반
    안내("조각으로만 말해라")가 쓸모없다 — 요약 전용 재시도 안내로 "두 값을 나란히 적되
    견주지 마라"는 구체적 예문을 준다(사용자 지시 2026-12-20 4번)."""
    payload = _v5_valid_template_payload()
    payload["summary_3lines"][0] = "녹지율이 {{green.ratio_pct}}로 지역 평균보다 낮아요."

    errors = validate_report(payload, _V5_INPUT, "template", version="v5")

    assert any(
        "요약(summary_3lines)" in e and "나란히" in e and "견주지 마라" in e for e in errors
    )
    assert not any("{{interp.*}} 조각으로만 말하고" in e for e in errors if "summary_3lines" in e)


@pytest.mark.parametrize(
    "direct_sentence",
    [
        "실거래가가 그 전과 거의 같아요.",
        "실거래가가 내렸어요.",
        "실거래가가 상승했어요.",
        "거래 건수가 줄었어요.",
        "거래 건수가 늘어 활발해요.",
    ],
)
def test_v5_trend_judgment_words_in_direct_sentence_fail(direct_sentence):
    """오르내림 표현(사용자 지시 2026-12-21 2번, 7차) — trades_price_trend·
    trades_volume_trend 조각이 이미 말하는 추세를 모델이 직접 또 쓰면 실패한다(81527
    "최근 시세 흐름" 사례: 모델이 조각 앞에 "실거래가가 내렸어요."를 직접 썼다)."""
    payload = _v5_valid_template_payload()
    payload["investment_view"] = f"{direct_sentence} {{{{interp.trades_price_trend}}}}"

    errors = validate_report(payload, _V5_INPUT, "template", version="v5")

    assert any("비교·판단 표현" in e for e in errors)


def test_v5_trend_judgment_words_inside_fragment_token_do_not_fail():
    """조각 자신의 문구(예: trades_price_trend의 "올랐어요")는 검증 시점엔 아직
    {{interp.이름}} 토큰이라 이 검사와 안 부딪힌다 — 기존 유효 payload가 그대로 통과하는지
    확인한다."""
    errors = validate_report(_v5_valid_template_payload(), _V5_INPUT, "template", version="v5")

    assert errors == []


def test_v5_cross_topic_causal_link_fails_for_direct_sentence():
    payload = _v5_valid_template_payload()
    payload["living_view"] = (
        "녹지율이 {{green.ratio_pct}}이고 범죄 등급은 {{crime.max_grad}}예요. "
        "{{interp.green_vs_region}}"
    )

    errors = validate_report(payload, _V5_INPUT, "template", version="v5")

    assert any("green" in e and "crime" in e for e in errors)


def _v5_valid_custom_payload():
    return {
        "title": "녹지·범죄 요약",
        "answer": "녹지율은 {{green.ratio_pct}}예요. {{interp.green_vs_region}}",
        "limitations": [],
    }


def test_v5_valid_custom_payload_passes():
    errors = validate_report(_v5_valid_custom_payload(), _V5_INPUT, "custom", version="v5")

    assert errors == []


def test_v5_custom_answer_allows_any_fragment():
    """custom answer는 제약 없음(전부 허용) — investment_view 전용 조각도 된다(사용자
    지시 2026-12-19 3번)."""
    payload = _v5_valid_custom_payload()
    payload["answer"] = "거래는 {{trades.count}}예요. {{interp.trades_price_trend}}"

    errors = validate_report(payload, _V5_INPUT, "custom", version="v5")

    assert errors == []


def test_v5_custom_title_rejects_fragment():
    payload = _v5_valid_custom_payload()
    payload["title"] = "{{interp.green_vs_region}}"

    errors = validate_report(payload, _V5_INPUT, "custom", version="v5")

    assert any("title" in e and "쓸 수 없는 조각" in e for e in errors)


def test_v5_custom_answer_is_not_checked_for_min_one_fragment():
    """질문형(custom)의 answer는 최소 1개 조각 검사를 끈다(사용자 지시 2026-12-21 3번,
    7차) — 쓸 수 있는 조각이 있어도(green_vs_region) 질문과 무관하면 안 써도 실패하지
    않는다(81527 "최근 시세 흐름" 질문에 change_nearest가 억지로 붙은 사례)."""
    payload = _v5_valid_custom_payload()
    payload["answer"] = "녹지율은 {{green.ratio_pct}}예요."

    errors = validate_report(payload, _V5_INPUT, "custom", version="v5")

    assert errors == []


def test_v5_custom_limitations_rejects_haeyo_violation():
    """limitations도 v5는 해요체 검사 대상이다(사용자 지시 2026-12-24 2번, 8차) —
    "제공된 데이터에는 실거래 시세 정보가 없습니다"처럼 합쇼체가 나오면 실패한다."""
    payload = _v5_valid_custom_payload()
    payload["limitations"] = ["제공된 데이터에는 실거래 시세 정보가 없습니다."]

    errors = validate_report(payload, _V5_INPUT, "custom", version="v5")

    assert any("limitations" in e and "해요체" in e for e in errors)


def test_v5_custom_limitations_passes_haeyo_ending():
    payload = _v5_valid_custom_payload()
    payload["limitations"] = ["제공된 데이터에는 실거래 시세 정보가 없어요."]

    errors = validate_report(payload, _V5_INPUT, "custom", version="v5")

    assert errors == []


def test_v4_custom_limitations_not_checked_for_haeyo():
    """v4는 limitations를 해요체 검사 대상으로 넓히지 않는다(2026-12-15 5번에서 정한
    범위 그대로) — 합쇼체를 써도 이 검사로는 실패하지 않는다."""
    payload = _v4_valid_custom_payload()
    payload["limitations"] = ["제공된 데이터에는 실거래 시세 정보가 없습니다."]

    errors = validate_report(payload, _INPUT, "custom", version="v4")

    assert not any("limitations" in e and "해요체" in e for e in errors)


# ---- v5(사용자 지시 2026-12-20 1번) — 프롬프트에 되살린 주제별 "비교·판단 없는 사실
# 문장" 본보기가 금지어·비교·판단 검사에 걸리지 않는지 확인한다. 이 문자열은
# backend/prompts/report_template_v5.txt·report_custom_v5.txt에 있는 예문과 같은 내용이다
# — 프롬프트 문구를 바꾸면 이 테스트도 같이 확인한다. ----

_FACT_EXAMPLE_INPUT = {
    "radius_m": 500,
    "spec": {"total_floor_area_m2": 12345.6, "far_pct": 250.0, "bcr_pct": 60.0},
    "green": {"ratio_pct": 23.4, "region_avg_pct": 30.1},
    "crime": {"max_grad": 7},
    "trades": {"latest_ym": "2026-05", "latest_median_price_per_m2": 812.3, "latest_count": 3},
    "change": {"total_area_m2": 120.0, "area_share_pct": 12.5},
}

_SPEC_FACT_EXAMPLE = (
    "이 건물의 연면적은 {{spec.total_floor_area_m2}}, 용적률은 {{spec.far_pct}}, "
    "건폐율은 {{spec.bcr_pct}}예요."
)
_GREEN_FACT_EXAMPLE = "반경 {{radius_m}} 안 녹지율은 {{green.ratio_pct}}, 지역 평균은 {{green.region_avg_pct}}예요."
_CRIME_FACT_EXAMPLE = "반경 {{radius_m}} 안 최근 1년 범죄 발생 밀도 최고 등급은 {{crime.max_grad}}예요."
_TRADES_FACT_EXAMPLE = (
    "최근 거래가 있던 달({{trades.latest_ym}}) 실거래가 중앙값은 "
    "{{trades.latest_median_price_per_m2}}, 거래 건수는 {{trades.latest_count}}예요."
)
_CHANGE_FACT_EXAMPLE = "개발 징후 면적은 {{change.total_area_m2}}로, 반경 전체 면적의 {{change.area_share_pct}}를 차지해요."


def test_v5_prompt_fact_examples_pass_validation():
    payload = {
        "summary_3lines": [_SPEC_FACT_EXAMPLE, _TRADES_FACT_EXAMPLE, _CHANGE_FACT_EXAMPLE],
        "living_view": _GREEN_FACT_EXAMPLE + " " + _CRIME_FACT_EXAMPLE,
        "investment_view": "정보 없음",
        "risks": [],
    }

    errors = validate_report(payload, _FACT_EXAMPLE_INPUT, "template", version="v5")

    assert errors == []


# ---- v5(사용자 지시 2026-12-24, 12차) — trades.latest_median_price_per_m2·
# trades.latest_count를 쓴 문장에는 trades.latest_ym도 같이 있어야 한다. 59번 리포트
# 투자 관점에서 "실거래가 중앙값은 307.1만원/㎡예요. 거래 건수는 3건이에요."가 바로 뒤
# "최근 12개월 48건"과 모순처럼 읽혔다 ----


def _latest_trade_test_payload(investment_view: str) -> dict:
    return {
        "summary_3lines": [_SPEC_FACT_EXAMPLE, _GREEN_FACT_EXAMPLE, _CHANGE_FACT_EXAMPLE],
        "living_view": "정보 없음",
        "investment_view": investment_view,
        "risks": [],
    }


def test_v5_latest_trade_value_without_ym_fails():
    """59번 리포트 재현 — 중앙값·건수를 각각 다른 문장에 쓰면서 trades.latest_ym을
    한 번도 안 쓰면 실패한다."""
    payload = _latest_trade_test_payload(
        "실거래가 중앙값은 {{trades.latest_median_price_per_m2}}예요. "
        "거래 건수는 {{trades.latest_count}}예요."
    )

    errors = validate_report(payload, _FACT_EXAMPLE_INPUT, "template", version="v5")

    assert len(errors) == 2
    for error in errors:
        assert "'{{trades.latest_ym}}'가 없습니다" in error
        assert "최근 거래월 값은 그 달({{trades.latest_ym}})을 함께 써라" in error


def test_v5_latest_trade_value_with_ym_in_same_sentence_passes():
    payload = _latest_trade_test_payload(
        "{{trades.latest_ym}} 실거래가 중앙값은 {{trades.latest_median_price_per_m2}}예요."
    )

    errors = validate_report(payload, _FACT_EXAMPLE_INPUT, "template", version="v5")

    assert errors == []


def test_v5_latest_trade_value_with_ym_repeated_in_each_sentence_passes():
    payload = _latest_trade_test_payload(
        "{{trades.latest_ym}} 실거래가 중앙값은 {{trades.latest_median_price_per_m2}}예요. "
        "{{trades.latest_ym}} 거래 건수는 {{trades.latest_count}}예요."
    )

    errors = validate_report(payload, _FACT_EXAMPLE_INPUT, "template", version="v5")

    assert errors == []


def test_v4_latest_trade_value_without_ym_not_checked():
    """이 검사는 v5 전용이다 — v4는 trades.latest_ym 동반 여부를 보지 않는다."""
    payload = _v4_valid_template_payload()
    payload["investment_view"] = "실거래가 중앙값은 {{trades.latest_median_price_per_m2}}예요."
    input_with_price = {**_INPUT, "trades": {**_INPUT["trades"], "latest_median_price_per_m2": 307.1}}

    errors = validate_report(payload, input_with_price, "template", version="v4")

    assert errors == []
