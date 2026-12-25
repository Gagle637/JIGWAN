import pytest

from reports import placeholders


def test_format_value_price_per_m2_uses_10k_won_unit():
    # price가 "만원" 단위(publicdata/models.py)라 median_price_per_m2도 만원/㎡다.
    assert placeholders.format_value("trades.latest_median_price_per_m2", 812.3) == "812.3만원/㎡"
    assert placeholders.format_value("trades.monthly.median_price_per_m2", 4523.0) == "4,523.0만원/㎡"


def test_format_value_pct_and_pp():
    assert placeholders.format_value("green.ratio_pct", 23.4) == "23.4%"
    assert placeholders.format_value("green.diff_pp_abs", 12.7) == "12.7%p"


def test_format_value_area_m2_strips_trailing_zero_and_adds_comma():
    assert placeholders.format_value("change.total_area_m2", 41200.0) == "41,200㎡"
    assert placeholders.format_value("change.total_area_m2", 14811.4) == "14,811.4㎡"


def test_format_value_distance_m():
    assert placeholders.format_value("change.largest_distance_m", 120.0) == "120m"
    assert placeholders.format_value("radius_m", 500) == "500m"


def test_format_value_grad_years_count():
    assert placeholders.format_value("crime.max_grad", 7) == "7등급"
    assert placeholders.format_value("spec.age_years", 15) == "15년"
    assert placeholders.format_value("trades.count", 87) == "87건"


def test_format_value_string_passes_through():
    assert placeholders.format_value("green.diff_direction", "낮음") == "낮음"


def test_extract_keys_dedups_preserving_order():
    text = "{{green.ratio_pct}}와 {{trades.count}}와 {{green.ratio_pct}}"

    assert placeholders.extract_keys(text) == ["green.ratio_pct", "trades.count"]


def test_has_list_index_detects_numeric_segment():
    assert placeholders.has_list_index("trades.monthly.0.count") is True
    assert placeholders.has_list_index("trades.latest_count") is False


def test_render_text_substitutes_formatted_values():
    text = "녹지율은 {{green.ratio_pct}}이고 거래는 {{trades.count}}입니다."
    input_snapshot = {"green": {"ratio_pct": 23.4}, "trades": {"count": 87}}

    assert placeholders.render_text(text, input_snapshot) == "녹지율은 23.4%이고 거래는 87건입니다."


def test_render_text_drops_duplicated_unit_symbol():
    """기호 단위 중복은 검증 실패로 돌려보내지 않고 render_text가 조용히 지운다(계획 승인
    메시지 2026-12-17 1번 — "만 원/㎡"처럼 공백이 섞인 중복까지 포함해 여기서 처리하는
    쪽으로 되살렸다)."""
    text = "면적은 {{change.total_area_m2}}㎡이며 거리는 {{change.largest_distance_m}}m입니다."
    input_snapshot = {"change": {"total_area_m2": 31732.3, "largest_distance_m": 138.8}}

    result = placeholders.render_text(text, input_snapshot)

    assert result == "면적은 31,732.3㎡이며 거리는 138.8m입니다."


def test_render_text_drops_duplicated_unit_symbol_with_whitespace_mixed_in():
    """"307.1만원/㎡만 원/㎡"처럼 단위 글자 사이에 공백이 끼어도 지운다(실제 v4 리포트에서
    발견된 사례, 계획 승인 메시지 2026-12-17 1번)."""
    text = "실거래가 중앙값은 {{trades.latest_median_price_per_m2}}만 원/㎡입니다."
    input_snapshot = {"trades": {"latest_median_price_per_m2": 307.1}}

    result = placeholders.render_text(text, input_snapshot)

    assert result == "실거래가 중앙값은 307.1만원/㎡입니다."


def test_render_text_does_not_drop_unrelated_trailing_text():
    text = "녹지율은 {{green.ratio_pct}}입니다."
    input_snapshot = {"green": {"ratio_pct": 23.4}}

    assert placeholders.render_text(text, input_snapshot) == "녹지율은 23.4%입니다."


def test_render_text_fixes_particle_for_batchim_requiring_consonant_unit():
    text = "최대 등급은 {{crime.max_grad}}로 나타났습니다."
    input_snapshot = {"crime": {"max_grad": 7}}

    assert placeholders.render_text(text, input_snapshot) == "최대 등급은 7등급으로 나타났습니다."


def test_render_text_fixes_particle_for_no_batchim_symbol_unit():
    text = "녹지율은 {{green.ratio_pct}}으로 나타났습니다."
    input_snapshot = {"green": {"ratio_pct": 61.2}}

    assert placeholders.render_text(text, input_snapshot) == "녹지율은 61.2%로 나타났습니다."


def test_render_text_keeps_ro_for_rieul_batchim_unit():
    text = "집계 기간은 {{trades.months}}으로 계산됩니다."
    input_snapshot = {"trades": {"months": 24}}

    assert placeholders.render_text(text, input_snapshot) == "집계 기간은 24개월로 계산됩니다."


def test_render_text_adds_i_for_copula_particle_with_batchim():
    text = "거래는 {{trades.count}}며 조사되었습니다."
    input_snapshot = {"trades": {"count": 3}}

    assert placeholders.render_text(text, input_snapshot) == "거래는 3건이며 조사되었습니다."


def test_render_text_keeps_full_copula_particle_without_batchim():
    """"이며"는 받침이 없어도 틀리지 않으므로 짧은 형태로 줄이지 않는다."""
    text = "실거래가는 {{trades.latest_median_price_per_m2}}이며 안정적입니다."
    input_snapshot = {"trades": {"latest_median_price_per_m2": 262.4}}

    result = placeholders.render_text(text, input_snapshot)

    assert result == "실거래가는 262.4만원/㎡이며 안정적입니다."


def test_render_text_fixes_particle_eun_neun_for_no_batchim_latin_unit():
    text = "반경은 {{radius_m}}은 넓은 편입니다."
    input_snapshot = {"radius_m": 500}

    assert placeholders.render_text(text, input_snapshot) == "반경은 500m는 넓은 편입니다."


def test_render_text_fixes_particle_i_ga_and_wa_gwa():
    text = "면적{{change.total_area_m2}}이 있고, 등급{{crime.max_grad}}와 함께입니다."
    input_snapshot = {"change": {"total_area_m2": 41200.0}, "crime": {"max_grad": 7}}

    result = placeholders.render_text(text, input_snapshot)

    assert result == "면적41,200㎡가 있고, 등급7등급과 함께입니다."


def test_render_text_adds_i_for_hae_yo_copula_with_batchim():
    """"등급"은 받침이 있어 "예요"만으로는 안 맞는다("7등급예요") — "이에요"로 고친다
    (계획 승인 메시지 2026-12-15 3번)."""
    text = "최대 등급은 {{crime.max_grad}}예요."
    input_snapshot = {"crime": {"max_grad": 7}}

    assert placeholders.render_text(text, input_snapshot) == "최대 등급은 7등급이에요."


def test_render_text_keeps_full_hae_yo_copula_without_batchim():
    text = "반경은 {{radius_m}}이에요."
    input_snapshot = {"radius_m": 500}

    assert placeholders.render_text(text, input_snapshot) == "반경은 500m이에요."


def test_render_text_adds_i_for_past_hae_yo_copula_with_batchim():
    """"보합"도 받침이 있어 "였어요"만으로는 안 맞는다 — "이었어요"로 고친다."""
    text = "가격 변동은 {{trades.trend_direction}}였어요."
    input_snapshot = {"trades": {"trend_direction": "보합"}}

    assert placeholders.render_text(text, input_snapshot) == "가격 변동은 보합이었어요."


def test_render_text_keeps_full_past_hae_yo_copula_without_batchim():
    text = "가격 변동은 {{trades.trend_direction}}이었어요."
    input_snapshot = {"trades": {"trend_direction": "하락"}}

    assert placeholders.render_text(text, input_snapshot) == "가격 변동은 하락이었어요."


def test_render_text_does_not_mistake_connective_eogo_for_particle_i():
    """"이고"(연결 어미)가 "이"(이/가 조사)로 시작한다고 "가고"로 잘못 고치면 안 된다."""
    text = "녹지율은 {{green.ratio_pct}}이고 거래는 {{trades.count}}입니다."
    input_snapshot = {"green": {"ratio_pct": 23.4}, "trades": {"count": 87}}

    assert placeholders.render_text(text, input_snapshot) == "녹지율은 23.4%이고 거래는 87건입니다."


def test_render_text_fixes_eyo_misuse_to_yeyo_without_batchim():
    """"에요"는 받침 유무와 상관없이 항상 틀린 표기다 — 받침 없는 값(㎡로 끝나 받침 없는
    소리로 판정됨) 뒤라면 "예요"로 고친다(계획 승인 메시지 2026-12-16 3번)."""
    text = "실거래가는 {{trades.latest_median_price_per_m2}}에요."
    input_snapshot = {"trades": {"latest_median_price_per_m2": 262.4}}

    assert placeholders.render_text(text, input_snapshot) == "실거래가는 262.4만원/㎡예요."


def test_render_text_fixes_eyo_misuse_to_ieyo_with_batchim():
    text = "최대 등급은 {{crime.max_grad}}에요."
    input_snapshot = {"crime": {"max_grad": 9}}

    assert placeholders.render_text(text, input_snapshot) == "최대 등급은 9등급이에요."


