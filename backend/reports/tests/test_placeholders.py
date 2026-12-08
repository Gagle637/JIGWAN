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


def test_render_text_drops_duplicated_unit_symbol_immediately_after_placeholder():
    text = "면적은 {{change.total_area_m2}}㎡이며 거리는 {{change.largest_distance_m}}m입니다."
    input_snapshot = {"change": {"total_area_m2": 31732.3, "largest_distance_m": 138.8}}

    result = placeholders.render_text(text, input_snapshot)

    assert result == "면적은 31,732.3㎡이며 거리는 138.8m입니다."


def test_render_text_drops_duplicated_unit_symbol_separated_by_one_space():
    text = "최대 등급 {{crime.max_grad}} 등급입니다."
    input_snapshot = {"crime": {"max_grad": 7}}

    assert placeholders.render_text(text, input_snapshot) == "최대 등급 7등급입니다."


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


def test_render_text_does_not_mistake_connective_eogo_for_particle_i():
    """"이고"(연결 어미)가 "이"(이/가 조사)로 시작한다고 "가고"로 잘못 고치면 안 된다."""
    text = "녹지율은 {{green.ratio_pct}}이고 거래는 {{trades.count}}입니다."
    input_snapshot = {"green": {"ratio_pct": 23.4}, "trades": {"count": 87}}

    assert placeholders.render_text(text, input_snapshot) == "녹지율은 23.4%이고 거래는 87건입니다."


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
