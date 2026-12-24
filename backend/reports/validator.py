"""리포트 출력 검증기(spec 7-4). v1·v2: 스키마 → evidence 키 존재·non-null → 본문 숫자
일치 → 금지어. v3: 스키마(evidence 없음) → 자리 표시 키 존재·non-null(목록 칸 번호·방향·
등급 구분 키 금지) → 자리 표시 밖 숫자 금지 → 말 단위 중복 금지(기호 단위 중복은 검증
실패가 아니라 placeholders.render_text가 렌더 단계에서 조용히 지운다) → 방향 말 일치 →
보합인데 오르내림 말을 쓰지 않는지(_trend_flat_errors) → 비교 문장(본래 값·비교 대상
동반) → 등급 평가어(crime.* 자리 표시가 있는 필드 전체에서 반대 평가어·반대 "고등급"
긍정·부정 표현 금지) → 금지어 → 치환 후 글자 수. v4(계획 승인 메시지 2026-12-15,
2026-12-16, 2026-12-17)는 v3와 같은 검사를 전부 거치고(_validate_v3_core), 그 위에
해석이 허용된 필드(living_view·investment_view·answer)의 문장마다 근거 자리 표시가
있는지(_interpretive_placeholder_errors), 문장이 해요체로 끝나는지(_hae_yo_ending_errors),
risks에 "문제없음"류 문장만 있지 않은지(_risks_no_concern_errors), 해석 허용 필드의 한
문장에 서로 다른 주제(green·crime·trades·change)가 섞여 인과처럼 읽히지 않는지
(_cross_topic_causal_errors)를 더 본다. 같은 문장이 여러 필드에 반복되는 것은 더 이상
검증 실패가 아니다 — placeholders.finalize_report_payload(version="v4")가 렌더 단계에서
뒤쪽 필드의 중복 문장을 지운다(계획 승인 메시지 2026-12-17 1번). v5(design/plans/
report-v5.md §7-2, 사용자 지시 2026-12-19)는 해석을 직접 쓰지 않고 조건이 맞을 때만
존재하는 {{interp.*}} 조각으로만 말한다 — _validate_v3_core를 공유하되 방향·비교·보합
검사 세 개는 안 걸고(_v5_placeholder_key_errors가 그 값을 애초에 자리 표시로 못 쓰게
막아 그 실패 모드 자체가 안 생긴다) 비교·판단 어휘 금지(_judgment_vocabulary_errors)·
필드별 허용 조각(_disallowed_field_fragment_errors)·필드별 최소 1개 조각
(_min_one_fragment_errors)·조각 단독 문장(_fragment_standalone_sentence_errors)·해요체
(스킵 포함)·_cross_topic_causal_errors를 더 본다. 하나라도 걸리면 실패 사유 목록을
돌려준다(빈 리스트면 통과). risks는 5차(사용자 지시 2026-12-20)부터 모델이 쓰지 않고
generation.py가 validate_report보다 먼저 부르는 placeholders.backfill_risks가 채운다 —
그래서 허용 조각·최소 1개·단독 문장 검사는 risks에 걸지 않는다(_disallowed_field_
fragment_errors·_fragment_standalone_sentence_errors가 risks를 건너뛰고,
V5_FRAGMENT_FIELDS에서 risks를 빼 _min_one_fragment_errors도 risks를 안 본다). 같은
5차에서 summary_3lines가 문자열 1개로 와도(문장이 정확히 3개면) placeholders.split_
summary_if_single_string이 스키마 검사 전에 3개 줄로 나누고, living_view·investment_view·
answer에 쓸 수 있는 조각이 있는데 하나도 안 쓰면 placeholders.auto_fill_missing_min_
fragment가 재시도 대신 끝에 하나 덧붙인다(치환 후 글자 수를 넘기면 건너뜀) — 둘 다
generation.py의 사전 보정이라 여기(validator.py)에는 검사 자체가 그대로 남는다(사전
보정이 실패할 수도 있으므로). placeholders.split_sentences도 5차에서 {{interp.*}} 토큰
뒤 공백을 문장 경계로 보게 고쳐져, 조각 토큰에 뒤이어 마침표 없이 새 문장을 쓴 원문도
_fragment_standalone_sentence_errors가 더 정확히 나눠 본다."""
import re

import jsonschema

from buildings.insight import TRADES_MONTHS
from crime.radius_stats import HIGH_GRAD_THRESHOLD

from . import placeholders
from .jsonpath import MISSING, lookup_path
from .schemas import schema_for
from .snapshot import TREND_HALF_MONTHS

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
# - 10, HIGH_GRAD_THRESHOLD(8): 범죄 등급 체계 자체가 고정한 눈금(GRADE_SCALE_NOTE로 이미
#   프롬프트에 알려준 값)이라, v4 해석 문장이 "10단계 중 고등급(8등급 이상)" 같은 등급
#   체계 설명을 쓸 수 있게 허용한다(계획 승인 메시지 2026-12-15 4번).
# - TREND_HALF_MONTHS(12): 실거래 추세를 "최근 12개월"·"그 전 12개월"로 설명할 때 쓰는
#   서비스 고정 상수(사용자 지시 2026-12-20) — TRADES_MONTHS와 같은 이유로, 리터럴 12가
#   아니라 snapshot.py의 상수 참조를 쓴다(TRADES_MONTHS//2가 바뀌면 같이 따라가게).
_ALWAYS_ALLOWED_NUMBERS = {
    0, 0.0, 1, 1.0, 50, 50.0, 10, 10.0,
    TRADES_MONTHS, float(TRADES_MONTHS),
    HIGH_GRAD_THRESHOLD, float(HIGH_GRAD_THRESHOLD),
    TREND_HALF_MONTHS, float(TREND_HALF_MONTHS),
}