# ---- v5(사용자 지시 2026-12-20 3번) — "157509 요약이 '7등급예요'로 렌더됐다"는 보고를
# 조사했다: render_text·_fix_particle을 직접 호출해도, 저장된 3차 실험 결과
# (design/plans/report-v5-experiment.md)를 다시 확인해도 "등급예요"(이 빠짐) 형태는
# 어디에도 없었다 — 이 세션의 채팅 보고에 적힌 "7등급예요"는 실제 렌더 결과를 손으로
# 옮겨 적다 생긴 오타였다. 그래도 1·7·8등급(받침 있음, 7·8은 ㄹ받침 아님)과 9등급
# (기존 테스트가 이미 덮음)에 걸쳐 조사 조합을 폭넓게 확인해 둔다. ----
@pytest.mark.parametrize("grad", [1, 7, 8, 9])
@pytest.mark.parametrize(
    "template,expected_suffix",
    [
        ("최대 등급은 {{crime.max_grad}}예요.", "이에요."),
        ("최대 등급은 {{crime.max_grad}}이에요.", "이에요."),
        ("최대 등급은 {{crime.max_grad}}로 올라요.", "으로 올라요."),
        ("최대 등급은 {{crime.max_grad}}는 높아요.", "은 높아요."),
        ("최대 등급은 {{crime.max_grad}}가 나와요.", "이 나와요."),
    ],
)
def test_render_text_particle_combinations_for_grad_with_batchim(grad, template, expected_suffix):
    input_snapshot = {"crime": {"max_grad": grad}}

    result = placeholders.render_text(template, input_snapshot)

    assert result == f"최대 등급은 {grad}등급{expected_suffix}"


def test_render_text_fixes_particle_after_parenthetical_using_placeholder_batchim():
    """81527의 실제 문장("9등급(반경 전체)와 8등급(건물 50m 이내)로") — 괄호 설명이
    자리 표시와 조사 사이에 끼어도, 괄호 앞 값의 받침으로 조사를 고친다(계획 승인 메시지
    2026-12-16 3번). 괄호 안 글자는 그대로 둔다."""
    text = (
        "최근 1년 범죄 발생 밀도는 {{crime.max_grad}}(반경 전체)와 "
        "{{crime.near_grad}}(건물 50m 이내)로 고등급이에요."
    )
    input_snapshot = {"crime": {"max_grad": 9, "near_grad": 8}}

    result = placeholders.render_text(text, input_snapshot)

    assert result == (
        "최근 1년 범죄 발생 밀도는 9등급(반경 전체)과 8등급(건물 50m 이내)으로 고등급이에요."
    )


def test_glossary_text_includes_keys_prone_to_misreading():
    text = placeholders.glossary_text()

    assert "- crime.near_grad:" in text
    assert "50m" in text
    assert "- crime.max_grad:" in text
    assert "- green.diff_pp_abs:" in text
    assert "- crime.max_grad_level:" in text
    assert "- crime.near_grad_level:" in text


def test_grade_scale_note_states_scale_and_high_threshold():
    from crime.radius_stats import HIGH_GRAD_THRESHOLD

    note = placeholders.GRADE_SCALE_NOTE

    assert "1~10등급" in note
    assert str(HIGH_GRAD_THRESHOLD) in note


def test_unit_suffix_for_matches_format_value_units():
    assert placeholders.unit_suffix_for("change.total_area_m2") == "㎡"
    assert placeholders.unit_suffix_for("trades.count") == "건"
    assert placeholders.unit_suffix_for("green.diff_direction") is None


def test_build_evidence_skips_fields_without_placeholders():
    evidence = placeholders.build_evidence(
        [("summary", 0, "{{green.ratio_pct}}"), ("summary", 1, "정보 없음")]
    )

    assert evidence == [{"section": "summary", "index": 0, "keys": ["green.ratio_pct"]}]


def test_finalize_report_payload_renders_and_builds_evidence_for_template():
    payload = {
        "summary_3lines": ["녹지율은 {{green.ratio_pct}}입니다.", "정보 없음", "세 번째."],
        "living_view": "녹지율은 {{green.ratio_pct}}입니다.",
        "investment_view": "거래는 {{trades.count}}입니다.",
        "risks": [],
        "evidence": [{"section": "summary", "index": 0, "keys": ["무시됨"]}],
    }
    input_snapshot = {"green": {"ratio_pct": 23.4}, "trades": {"count": 87}}

    result = placeholders.finalize_report_payload(payload, input_snapshot, "template")

    assert result["summary_3lines"][0] == "녹지율은 23.4%입니다."
    assert result["living_view"] == "녹지율은 23.4%입니다."
    assert result["investment_view"] == "거래는 87건입니다."
    assert result["raw_template"]["living_view"] == "녹지율은 {{green.ratio_pct}}입니다."
    assert all(item["keys"] != ["무시됨"] for item in result["evidence"])
    assert {"section": "summary", "index": 0, "keys": ["green.ratio_pct"]} in result["evidence"]


def test_finalize_report_payload_renders_custom():
    payload = {
        "title": "요약",
        "answer": "녹지율은 {{green.ratio_pct}}입니다.",
        "limitations": [],
    }

    result = placeholders.finalize_report_payload(payload, {"green": {"ratio_pct": 23.4}}, "custom")

    assert result["answer"] == "녹지율은 23.4%입니다."
    assert result["evidence"] == [{"section": "answer", "index": 0, "keys": ["green.ratio_pct"]}]
    assert result["raw_template"]["answer"] == "녹지율은 {{green.ratio_pct}}입니다."


def test_split_sentences_does_not_split_inside_placeholder_key():
    text = "{{green.diff_pp_abs}}만큼 낮아요. 두 번째 문장이에요."

    result = placeholders.split_sentences(text)

    assert result == ["{{green.diff_pp_abs}}만큼 낮아요.", " 두 번째 문장이에요.", ""]


def test_drop_repeated_sentences_removes_duplicate_from_investment_view():
    """같은 문장이 summary_3lines에 이미 나왔으면 뒤쪽 필드에서 지운다(계획 승인 메시지
    2026-12-17 1번) — v4 전용, summary_3lines는 보호 필드라 그대로 남고, living_view도
    summary와 겹치는 문장만 지워지고 새로 쓴 문장은 남는다."""
    payload = {
        "summary_3lines": ["녹지율은 23.4%예요.", "두 번째 줄이에요.", "세 번째 줄이에요."],
        "living_view": "녹지율은 23.4%예요. 지역 평균보다 낮은 편이에요.",
        "investment_view": "녹지율은 23.4%예요.",
        "risks": [],
    }

    result = placeholders.drop_repeated_sentences(payload, "template")

    assert result["summary_3lines"] == payload["summary_3lines"]
    assert result["living_view"] == "지역 평균보다 낮은 편이에요."
    assert result["investment_view"] == "정보 없음"


def test_drop_repeated_sentences_keeps_empty_risks_list_entry_dropped():
    payload = {
        "summary_3lines": ["주의할 점이 있어요.", "두 번째.", "세 번째."],
        "living_view": "설명이에요.",
        "investment_view": "설명이에요.",
        "risks": ["주의할 점이 있어요.", "새로운 내용이에요."],
    }

    result = placeholders.drop_repeated_sentences(payload, "template")

    assert result["risks"] == ["새로운 내용이에요."]


def test_drop_repeated_sentences_is_noop_without_duplicates():
    payload = {
        "summary_3lines": ["첫 줄이에요.", "둘째 줄이에요.", "셋째 줄이에요."],
        "living_view": "녹지율 설명이에요.",
        "investment_view": "실거래 설명이에요.",
        "risks": ["유의할 점이에요."],
    }

    result = placeholders.drop_repeated_sentences(payload, "template")

    assert result == payload


def test_finalize_report_payload_v4_drops_repeated_sentence_before_rendering():
    payload = {
        "summary_3lines": ["녹지율은 {{green.ratio_pct}}예요.", "둘째 줄이에요.", "셋째 줄이에요."],
        "living_view": "녹지율은 {{green.ratio_pct}}예요. 지역 평균보다 낮은 편이에요.",
        "investment_view": "녹지율은 {{green.ratio_pct}}예요.",
        "risks": [],
    }
    input_snapshot = {"green": {"ratio_pct": 23.4}}

    result = placeholders.finalize_report_payload(payload, input_snapshot, "template", version="v4")

    assert result["living_view"] == "지역 평균보다 낮은 편이에요."
    assert result["investment_view"] == "정보 없음"


def test_finalize_report_payload_v3_does_not_drop_repeated_sentence():
    """v3는 living_view·investment_view가 summary를 그대로 옮겨 적어도 되는 설계라
    반복 문장 자동 교정을 적용하지 않는다."""
    payload = {
        "summary_3lines": ["녹지율은 {{green.ratio_pct}}입니다.", "둘째 줄.", "셋째 줄."],
        "living_view": "녹지율은 {{green.ratio_pct}}입니다.",
        "investment_view": "녹지율은 {{green.ratio_pct}}입니다.",
        "risks": [],
    }
    input_snapshot = {"green": {"ratio_pct": 23.4}}

    result = placeholders.finalize_report_payload(payload, input_snapshot, "template", version="v3")

    assert result["living_view"] == "녹지율은 23.4%입니다."
    assert result["investment_view"] == "녹지율은 23.4%입니다."


# ---- v5(계획 승인 메시지 2026-12-18): interp 치환은 정확히 한 단계, 중복 조각 제거,
# 겹친 마침표 교정, evidence의 interp keys 위임 ----


def test_render_text_resolves_interp_fragment_one_level():
    text = "{{interp.green_vs_region}}"
    input_snapshot = {
        "interp": {
            "green_vs_region": {
                "text": "녹지율이 {{green.ratio_pct}}로 지역 평균보다 낮은 편이에요.",
                "keys": ["green.ratio_pct"],
            }
        },
        "green": {"ratio_pct": 23.4},
    }

    result = placeholders.render_text(text, input_snapshot)

    assert result == "녹지율이 23.4%로 지역 평균보다 낮은 편이에요."


def test_render_text_does_not_resolve_nested_interp_reference():
    """조각 글 안에 또 다른 {{interp.*}} 참조가 있어도(설계상 없어야 하지만) 한 단계만
    치환하고 중첩은 손대지 않는다(계획 승인 메시지 2026-12-18 2번)."""
    text = "{{interp.outer}}"
    input_snapshot = {
        "interp": {
            "outer": {"text": "바깥 글 {{interp.inner}} 그대로.", "keys": []},
            "inner": {"text": "안쪽 글.", "keys": []},
        }
    }

    result = placeholders.render_text(text, input_snapshot)

    assert result == "바깥 글 {{interp.inner}} 그대로."


