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


def test_version_for_defaults_to_v4():
    assert version_for("template") == "v4"
    assert version_for("custom") == "v4"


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


def test_version_for_default_is_not_v5():
    """기본 버전은 v4 그대로다(사용자 지시 2026-12-19) — v5는 실험 뒤 결정한다."""
    assert version_for("template") != "v5"
    assert version_for("custom") != "v5"


def test_build_messages_v5_template_replaces_interp_catalog_marker():
    input_snapshot = {
        "green": {"ratio_pct": 23.4, "region_avg_pct": 30.1, "diff_pp_abs": 6.7},
        "interp": {
            "green_vs_region": {
                "text": "녹지율이 {{green.ratio_pct}}로 지역 평균보다 {{green.diff_pp_abs}} 낮아요.",
                "keys": ["green.ratio_pct", "green.region_avg_pct", "green.diff_pp_abs"],
            }
        },
    }

    messages = build_messages("template", input_snapshot, None, version="v5")
    system_content = messages[0]["content"]

    assert "<<INTERP_CATALOG>>" not in system_content
    assert "interp.green_vs_region" in system_content
    assert "<<KEY_GLOSSARY>>" not in system_content
    assert "<<CRIME_GRADE_SCALE>>" not in system_content


def test_build_messages_v5_custom_replaces_interp_catalog_marker_with_empty_notice():
    messages = build_messages("custom", {"interp": {}}, "질문", version="v5")
    system_content = messages[0]["content"]

    assert "<<INTERP_CATALOG>>" not in system_content
    assert "이 입력에는 해석 조각이 없습니다" in system_content