# spec 7-4 예시 + CLAUDE.md의 "'위험' 표현 금지"(9단계 crime에서도 같은 이유로 넓게 잡음) +
# v3(spec 7-2)에서 더한 "안전" 단정 금지 + v4(계획 승인 메시지 2026-12-15)가 더한 근거 없는
# 종합 판정·추천·미래 예측 금지어. 활용형까지 substring으로 잡히게 어간만 적는다("위험"·
# "안전"과 같은 방식). v3·v4 둘 다 이 목록을 그대로 거치므로 v3 리포트에도 바로 적용된다.
# "오를 "·"내릴 "은 뒤에 공백을 둬 "오를 것"·"오를 전망"·"오를 수"처럼 미래형 어미(-ㄹ) 뒤에
# 오는 말을 넓게 잡는다 — "오르는"·"올랐어요"는 "오를"이라는 글자열 자체를 포함하지 않아
# 안 걸린다(이미 관측된 추세 서술은 허용). "것으로 보인다"류는 처음에 후보로 뒀지만 데모
# 리포트의 실제 문구("개발 징후가 ... 관측돼 ... 바뀌고 있는 것으로 보입니다" — 이미 관측된
# 변화를 말하는 것이지 미래 예측이 아니다)에서 오탐이 확인돼 뺐다.
FORBIDDEN_PHRASES = [
    "매수 추천",
    "매도 추천",
    "반드시",
    "확실히 오른다",
    "위험",
    "안전",
    "적합",
    "살기 좋",
    "추천",
    "유망",
    "투자 가치가 높",
    "저평가",
    "고평가",
    "최적",
    "이상적",
    "오를 것",
    "내릴 것",
    "떨어질 것",
    "상승할 것",
    "하락할 것",
    "오를 ",
    "내릴 ",
    "전망",
    "예상",
    "예측",
]

# 금지어 대신 쓸 수 있는 표현(재시도 피드백에 같이 적어 모델이 매번 다른 금지어로 또
# 틀리지 않게 한다). 매수·매도 권유·단정 표현은 자연스러운 대체어가 없어 "빼고 다시 써라"로
# 안내한다.
_FORBIDDEN_PHRASE_REPLACEMENTS = {"위험": "주의가 필요·유의할 점", "안전": "주의가 필요·유의할 점"}

# 종합 판정·추천어 공통 힌트("매수 추천" 등과 달리 대체할 단어가 하나가 아니라 "쓰는 방식"
# 자체를 바꿔야 해서 _FORBIDDEN_PHRASE_REPLACEMENTS의 1:1 치환 대신 공통 문구를 쓴다).
_JUDGMENT_PHRASES = {
    "적합", "살기 좋", "추천", "유망", "투자 가치가 높", "저평가", "고평가",
    "최적", "이상적",
}
_JUDGMENT_HINT = " 입력 값과 비교 기준을 근거로 그 항목 하나의 뜻만 설명하는 문장으로 바꿔 쓴다(여러 항목을 합친 결론은 내리지 않는다)."
_PREDICTION_PHRASES = {
    "오를 것", "내릴 것", "떨어질 것", "상승할 것", "하락할 것", "오를 ", "내릴 ",
    "전망", "예상", "예측",
}
_PREDICTION_HINT = " 미래를 예측하지 말고, 이미 관측된 추세(trend_direction)를 설명하는 문장으로 바꿔 쓴다."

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
                if phrase in _JUDGMENT_PHRASES:
                    hint = _JUDGMENT_HINT
                elif phrase in _PREDICTION_PHRASES:
                    hint = _PREDICTION_HINT
                else:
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


# v5(design/plans/report-v5.md §7-2) 전용 — interp 조각 "안에서만" 쓰는 비교·추세 계산값.
# 접미사 패턴(leaf.endswith("_diff_pp_abs"))은 leaf가 "diff_pp_abs"인 green.diff_pp_abs를
# 못 막는다("_diff_pp_abs"가 leaf보다 길어 애초에 매치가 성립하지 않는다) — 그래서 명시적
# 키 집합을 쓴다(사용자 지시 2026-12-19 1번). reports/snapshot.py의 _add_green_direction_
# fields·_add_green_yoy_fields·_add_trades_trend_fields·_add_trades_volume_fields가 만드는
# 전체 계산값을 대조해 빠짐없이 추렸다 — *_direction은 이미 위에서 접미사로 막으므로 여기엔
# 안 넣는다.
_V5_INTERP_ONLY_KEYS = frozenset(
    {
        "green.diff_pp",
        "green.diff_pp_abs",
        "green.yoy_diff_pp",
        "green.yoy_diff_pp_abs",
        "trades.trend_diff_per_m2",
        "trades.trend_diff_pct",
        "trades.volume_trend_diff_count",
        "trades.volume_trend_diff_pct",
    }
)


