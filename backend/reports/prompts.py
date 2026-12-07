"""프롬프트 파일 로드 + 메시지 조립(spec 7-2, 7-6). 프롬프트는 코드가 아닌 파일로 관리하고
버전을 report.template_version/prompt_version에 남긴다."""
import json
from pathlib import Path

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"

TEMPLATE_VERSION = "v2"
PROMPT_VERSION = "v2"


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
    input_json = json.dumps(input_snapshot, ensure_ascii=False)
    resolved_version = version or (TEMPLATE_VERSION if report_type == "template" else PROMPT_VERSION)
    system_content = _prompt_file(report_type, resolved_version).read_text(encoding="utf-8")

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
