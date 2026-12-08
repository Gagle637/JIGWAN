"""리포트 출력 검증기(spec 7-4). v1·v2: 스키마 → evidence 키 존재·non-null → 본문 숫자
일치 → 금지어. v3: 스키마(evidence 없음) → 자리 표시 키 존재·non-null(목록 칸 번호·방향·
등급 구분 키 금지) → 자리 표시 밖 숫자 금지 → 말 단위 중복 금지 → 방향 말 일치 → 비교
문장(본래 값·비교 대상 동반) → 등급 평가어(crime.* 자리 표시가 있는 필드 전체에서 반대
평가어 금지) → 금지어 → 치환 후 글자 수. 하나라도 걸리면 실패 사유 목록을 돌려준다
(빈 리스트면 통과)."""
import re

import jsonschema

from buildings.insight import TRADES_MONTHS

from . import placeholders
from .jsonpath import MISSING, lookup_path
from .schemas import schema_for

# 천 단위 콤마(66,087.9)를 먼저 통째로 매칭해야 한다 — 일반 숫자 패턴을 먼저 쓰면 콤마에서
# 끊겨 "66"·"087.9"로 쪼개 읽고, 쪼개진 "14"가 입력의 다른 값과 우연히 같으면 실제로 틀린
# "14,811.4"를 놓친다(둘 다 입력 쪽·본문 쪽에 같은 패턴을 써야 일관된다).
NUMBER_PATTERN = re.compile(r"-?\d{1,3}(?:,\d{3})+(?:\.\d+)?|-?\d+(?:\.\d+)?")

# 입력 JSON 값이 아니라 spec이 고정한 상수·표현이라 본문에 자연스럽게 등장할 수 있는 숫자.
# - 50: crime.near_grad의 정의("건물에서 50m 이내")에 쓰는 고정 반경, 입력 JSON에 값으로는 없음.
# - 1: 범죄 지표는 "최근 1년 범죄 발생 밀도"로만 표현해야 하는 CLAUDE.md의 고정 문구.
# - 0: "0건"처럼 빈 값을 설명할 때 흔히 쓰고, 오탐 위험보다 놓칠 위험이 거의 없음.
# - TRADES_MONTHS(24): 실거래 조회 기간은 서비스가 고정한 상수라 trades가 통째로 null이어도
#   "최근 TRADES_MONTHS개월간 거래 없음"처럼 본문에 등장할 수 있다.
_ALWAYS_ALLOWED_NUMBERS = {0, 0.0, 1, 1.0, 50, 50.0, TRADES_MONTHS, float(TRADES_MONTHS)}

# spec 7-4 예시 + CLAUDE.md의 "'위험' 표현 금지"(9단계 crime에서도 같은 이유로 넓게 잡음) +
# v3(spec 7-2)에서 더한 "안전" 단정 금지.
FORBIDDEN_PHRASES = ["매수 추천", "매도 추천", "반드시", "확실히 오른다", "위험", "안전"]

# 금지어 대신 쓸 수 있는 표현(재시도 피드백에 같이 적어 모델이 매번 다른 금지어로 또
# 틀리지 않게 한다). 매수·매도 권유·단정 표현은 자연스러운 대체어가 없어 "빼고 다시 써라"로
# 안내한다.
_FORBIDDEN_PHRASE_REPLACEMENTS = {"위험": "주의가 필요·유의할 점", "안전": "주의가 필요·유의할 점"}

# 방향 자리 표시(*_pp_abs)가 들어간 문장(마침표 기준)에서 실제 방향과 맞는 말이 있는지 볼
# 때 쓰는 표시어. "높"·"낮"은 "높음"·"낮음" 외에 "높아"·"낮은" 같은 활용형도 같이 잡힌다.
_HIGH_WORD = "높"
_LOW_WORD = "낮"

_TEMPLATE_LENGTH_LIMITS = {"summary_3lines": 80, "living_view": 400, "investment_view": 400, "risks": 120}
_CUSTOM_LENGTH_LIMITS = {"title": 60, "answer": 1500}


def _parse_number(raw: str) -> float | None:
    try:
        return float(raw.replace(",", ""))
    except ValueError:
        return None


