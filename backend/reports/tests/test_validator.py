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


def test_v3_symbol_unit_duplicated_after_placeholder_is_not_a_validation_error():
    """"㎡" 같은 기호 단위는 재시도로 풀지 않고 렌더러가 조용히 지운다(계획 승인 메시지
    2026-12-08 1번) — 검증기는 실패시키지 않아야 한다."""
    payload = _v3_valid_template_payload()
    payload["risks"] = ["개발 징후 면적은 {{change.total_area_m2}}㎡입니다."]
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


def test_forbidden_phrase_error_names_field_and_suggests_replacement():
    payload = _valid_template_payload()
    payload["living_view"] = "이 지역은 위험합니다."

    errors = validate_report(payload, _INPUT, "template")

    assert len(errors) == 1
    assert "living_view" in errors[0]
    assert "위험" in errors[0]
    assert "주의가 필요" in errors[0]