def _v5_placeholder_key_errors(key: str) -> list[str]:
    errors = _v3_placeholder_key_errors(key)  # 목록 칸 번호·_direction·_grad_level은 그대로
    if errors:
        return errors
    if key in _V5_INTERP_ONLY_KEYS:
        return [
            f"'{{{{{key}}}}}'는 interp 조각 안에서만 쓰는 값이라 직접 자리 표시로 쓸 수 "
            "없습니다. 이 값을 말하고 싶으면 해당하는 {{interp.*}} 조각을 써라."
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


# (차이 자리 표시 키) → (방향 키, 같은 문장에 같이 있어야 하는 본래값·비교대상 키 쌍 또는
# None). v4(계획 승인 메시지 2026-12-15 4번)가 trades 추세 쌍을 추가하면서 green 전용이던
# 하드코딩을 작은 매핑으로 바꿨다 — 키가 늘어도 본문 로직은 그대로다.
_PAIRED_DIFF_KEYS: dict[str, tuple[str, tuple[str, str] | None]] = {
    "green.diff_pp_abs": ("green.diff_direction", ("green.ratio_pct", "green.region_avg_pct")),
    "trades.trend_diff_per_m2": (
        "trades.trend_direction",
        ("trades.recent_window_avg_price_per_m2", "trades.prior_window_avg_price_per_m2"),
    ),
    "trades.trend_diff_pct": (
        "trades.trend_direction",
        ("trades.recent_window_avg_price_per_m2", "trades.prior_window_avg_price_per_m2"),
    ),
}


def _direction_key_for(abs_key: str) -> str | None:
    pair = _PAIRED_DIFF_KEYS.get(abs_key)
    return pair[0] if pair else None


# (방향 키) → (높은 쪽 말 조각들, 낮은 쪽 말 조각들, 높은 값 문자열, 낮은 값 문자열, 같음
# 값 문자열). green은 "높"·"낮" 한 글자로 활용형을 다 잡지만, trades.trend_direction은
# "상승"/"오르"·"하락"/"내리"/"떨어지"처럼 말 조각이 여러 개라 축마다 다른 낱말 집합이
# 필요하다(v4, 계획 승인 메시지 2026-12-15 4번).
_DIRECTION_WORDS: dict[str, tuple[tuple[str, ...], tuple[str, ...], str, str, str]] = {
    "green.diff_direction": (("높",), ("낮",), "높음", "낮음", "같음"),
    # "오르다"·"떨어지다"는 르/으 불규칙 활용이라 과거형·연결형에서 어간("오르"·"떨어지")이
    # 그대로 안 남는다(올랐다·떨어졌다) — 비과거형·과거형 어간을 따로 적는다.
    "trades.trend_direction": (
        ("상승", "오르", "올랐", "올라"),
        ("하락", "내리", "내렸", "떨어지", "떨어졌"),
        "상승",
        "하락",
        "보합",
    ),
}


def _direction_consistency_errors(text: str, input_snapshot: dict) -> list[str]:
    """차이 자리 표시(*_pp_abs·trades.trend_diff_* 등)가 들어간 문장(마침표 기준)에, 그
    짝인 방향 값과 맞는 말이 있고 반대말은 없어야 한다(계획 승인 메시지 2026-12-08 2번) —
    모델이 방향을 자리 표시 없이 자연스러운 말로 쓰게 하는 대신, 그 말이 실제 방향과
    맞는지는 여기서 확인한다."""
    errors = []
    for sentence in placeholders.split_sentences(text):
        for key in placeholders.extract_keys(sentence):
            direction_key = _direction_key_for(key)
            if direction_key is None:
                continue
            direction = lookup_path(direction_key, input_snapshot)
            if direction is MISSING or direction is None:
                continue
            words = _DIRECTION_WORDS.get(direction_key)
            if words is None:
                continue
            high_words, low_words, high_value, low_value, same_value = words
            has_high = any(w in sentence for w in high_words)
            has_low = any(w in sentence for w in low_words)
            if direction == high_value and not (has_high and not has_low):
                errors.append(
                    f"'{{{{{key}}}}}'가 들어간 문장의 방향이 실제 값({high_value})과 안 맞습니다. "
                    f"'{high_value}'에 맞는 말을 쓰고 '{low_value}'에 맞는 말은 쓰지 마라."
                )
            elif direction == low_value and not (has_low and not has_high):
                errors.append(
                    f"'{{{{{key}}}}}'가 들어간 문장의 방향이 실제 값({low_value})과 안 맞습니다. "
                    f"'{low_value}'에 맞는 말을 쓰고 '{high_value}'에 맞는 말은 쓰지 마라."
                )
            elif direction == same_value and (has_high or has_low):
                errors.append(
                    f"'{{{{{key}}}}}'가 들어간 문장의 방향이 실제 값({same_value})과 안 맞습니다. "
                    f"'{high_value}'·'{low_value}' 모두 쓰지 마라."
                )
    return errors


# v5(사용자 지시 2026-12-24, 12차) — trades.latest_median_price_per_m2·trades.latest_count는
# "집계 기간 중 거래가 있던 가장 최근 달"의 값이라, 그 달이 몇 월인지(trades.latest_ym)
# 없이 쓰면 바로 다음 문장의 "최근 12개월 48건" 같은 기간 집계와 모순처럼 읽힌다(59번
# 리포트 투자 관점: "실거래가 중앙값은 307.1만원/㎡예요. 거래 건수는 3건이에요."가 바로
# 뒤 최근 12개월 집계와 헷갈렸다).
_LATEST_TRADE_VALUE_KEYS = ("trades.latest_median_price_per_m2", "trades.latest_count")


def _latest_trade_period_errors(text: str) -> list[str]:
    errors = []
    for sentence in placeholders.split_sentences(text):
        keys_in_sentence = placeholders.extract_keys(sentence)
        used = [key for key in _LATEST_TRADE_VALUE_KEYS if key in keys_in_sentence]
        if used and "trades.latest_ym" not in keys_in_sentence:
            used_placeholders = "·".join(f"'{{{{{key}}}}}'" for key in used)
            errors.append(
                f"{used_placeholders}를 쓴 문장에 '{{{{trades.latest_ym}}}}'가 없습니다. "
                "최근 거래월 값은 그 달({{trades.latest_ym}})을 함께 써라. 예: "
                "'{{trades.latest_ym}} 실거래가 중앙값은 "
                "{{trades.latest_median_price_per_m2}}예요.'"
            )
    return errors


def _comparison_base_keys_for(abs_key: str) -> tuple[str, str] | None:
    pair = _PAIRED_DIFF_KEYS.get(abs_key)
    return pair[1] if pair else None


def _comparison_sentence_errors(text: str) -> list[str]:
    """차이 값(*_abs)만 있는 문장은 그 값이 본래 값처럼 읽힌다(계획 승인 메시지
    2026-12-08 2번: "녹지율은 45.9%p 낮습니다"처럼 비교 대상·본래 값이 빠지면 차이 값이
    녹지율 자체처럼 읽힌다) — 같은 문장에 본래 값·비교 대상 키도 함께 있어야 한다."""
    errors = []
    for sentence in placeholders.split_sentences(text):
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


# "고등급이다"/"고등급 기준 이상"류 긍정 표현과 "고등급이 아니다"/"고등급 기준 미만"류
# 부정 표현(계획 승인 메시지 2026-12-15 4번이 프롬프트에 허용한 "등급 체계 안 위치" 해석
# 표현도 포함) — _HIGH_GRADE_EVAL_PHRASES류("밀도가 높"·"높은 등급")와 달리 "고등급"이라는
# 글자 자체를 긍정·부정으로 쓰는 경우를 따로 잡는다(2026-12-15 1번 — 9등급(고등급)을 두고
# "고등급이 아니에요"라고 써도 기존 목록엔 안 걸렸다).
_HIGH_GRADE_ASSERTION_PATTERN = re.compile(r"고등급\s*(이다|입니다|이에요|예요|이고|이며|이야|임|기준\s*이상)")
_NOT_HIGH_GRADE_ASSERTION_PATTERN = re.compile(
    r"고등급\s*(이\s*아니|가\s*아니|아닌|아님|기준\s*(미만|에는\s*못\s*미치)|기준보다\s*낮)"
)


def _crime_level_assertion_errors(label: str, text: str, input_snapshot: dict) -> list[str]:
    """이 문장이 실제로 언급한 등급(crime.max_grad·crime.near_grad 중 이 문장에 쓰인 것)의
    *_level과 "고등급"긍정·부정 표현이 맞는지 본다. _crime_grade_is_high처럼 전체 snapshot을
    한 번에 보면 안 된다 — max_grad·near_grad 등급이 서로 다를 때(이 사례처럼 max=9=고등급,
    near=3=고등급 아님) 이 문장이 쓰지도 않은 쪽 등급 기준으로 엉뚱하게 오탐·누락한다."""
    referenced = [k for k in ("crime.max_grad", "crime.near_grad") if k in placeholders.extract_keys(text)]
    if not referenced:
        return []
    levels = {lookup_path(f"{key}_level", input_snapshot) for key in referenced}
    levels.discard(MISSING)
    levels.discard(None)
    if not levels:
        return []
    errors = []
    if levels == {"고등급 아님"} and _HIGH_GRADE_ASSERTION_PATTERN.search(text):
        errors.append(
            f"{label}에 '고등급'이라는 긍정 표현이 있지만 이 문장이 쓴 등급은 실제로 고등급이 "
            "아닙니다. crime.max_grad_level·crime.near_grad_level 값에 맞게 고쳐 써라."
        )
    if levels == {"고등급"} and _NOT_HIGH_GRADE_ASSERTION_PATTERN.search(text):
        errors.append(
            f"{label}에 '고등급이 아니다'류 부정 표현이 있지만 이 문장이 쓴 등급은 실제로 "
            "고등급입니다. crime.max_grad_level·crime.near_grad_level 값에 맞게 고쳐 써라."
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


def _risks_no_concern_errors(payload: dict, report_type: str, input_snapshot: dict) -> list[str]:
    """risks(유의할 점)에는 확인해 볼 만한 것만 담는다(계획 승인 메시지 2026-12-15 3번) —
    "고등급이 아니에요"처럼 문제가 없다는 사실만 말하는 문장은 유의할 점이 아니다. 이
    문장이 언급한 crime 등급(max_grad·near_grad 중 이 줄에 쓰인 것)이 전부 "고등급 아님"
    이면(걱정할 근거가 없으면) risks에 넣지 않는다 — 근거가 없는 항목은 빈 배열로 둔다.
    v4 전용(_validate_report_v4에서만 호출) — v3 프롬프트는 이 기준을 요구하지 않는다."""
    if report_type != "template":
        return []
    errors = []
    for i, line in enumerate(payload.get("risks") or []):
        referenced = [k for k in ("crime.max_grad", "crime.near_grad") if k in placeholders.extract_keys(line)]
        if not referenced:
            continue
        levels = {lookup_path(f"{key}_level", input_snapshot) for key in referenced}
        levels.discard(MISSING)
        levels.discard(None)
        if levels == {"고등급 아님"}:
            errors.append(
                f"risks[{i}]가 고등급이 아니라는, 문제없다는 내용만 담고 있습니다"
                f"('{line.strip()}'). 유의할 점(risks)에는 확인해 볼 만한 것만 적는다 — 근거가 "
                "없으면(고등급이 아니거나 개발 징후가 없으면) 그 줄을 빼고 risks를 비워 둔다."
            )
    return errors


_TREND_FLAT_FORBIDDEN_WORDS = ("높", "낮", "오르", "올랐", "내리", "내렸", "상승", "하락")


def _trend_flat_errors(text: str, input_snapshot: dict) -> list[str]:
    """trades.trend_direction이 "보합"이면, trend 차이 자리 표시(trend_diff_per_m2·
    trend_diff_pct)가 있는 문장에 오르내림을 뜻하는 말이 있으면 실패시킨다(계획 승인
    메시지 2026-12-16 2번 — 112947 investment_view "...0.3만원/㎡ 높아, 가격이
    보합이에요"는 "높아"가 _DIRECTION_WORDS의 상승/하락 낱말 목록에 없어 기존 방향 일치
    검사(_direction_consistency_errors)를 피해갔다). 그 검사와 별개로 둔다 — 상승·하락
    쪽 말투에는 "높/낮"을 넣지 않는다(이번 요청은 보합 사례로 한정됐다). v3·v4 공유
    (v3 프롬프트는 trend 키를 안 써서 적용돼도 아무 영향이 없다)."""
    if lookup_path("trades.trend_direction", input_snapshot) != "보합":
        return []
    errors = []
    for sentence in placeholders.split_sentences(text):
        keys = placeholders.extract_keys(sentence)
        if "trades.trend_diff_per_m2" not in keys and "trades.trend_diff_pct" not in keys:
            continue
        for word in _TREND_FLAT_FORBIDDEN_WORDS:
            if word in sentence:
                errors.append(
                    f"trend 차이 자리 표시가 들어간 문장에 오르내림을 뜻하는 말 '{word}'가 "
                    "있지만 실제 trades.trend_direction은 보합입니다. '최근 구간과 그 전 "
                    "구간이 거의 같아, 가격 변동이 거의 없는 흐름이에요'처럼 쓴다."
                )
    return errors


_TOPIC_PREFIXES = {"green", "crime", "trades", "change"}


def _topics_in_sentence(sentence: str) -> set[str]:
    topics = set()
    for key in placeholders.extract_keys(sentence):
        prefix = key.split(".", 1)[0]
        if prefix in _TOPIC_PREFIXES:
            topics.add(prefix)
    return topics


def _cross_topic_causal_errors(payload: dict, report_type: str) -> list[str]:
    """해석이 허용된 필드(template: living_view·investment_view / custom: answer)의 한
    문장에 서로 다른 주제(green·crime·trades·change)의 자리 표시가 함께 있으면, 그 둘이
    인과관계처럼 읽힌다(계획 승인 메시지 2026-12-16 1번 — 112947 living_view "녹지율이
    19.4%로 낮아, 반경 안 최고 범죄 발생 밀도는 9등급으로 고등급이에요"는 녹지율 때문에
    범죄 등급이 높은 것처럼 읽혔다). spec.*·radius_m은 주제가 아니라 예외다. v4 전용
    (해석이 허용된 필드 자체가 v4에만 있다)."""
    errors = []
    for field in _INTERPRETIVE_FIELDS.get(report_type, ()):
        text = payload.get(field) or ""
        for sentence in placeholders.split_sentences(text):
            topics = _topics_in_sentence(sentence)
            if len(topics) > 1:
                topic_list = "·".join(sorted(topics))
                errors.append(
                    f"{field}의 문장에 서로 다른 주제({topic_list})의 자리 표시가 함께 있어 "
                    f"인과관계처럼 읽힙니다('{sentence.strip()}'). 주제마다 문장을 나누고, "
                    "'~아/어,'로 다른 주제를 잇지 마라."
                )
    return errors


def _validate_v3_core(payload, input_snapshot: dict, report_type: str, version: str) -> list[str]:
    """v3·v4·v5가 공유하는 검사(스키마·자리 표시 키·숫자·단위·방향·비교·등급평가·금지어).
    v4는 이 위에 해석 문장의 근거 자리 표시 검사(2-2)만 더 얹는다. v5(design/plans/
    report-v5.md §7-2)는 해석을 {{interp.*}} 조각으로만 하므로, 모델이 방향·차이 값을
    자리 표시로 직접 못 쓰게 된 결과 그 값에 기대던 세 검사(_direction_consistency_errors·
    _comparison_sentence_errors·_trend_flat_errors)가 걸릴 일 자체가 없어져 호출하지
    않고, 자리 표시 키 검사도 interp 전용 값까지 막는 _v5_placeholder_key_errors로
    바꾼다."""
    try:
        jsonschema.validate(payload, schema_for(report_type, version))
    except jsonschema.ValidationError as exc:
        return [_schema_error_message(exc)]  # 스키마가 안 맞으면 이후 검사는 의미 없음

    key_error_fn = _v5_placeholder_key_errors if version == "v5" else _v3_placeholder_key_errors
    errors: list[str] = []
    for field, index, text in _labeled_prose_fields(payload, report_type):
        label = field if index is None else f"{field}[{index}]"
        for key in placeholders.extract_keys(text):
            key_errors = key_error_fn(key)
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
        if version != "v5":
            errors.extend(_direction_consistency_errors(text, input_snapshot))
            errors.extend(_comparison_sentence_errors(text))
            errors.extend(_trend_flat_errors(text, input_snapshot))
        else:
            errors.extend(_latest_trade_period_errors(text))
        errors.extend(_field_grade_evaluation_errors(label, text, input_snapshot))
        errors.extend(_crime_level_assertion_errors(label, text, input_snapshot))

    errors.extend(_forbidden_phrase_errors(payload, report_type))
    return errors


def _validate_report_v3(payload, input_snapshot: dict, report_type: str) -> list[str]:
    errors = _validate_v3_core(payload, input_snapshot, report_type, "v3")
    if errors:
        return _deduplicated(errors)

    rendered = placeholders.finalize_report_payload(payload, input_snapshot, report_type, version="v3")
    errors.extend(_v3_length_errors(rendered, report_type))
    return _deduplicated(errors)


# v4(계획 승인 메시지 2026-12-15)에서 해석이 허용되는 필드만 — template은 living_view·
# investment_view, custom은 answer. summary_3lines·risks·title·limitations은 지금처럼
# 사실만 쓰므로 "해석 문장엔 근거 자리 표시 필수" 검사 대상이 아니다.
_INTERPRETIVE_FIELDS: dict[str, tuple[str, ...]] = {
    "template": ("living_view", "investment_view"),
    "custom": ("answer",),
}

def _interpretive_placeholder_errors(payload: dict, report_type: str) -> list[str]:
    """해석이 허용된 필드의 문장은 상용구("데이터 없음")가 아닌 한 근거가 되는 자리
    표시를 최소 하나 가져야 한다(계획 승인 메시지 2026-12-15 §1·§3) — 그래야 해석이
    입력 값에 묶여 있다고 볼 수 있다."""
    errors = []
    for field in _INTERPRETIVE_FIELDS.get(report_type, ()):
        text = payload.get(field) or ""
        for sentence in placeholders.split_sentences(text):
            stripped = sentence.strip()
            if not stripped:
                continue
            if any(phrase in stripped for phrase in placeholders.NO_DATA_BOILERPLATE):
                continue
            if placeholders.PLACEHOLDER_PATTERN.search(stripped):
                continue
            errors.append(
                f"{field}의 해석 문장에 근거가 되는 자리 표시가 없습니다('{stripped}'). "
                "입력 값(자리 표시)과 비교 대상·기준을 들어 '~한 편이에요'처럼 쓰되, "
                "그 문장에 {{키.경로}}를 최소 하나 넣어라."
            )
    return errors


# v4는 해요체만 쓴다(1-4) — 해석 허용 필드(template: living_view·investment_view, custom:
# answer)뿐 아니라 사실만 쓰는 summary_3lines·risks도 포함한다(2026-12-15 5번). custom의
# title·limitations은 포함하지 않는다(사용자가 지정한 범위 그대로).
_HAE_YO_CHECKED_FIELDS: dict[str, tuple[str, ...]] = {
    "template": ("summary_3lines", "living_view", "investment_view", "risks"),
    "custom": ("answer",),
}

# v5 전용 확장(사용자 지시 2026-12-24 2번) — limitations도 해요체 검사 대상에 넣는다
# ("제공된 데이터에는 실거래 시세 정보가 없습니다"처럼 합쇼체가 나온 사례). v4는 이
# 범위를 넓히지 않는다(2026-12-15 5번에서 정한 범위 그대로) — skip_interp_only(v5 전용
# 호출 표시)일 때만 더한다. template에는 limitations 필드 자체가 없어 여기 없다.
_HAE_YO_CHECKED_FIELDS_V5_EXTRA: dict[str, tuple[str, ...]] = {
    "custom": ("limitations",),
}


def _hae_yo_ending_errors(payload: dict, report_type: str, *, skip_interp_only: bool = False) -> list[str]:
    """v4·v5는 해요체로 쓴다(1-4, 3-4) — 문장 끝(마침표·공백 제거)이 "요"로 끝나는지 본다
    (2026-12-15 5번. "정보 없음" 상용구는 예외).

    skip_interp_only=True(v5 전용)면 {{interp.*}} 토큰만으로 이뤄진 문장은 건너뛴다 —
    이런 문장은 raw 텍스트 끝이 "}}"라 "요"로 안 끝나지만, 조각 "text"는 전부 "~요."로
    끝나게 이미 확인돼 있어(§1-3) 렌더되면 해요체가 보장된다. v3·v4는 interp가 없어
    이 분기 자체가 걸릴 일이 없다.

    skip_interp_only는 "이 호출이 v5다"의 표시이기도 해서, 참이면
    _HAE_YO_CHECKED_FIELDS_V5_EXTRA의 필드(custom의 limitations)도 같이 검사한다(v5
    전용, 사용자 지시 2026-12-24 2번)."""
    errors = []
    checked_fields = list(_HAE_YO_CHECKED_FIELDS.get(report_type, ()))
    if skip_interp_only:
        checked_fields += list(_HAE_YO_CHECKED_FIELDS_V5_EXTRA.get(report_type, ()))
    for field in checked_fields:
        value = payload.get(field)
        is_list = isinstance(value, list)
        lines = value if is_list else [value]
        for i, line in enumerate(lines):
            label = f"{field}[{i}]" if is_list else field
            for sentence in placeholders.split_sentences(line or ""):
                if skip_interp_only and _FRAGMENT_STANDALONE_PATTERN.fullmatch(sentence):
                    continue
                stripped = sentence.strip().rstrip(".!?")
                if not stripped or any(phrase in stripped for phrase in placeholders.NO_DATA_BOILERPLATE):
                    continue
                if not stripped.endswith("요"):
                    errors.append(
                        f"{label}의 문장이 해요체로 끝나지 않습니다('{stripped}'). "
                        "'~예요'·'~해요'·'~있어요'처럼 '요'로 끝나게 쓴다."
                    )
    return errors


def _validate_report_v4(payload, input_snapshot: dict, report_type: str) -> list[str]:
    errors = _validate_v3_core(payload, input_snapshot, report_type, "v4")
    if errors:
        return _deduplicated(errors)

    errors.extend(_interpretive_placeholder_errors(payload, report_type))
    errors.extend(_hae_yo_ending_errors(payload, report_type))
    errors.extend(_risks_no_concern_errors(payload, report_type, input_snapshot))
    errors.extend(_cross_topic_causal_errors(payload, report_type))
    if errors:
        return _deduplicated(errors)

    rendered = placeholders.finalize_report_payload(payload, input_snapshot, report_type, version="v4")
    errors.extend(_v3_length_errors(rendered, report_type))
    return _deduplicated(errors)


# _ALLOWED_FRAGMENTS_BY_FIELD·_V5_FRAGMENT_FIELDS는 placeholders.py로 옮겼다(사용자 지시
# 2026-12-20 2번) — interp_catalog_text가 프롬프트의 <<INTERP_CATALOG>>를 필드별로 묶어
# 보여줄 때도 같은 매핑을 써야, 여기(검증)와 거기(프롬프트에 보여주는 목록)가 서로 다른
# 조각 목록을 갖지 않는다. placeholders.ALLOWED_FRAGMENTS_BY_FIELD·
# placeholders.V5_FRAGMENT_FIELDS를 그대로 쓴다.

# {{interp.조각}} 토큰 하나, 또는 공백만 두고 이어 쓴 토큰 여러 개로만 이뤄진 "문장"(사용자
# 지시 2026-12-19 2번 — 조각 끝 마침표는 조각 text 안에 있어서, 모델이 두 조각을
# "{{interp.a}} {{interp.b}}."처럼 이으면 원문엔 마침표가 맨 끝에 하나뿐이라 split_sentences가
# 한 문장으로 묶는다. 렌더되면 각 조각이 자기 마침표로 끝나 올바르게 두 문장으로 나뉘므로
# 이 형태는 정상 사용이다 — 토큰 뒤에 다른 말이 오거나 토큰 사이에 다른 말이 끼면 실패).
_FRAGMENT_STANDALONE_PATTERN = re.compile(r"^\s*(\{\{interp\.\w+\}\}\.?\s*)+$")

# v5(design/plans/report-v5.md §3-2 원안 + §7-2, 사용자 지시 2026-12-19 4번) — 모델이 직접
# 쓰는 사실 문장에서 비교·판단을 걸러낸다. 어간+활용형(높낮많넓좁), "적"(면적·용적·누적과
# 안 겹치게 "면" 뒤는 제외), 비교 표지 "보다", 원래 설계 후보 어휘(편이에요·풍부·쾌적·부족·
# 양호·우수·열악), 거리 판단(가깝·가까이·멀 — change_nearest 조각이 이미 "가까이 있어요"를
# 말하므로 모델이 또 판단하면 중복이다). 오르내림 표현(사용자 지시 2026-12-21 2번, 7차) —
# trades_price_trend·trades_volume_trend 조각이 이미 "올랐어요"·"내렸어요"·"늘었어요"·
# "줄었어요"·"거의 같아요"로 말하는데, 모델이 조각 대신 직접 이 말로 추세를 써 버리는
# 사례가 실험에서 나와(81527 "최근 시세 흐름" 질문 등) 막는다. 조각 자신의 문구는 검증
# 시점엔 아직 {{interp.이름}} 토큰이라 이 목록과 안 부딪힌다(위 함수 docstring 참고).
_JUDGMENT_VOCAB_PATTERN = re.compile(
    r"(높|낮|많|넓|좁)(아|어|아요|어요|아서|어서|은|고|다|네요|습니다)"
    r"|(?<!면)적(은|어|고|다)"
    r"|보다"
    r"|편이에요|풍부|쾌적|부족|양호|우수|열악"
    r"|가깝|가까이|멀"
    r"|오르|올랐|내리|내렸|상승|하락|늘었|줄었|늘어|줄어|거의\s*같"
)


def _judgment_vocabulary_errors(payload: dict, report_type: str) -> list[str]:
    """모델이 직접 쓰는 문장(아직 치환 전 원문)에 비교·판단 어휘가 있으면 실패시킨다.
    {{...}} 토큰은 영문·숫자·점뿐이라 이 정규식과 안 겹치고, interp 조각 자신의 문구
    ("...편이에요." 등)도 모델의 원문에는 {{interp.이름}} 토큰으로만 나타나 실제 글자가
    없으므로, 이 검사가 조각 자신의 문구와 부딪힐 일이 없다."""
    errors = []
    for field, index, text in _labeled_prose_fields(payload, report_type):
        label = field if index is None else f"{field}[{index}]"
        for match in _JUDGMENT_VOCAB_PATTERN.finditer(text):
            if field == "summary_3lines":
                # summary_3lines는 애초에 조각을 못 쓰는 필드라(ALLOWED_FRAGMENTS_BY_FIELD가
                # 빈 set) "조각으로 말해라"라는 일반 안내가 쓸모없다 — 요약 전용 재시도
                # 안내로 바꾼다(사용자 지시 2026-12-20 4번): 비교하지 말고 두 값을 나란히만
                # 적으라고 구체적 예문으로 보여준다.
                errors.append(
                    f"{label}에 모델이 직접 쓴 비교·판단 표현이 있습니다('{match.group()}'). "
                    "요약(summary_3lines)에는 해석 조각을 쓸 수 없으니, 두 값을 나란히 "
                    "적되 서로 견주지 마라. 예: \"녹지율은 {{green.ratio_pct}}, 지역 평균은 "
                    "{{green.region_avg_pct}}예요.\""
                )
            else:
                errors.append(
                    f"{label}에 모델이 직접 쓴 비교·판단 표현이 있습니다('{match.group()}'). "
                    "비교·판단은 {{interp.*}} 조각으로만 말하고, 직접 쓰는 문장은 입력값을 "
                    "그대로 전달하는 사실 문장만 써라."
                )
    return errors


def _disallowed_field_fragment_errors(payload: dict, report_type: str) -> list[str]:
    """placeholders.ALLOWED_FRAGMENTS_BY_FIELD에 그 필드가 매핑돼 있는데(제약 있음)
    매핑되지 않은 조각을 쓰면 실패시킨다. 매핑 자체가 없는 필드(custom의 answer)는
    제약이 없다. risks는 더 이상 모델이 쓰는 필드가 아니라(사용자 지시 2026-12-20 3번,
    5차 — placeholders.backfill_risks가 채운다) 검사 대상에서 뺀다."""
    errors = []
    for field, index, text in _labeled_prose_fields(payload, report_type):
        if field == "risks":
            continue
        allowed = placeholders.ALLOWED_FRAGMENTS_BY_FIELD.get((report_type, field))
        if allowed is None:
            continue
        label = field if index is None else f"{field}[{index}]"
        for key in placeholders.extract_keys(text):
            if not key.startswith("interp."):
                continue
            name = key.split(".", 1)[1]
            if name not in allowed:
                errors.append(
                    f"{label}에 쓸 수 없는 조각 '{{{{interp.{name}}}}}'을 썼습니다. 이 필드에서 "
                    f"쓸 수 있는 조각: {', '.join(sorted(allowed)) or '없음'}."
                )
    return errors


def _min_one_fragment_errors(payload: dict, report_type: str, input_snapshot: dict) -> list[str]:
    """이 건물에서 그 필드에 쓸 수 있는 조각이 있는데(허용 집합 ∩ 이 건물에서 켜진 조각)
    하나도 안 썼으면 실패시킨다(3-4에서 보류했던 항목, B단계에서 켠다). 교집합이 비어
    있으면(이 건물에서 그 필드에 쓸 조각 자체가 없으면) 검사하지 않는다.

    질문형(custom)의 answer는 끈다(사용자 지시 2026-12-21 3번, 7차) — answer는 질문
    주제에 맞는 조각만 써야 하는데, "쓸 수 있는 조각이 있으면 최소 하나"를 강제하면
    질문과 무관한 조각까지 붙는다(81527 "최근 시세 흐름" 질문에 change_nearest가 붙은
    사례). 템플릿의 living_view·investment_view는 주제가 필드로 이미 고정돼 있어
    그대로 둔다."""
    if report_type == "custom":
        return []
    available = set((input_snapshot.get("interp") or {}).keys())
    if not available:
        return []
    errors = []
    for field in placeholders.V5_FRAGMENT_FIELDS.get(report_type, ()):
        allowed = placeholders.ALLOWED_FRAGMENTS_BY_FIELD.get((report_type, field))
        usable = available if allowed is None else (allowed & available)
        if not usable:
            continue
        value = payload.get(field)
        lines = value if isinstance(value, list) else [value or ""]
        used = set()
        for line in lines:
            used.update(
                key.split(".", 1)[1]
                for key in placeholders.extract_keys(line or "")
                if key.startswith("interp.")
            )
        if not (usable & used):
            errors.append(
                f"{field}에서 쓸 수 있는 해석 조각이 있는데({', '.join(sorted(usable))}) "
                "하나도 안 썼습니다. 가능하면 그중 하나를 그 문장 전체로 써라."
            )
    return errors


def _fragment_standalone_sentence_errors(payload: dict, report_type: str) -> list[str]:
    """{{interp.*}}는 그 문장 전체여야 한다 — 앞뒤에 다른 말을 붙이거나 토큰 사이에 다른
    말을 끼워 넣으면 실패시킨다. 토큰 여러 개를 공백만 두고 이어 쓰는 것은 허용한다(위
    _FRAGMENT_STANDALONE_PATTERN 주석 참고). risks는 더 이상 모델이 쓰는 필드가 아니라
    (사용자 지시 2026-12-20 3번, 5차 — placeholders.backfill_risks가 채운다) 검사
    대상에서 뺀다. 문장 경계는 split_sentences_with_interp_boundary로 본다(사용자 지시
    2026-12-20 2번, 5차) — 조각 토큰 뒤에 공백만 두고 새 문장을 이어 쓰면(마침표 생략)
    토큰과 그 뒤 문장을 나눠서 봐야, 뒤 문장이 평범한 사실 문장이어도 "조각에 다른 말이
    붙었다"고 오탐하지 않는다. 다른 문장 단위 검사(dedup 등)는 일반 split_sentences를
    그대로 쓴다 — 거기서는 "토큰+뒤따르는 말"을 한 덩어리로 보는 지금 동작이 맞다."""
    errors = []
    for field, index, text in _labeled_prose_fields(payload, report_type):
        if field == "risks":
            continue
        label = field if index is None else f"{field}[{index}]"
        for sentence in placeholders.split_sentences_with_interp_boundary(text):
            if not any(key.startswith("interp.") for key in placeholders.extract_keys(sentence)):
                continue
            if not _FRAGMENT_STANDALONE_PATTERN.fullmatch(sentence):
                errors.append(
                    f"{label}의 '{sentence.strip()}'에서 {{interp.*}} 앞뒤에 다른 말이 "
                    "붙어 있습니다. interp 조각은 단독으로 쓰거나, 다른 조각과 공백만 두고 "
                    "이어 쓴다(그 사이·앞뒤에 직접 쓴 말을 넣지 않는다)."
                )
    return errors


def _validate_report_v5(payload, input_snapshot: dict, report_type: str) -> list[str]:
    errors = _validate_v3_core(payload, input_snapshot, report_type, "v5")
    if errors:
        return _deduplicated(errors)

    errors.extend(_judgment_vocabulary_errors(payload, report_type))
    errors.extend(_disallowed_field_fragment_errors(payload, report_type))
    errors.extend(_min_one_fragment_errors(payload, report_type, input_snapshot))
    errors.extend(_fragment_standalone_sentence_errors(payload, report_type))
    errors.extend(_hae_yo_ending_errors(payload, report_type, skip_interp_only=True))
    errors.extend(_cross_topic_causal_errors(payload, report_type))
    if errors:
        return _deduplicated(errors)

    rendered = placeholders.finalize_report_payload(payload, input_snapshot, report_type, version="v5")
    errors.extend(_v3_length_errors(rendered, report_type))
    return _deduplicated(errors)


def validate_report(payload, input_snapshot: dict, report_type: str, version: str | None = None) -> list[str]:
    if version == "v5":
        return _validate_report_v5(payload, input_snapshot, report_type)
    if version == "v4":
        return _validate_report_v4(payload, input_snapshot, report_type)
    if version == "v3":
        return _validate_report_v3(payload, input_snapshot, report_type)
    return _validate_report_v1v2(payload, input_snapshot, report_type)