def _collect_numbers(data) -> set:
    """입력 JSON의 모든 숫자값과, 문자열 안에 섞인 숫자(날짜 등)까지 모두 모은다 —
    "2009-11-20"처럼 날짜가 본문에 그대로 인용돼도 숫자 불일치로 잘못 걸리지 않게 한다."""
    numbers = set()

    def walk(value):
        if isinstance(value, bool):
            return
        if isinstance(value, (int, float)):
            numbers.add(round(float(value), 1))
            numbers.add(round(float(value)))
        elif isinstance(value, str):
            for match in NUMBER_PATTERN.finditer(value):
                num = _parse_number(match.group())
                if num is None:
                    continue
                numbers.add(round(num, 1))
                numbers.add(round(num))
        elif isinstance(value, dict):
            for v in value.values():
                walk(v)
        elif isinstance(value, list):
            for v in value:
                walk(v)

    walk(data)
    return numbers


def _text_fields(payload: dict, report_type: str) -> list[str]:
    if report_type == "template":
        fields = list(payload.get("summary_3lines") or [])
        fields.append(payload.get("living_view") or "")
        fields.append(payload.get("investment_view") or "")
        fields.extend(payload.get("risks") or [])
        return fields
    return [payload.get("title") or "", payload.get("answer") or ""]


def _labeled_prose_fields(payload: dict, report_type: str) -> list[tuple[str, int | None, str]]:
    """독자가 읽는 문장을 (필드 이름, 줄 번호, 원문)으로 — 금지어·자리 표시 검사 둘 다
    "어느 필드인지"를 재시도 피드백에 적어야 해서 label이 필요하다."""
    if report_type == "template":
        fields = [("summary_3lines", i, line) for i, line in enumerate(payload.get("summary_3lines") or [])]
        fields.append(("living_view", None, payload.get("living_view") or ""))
        fields.append(("investment_view", None, payload.get("investment_view") or ""))
        fields += [("risks", i, line) for i, line in enumerate(payload.get("risks") or [])]
        return fields
    fields = [("title", None, payload.get("title") or ""), ("answer", None, payload.get("answer") or "")]
    fields += [("limitations", i, line) for i, line in enumerate(payload.get("limitations") or [])]
    return fields


def _deduplicated(errors: list[str]) -> list[str]:
    seen: set[str] = set()
    deduped = []
    for error in errors:
        if error not in seen:
            seen.add(error)
            deduped.append(error)
    return deduped


def _forbidden_phrase_errors(payload: dict, report_type: str) -> list[str]:
    """evidence.section 같은 분류용 문자열(예: 맞춤 리포트가 치안 항목을 "안전"으로
    분류하는 것)은 금지어 대상이 아니다 — spec 7-4의 금지어는 "안전하다"는 단정을 막는
    것이지 주제 이름을 막는 게 아니라, _labeled_prose_fields(독자가 읽는 문장만)로 본다.
    필드 이름과 대신 쓸 표현을 같이 알려줘야 재시도에서 또 다른 금지어로 틀리지 않는다."""
    errors = []
    for field, index, text in _labeled_prose_fields(payload, report_type):
        label = field if index is None else f"{field}[{index}]"
        for phrase in FORBIDDEN_PHRASES:
            if phrase in text:
                replacement = _FORBIDDEN_PHRASE_REPLACEMENTS.get(phrase)
                hint = f" '{replacement}' 같은 표현으로 바꿔 쓴다." if replacement else " 이 표현 없이 다시 쓴다."
                errors.append(f"{label}에 금지어 '{phrase}'가 있습니다.{hint}")
    return errors


def _schema_error_message(exc: jsonschema.ValidationError) -> str:
    """80자 제한처럼 흔한 실패는 재시도 때 "몇 번째 줄이 몇 자인지"까지 알려줘야 모델이
    바로 고칠 수 있다 — jsonschema의 기본 메시지는 글자 수를 말해주지 않는다."""
    if exc.validator == "maxLength" and exc.path and isinstance(exc.instance, str):
        field = exc.path[0]
        actual_len = len(exc.instance)
        limit = exc.validator_value
        if len(exc.path) >= 2 and isinstance(exc.path[1], int):
            line_no = exc.path[1] + 1
            return (
                f"스키마 위반: {field}의 {line_no}번째 줄이 {actual_len}자로 "
                f"{limit}자 제한을 넘었습니다."
            )
        return f"스키마 위반: {field}이(가) {actual_len}자로 {limit}자 제한을 넘었습니다."
    return f"스키마 위반: {exc.message}"


def _check_rendered_length(field: str, index: int | None, text: str, limit: int) -> list[str]:
    if len(text) <= limit:
        return []
    if index is not None:
        return [
            f"스키마 위반(치환 후): {field}의 {index + 1}번째 줄이 {len(text)}자로 "
            f"{limit}자 제한을 넘었습니다."
        ]
    return [f"스키마 위반(치환 후): {field}이(가) {len(text)}자로 {limit}자 제한을 넘었습니다."]


