from reports import placeholders
from reports.prompts import build_messages, version_for


def test_build_messages_v3_template_replaces_glossary_marker():
    messages = build_messages("template", {"green": {"ratio_pct": 23.4}}, None, version="v3")
    system_content = messages[0]["content"]

    assert "<<KEY_GLOSSARY>>" not in system_content
    assert "- crime.near_grad:" in system_content


def test_build_messages_v3_custom_replaces_glossary_marker():
    messages = build_messages("custom", {"green": {"ratio_pct": 23.4}}, "질문", version="v3")
    system_content = messages[0]["content"]

    assert "<<KEY_GLOSSARY>>" not in system_content
    assert placeholders.glossary_text() in system_content


def test_build_messages_v3_replaces_grade_scale_marker():
    messages = build_messages("template", {"green": {"ratio_pct": 23.4}}, None, version="v3")
    system_content = messages[0]["content"]

    assert "<<CRIME_GRADE_SCALE>>" not in system_content
    assert placeholders.GRADE_SCALE_NOTE in system_content


def test_version_for_defaults_to_v5_for_both_template_and_custom():
    """템플릿은 6차(사용자 지시 2026-12-21 2번)에, 질문형(custom)은 8차(사용자 지시
    2026-12-24 5번)에 각각 기본이 v5로 올랐다."""
    assert version_for("template") == "v5"
    assert version_for("custom") == "v5"


def test_build_messages_v4_template_uses_hae_yo_style_and_replaces_markers():
    messages = build_messages("template", {"green": {"ratio_pct": 23.4}}, None, version="v4")
    system_content = messages[0]["content"]

    assert "<<KEY_GLOSSARY>>" not in system_content
    assert "<<CRIME_GRADE_SCALE>>" not in system_content
    assert "해요체" in system_content
    assert "평서문" not in system_content


def test_build_messages_v4_custom_uses_hae_yo_style():
    messages = build_messages("custom", {"green": {"ratio_pct": 23.4}}, "질문", version="v4")
    system_content = messages[0]["content"]

    assert "해요체" in system_content
    assert "평서문" not in system_content


def test_build_messages_identical_with_and_without_tools_key():
    """F10 1단계: tools는 리포트 글에 영향을 주면 안 된다(사용자 지시) — build_messages
    결과가 tools 유무와 무관하게 완전히 같아야 한다."""
    without_tools = {"green": {"ratio_pct": 23.4}, "missing": []}
    with_tools = {
        **without_tools,
        "tools": {
            "selected": ["assigned_elementary_school"],
            "results": {},
            "failed": {},
            "plan_error": None,
            "elapsed_s": 1.2,
        },
    }

    messages_without = build_messages("custom", without_tools, "질문", version="v5")
    messages_with = build_messages("custom", with_tools, "질문", version="v5")

    assert messages_without == messages_with


_V5_INTERP_SNAPSHOT = {
    "green": {"ratio_pct": 23.4, "region_avg_pct": 30.1, "diff_pp_abs": 6.7},
    "interp": {
        "green_vs_region": {
            "text": "녹지율이 {{green.ratio_pct}}로 지역 평균보다 {{green.diff_pp_abs}} 낮아요.",
            "keys": ["green.ratio_pct", "green.region_avg_pct", "green.diff_pp_abs"],
            "desc": "녹지율이 지역 평균보다 낮다는 설명",
        }
    },
}


def test_build_messages_v5_template_replaces_interp_catalog_marker():
    messages = build_messages("template", _V5_INTERP_SNAPSHOT, None, version="v5")
    system_content = messages[0]["content"]

    assert "<<INTERP_CATALOG>>" not in system_content
    assert "interp.green_vs_region" in system_content
    assert "녹지율이 지역 평균보다 낮다는 설명" in system_content
    assert "<<KEY_GLOSSARY>>" not in system_content
    assert "<<CRIME_GRADE_SCALE>>" not in system_content


def test_build_messages_v5_does_not_show_interp_section_in_model_input_json():
    """interp 섹션은 {"text","keys","desc"} 모양 그대로라 모델에게 보여주면 그 모양을
    베끼거나 문장틀을 옮겨 적는다(사용자 지시 2026-12-20 2번) — 모델은 <<INTERP_CATALOG>>
    (이름+설명+글자 수)만 보고, 입력 JSON 자체에는 interp가 없어야 한다."""
    messages = build_messages("template", _V5_INTERP_SNAPSHOT, None, version="v5")
    user_content = messages[1]["content"]

    assert '"interp"' not in user_content
    assert "green_vs_region" not in user_content
    assert '"green"' in user_content  # 다른 섹션은 그대로 보인다


def test_build_messages_v5_custom_replaces_interp_catalog_marker_with_empty_notice():
    messages = build_messages("custom", {"interp": {}}, "질문", version="v5")
    system_content = messages[0]["content"]

    assert "<<INTERP_CATALOG>>" not in system_content
    assert "이 입력에는 해석 조각이 없습니다" in system_content