def test_render_text_leaves_placeholder_when_interp_fragment_missing():
    result = placeholders.render_text("{{interp.green_yoy}}", {"interp": {}})

    assert result == "{{interp.green_yoy}}"


def test_render_text_fixes_particle_inside_resolved_interp_fragment():
    text = "{{interp.risk_high_crime_grade}}"
    input_snapshot = {
        "interp": {
            "risk_high_crime_grade": {
                "text": "건물 50m 이내 최고 등급이 {{crime.near_grad}}로, 확인해 볼 만해요.",
                "keys": ["crime.near_grad"],
            }
        },
        "crime": {"near_grad": 9},
    }

    result = placeholders.render_text(text, input_snapshot)

    assert result == "건물 50m 이내 최고 등급이 9등급으로, 확인해 볼 만해요."


def test_render_text_collapses_double_period_after_interp_fragment():
    input_snapshot = {
        "interp": {"green_yoy": {"text": "녹지율이 많이 줄었어요.", "keys": []}}
    }

    assert (
        placeholders.render_text("{{interp.green_yoy}}.", input_snapshot)
        == "녹지율이 많이 줄었어요."
    )
    assert (
        placeholders.render_text("{{interp.green_yoy}} .", input_snapshot)
        == "녹지율이 많이 줄었어요."
    )


def test_render_text_keeps_single_period_when_model_does_not_duplicate():
    input_snapshot = {
        "interp": {"green_yoy": {"text": "녹지율이 많이 줄었어요.", "keys": []}}
    }

    result = placeholders.render_text("{{interp.green_yoy}} 다음 문장이에요.", input_snapshot)

    assert result == "녹지율이 많이 줄었어요. 다음 문장이에요."


def test_build_evidence_uses_interp_fragment_keys():
    input_snapshot = {
        "interp": {
            "green_vs_region": {"text": "...", "keys": ["green.ratio_pct", "green.diff_pp_abs"]}
        }
    }

    evidence = placeholders.build_evidence(
        [("living", 0, "{{interp.green_vs_region}}")], input_snapshot
    )

    assert evidence == [
        {"section": "living", "index": 0, "keys": ["green.ratio_pct", "green.diff_pp_abs"]}
    ]


def test_drop_duplicate_interp_usages_drops_second_occurrence():
    payload = {
        "living_view": "{{interp.green_vs_region}}",
        "investment_view": "{{interp.trades_price_trend}}",
        "risks": ["{{interp.green_vs_region}} 추가 문장이에요."],
    }

    result = placeholders.drop_duplicate_interp_usages(payload, "template")

    assert result["living_view"] == "{{interp.green_vs_region}}"
    assert result["investment_view"] == "{{interp.trades_price_trend}}"
    # risks는 목록 필드라 drop_repeated_sentences와 같은 방식으로 지워진 항목만 빠지고
    # 빈 배열 자체는 유효한 값으로 남는다("정보 없음"으로 채우는 건 문자열 필드일 때뿐).
    assert result["risks"] == []


def test_drop_duplicate_interp_usages_is_noop_without_duplicates():
    payload = {
        "living_view": "{{interp.green_vs_region}}",
        "investment_view": "{{interp.trades_price_trend}}",
        "risks": ["평범한 문장이에요."],
    }

    result = placeholders.drop_duplicate_interp_usages(payload, "template")

    assert result == payload


def test_finalize_report_payload_v5_also_drops_cross_field_repeated_sentence():
    """사용자 지시 2026-12-20 2번 — v5도 drop_repeated_sentences를 거쳐야 한다(112947에서
    "이 건물은 업무시설이에요."가 summary_3lines와 living_view에 그대로 또 나온 사례)."""
    payload = {
        "summary_3lines": ["이 건물은 업무시설이에요.", "녹지율은 {{green.ratio_pct}}예요.", "요약 3."],
        "living_view": "이 건물은 업무시설이에요. {{interp.green_vs_region}}",
        "investment_view": "정보 없음",
        "risks": [],
    }
    input_snapshot = {
        "interp": {
            "green_vs_region": {
                "text": "녹지율이 {{green.ratio_pct}}로 낮은 편이에요.",
                "keys": ["green.ratio_pct"],
            }
        },
        "green": {"ratio_pct": 23.4},
    }

    result = placeholders.finalize_report_payload(payload, input_snapshot, "template", version="v5")

    assert result["living_view"] == "녹지율이 23.4%로 낮은 편이에요."


# ---- v5(사용자 지시 2026-12-20 1번) — 모델이 직접 쓴 사실 문장이 같은 필드에서 쓴 interp
# 조각의 값과 겹치면 지운다 ----


def test_drop_facts_covered_by_fragments_drops_fully_covered_direct_sentence():
    payload = {
        "living_view": "녹지율은 {{green.ratio_pct}}예요. {{interp.green_vs_region}}",
        "investment_view": "정보 없음",
    }
    input_snapshot = {
        "interp": {
            "green_vs_region": {
                "text": "녹지율이 {{green.ratio_pct}}로 낮은 편이에요.",
                "keys": ["green.ratio_pct", "green.region_avg_pct"],
            }
        }
    }

    result = placeholders.drop_facts_covered_by_fragments(payload, "template", input_snapshot)

    assert result["living_view"] == "{{interp.green_vs_region}}"


def test_drop_facts_covered_by_fragments_keeps_sentence_with_key_outside_fragment():
    """조각이 말하지 않는 키가 하나라도 있으면 그 문장은 남긴다."""
    payload = {
        "living_view": "용적률은 {{spec.far_pct}}예요. {{interp.green_vs_region}}",
        "investment_view": "정보 없음",
    }
    input_snapshot = {
        "interp": {
            "green_vs_region": {
                "text": "녹지율이 {{green.ratio_pct}}로 낮은 편이에요.",
                "keys": ["green.ratio_pct"],
            }
        }
    }

    result = placeholders.drop_facts_covered_by_fragments(payload, "template", input_snapshot)

    assert result["living_view"] == "용적률은 {{spec.far_pct}}예요. {{interp.green_vs_region}}"


def test_drop_facts_covered_by_fragments_keeps_sentence_without_any_placeholder():
    payload = {"living_view": "정보 없음", "investment_view": "정보 없음"}
    input_snapshot = {"interp": {}}

    result = placeholders.drop_facts_covered_by_fragments(payload, "template", input_snapshot)

    assert result["living_view"] == "정보 없음"


def test_drop_facts_covered_by_fragments_fills_info_none_when_field_empty():
    payload = {"living_view": "", "investment_view": "정보 없음"}
    input_snapshot = {"interp": {}}

    result = placeholders.drop_facts_covered_by_fragments(payload, "template", input_snapshot)

    assert result["living_view"] == "정보 없음"


def test_drop_facts_covered_by_fragments_does_not_touch_summary_3lines():
    payload = {
        "summary_3lines": ["녹지율은 {{green.ratio_pct}}예요.", "b", "c"],
        "living_view": "{{interp.green_vs_region}}",
        "investment_view": "정보 없음",
    }
    input_snapshot = {
        "interp": {
            "green_vs_region": {
                "text": "녹지율이 {{green.ratio_pct}}로 낮은 편이에요.",
                "keys": ["green.ratio_pct"],
            }
        }
    }

    result = placeholders.drop_facts_covered_by_fragments(payload, "template", input_snapshot)

    assert result["summary_3lines"] == ["녹지율은 {{green.ratio_pct}}예요.", "b", "c"]


def test_drop_facts_covered_by_fragments_custom_answer_field():
    payload = {"answer": "녹지율은 {{green.ratio_pct}}예요. {{interp.green_vs_region}}"}
    input_snapshot = {
        "interp": {
            "green_vs_region": {
                "text": "녹지율이 {{green.ratio_pct}}로 낮은 편이에요.",
                "keys": ["green.ratio_pct"],
            }
        }
    }

    result = placeholders.drop_facts_covered_by_fragments(payload, "custom", input_snapshot)

    assert result["answer"] == "{{interp.green_vs_region}}"


def test_drop_facts_covered_by_fragments_drops_fact_sentence_right_after_token():
    """조각 토큰이 사실 문장보다 먼저 나오고 그 뒤에 마침표 없이 바로 이어 쓴 경우(81527
    사례, 사용자 지시 2026-12-21 1번, 7차)도 지운다 — 일반 split_sentences를 쓰면 토큰과
    뒤 문장이 한 덩어리로 묶여(interp 키가 섞여 있다고 보고) 무조건 남아 버렸다."""
    payload = {
        "living_view": "{{interp.green_vs_region}} 녹지율은 {{green.ratio_pct}}예요.",
        "investment_view": "정보 없음",
    }
    input_snapshot = {
        "interp": {
            "green_vs_region": {
                "text": "녹지율이 {{green.ratio_pct}}로 낮은 편이에요.",
                "keys": ["green.ratio_pct"],
            }
        }
    }

    result = placeholders.drop_facts_covered_by_fragments(payload, "template", input_snapshot)

    assert result["living_view"] == "{{interp.green_vs_region}}"