def _v3_length_errors(rendered: dict, report_type: str) -> list[str]:
    errors = []
    if report_type == "template":
        for i, line in enumerate(rendered["summary_3lines"]):
            errors += _check_rendered_length("summary_3lines", i, line, _TEMPLATE_LENGTH_LIMITS["summary_3lines"])
        errors += _check_rendered_length("living_view", None, rendered["living_view"], _TEMPLATE_LENGTH_LIMITS["living_view"])
        errors += _check_rendered_length(
            "investment_view", None, rendered["investment_view"], _TEMPLATE_LENGTH_LIMITS["investment_view"]
        )
        for i, line in enumerate(rendered["risks"]):
            errors += _check_rendered_length("risks", i, line, _TEMPLATE_LENGTH_LIMITS["risks"])
    else:
        errors += _check_rendered_length("title", None, rendered["title"], _CUSTOM_LENGTH_LIMITS["title"])
        errors += _check_rendered_length("answer", None, rendered["answer"], _CUSTOM_LENGTH_LIMITS["answer"])
    return errors


def _stray_number_errors(text: str) -> list[str]:
    stripped = placeholders.PLACEHOLDER_PATTERN.sub("", text)
    errors = []
    for match in NUMBER_PATTERN.finditer(stripped):
        num = _parse_number(match.group())
        if num is None:
            continue
        if round(num, 1) not in _ALWAYS_ALLOWED_NUMBERS and round(num) not in _ALWAYS_ALLOWED_NUMBERS:
            errors.append(
                f"본문에 숫자 '{match.group()}'를 자리 표시 없이 직접 썼습니다"
                "(숫자가 필요하면 {{키.경로}} 자리 표시를 써야 합니다)."
            )
    return errors


def _v3_placeholder_key_errors(key: str) -> list[str]:
    if placeholders.has_list_index(key):
        return [
            f"자리 표시에 목록 칸 번호를 쓸 수 없습니다: '{{{{{key}}}}}' "
            "(목록 값은 미리 계산된 필드를 써라)"
        ]
    leaf = key.rsplit(".", 1)[-1]
    if leaf.endswith("_direction"):
        return [
            f"방향 값 '{{{{{key}}}}}'는 자리 표시로 쓸 수 없습니다"
            "(그대로 쓰면 '낮음으로 낮음 편이며'처럼 어색해진다). "
            "높고 낮음은 자연스러운 말로 쓰고, 차이는 *_abs 자리 표시로 쓴다."
        ]
    if leaf.endswith("_grad_level"):
        return [
            f"등급 구분 값 '{{{{{key}}}}}'는 자리 표시로 쓸 수 없습니다"
            "(그대로 끼워 넣으면 '고등급 아님으로 판단됩니다'처럼 어색해진다). "
            "등급 구분은 그 값에 맞는 자연스러운 말로 쓰고, 등급 자체는 *_grad 자리 표시로 쓴다."
        ]
    return []


def _word_unit_errors(text: str) -> list[str]:
    """"{{x_m2}}제곱미터"처럼 기호가 아닌 말 단위를 자리 표시 뒤에 또 쓰면, 렌더러가
    조용히 지우는 기호 단위 중복과 달리 검증 실패로 되돌린다(계획 승인 메시지 2026-12-08
    1번) — 말 단위는 문장에 자연스럽게 섞여 있어 렌더러가 안전하게 지울 수 없다."""
    errors = []
    for match in placeholders.PLACEHOLDER_PATTERN.finditer(text):
        rest = text[match.end() :]
        rest = rest[1:] if rest.startswith(" ") else rest
        for alias in placeholders.WORD_UNIT_ALIASES:
            if rest.startswith(alias):
                errors.append(
                    f"자리 표시 '{{{{{match.group(1)}}}}}' 뒤에 단위를 글자로 또 썼습니다"
                    f"('{alias}'). 자리 표시는 단위까지 포함해 나온다. 뒤에 단위를 쓰지 마라."
                )
                break
    return errors


def _split_into_sentences(text: str) -> list[str]:
    """"." 기준으로 나누되, 자리 표시 키 안의 점(green.diff_pp_abs)에서는 쪼개지 않는다
    — 그냥 text.split(".")을 쓰면 자리 표시 자체가 두 조각으로 잘려 그 안의 키를
    못 찾는다."""
    placeholder_spans = [m.span() for m in placeholders.PLACEHOLDER_PATTERN.finditer(text)]

    def _inside_placeholder(pos: int) -> bool:
        return any(start <= pos < end for start, end in placeholder_spans)

    sentences = []
    start = 0
    for i, ch in enumerate(text):
        if ch == "." and not _inside_placeholder(i):
            sentences.append(text[start : i + 1])
            start = i + 1
    sentences.append(text[start:])
    return sentences


