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
