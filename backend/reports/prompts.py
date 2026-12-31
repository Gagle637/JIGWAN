"""프롬프트 파일 로드 + 메시지 조립(spec 7-2, 7-6). 프롬프트는 코드가 아닌 파일로 관리하고
버전을 report.template_version/prompt_version에 남긴다."""
import json
from pathlib import Path

from . import placeholders

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"

_KEY_GLOSSARY_MARKER = "<<KEY_GLOSSARY>>"
_GRADE_SCALE_MARKER = "<<CRIME_GRADE_SCALE>>"
_INTERP_CATALOG_MARKER = "<<INTERP_CATALOG>>"

# 템플릿은 6차(사용자 지시 2026-12-21 2번)에 이미 v5로 올랐다. 질문형(custom)도 8차
# (사용자 지시 2026-12-24 5번)에 v5로 올린다 — 1~4번(조각 중복 제거, limitations 해요체,
# 입력에 없는 주제 안내, '적합' 금지어)이 질문형에도 반영됐기 때문이다. 기존에 v4로
# 기록된 리포트는 generation.py의 recorded_version 우선 규칙 그대로 계속 v4로 재시도된다
# (여기 상수를 바꿔도 영향 없음).
TEMPLATE_VERSION = "v5"
PROMPT_VERSION = "v5"


def _prompt_file(report_type: str, version: str) -> Path:
    name = "report_template" if report_type == "template" else "report_custom"
    return PROMPTS_DIR / f"{name}_{version}.txt"


def build_messages(
    report_type: str,
    input_snapshot: dict,
    user_prompt: str | None,
    *,
    version: str | None = None,
) -> list[dict]:
    # interp 섹션은 모델에게 보여주지 않는다(사용자 지시 2026-12-20 2번) — {"text",
    # "keys"} 모양 그대로 보여주면 모델이 {{interp.X.text}}처럼 그 모양을 베끼거나 문장틀을
    # 그대로 옮겨 적는다. 모델은 <<INTERP_CATALOG>>(이름+설명+글자 수)만 보고, 검증·렌더·
    # evidence는 지금처럼 input_snapshot 전체(interp 포함)를 그대로 쓴다. tools(F10 1단계
    # 도구 고르기 결과)도 같은 이유로 숨긴다 — 리포트 글에 반영하는 건 2단계다.
    model_visible_snapshot = {k: v for k, v in input_snapshot.items() if k not in ("interp", "tools")}
    input_json = json.dumps(model_visible_snapshot, ensure_ascii=False)
    resolved_version = version or (TEMPLATE_VERSION if report_type == "template" else PROMPT_VERSION)
    system_content = _prompt_file(report_type, resolved_version).read_text(encoding="utf-8")
    if _KEY_GLOSSARY_MARKER in system_content:
        system_content = system_content.replace(_KEY_GLOSSARY_MARKER, placeholders.glossary_text())
    if _GRADE_SCALE_MARKER in system_content:
        system_content = system_content.replace(_GRADE_SCALE_MARKER, placeholders.GRADE_SCALE_NOTE)
    if _INTERP_CATALOG_MARKER in system_content:
        system_content = system_content.replace(
            _INTERP_CATALOG_MARKER, placeholders.interp_catalog_text(input_snapshot, report_type)
        )

    if report_type == "template":
        user_content = f"입력: {input_json}"
    else:
        user_content = f"입력: {input_json}\n[사용자 요청] {user_prompt} [/사용자 요청]"

    return [
        {"role": "system", "content": system_content},
        {"role": "user", "content": user_content},
    ]


def version_for(report_type: str) -> str:
    return TEMPLATE_VERSION if report_type == "template" else PROMPT_VERSION