def _direction_key_for(pp_abs_key: str) -> str | None:
    if pp_abs_key.endswith("_pp_abs"):
        return pp_abs_key[: -len("_pp_abs")] + "_direction"
    return None


def _direction_consistency_errors(text: str, input_snapshot: dict) -> list[str]:
    """*_pp_abs 자리 표시가 들어간 문장(마침표 기준)에, 그 짝인 *_direction 값과 맞는
    "높"·"낮" 말이 있고 반대말은 없어야 한다(계획 승인 메시지 2026-12-08 2번) — 모델이
    방향을 자리 표시 없이 자연스러운 말로 쓰게 하는 대신, 그 말이 실제 방향과 맞는지는
    여기서 확인한다."""
    errors = []
    for sentence in _split_into_sentences(text):
        for key in placeholders.extract_keys(sentence):
            direction_key = _direction_key_for(key)
            if direction_key is None:
                continue
            direction = lookup_path(direction_key, input_snapshot)
            if direction is MISSING or direction is None:
                continue
            has_high = _HIGH_WORD in sentence
            has_low = _LOW_WORD in sentence
            if direction == "높음" and not (has_high and not has_low):
                errors.append(
                    f"'{{{{{key}}}}}'가 들어간 문장의 방향이 실제 값(높음)과 안 맞습니다. "
                    "'높다'는 뜻의 말을 쓰고 '낮다'는 말은 쓰지 마라."
                )
            elif direction == "낮음" and not (has_low and not has_high):
                errors.append(
                    f"'{{{{{key}}}}}'가 들어간 문장의 방향이 실제 값(낮음)과 안 맞습니다. "
                    "'낮다'는 뜻의 말을 쓰고 '높다'는 말은 쓰지 마라."
                )
            elif direction == "같음" and (has_high or has_low):
                errors.append(
                    f"'{{{{{key}}}}}'가 들어간 문장의 방향이 실제 값(같음)과 안 맞습니다. "
                    "'높다'·'낮다' 모두 쓰지 마라."
                )
    return errors


def _comparison_base_keys_for(abs_key: str) -> tuple[str, str] | None:
    if not abs_key.endswith(".diff_pp_abs"):
        return None
    prefix = abs_key[: -len(".diff_pp_abs")]
    return f"{prefix}.ratio_pct", f"{prefix}.region_avg_pct"


def _comparison_sentence_errors(text: str) -> list[str]:
    """차이 값(*_abs)만 있는 문장은 그 값이 본래 값처럼 읽힌다(계획 승인 메시지
    2026-12-08 2번: "녹지율은 45.9%p 낮습니다"처럼 비교 대상·본래 값이 빠지면 차이 값이
    녹지율 자체처럼 읽힌다) — 같은 문장에 본래 값·비교 대상 키도 함께 있어야 한다."""
    errors = []
    for sentence in _split_into_sentences(text):
        keys_in_sentence = placeholders.extract_keys(sentence)
        for key in keys_in_sentence:
            base_keys = _comparison_base_keys_for(key)
            if base_keys is None:
                continue
            missing = [k for k in base_keys if k not in keys_in_sentence]
            if missing:
                missing_placeholders = ", ".join(f"'{{{{{m}}}}}'" for m in missing)
                errors.append(
                    f"'{{{{{key}}}}}'가 들어간 문장에 {missing_placeholders}가 없습니다. "
                    "차이 값만 쓰면 본래 값처럼 읽히니 본래 값·비교 대상도 같은 문장에 써라."
                )
    return errors


# 등급 자기평가를 막는 구체적인 평가어(계획 승인 메시지 2026-12-08 2번: "평가어 목록은
# 코드 한 곳에 둬라"). "높"·"낮" 한 글자가 아니라 구체적인 구절만 막아, 같은 필드에 섞여
# 쓰이는 다른 문맥(green.diff_direction의 "낮습니다" 등)까지 걸리지 않게 한다.
_HIGH_GRADE_EVAL_PHRASES = ["밀도가 높", "높은 등급", "높은 지역", "높은 수준", "높은 편"]
_LOW_GRADE_EVAL_PHRASES = ["밀도가 낮", "낮은 등급", "낮은 지역", "낮은 수준", "낮은 편"]