def test_drop_facts_covered_by_fragments_custom_drops_multiple_facts_after_tokens():
    """81527 질문형 사례를 그대로 재현 — 조각 셋이 각각 뒤에 중복 사실 문장을 달고 있어도
    (토큰+사실문장이 반복) 셋 다 지운다."""
    payload = {
        "answer": (
            "녹지율이 {{green.ratio_pct}}예요. {{interp.green_vs_region}} 반경 안 최고 "
            "등급은 {{crime.max_grad}}예요. {{interp.crime_grade_compare}} 가장 가까운 "
            "개발 징후 구역까지 거리는 {{change.nearest_distance_m}}예요. "
            "{{interp.change_nearest}}"
        )
    }
    input_snapshot = {
        "interp": {
            "green_vs_region": {"keys": ["green.ratio_pct", "green.region_avg_pct", "green.diff_pp_abs"]},
            "crime_grade_compare": {"keys": ["crime.max_grad", "crime.near_grad"]},
            "change_nearest": {"keys": ["change.nearest_distance_m"]},
        }
    }

    result = placeholders.drop_facts_covered_by_fragments(payload, "custom", input_snapshot)

    assert result["answer"] == "{{interp.green_vs_region}} {{interp.crime_grade_compare}} {{interp.change_nearest}}"


def test_finalize_report_payload_v5_drops_fact_covered_by_fragment_before_rendering():
    payload = {
        "summary_3lines": ["요약 1.", "요약 2.", "요약 3."],
        "living_view": "녹지율은 {{green.ratio_pct}}예요. {{interp.green_vs_region}}",
        "investment_view": "정보 없음",
        "risks": [],
    }
    input_snapshot = {
        "interp": {
            "green_vs_region": {
                "text": "녹지율이 {{green.ratio_pct}}로 낮은 편이에요.",
                "keys": ["green.ratio_pct"],
            }
        },
        "green": {"ratio_pct": 23.4},
    }

    result = placeholders.finalize_report_payload(payload, input_snapshot, "template", version="v5")

    assert result["living_view"] == "녹지율이 23.4%로 낮은 편이에요."
    assert result["raw_template"]["living_view"] == "{{interp.green_vs_region}}"


def test_finalize_report_payload_v5_drops_duplicate_interp_before_rendering():
    payload = {
        "summary_3lines": ["요약 1.", "요약 2.", "요약 3."],
        "living_view": "{{interp.green_vs_region}}",
        "investment_view": "{{interp.green_vs_region}} 추가 설명이에요.",
        "risks": [],
    }
    input_snapshot = {
        "interp": {
            "green_vs_region": {
                "text": "녹지율이 {{green.ratio_pct}}로 낮은 편이에요.",
                "keys": ["green.ratio_pct"],
            }
        },
        "green": {"ratio_pct": 23.4},
    }

    result = placeholders.finalize_report_payload(payload, input_snapshot, "template", version="v5")

    assert result["living_view"] == "녹지율이 23.4%로 낮은 편이에요."
    assert result["investment_view"] == "정보 없음"
    assert {"section": "living", "index": 0, "keys": ["green.ratio_pct"]} in result["evidence"]


def test_finalize_report_payload_v4_does_not_drop_duplicate_interp():
    """interp은 v5 전용이라 v4 입력엔 애초에 {{interp.*}} 자체가 없다 — version="v4"일 때
    drop_duplicate_interp_usages를 부르지 않는지 확인한다(그래도 interp 키가 섞여 들어와도
    아무 일도 안 생겨야 한다는 뜻은 아니고, 단지 그 분기가 안 걸린다는 뜻)."""
    payload = {
        "summary_3lines": ["요약 1.", "요약 2.", "요약 3."],
        "living_view": "녹지율은 {{green.ratio_pct}}예요.",
        "investment_view": "녹지율은 {{green.ratio_pct}}예요.",
        "risks": [],
    }
    input_snapshot = {"green": {"ratio_pct": 23.4}}

    result = placeholders.finalize_report_payload(payload, input_snapshot, "template", version="v4")

    # v4는 drop_repeated_sentences(문장 중복 제거)만 거친다 — 같은 문장이 반복되므로
    # investment_view는 그 교정으로 "정보 없음"이 된다(drop_duplicate_interp_usages가
    # 아니라 drop_repeated_sentences가 한 일).
    assert result["investment_view"] == "정보 없음"


# ---- v5 템플릿 전용(사용자 지시 2026-12-25 1번) — 생활·투자 관점의 직접 쓴 사실 문장이
# summary_3lines에 이미 나온 키만 가지면 지운다 ----


def test_drop_facts_covered_by_summary_drops_fully_covered_direct_sentence():
    payload = {
        "summary_3lines": ["녹지율은 {{green.ratio_pct}}예요.", "요약 2.", "요약 3."],
        "living_view": "녹지율은 {{green.ratio_pct}}로 낮은 편이에요. {{interp.green_vs_region}}",
        "investment_view": "정보 없음",
    }

    result = placeholders.drop_facts_covered_by_summary(payload, "template")

    assert result["living_view"] == "{{interp.green_vs_region}}"


def test_drop_facts_covered_by_summary_keeps_sentence_with_key_outside_summary():
    """요약이 말하지 않는 키가 하나라도 있으면 그 문장은 남긴다."""
    payload = {
        "summary_3lines": ["녹지율은 {{green.ratio_pct}}예요.", "요약 2.", "요약 3."],
        "living_view": "용적률은 {{spec.far_pct}}예요.",
        "investment_view": "정보 없음",
    }

    result = placeholders.drop_facts_covered_by_summary(payload, "template")

    assert result["living_view"] == "용적률은 {{spec.far_pct}}예요."


def test_drop_facts_covered_by_summary_keeps_interp_fragment_sentence():
    """interp 조각은 지우지 않는다 — 그 조각의 keys가 summary에 전부 있어도 남긴다."""
    payload = {
        "summary_3lines": ["녹지율은 {{green.ratio_pct}}예요.", "요약 2.", "요약 3."],
        "living_view": "{{interp.green_vs_region}}",
        "investment_view": "정보 없음",
    }

    result = placeholders.drop_facts_covered_by_summary(payload, "template")

    assert result["living_view"] == "{{interp.green_vs_region}}"


def test_drop_facts_covered_by_summary_keeps_sentence_without_any_placeholder():
    payload = {
        "summary_3lines": ["요약 1.", "요약 2.", "요약 3."],
        "living_view": "정보 없음",
        "investment_view": "정보 없음",
    }

    result = placeholders.drop_facts_covered_by_summary(payload, "template")

    assert result["living_view"] == "정보 없음"


def test_drop_facts_covered_by_summary_fills_info_none_when_field_empty():
    payload = {
        "summary_3lines": ["녹지율은 {{green.ratio_pct}}예요.", "요약 2.", "요약 3."],
        "living_view": "녹지율은 {{green.ratio_pct}}예요.",
        "investment_view": "정보 없음",
    }

    result = placeholders.drop_facts_covered_by_summary(payload, "template")

    assert result["living_view"] == "정보 없음"


def test_drop_facts_covered_by_summary_does_not_touch_summary_3lines():
    payload = {
        "summary_3lines": ["녹지율은 {{green.ratio_pct}}예요.", "b", "c"],
        "living_view": "녹지율은 {{green.ratio_pct}}예요.",
        "investment_view": "정보 없음",
    }

    result = placeholders.drop_facts_covered_by_summary(payload, "template")

    assert result["summary_3lines"] == ["녹지율은 {{green.ratio_pct}}예요.", "b", "c"]


def test_drop_facts_covered_by_summary_is_noop_for_custom():
    """질문형(custom)은 summary_3lines 자체가 없어 범위 밖이다 — answer를 그대로 둔다."""
    payload = {"title": "t", "answer": "녹지율은 {{green.ratio_pct}}예요.", "limitations": []}

    result = placeholders.drop_facts_covered_by_summary(payload, "custom")

    assert result["answer"] == "녹지율은 {{green.ratio_pct}}예요."


def test_finalize_report_payload_v5_drops_fact_covered_by_summary_before_rendering():
    payload = {
        "summary_3lines": ["녹지율은 {{green.ratio_pct}}예요.", "요약 2.", "요약 3."],
        "living_view": "녹지율은 {{green.ratio_pct}}로 낮은 편이에요. {{interp.green_vs_region}}",
        "investment_view": "정보 없음",
        "risks": [],
    }
    input_snapshot = {
        "interp": {
            "green_vs_region": {
                "text": "녹지율이 {{green.ratio_pct}}로 낮은 편이에요.",
                "keys": ["green.ratio_pct"],
            }
        },
        "green": {"ratio_pct": 23.4},
    }

    result = placeholders.finalize_report_payload(payload, input_snapshot, "template", version="v5")

    assert result["living_view"] == "녹지율이 23.4%로 낮은 편이에요."
    assert result["raw_template"]["living_view"] == "{{interp.green_vs_region}}"


def test_finalize_report_payload_v4_does_not_drop_fact_covered_by_summary():
    """v4엔 summary 기준 중복 제거가 걸리지 않는다 — 요약과 겹치는 직접 쓴 사실 문장도
    그대로 남는다(drop_repeated_sentences만 거치고, 그 교정은 "같은 문장 그대로 반복"만
    잡아 서로 다른 문장으로 쓴 이 경우는 안 걸린다)."""
    payload = {
        "summary_3lines": ["녹지율은 {{green.ratio_pct}}예요.", "요약 2.", "요약 3."],
        "living_view": "녹지율은 {{green.ratio_pct}}로 낮은 편이에요.",
        "investment_view": "정보 없음",
        "risks": [],
    }
    input_snapshot = {"green": {"ratio_pct": 23.4}}

    result = placeholders.finalize_report_payload(payload, input_snapshot, "template", version="v4")

    assert result["living_view"] == "녹지율은 23.4%로 낮은 편이에요."


def test_finalize_report_payload_v5_does_not_drop_fact_covered_by_summary_for_custom():
    """질문형(custom)은 v5라도 summary 기준 규칙이 적용되지 않는다(summary_3lines 자체가
    없다)."""
    payload = {"title": "t", "answer": "녹지율은 {{green.ratio_pct}}예요.", "limitations": []}
    input_snapshot = {"green": {"ratio_pct": 23.4}}

    result = placeholders.finalize_report_payload(payload, input_snapshot, "custom", version="v5")

    assert result["answer"] == "녹지율은 23.4%예요."


