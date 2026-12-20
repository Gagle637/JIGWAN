"""리포트 출력 JSON 스키마(spec 7-3 기본 템플릿, 7-6 맞춤)."""

_TEMPLATE_EVIDENCE_ITEM = {
    "type": "object",
    "required": ["section", "index", "keys"],
    "properties": {
        "section": {"enum": ["summary", "living", "investment", "risks"]},
        "index": {"type": "integer"},
        "keys": {"type": "array", "items": {"type": "string"}},
    },
    "additionalProperties": False,
}

TEMPLATE_RESULT_SCHEMA = {
    "type": "object",
    "required": ["summary_3lines", "living_view", "investment_view", "risks", "evidence"],
    "properties": {
        "summary_3lines": {
            "type": "array",
            "minItems": 3,
            "maxItems": 3,
            "items": {"type": "string", "maxLength": 80},
        },
        "living_view": {"type": "string", "maxLength": 400},
        "investment_view": {"type": "string", "maxLength": 400},
        "risks": {
            "type": "array",
            "minItems": 0,
            "maxItems": 3,
            "items": {"type": "string", "maxLength": 120},
        },
        "evidence": {"type": "array", "items": _TEMPLATE_EVIDENCE_ITEM},
    },
    "additionalProperties": False,
}

# 맞춤 리포트는 고정된 4개 섹션이 없어, evidence.section을 자유 문자열로 둔다(7-6엔 enum이
# 없음 — 플랜 리뷰에서 결정).
_CUSTOM_EVIDENCE_ITEM = {
    "type": "object",
    "required": ["index", "keys"],
    "properties": {
        "section": {"type": "string"},
        "index": {"type": "integer"},
        "keys": {"type": "array", "items": {"type": "string"}},
    },
    "additionalProperties": False,
}

CUSTOM_RESULT_SCHEMA = {
    "type": "object",
    "required": ["title", "answer", "evidence", "limitations"],
    "properties": {
        "title": {"type": "string", "maxLength": 60},
        "answer": {"type": "string", "maxLength": 1500},
        "evidence": {"type": "array", "items": _CUSTOM_EVIDENCE_ITEM},
        "limitations": {"type": "array", "items": {"type": "string"}},
    },
    "additionalProperties": False,
}


# v3(spec 7-3)는 모델이 evidence를 안 쓰고 백엔드가 자리 표시 키로 만든다. 모델이 그래도
# evidence를 내면 실패시키지 않고 버린다(그래서 타입을 느슨하게 허용), 그 밖의 모르는
# 필드는 지금처럼 실패(additionalProperties: False)한다. 글자 수(maxLength)는 자리 표시를
# 치환한 뒤 길이로 검사해야 해서(spec 7-4-4) 스키마에는 안 둔다 — validator.py가 치환 후
# 길이를 따로 본다.
TEMPLATE_RESULT_SCHEMA_V3 = {
    "type": "object",
    "required": ["summary_3lines", "living_view", "investment_view", "risks"],
    "properties": {
        "summary_3lines": {
            "type": "array",
            "minItems": 3,
            "maxItems": 3,
            "items": {"type": "string"},
        },
        "living_view": {"type": "string"},
        "investment_view": {"type": "string"},
        "risks": {
            "type": "array",
            "minItems": 0,
            "maxItems": 3,
            "items": {"type": "string"},
        },
        "evidence": {},
    },
    "additionalProperties": False,
}

CUSTOM_RESULT_SCHEMA_V3 = {
    "type": "object",
    "required": ["title", "answer", "limitations"],
    "properties": {
        "title": {"type": "string"},
        "answer": {"type": "string"},
        "limitations": {"type": "array", "items": {"type": "string"}},
        "evidence": {},
    },
    "additionalProperties": False,
}


def schema_for(report_type: str, version: str | None = None) -> dict:
    # v4(계획 승인 메시지 2026-12-15)는 해석을 living_view·investment_view·answer "안"에
    # 사실→뜻 순서로 쓰게 할 뿐 출력 키·모양은 v3와 완전히 같아 같은 스키마를 쓴다. v5
    # (design/plans/report-v5.md §4)도 해석을 {{interp.*}} 조각으로 바꿔 쓸 뿐 출력
    # 키·모양 자체는 그대로라 같은 스키마를 쓴다.
    if version in ("v3", "v4", "v5"):
        return TEMPLATE_RESULT_SCHEMA_V3 if report_type == "template" else CUSTOM_RESULT_SCHEMA_V3
    return TEMPLATE_RESULT_SCHEMA if report_type == "template" else CUSTOM_RESULT_SCHEMA