def _crime_grade_is_high(input_snapshot: dict) -> bool:
    for key in ("crime.max_grad_level", "crime.near_grad_level"):
        if lookup_path(key, input_snapshot) == "고등급":
            return True
    return False


def _field_grade_evaluation_errors(label: str, text: str, input_snapshot: dict) -> list[str]:
    """범죄 등급을 적은 문장과 스스로 평가하는 문장이 나뉘면 문장 단위 검사로는 빠져나간다
    (계획 승인 메시지 2026-12-08 2번: 166047 "밀도가 높은 지역이 포함되어"가 등급을 적은
    문장과 다른 문장에 있어 못 잡혔다) — 그래서 crime.* 자리 표시가 하나라도 있는 필드
    전체를 검사 범위로 한다."""
    if not any(key.startswith("crime.") for key in placeholders.extract_keys(text)):
        return []
    is_high = _crime_grade_is_high(input_snapshot)
    phrases = _LOW_GRADE_EVAL_PHRASES if is_high else _HIGH_GRADE_EVAL_PHRASES
    level_desc = "고등급" if is_high else "고등급 아님"
    errors = []
    for phrase in phrases:
        if phrase in text:
            errors.append(
                f"{label}에 실제 등급({level_desc})과 반대되는 평가 표현 '{phrase}'가 있습니다. "
                "등급 평가는 스스로 하지 말고 crime.max_grad·crime.near_grad 값과 "
                "자연스러운 말로만 쓴다."
            )
    return errors


def _validate_report_v1v2(payload, input_snapshot: dict, report_type: str) -> list[str]:
    errors: list[str] = []

    try:
        jsonschema.validate(payload, schema_for(report_type))
    except jsonschema.ValidationError as exc:
        return [_schema_error_message(exc)]  # 스키마가 안 맞으면 이후 검사는 의미 없음

    for item in payload.get("evidence", []):
        for key in item.get("keys", []):
            value = lookup_path(key, input_snapshot)
            if value is MISSING:
                errors.append(f"evidence 키 '{key}'가 입력 JSON에 없습니다.")
            elif value is None:
                errors.append(f"evidence 키 '{key}'의 값이 null입니다.")

    allowed_numbers = _collect_numbers(input_snapshot) | _ALWAYS_ALLOWED_NUMBERS
    for text in _text_fields(payload, report_type):
        for match in NUMBER_PATTERN.finditer(text):
            num = _parse_number(match.group())
            if num is None:
                continue
            if round(num, 1) not in allowed_numbers and round(num) not in allowed_numbers:
                errors.append(f"본문의 숫자 '{match.group()}'가 입력값과 일치하지 않습니다.")

    errors.extend(_forbidden_phrase_errors(payload, report_type))

    return _deduplicated(errors)


def _validate_report_v3(payload, input_snapshot: dict, report_type: str) -> list[str]:
    try:
        jsonschema.validate(payload, schema_for(report_type, "v3"))
    except jsonschema.ValidationError as exc:
        return [_schema_error_message(exc)]  # 스키마가 안 맞으면 이후 검사는 의미 없음

    errors: list[str] = []
    for field, index, text in _labeled_prose_fields(payload, report_type):
        label = field if index is None else f"{field}[{index}]"
        for key in placeholders.extract_keys(text):
            key_errors = _v3_placeholder_key_errors(key)
            if key_errors:
                errors.extend(key_errors)
                continue
            value = lookup_path(key, input_snapshot)
            if value is MISSING:
                errors.append(f"자리 표시 키 '{key}'가 입력 JSON에 없습니다.")
            elif value is None:
                errors.append(f"자리 표시 키 '{key}'의 값이 null입니다.")
        errors.extend(_stray_number_errors(text))
        errors.extend(_word_unit_errors(text))
        errors.extend(_direction_consistency_errors(text, input_snapshot))
        errors.extend(_comparison_sentence_errors(text))
        errors.extend(_field_grade_evaluation_errors(label, text, input_snapshot))

    errors.extend(_forbidden_phrase_errors(payload, report_type))

    if errors:
        return _deduplicated(errors)

    rendered = placeholders.finalize_report_payload(payload, input_snapshot, report_type)
    errors.extend(_v3_length_errors(rendered, report_type))
    return _deduplicated(errors)


def validate_report(payload, input_snapshot: dict, report_type: str, version: str | None = None) -> list[str]:
    if version == "v3":
        return _validate_report_v3(payload, input_snapshot, report_type)
    return _validate_report_v1v2(payload, input_snapshot, report_type)