def test_finalize_report_payload_v5_drops_fact_covered_by_summary_after_fragment_in_pipeline():
    """finalize_report_payload의 v5 파이프라인 순서를 고정한다: drop_facts_covered_by_
    fragments(조각 기준)가 먼저 돌고, drop_facts_covered_by_summary(summary 기준)가
    나중에 돈다. 문장 하나가 두 규칙 중 어느 하나에만 걸려도(조각 기준으로는 안 지워지고
    summary 기준으로만 지워지는 경우) 최종 결과에서 지워져야, 두 번째 규칙이 실제로
    호출됐다는 뜻이다."""
    payload = {
        "summary_3lines": ["용적률은 {{spec.far_pct}}예요.", "요약 2.", "요약 3."],
        "living_view": (
            "녹지율은 {{green.ratio_pct}}로 낮은 편이에요. {{interp.green_vs_region}} "
            "이 반경의 용적률도 {{spec.far_pct}}로 같아요."
        ),
        "investment_view": "정보 없음",
        "risks": [],
    }
    input_snapshot = {
        "interp": {
            "green_vs_region": {
                "text": "녹지율이 {{green.ratio_pct}}로 낮은 편이에요.",
                "keys": ["green.ratio_pct"],
            }
        },
        "green": {"ratio_pct": 23.4},
        "spec": {"far_pct": 86.5},
    }

    result = placeholders.finalize_report_payload(payload, input_snapshot, "template", version="v5")

    # "녹지율은 ..." 문장은 drop_facts_covered_by_fragments가 지우고(조각이 이미 말함),
    # "이 반경의 용적률도 ..." 문장은 그 규칙엔 안 걸리지만(조각 keys 밖) drop_facts_
    # covered_by_summary가 지운다(요약이 이미 말함) — 둘 다 지워지면 남는 건 조각 토큰뿐이다.
    assert result["living_view"] == "녹지율이 23.4%로 낮은 편이에요."


# ---- v5(design/plans/report-v5.md §7-1-1, 사용자 지시 2026-12-19) — <<INTERP_CATALOG>>
# 자리에 넣을 "이 건물에서 켜진 조각만" 목록 ----


_CATALOG_SNAPSHOT = {
    "green": {"ratio_pct": 23.4, "region_avg_pct": 30.1, "diff_pp_abs": 6.7},
    "interp": {
        "green_vs_region": {
            "text": (
                "녹지율이 {{green.ratio_pct}}로 지역 평균 {{green.region_avg_pct}}보다 "
                "{{green.diff_pp_abs}} 낮아요."
            ),
            "keys": ["green.ratio_pct", "green.region_avg_pct", "green.diff_pp_abs"],
            "desc": "녹지율이 지역 평균보다 낮다는 설명(값: 녹지율, 지역 평균 포함)",
        },
        "change_share": {
            "text": "개발 징후 면적이 반경 전체 면적의 {{change.area_share_pct}}를 차지해요.",
            "keys": ["change.total_area_m2", "change.area_share_pct"],
            "desc": "개발 징후 면적이 반경 전체 면적에서 차지하는 비중 설명(값: 개발 징후 면적, 반경 전체 면적 포함)",
        },
    },
}


def test_interp_catalog_text_groups_by_field_and_hides_sentence_template():
    """카탈로그는 "desc"(숫자·자리 표시·완성 문장 없는 설명)만 필드별로 묶어 보여준다 —
    "text" 문장틀을 그대로 보여주면 모델이 그 문장을 베끼며 입력 JSON 값을 직접 채워
    넣는 실패로 이어졌다(사용자 지시 2026-12-20 1번, 1차 실험에서 확인). 필드별로 묶는
    이유는 2번(112947이 꺼진 risk_*를 지어낸 사례) — 고정 목록 대신 그 필드에서 실제로
    쓸 수 있는 조각만 보여준다."""
    text = placeholders.interp_catalog_text(_CATALOG_SNAPSHOT, "template")

    assert "- living_view에서 쓸 수 있는 조각:" in text
    assert "interp.green_vs_region" in text
    assert "녹지율이 지역 평균보다 낮다는 설명(값: 녹지율, 지역 평균 포함)" in text
    assert "{{green.ratio_pct}}" not in text  # 문장틀(토큰)은 안 보여준다
    assert "23.4" not in text  # 숫자도 안 보여준다
    rendered_length = len(
        placeholders.render_text(_CATALOG_SNAPSHOT["interp"]["green_vs_region"]["text"], _CATALOG_SNAPSHOT)
    )
    assert f"{rendered_length}자" in text

    assert "- investment_view에서 쓸 수 있는 조각:" in text
    assert "interp.change_share" in text

    # green_vs_region은 living_view 전용 조각이라 investment_view 블록에는 안 보인다.
    investment_block = text.split("- investment_view에서 쓸 수 있는 조각:")[1]
    assert "green_vs_region" not in investment_block


_CATALOG_SNAPSHOT_INVESTMENT_ONLY = {
    "interp": {
        "change_share": _CATALOG_SNAPSHOT["interp"]["change_share"],
    },
}


def test_interp_catalog_text_marks_field_with_no_usable_fragment():
    """이 건물에서 켜진 조각이 없는 필드는 "이 필드에 쓸 수 있는 조각 없음"이라고 보여준다
    — 112947이 꺼진 risk_high_crime_grade·risk_change_present를 지어낸 원인(필드 목록에
    고정으로 적힌 이름이 실제로는 이 건물에 없었다)을 막는다(사용자 지시 2026-12-20 2번).
    risks는 더 이상 이 카탈로그에 안 나온다(사용자 지시 2026-12-20 3번, 5차 — 모델이
    쓰지 않는 필드가 됐다)."""
    text = placeholders.interp_catalog_text(_CATALOG_SNAPSHOT_INVESTMENT_ONLY, "template")

    living_block = text.split("- living_view에서 쓸 수 있는 조각:")[1].split("- investment_view에서")[0]
    assert "(이 필드에 쓸 수 있는 조각 없음)" in living_block
    assert "- risks에서 쓸 수 있는 조각:" not in text


def test_interp_catalog_text_custom_answer_is_unrestricted():
    """custom의 answer는 제약이 없는 필드라(ALLOWED_FRAGMENTS_BY_FIELD에 매핑이 없음)
    이 건물에서 켜진 조각이면 전부 answer 블록에 나온다."""
    text = placeholders.interp_catalog_text(_CATALOG_SNAPSHOT, "custom")

    assert "- answer에서 쓸 수 있는 조각:" in text
    assert "interp.green_vs_region" in text
    assert "interp.change_share" in text


def test_interp_catalog_text_is_empty_notice_when_no_fragments():
    assert placeholders.interp_catalog_text({"interp": {}}, "template") == "(이 입력에는 해석 조각이 없습니다)"
    assert placeholders.interp_catalog_text({}, "custom") == "(이 입력에는 해석 조각이 없습니다)"


# ---- v5(사용자 지시 2026-12-20 3번) — 검증보다 먼저 고치는 기계적 토큰 실수 ----

_FIX_INPUT = {
    "green": {"ratio_pct": 23.4},
    "interp": {
        "green_vs_region": {"text": "녹지율이 {{green.ratio_pct}}로 낮아요.", "keys": [], "desc": "설명"}
    },
}


def test_fix_interp_token_mistakes_strips_text_suffix():
    payload = {
        "summary_3lines": ["a", "b", "c"],
        "living_view": "{{interp.green_vs_region.text}}",
        "investment_view": "정보 없음",
        "risks": [],
    }

    fixed = placeholders.fix_interp_token_mistakes(payload, "template", _FIX_INPUT)

    assert fixed["living_view"] == "{{interp.green_vs_region}}"


def test_fix_interp_token_mistakes_strips_keys_suffix():
    payload = {
        "summary_3lines": ["a", "b", "c"],
        "living_view": "{{interp.green_vs_region.keys}}",
        "investment_view": "정보 없음",
        "risks": [],
    }

    fixed = placeholders.fix_interp_token_mistakes(payload, "template", _FIX_INPUT)

    assert fixed["living_view"] == "{{interp.green_vs_region}}"


def test_fix_interp_token_mistakes_adds_missing_interp_prefix():
    payload = {
        "summary_3lines": ["a", "b", "c"],
        "living_view": "{{green_vs_region}}",
        "investment_view": "정보 없음",
        "risks": ["{{green_vs_region}}"],
    }

    fixed = placeholders.fix_interp_token_mistakes(payload, "template", _FIX_INPUT)

    assert fixed["living_view"] == "{{interp.green_vs_region}}"
    assert fixed["risks"] == ["{{interp.green_vs_region}}"]


def test_fix_interp_token_mistakes_leaves_real_bare_key_untouched():
    """radius_m처럼 점이 없는 실제 키는 조각 이름이 아니므로 건드리지 않는다."""
    payload = {
        "summary_3lines": ["a", "b", "c"],
        "living_view": "{{radius_m}}",
        "investment_view": "정보 없음",
        "risks": [],
    }
    input_snapshot = {**_FIX_INPUT, "radius_m": 500}

    fixed = placeholders.fix_interp_token_mistakes(payload, "template", input_snapshot)

    assert fixed["living_view"] == "{{radius_m}}"


def test_fix_interp_token_mistakes_leaves_unknown_bare_name_untouched():
    """이 입력에 없는 조각 이름이면 고치지 않고 그대로 둬 기존 검사가 실패시키게 한다."""
    payload = {
        "summary_3lines": ["a", "b", "c"],
        "living_view": "{{risk_change_present}}",
        "investment_view": "정보 없음",
        "risks": [],
    }

    fixed = placeholders.fix_interp_token_mistakes(payload, "template", _FIX_INPUT)

    assert fixed["living_view"] == "{{risk_change_present}}"


