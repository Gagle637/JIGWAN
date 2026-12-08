from reports import placeholders
from reports.prompts import build_messages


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