def test_fix_interp_token_mistakes_applies_to_all_prose_fields():
    payload = {
        "summary_3lines": ["{{green_vs_region}}", "b", "c"],
        "living_view": "x",
        "investment_view": "x",
        "risks": ["{{interp.green_vs_region.text}}"],
    }

    fixed = placeholders.fix_interp_token_mistakes(payload, "template", _FIX_INPUT)

    assert fixed["summary_3lines"][0] == "{{interp.green_vs_region}}"
    assert fixed["risks"][0] == "{{interp.green_vs_region}}"


def test_fix_interp_token_mistakes_applies_to_custom_fields():
    payload = {"title": "t", "answer": "{{green_vs_region}}", "limitations": ["{{interp.green_vs_region.keys}}"]}

    fixed = placeholders.fix_interp_token_mistakes(payload, "custom", _FIX_INPUT)

    assert fixed["answer"] == "{{interp.green_vs_region}}"
    assert fixed["limitations"][0] == "{{interp.green_vs_region}}"


# ---- v5(사용자 지시 2026-12-24, 10차) — {{interp.*}} 토큰 바로 앞, 마지막 문장 경계
# 이후의 글이 해요체로 끝나지 않으면(desc를 그대로 또는 바꿔 쓴 꼬리표) 떼어낸다. 글자
# 일치에 기대던 9차의 fix_desc_copied_before_token을 대체한다(59649 사례 — "반경 전체"를
# "반경 안"으로 바꿔 쓴 desc는 글자 일치로는 못 잡았다) ----

_DESC_COPY_INPUT = {
    "green": {"ratio_pct": 23.4, "region_avg_pct": 30.1, "diff_pp_abs": 6.7},
    "interp": {
        "green_vs_region": {
            "text": "녹지율이 {{green.ratio_pct}}로 지역 평균보다 {{green.diff_pp_abs}} 낮아요.",
            "keys": ["green.ratio_pct", "green.region_avg_pct", "green.diff_pp_abs"],
            "desc": "녹지율과 지역 평균의 비교(값: 녹지율, 지역 평균 포함)",
        }
    },
}


def test_fix_tag_before_interp_token_strips_desc_copied_verbatim():
    payload = {"title": "t", "answer": "녹지율과 지역 평균의 비교{{interp.green_vs_region}}", "limitations": []}

    fixed = placeholders.fix_tag_before_interp_token(payload, "custom", _DESC_COPY_INPUT)

    assert fixed["answer"] == "{{interp.green_vs_region}}"


def test_fix_tag_before_interp_token_strips_desc_paraphrased():
    """59649 사례 — desc를 글자 그대로가 아니라 바꿔 써도("지역"→"그 동네") 해요체로
    끝나지 않는 꼬리표면 똑같이 떼어낸다(글자 일치가 아니라 문장 구조만 본다)."""
    payload = {"title": "t", "answer": "녹지율과 그 동네 평균을 견줌{{interp.green_vs_region}}", "limitations": []}

    fixed = placeholders.fix_tag_before_interp_token(payload, "custom", _DESC_COPY_INPUT)

    assert fixed["answer"] == "{{interp.green_vs_region}}"


def test_fix_tag_before_interp_token_keeps_haeyo_sentence_without_period():
    """마침표 없이 해요체로 끝나는 사실 문장은 꼬리표가 아니라 그대로 두되, 토큰 앞
    공백을 한 칸으로 맞춘다."""
    payload = {
        "title": "t",
        "answer": "가장 가까운 개발 징후 구역은 건물에서 16.8m만큼 떨어져 있어요{{interp.change_nearest}}",
        "limitations": [],
    }
    input_snapshot = {"interp": {"change_nearest": {}}}

    fixed = placeholders.fix_tag_before_interp_token(payload, "custom", input_snapshot)

    assert fixed["answer"] == "가장 가까운 개발 징후 구역은 건물에서 16.8m만큼 떨어져 있어요 {{interp.change_nearest}}"


def test_fix_tag_before_interp_token_noop_on_normal_sentence():
    payload = {
        "title": "t",
        "answer": "가장 가까운 개발 징후 구역은 건물에서 16.8m만큼 떨어져 있어요. {{interp.change_nearest}}",
        "limitations": [],
    }
    input_snapshot = {"interp": {"change_nearest": {}}}

    fixed = placeholders.fix_tag_before_interp_token(payload, "custom", input_snapshot)

    assert fixed["answer"] == payload["answer"]


def test_fix_tag_before_interp_token_strips_tag_between_two_tokens_and_keeps_single_space():
    """445 전체 재현 — 서로 다른 조각 넷이 각각 자기 desc를 베낀(또는 바꿔 쓴) 꼬리표를
    달고 있어도 전부 떼어내고, 토큰끼리는 공백 하나로 붙인다(렌더 후 문장이 붙어버리지
    않게)."""
    payload = {
        "title": "t",
        "answer": (
            "녹지율과 시·구 전체 평균의 비교 {{interp.green_vs_region}} 녹지율의 변화 "
            "{{interp.green_yoy}} 등급 비교 {{interp.crime_grade_compare}} 비중이 큰지 "
            "{{interp.risk_change_present}}"
        ),
        "limitations": [],
    }
    input_snapshot = {
        "interp": {
            "green_vs_region": {},
            "green_yoy": {},
            "crime_grade_compare": {},
            "risk_change_present": {},
        }
    }

    fixed = placeholders.fix_tag_before_interp_token(payload, "custom", input_snapshot)

    assert fixed["answer"] == (
        "{{interp.green_vs_region}} {{interp.green_yoy}} {{interp.crime_grade_compare}} "
        "{{interp.risk_change_present}}"
    )


def test_fix_tag_before_interp_token_noop_when_already_clean():
    payload = {"title": "t", "answer": "{{interp.green_vs_region}}", "limitations": []}

    fixed = placeholders.fix_tag_before_interp_token(payload, "custom", _DESC_COPY_INPUT)

    assert fixed["answer"] == "{{interp.green_vs_region}}"


def test_fix_tag_before_interp_token_applies_to_template_fields():
    payload = {
        "summary_3lines": ["a", "b", "c"],
        "living_view": "녹지율과 지역 평균의 비교{{interp.green_vs_region}}",
        "investment_view": "정보 없음",
        "risks": [],
    }

    fixed = placeholders.fix_tag_before_interp_token(payload, "template", _DESC_COPY_INPUT)

    assert fixed["living_view"] == "{{interp.green_vs_region}}"


# ---- v5(사용자 지시 2026-12-24, 10차) — limitations에 입력 JSON 내부 필드 그룹 이름이
# 그대로 나오면(445 사례) 사람이 쓰는 말로 바꾼다 ----


def test_fix_internal_field_names_in_limitations_replaces_known_groups():
    payload = {
        "title": "t",
        "answer": "a",
        "limitations": [
            "제공된 데이터에는 spec 정보가 없어요",
            "제공된 데이터에는 trades 정보가 없어요",
        ],
    }

    fixed = placeholders.fix_internal_field_names_in_limitations(payload)

    assert fixed["limitations"] == [
        "제공된 데이터에는 건물 정보가 없어요",
        "제공된 데이터에는 실거래 정보가 없어요",
    ]


def test_fix_internal_field_names_in_limitations_collapses_repeated_info_word():
    """사용자 지시 2026-12-24, 11차 — "spec"→"건물 정보"가 모델이 이미 쓴 "정보"와
    겹치면("건물 정보 정보가 없어요") "정보"를 하나로 합친다."""
    payload = {"limitations": ["제공된 데이터에는 spec 정보가 없어요"]}

    fixed = placeholders.fix_internal_field_names_in_limitations(payload)

    assert fixed["limitations"] == ["제공된 데이터에는 건물 정보가 없어요"]


def test_fix_internal_field_names_in_limitations_replaces_all_five_groups():
    payload = {
        "limitations": ["spec green crime trades change"],
    }

    fixed = placeholders.fix_internal_field_names_in_limitations(payload)

    assert fixed["limitations"] == ["건물 정보 녹지 범죄 발생 밀도 실거래 개발 징후"]


def test_fix_internal_field_names_in_limitations_does_not_touch_substrings():
    """예: "change"가 다른 단어 일부로 들어간 경우까지 바꾸지 않는다(단어 경계만)."""
    payload = {"limitations": ["exchange 정보가 없어요"]}

    fixed = placeholders.fix_internal_field_names_in_limitations(payload)

    assert fixed["limitations"] == ["exchange 정보가 없어요"]


def test_fix_internal_field_names_in_limitations_noop_when_no_internal_names():
    payload = {"limitations": ["제공된 데이터에는 학교 정보가 없어요"]}

    fixed = placeholders.fix_internal_field_names_in_limitations(payload)

    assert fixed["limitations"] == ["제공된 데이터에는 학교 정보가 없어요"]


def test_fix_internal_field_names_in_limitations_noop_when_field_missing():
    payload = {"title": "t", "answer": "a"}

    fixed = placeholders.fix_internal_field_names_in_limitations(payload)

    assert fixed == payload


# ---- 사용자 지시 2026-12-24 3번(9차) — 60988 사례: 모델이 "가장 가까운" 구역을 말하려고
# change.largest_distance_m(면적이 가장 큰 구역까지 거리)을 썼다. change.nearest_distance_m이
# 용어집에 없어 생긴 문서화 공백이 원인이었다 ----


def test_key_glossary_distinguishes_nearest_from_largest_distance():
    assert "change.nearest_distance_m" in placeholders.KEY_GLOSSARY
    assert "change.nearest_distance_m" in placeholders.glossary_text()
    assert "largest_distance_m" in placeholders.KEY_GLOSSARY["change.nearest_distance_m"]


def test_drop_facts_covered_by_fragments_drops_duplicate_when_correct_nearest_key_used():
    """60988의 "확인" 재렌더(올바른 키를 썼다고 가정)와 같은 모양 — change.nearest_distance_m을
    직접 쓴 사실 문장도 change_nearest 조각과 중복이면 지운다(기존 파이프라인이 이미
    처리한다 — 원인은 모델이 다른 키를 골랐다는 프롬프트 쪽 문제였다)."""
    payload = {
        "answer": (
            "개발 징후 면적은 {{change.total_area_m2}}이고, 반경 전체 면적에서 차지하는 "
            "비중은 {{change.area_share_pct}}예요. 가장 가까운 개발 징후 구역은 건물에서 "
            "{{change.nearest_distance_m}}만큼 떨어져 있어요. {{interp.change_nearest}} "
            "{{interp.change_share}}"
        )
    }
    input_snapshot = {
        "interp": {
            "change_nearest": {"keys": ["change.nearest_distance_m"]},
            "change_share": {"keys": ["change.total_area_m2", "change.area_share_pct"]},
        }
    }

    result = placeholders.drop_facts_covered_by_fragments(payload, "custom", input_snapshot)

    assert result["answer"] == "{{interp.change_nearest}} {{interp.change_share}}"


# ---- v5(사용자 지시 2026-12-20, 5차) — split_sentences_with_interp_boundary가
# {{interp.*}} 토큰 뒤 공백도 문장 경계로 본다(445 반복2: 단독 문장 검사 오탐 수정).
# 일반 split_sentences는 그대로다(아래 noop 테스트) ----


def test_split_sentences_with_interp_boundary_splits_after_token_followed_by_space():
    text = "{{interp.a}} 건물 50m 이내 최고 등급이에요."

    result = placeholders.split_sentences_with_interp_boundary(text)

    assert result == ["{{interp.a}}", " 건물 50m 이내 최고 등급이에요.", ""]


def test_split_sentences_with_interp_boundary_does_not_split_when_particle_attached():
    """토큰 바로 뒤에 조사가 공백 없이 붙으면(토큰을 문장 일부 단어처럼 쓴 것) 경계로
    보지 않는다 — 이런 문장은 한 덩어리로 남아야 단독 문장 검사가 실패시킬 수 있다."""
    text = "{{interp.a}}은 다른 뜻이에요."

    result = placeholders.split_sentences_with_interp_boundary(text)

    assert result == ["{{interp.a}}은 다른 뜻이에요.", ""]


def test_split_sentences_with_interp_boundary_keeps_prefixed_token_as_one_sentence():
    """토큰 앞에 다른 말이 있고 뒤에는 아무것도 없으면, 토큰 끝 경계를 더해도 쪼갤 게
    없어 원문 그대로 한 문장으로 남는다(여전히 "앞에 다른 말이 붙었다"로 실패해야 한다)."""
    text = "참고로 {{interp.a}}"

    result = placeholders.split_sentences_with_interp_boundary(text)

    assert result == ["참고로 {{interp.a}}"]


def test_split_sentences_with_interp_boundary_ignores_non_interp_placeholder():
    """interp가 아닌 실제 데이터 키는(자리 표시 뒤에 조사·말이 공백 없이 바로 붙는 게
    정상이라) 이 새 경계 규칙의 대상이 아니다."""
    text = "{{green.ratio_pct}}로 조금 낮아요."

    result = placeholders.split_sentences_with_interp_boundary(text)

    assert result == ["{{green.ratio_pct}}로 조금 낮아요.", ""]


def test_split_sentences_unaffected_by_interp_boundary_rule():
    """일반 split_sentences는 그대로다 — dedup 로직(drop_duplicate_interp_usages 등)이
    "토큰+뒤따르는 말"을 한 덩어리로 보는 지금 동작에 기댄다."""
    text = "{{interp.a}} 건물 50m 이내 최고 등급이에요."

    result = placeholders.split_sentences(text)

    assert result == ["{{interp.a}} 건물 50m 이내 최고 등급이에요.", ""]


# ---- v5(사용자 지시 2026-12-20 1번, 5차) — summary_3lines가 문자열 1개로 오고 그 안의
# 문장이 정확히 3개면 스키마 검사 전에 3개 줄로 나눈다(120441 사례) ----


def test_split_summary_if_single_string_splits_exactly_three_sentences():
    payload = {
        "summary_3lines": "첫째 문장이에요. 둘째 문장이에요. 셋째 문장이에요.",
        "living_view": "x",
        "investment_view": "x",
        "risks": [],
    }

    cleaned = placeholders.split_summary_if_single_string(payload, "template")

    assert cleaned["summary_3lines"] == ["첫째 문장이에요.", "둘째 문장이에요.", "셋째 문장이에요."]


def test_split_summary_if_single_string_leaves_wrong_sentence_count_untouched():
    """문장이 3개가 아니면(여기선 2개) 애매하게 나누지 않고 그대로 둬 지금처럼 스키마
    실패로 남긴다."""
    payload = {"summary_3lines": "첫째 문장이에요. 둘째 문장이에요.", "living_view": "x", "investment_view": "x", "risks": []}

    cleaned = placeholders.split_summary_if_single_string(payload, "template")

    assert cleaned["summary_3lines"] == "첫째 문장이에요. 둘째 문장이에요."


def test_split_summary_if_single_string_leaves_list_untouched():
    payload = {"summary_3lines": ["a", "b", "c"], "living_view": "x", "investment_view": "x", "risks": []}

    cleaned = placeholders.split_summary_if_single_string(payload, "template")

    assert cleaned["summary_3lines"] == ["a", "b", "c"]


def test_split_summary_if_single_string_noop_for_custom_report():
    payload = {"title": "t", "answer": "a", "limitations": []}

    cleaned = placeholders.split_summary_if_single_string(payload, "custom")

    assert cleaned == payload


# ---- v5(사용자 지시 2026-12-20 3번, 5차) — risks는 모델 출력을 버리고 백엔드가 켜진
# risk_* 조각으로 채운다 ----

_BACKFILL_RISKS_INPUT = {
    "interp": {
        "risk_high_crime_grade": {"text": "건물 50m 이내 최고 등급이에요.", "keys": [], "desc": "설명"},
        "risk_change_present": {"text": "개발 징후가 있어요.", "keys": [], "desc": "설명"},
    },
}


def test_backfill_risks_fills_both_fragments_in_fixed_order():
    payload = {"summary_3lines": ["a", "b", "c"], "living_view": "x", "investment_view": "x", "risks": []}

    cleaned = placeholders.backfill_risks(payload, "template", _BACKFILL_RISKS_INPUT)

    assert cleaned["risks"] == ["{{interp.risk_high_crime_grade}}", "{{interp.risk_change_present}}"]


def test_backfill_risks_ignores_whatever_the_model_wrote():
    """모델 출력의 risks는 무시한다(사용자 지시) — 모델이 다른 내용을 냈어도 백엔드
    계산 결과로 통째로 바뀐다."""
    payload = {
        "summary_3lines": ["a", "b", "c"],
        "living_view": "x",
        "investment_view": "x",
        "risks": ["모델이 지어낸 줄", "{{interp.risk_change_present}}도 아니고"],
    }

    cleaned = placeholders.backfill_risks(payload, "template", _BACKFILL_RISKS_INPUT)

    assert cleaned["risks"] == ["{{interp.risk_high_crime_grade}}", "{{interp.risk_change_present}}"]


def test_backfill_risks_empty_when_no_risk_fragment_available():
    payload = {"summary_3lines": ["a", "b", "c"], "living_view": "x", "investment_view": "x", "risks": ["x"]}

    cleaned = placeholders.backfill_risks(payload, "template", {"interp": {}})

    assert cleaned["risks"] == []


def test_backfill_risks_only_includes_fragment_actually_present():
    payload = {"summary_3lines": ["a", "b", "c"], "living_view": "x", "investment_view": "x", "risks": []}
    input_snapshot = {
        "interp": {"risk_change_present": _BACKFILL_RISKS_INPUT["interp"]["risk_change_present"]}
    }

    cleaned = placeholders.backfill_risks(payload, "template", input_snapshot)

    assert cleaned["risks"] == ["{{interp.risk_change_present}}"]


def test_backfill_risks_noop_for_custom_report():
    payload = {"title": "t", "answer": "a", "limitations": []}

    cleaned = placeholders.backfill_risks(payload, "custom", _BACKFILL_RISKS_INPUT)

    assert cleaned == payload


# ---- v5(사용자 지시 2026-12-20 4번, 5차) — 쓸 수 있는 조각이 있는데 하나도 안 썼으면
# 재시도 대신 정해진 순서로 끝에 하나 덧붙인다 ----

_AUTO_FILL_INPUT = {
    "interp": {
        "green_vs_region": {"text": "녹지율이 지역 평균보다 낮아요.", "keys": [], "desc": "설명"},
        "crime_grade_compare": {"text": "반경 안 등급이 더 높아요.", "keys": [], "desc": "설명"},
    },
}


def test_auto_fill_missing_min_fragment_appends_field_priority_first_candidate():
    """living_view에 쓸 수 있는 조각이 둘(crime_grade_compare·green_vs_region)이면,
    알파벳 순이 아니라 _MIN_FRAGMENT_FILL_ORDER의 living_view 순서(green_vs_region이
    먼저)대로 붙인다(사용자 지시 2026-12-21 1번, 6차)."""
    payload = {
        "summary_3lines": ["a", "b", "c"],
        "living_view": "녹지율은 {{green.ratio_pct}}예요.",
        "investment_view": "x",
        "risks": [],
    }
    input_snapshot = {**_AUTO_FILL_INPUT, "green": {"ratio_pct": 23.4}}

    cleaned = placeholders.auto_fill_missing_min_fragment(payload, "template", input_snapshot)

    assert cleaned["living_view"] == "녹지율은 {{green.ratio_pct}}예요. {{interp.green_vs_region}}"


def test_auto_fill_missing_min_fragment_investment_view_follows_field_priority():
    """investment_view는 trades_price_trend → trades_volume_trend → change_share →
    change_nearest 순(사용자 지시 2026-12-21 1번, 6차) — 쓸 수 있는 둘 중
    change_share(알파벳 순으로 더 뒤) 아닌 change_nearest가 뒤에 있어도, 우선순위가
    더 앞인 쪽(이 테스트에선 change_share)을 붙인다."""
    payload = {
        "summary_3lines": ["a", "b", "c"],
        "living_view": "x",
        "investment_view": "거래는 {{trades.count}}예요.",
        "risks": [],
    }
    input_snapshot = {
        "trades": {"count": 87},
        "interp": {
            "change_nearest": {"text": "가장 가까운 개발 징후까지 거리가 있어요.", "keys": [], "desc": "설명"},
            "change_share": {"text": "개발 징후 면적 비중이 있어요.", "keys": [], "desc": "설명"},
        },
    }

    cleaned = placeholders.auto_fill_missing_min_fragment(payload, "template", input_snapshot)

    assert cleaned["investment_view"] == "거래는 {{trades.count}}예요. {{interp.change_share}}"


def test_auto_fill_missing_min_fragment_does_nothing_when_already_used():
    payload = {
        "summary_3lines": ["a", "b", "c"],
        "living_view": "{{interp.green_vs_region}}",
        "investment_view": "x",
        "risks": [],
    }

    cleaned = placeholders.auto_fill_missing_min_fragment(payload, "template", _AUTO_FILL_INPUT)

    assert cleaned["living_view"] == "{{interp.green_vs_region}}"


def test_auto_fill_missing_min_fragment_does_nothing_when_no_fragment_available():
    payload = {
        "summary_3lines": ["a", "b", "c"],
        "living_view": "녹지율은 {{green.ratio_pct}}예요.",
        "investment_view": "x",
        "risks": [],
    }

    cleaned = placeholders.auto_fill_missing_min_fragment(payload, "template", {"interp": {}})

    assert cleaned["living_view"] == "녹지율은 {{green.ratio_pct}}예요."


def test_auto_fill_missing_min_fragment_skips_oversized_candidate_and_uses_next():
    """첫 우선순위(green_vs_region)를 붙이면 400자 한도를 넘기면, 건너뛰고 다음 우선순위
    (crime_grade_compare, 짧음)를 붙인다(사용자 지시 2026-12-21 1번, 6차)."""
    base_text = "녹지율은 {{green.ratio_pct}}예요. " + "글" * 365
    payload = {"summary_3lines": ["a", "b", "c"], "living_view": base_text, "investment_view": "x", "risks": []}
    input_snapshot = {
        "green": {"ratio_pct": 23.4},
        "interp": {
            "green_vs_region": {"text": "매우 긴 설명 " * 10, "keys": [], "desc": "설명"},
            "crime_grade_compare": {"text": "반경 안 등급이 더 높아요.", "keys": [], "desc": "설명"},
        },
    }

    cleaned = placeholders.auto_fill_missing_min_fragment(payload, "template", input_snapshot)

    assert cleaned["living_view"] == base_text + ". {{interp.crime_grade_compare}}"


def test_auto_fill_missing_min_fragment_leaves_unchanged_when_nothing_fits():
    long_text = "녹지율은 {{green.ratio_pct}}예요. " + "글" * 395
    payload = {"summary_3lines": ["a", "b", "c"], "living_view": long_text, "investment_view": "x", "risks": []}
    input_snapshot = {**_AUTO_FILL_INPUT, "green": {"ratio_pct": 23.4}}

    cleaned = placeholders.auto_fill_missing_min_fragment(payload, "template", input_snapshot)

    assert cleaned["living_view"] == long_text


def test_auto_fill_missing_min_fragment_does_nothing_for_custom_answer():
    """질문형(custom)의 answer는 자동 보충을 끈다(사용자 지시 2026-12-21 3번, 7차) —
    질문과 무관한 조각이 끝에 붙는 걸 막는다."""
    payload = {"title": "t", "answer": "녹지율은 {{green.ratio_pct}}예요.", "limitations": []}
    input_snapshot = {
        "interp": {"green_vs_region": _AUTO_FILL_INPUT["interp"]["green_vs_region"]},
        "green": {"ratio_pct": 23.4},
    }

    cleaned = placeholders.auto_fill_missing_min_fragment(payload, "custom", input_snapshot)

    assert cleaned["answer"] == "녹지율은 {{green.ratio_pct}}예요."


# ---- v5(사용자 지시 2026-12-24 1번, 8차) — 같은 필드 안에서 조각끼리 값(keys)이
# 겹치면(부분집합) 더 좁은 쪽을 지운다 ----

# 59649 질문형 "주변 개발 상황" 사례 그대로 — change_share(keys: change.total_area_m2,
# change.area_share_pct)와 risk_change_present(keys: change.area_share_pct, 진
# 부분집합)를 answer에 둘 다 써서 "12.0%를 차지해요"를 두 번 말했다.
_REDUNDANT_FRAGMENTS_INPUT = {
    "change": {"total_area_m2": 601.0, "area_share_pct": 12.0},
    "interp": {
        "change_share": {
            "text": "개발 징후 면적이 반경 전체 면적의 {{change.area_share_pct}}를 차지해요.",
            "keys": ["change.total_area_m2", "change.area_share_pct"],
        },
        "risk_change_present": {
            "text": "개발 징후 면적이 반경 전체 면적의 {{change.area_share_pct}}를 차지하고 있어, 확인해 볼 만해요.",
            "keys": ["change.area_share_pct"],
        },
    },
}


def test_drop_redundant_interp_fragments_drops_subset_keys_fragment():
    payload = {"answer": "{{interp.change_share}} {{interp.risk_change_present}}"}

    result = placeholders.drop_redundant_interp_fragments(payload, "custom", _REDUNDANT_FRAGMENTS_INPUT)

    assert result["answer"] == "{{interp.change_share}}"


def test_drop_redundant_interp_fragments_order_does_not_matter():
    """조각이 어느 순서로 쓰였든(더 좁은 쪽이 먼저 오든 나중에 오든) 더 좁은 쪽만 지운다."""
    payload = {"answer": "{{interp.risk_change_present}} {{interp.change_share}}"}

    result = placeholders.drop_redundant_interp_fragments(payload, "custom", _REDUNDANT_FRAGMENTS_INPUT)

    assert result["answer"] == "{{interp.change_share}}"


def test_drop_redundant_interp_fragments_keeps_risk_fragment_when_keys_are_equal():
    """keys가 완전히 같으면(부분집합이 아니라 등호) risk_* 쪽을 남긴다."""
    payload = {"answer": "{{interp.change_share}} {{interp.risk_change_present}}"}
    input_snapshot = {
        "change": {"total_area_m2": 601.0, "area_share_pct": 12.0},
        "interp": {
            "change_share": {
                "text": "개발 징후 면적이 반경 전체 면적의 {{change.area_share_pct}}를 차지해요.",
                "keys": ["change.area_share_pct"],
            },
            "risk_change_present": {
                "text": "개발 징후 면적이 반경 전체 면적의 {{change.area_share_pct}}를 차지하고 있어, 확인해 볼 만해요.",
                "keys": ["change.area_share_pct"],
            },
        },
    }

    result = placeholders.drop_redundant_interp_fragments(payload, "custom", input_snapshot)

    assert result["answer"] == "{{interp.risk_change_present}}"


def test_drop_redundant_interp_fragments_keeps_both_when_keys_do_not_overlap_by_subset():
    """어느 한쪽도 상대의 부분집합이 아니면(겹치는 키가 있어도) 둘 다 남긴다."""
    payload = {"answer": "{{interp.green_vs_region}} {{interp.crime_grade_compare}}"}
    input_snapshot = {
        "interp": {
            "green_vs_region": {"text": "...", "keys": ["green.ratio_pct", "green.region_avg_pct"]},
            "crime_grade_compare": {"text": "...", "keys": ["crime.max_grad", "crime.near_grad"]},
        },
    }

    result = placeholders.drop_redundant_interp_fragments(payload, "custom", input_snapshot)

    assert result["answer"] == "{{interp.green_vs_region}} {{interp.crime_grade_compare}}"


def test_drop_redundant_interp_fragments_template_noop_when_fields_disjoint_by_design():
    """템플릿은 필드별 허용 조각이 주제별로 나뉘어(living_view: green·crime, investment_view:
    trades·change) 같은 필드 안에서 두 조각의 keys가 겹칠 일이 설계상 없다 — 실제로 아무
    영향이 없는지 확인한다(사용자 지시 2026-12-24 1번: "템플릿은 ... 영향이 없을 것이니
    테스트로 확인")."""
    payload = {
        "living_view": "{{interp.green_vs_region}} {{interp.crime_grade_compare}}",
        "investment_view": "{{interp.trades_price_trend}} {{interp.change_share}}",
    }
    input_snapshot = {
        "interp": {
            "green_vs_region": {"text": "...", "keys": ["green.ratio_pct", "green.region_avg_pct"]},
            "crime_grade_compare": {"text": "...", "keys": ["crime.max_grad", "crime.near_grad"]},
            "trades_price_trend": {
                "text": "...",
                "keys": ["trades.recent_window_avg_price_per_m2", "trades.prior_window_avg_price_per_m2"],
            },
            "change_share": {"text": "...", "keys": ["change.total_area_m2", "change.area_share_pct"]},
        },
    }

    result = placeholders.drop_redundant_interp_fragments(payload, "template", input_snapshot)

    assert result["living_view"] == "{{interp.green_vs_region}} {{interp.crime_grade_compare}}"
    assert result["investment_view"] == "{{interp.trades_price_trend}} {{interp.change_share}}"


def test_finalize_report_payload_v5_drops_redundant_fragment_before_rendering():
    payload = {"title": "t", "answer": "{{interp.change_share}} {{interp.risk_change_present}}", "limitations": []}

    result = placeholders.finalize_report_payload(payload, _REDUNDANT_FRAGMENTS_INPUT, "custom", version="v5")

    assert result["answer"] == "개발 징후 면적이 반경 전체 면적의 12.0%를 차지해요."
