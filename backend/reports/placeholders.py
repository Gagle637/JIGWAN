"""v3 리포트의 {{키.경로}} 자리 표시: 추출·형식·치환·evidence 생성(spec 7-3·7-4).

키별 표시 형식은 그 값을 만드는 코드로 확인한 단위를 따른다(계획 승인 메시지 기준):
- *_per_m2(trades.monthly[].median_price_per_m2, trades.latest_median_price_per_m2):
  publicdata.models.Trade.price가 "만원" 단위(코드 주석 확인)라 ㎡당 중앙값도 만원이다.
  "812.3만원/㎡"처럼 쓴다 — "원/㎡"로 쓰면 1만 배 틀린다.
- *_pp, *_pp_abs / *_pct: satellite·crime의 radius_stats.py가 전부 "x/y*100" 또는
  구·시 평균과의 뺄셈으로 만든 순수 비율(%)·%p다.
- *_m2(land_area_m2, total_area_m2, area_m2, flagged_area_m2 등): ST_Area(...::geography)
  또는 건축물대장 속성이라 전부 제곱미터다.
- *_m(distance_m, radius_m, trades.radius_m): ST_Distance(...::geography) 또는 반경
  설정값이라 전부 미터다.
- *_grad(max_grad, near_grad): 생활안전지도 GRAD 등급(1~10 정수), 단위 없이 "N등급".
- *_years(age_years): 건축물대장 사용승인일로 계산한 정수 연수.
- count 전체 또는 *_count: 건수 정수.
"""
import re
from itertools import combinations

from crime.radius_stats import HIGH_GRAD_THRESHOLD

from .jsonpath import MISSING, lookup_path

PLACEHOLDER_PATTERN = re.compile(r"\{\{\s*([A-Za-z0-9_.]+)\s*\}\}")

# 기호가 아닌 말 단위 — 모델이 자리 표시 뒤에 이런 말을 또 붙이면(렌더러가 조용히 지우는
# 기호 단위와 달리) 검증 실패로 처리한다(계획 승인 메시지 2026-12-08 1번). "제곱미터"·
# "평방미터"가 "미터"로 끝나지만 자리 표시 바로 뒤 문자열의 startswith만 보므로 순서는
# 상관없다.
WORD_UNIT_ALIASES = ["제곱미터", "평방미터", "퍼센트", "미터"]

# 자리 표시로 쓸 수 있는 키의 뜻 — 모델이 키 이름만 보고 뜻을 짐작해 틀리는 것을 막는다
# (예: crime.near_grad를 "인근 지역"으로, crime.max_grad의 등급을 "발생률"로 잘못 읽음).
# 값을 만드는 코드(buildings/insight.py, satellite/radius_stats.py, crime/radius_stats.py,
# reports/snapshot.py) 기준으로 적었다. frontend/src/features/report/evidenceKeyLabels.ts의
# 근거 칩 라벨과 뜻이 어긋나지 않게 맞췄다(그 파일은 여기서 고치지 않음). prompts.build_messages가
# 프롬프트 파일의 <<KEY_GLOSSARY>> 자리에 glossary_text()로 넣는다.
KEY_GLOSSARY: dict[str, str] = {
    "radius_m": "조회에 사용한 반경(사용자가 요청한 값)",
    "spec.use": "건축물 용도",
    "spec.land_area_m2": "대지면적",
    "spec.total_floor_area_m2": "연면적(건물 전체 층 면적 합)",
    "spec.bcr_pct": "건폐율",
    "spec.far_pct": "용적률",
    "spec.approval_date": "사용승인일",
    "spec.age_years": "사용승인일로부터 지난 연수",
    "green.ratio_pct": "반경 안 최근 계절 녹지 비율",
    "green.region_avg_pct": "같은 시·군·구의 같은 시기 평균 녹지 비율(비교 대상)",
    "green.diff_pp_abs": "green.ratio_pct와 green.region_avg_pct의 차이 절댓값(%p). "
    "단독으로 쓰지 않고 두 값과 함께 쓴다",
    "green.coverage_pct": "녹지 통계를 낼 수 있었던 유효 화소 비율(정확도 참고용, 녹지율이 아님)",
    "change.total_area_m2": "반경 안에서 개발 변화로 표시된 면적 합",
    "change.largest_area_m2": "반경 안 가장 큰 개발 징후 구역의 면적",
    "change.largest_distance_m": "그 가장 큰 개발 징후 구역과 건물 사이 거리",
    "change.nearest_distance_m": "거리 기준으로 가장 가까운 개발 징후 구역과 건물 사이 거리"
    "(change.largest_distance_m은 면적이 가장 큰 구역까지 거리라 다른 구역을 가리킬 수 "
    "있다 — 같은 구역일 수도 있지만, '가장 가까운'을 말하고 싶으면 이 키를 쓴다)",
    "change.area_count": "반경 안 개발 징후 구역 수(전체 개수이며, change.areas는 면적 상위 "
    "3개만 담아 이 수와 다를 수 있다)",
    "change.area_share_pct": "개발 징후 구역 총면적(change.total_area_m2)이 반경 전체 "
    "면적에서 차지하는 비중",
    "trades.count": "집계 기간(trades.months개월) 전체의 거래 건수 합",
    "trades.months": "실거래를 집계한 기간(개월 수)",
    "trades.radius_m": "실거래를 집계한 반경(항상 500m 고정, radius_m과 다른 값일 수 있다)",
    "trades.latest_ym": "집계 기간 중 거래가 있던 가장 최근 달",
    "trades.latest_median_price_per_m2": "가장 최근 거래가 있는 한 달의 중앙값(㎡당 만원. "
    "최근 12개월 전체의 중앙값이 아니다)",
    "trades.latest_count": "그 가장 최근 달의 거래 건수",
    "trades.recent_window_avg_price_per_m2": "집계 기간(trades.months개월)의 뒤쪽 절반(최근 "
    "구간)에서 거래 건수로 가중 평균한 가격(㎡당 만원). 개월 수를 숫자로 적지 말고 '최근 "
    "구간'이라고만 쓴다. trend_diff_per_m2·trend_diff_pct와 같은 문장에 써야 본래 값이 드러난다",
    "trades.prior_window_avg_price_per_m2": "같은 집계 기간의 앞쪽 절반(그 전 구간)에서 거래 "
    "건수로 가중 평균한 가격(㎡당 만원, 비교 대상). 개월 수를 숫자로 적지 말고 '그 전 구간'"
    "이라고만 쓴다",
    "trades.trend_diff_per_m2": "recent_window_avg_price_per_m2와 prior_window_avg_price_per_m2의 "
    "차이 절댓값(㎡당 만원). 단독으로 쓰지 않고 두 값과 함께 쓴다",
    "trades.trend_diff_pct": "같은 차이를 prior_window_avg_price_per_m2 대비 비율(%)로 "
    "나타낸 값의 절댓값. 단독으로 쓰지 않고 두 값과 함께 쓴다",
    "crime.max_grad": "반경 전체에서 가장 높은 '범죄 발생 밀도' 등급(등급 번호 자체이며, "
    "발생률·건수가 아니다)",
    "crime.near_grad": "건물에서 50m 이내로 좁혀 본 가장 높은 '범죄 발생 밀도' 등급"
    "(반경 전체 등급인 max_grad와는 범위가 다르다 — '인근 지역'이 아니라 '건물 바로 주변'이다)",
    "crime.flagged_area_m2": "반경 안에서 범죄주의구간으로 표시된 면적 합",
    "crime.high_share_pct": "그 주의구간 면적 중 고등급 구간이 차지하는 비중",
    "crime.max_grad_level": "crime.max_grad이 고등급 기준 이상인지 — '고등급' 또는 '고등급 아님' "
    "둘 중 하나. 자리 표시로 쓰지 않고, 이 값에 맞는 자연스러운 말로 등급 구분을 쓸 때 참고한다",
    "crime.near_grad_level": "crime.near_grad이 고등급 기준 이상인지 — '고등급' 또는 '고등급 아님' "
    "둘 중 하나. 자리 표시로 쓰지 않고, 이 값에 맞는 자연스러운 말로 등급 구분을 쓸 때 참고한다",
}

# 등급 체계 자체(몇 단계인지, 숫자가 클수록 무엇이 높은지)에 대한 설명 — docs/spec.md 5-6과
# crime.radius_stats.HIGH_GRAD_THRESHOLD로 확인한 사실만 적는다(계획 승인 메시지 2026-12-08
# 2번: 코드에서 확인한 사실만). 중간·저등급을 나누는 기준은 spec·코드 어디에도 없어 적지
# 않는다 — crime.max_grad_level·near_grad_level도 "고등급"/"고등급 아님" 두 단계만 쓴다.
GRADE_SCALE_NOTE = (
    "범죄 등급(GRAD)은 1~10등급이며, 숫자가 클수록 최근 1년 범죄 발생 밀도가 높다(그 지역이 "
    f"위험하다는 뜻은 아니다). {HIGH_GRAD_THRESHOLD}등급 이상을 고등급으로 본다."
)


def glossary_text() -> str:
    return "\n".join(f"- {key}: {meaning}" for key, meaning in KEY_GLOSSARY.items())


def _format_area_m2(value: float) -> str:
    text = f"{value:,.1f}"
    if text.endswith(".0"):
        text = text[:-2]
    return f"{text}㎡"


def _format_distance_m(value: float) -> str:
    text = f"{value:,.1f}"
    if text.endswith(".0"):
        text = text[:-2]
    return f"{text}m"


def _format_plain_number(value: float) -> str:
    if float(value).is_integer():
        return str(int(value))
    return f"{value:.1f}"


# (리프 접미사, 형식 함수). per_m2는 m2보다, pp_abs는 pp보다 먼저 와야 한다(둘 다 뒤쪽이
# 서로의 접미사라 순서를 바꾸면 더 일반적인 규칙이 먼저 걸린다).
_NUMERIC_FORMATTERS: list[tuple[str, callable]] = [
    ("_per_m2", lambda v: f"{v:,.1f}만원/㎡"),
    ("_pp_abs", lambda v: f"{v:.1f}%p"),
    ("_pp", lambda v: f"{v:.1f}%p"),
    ("_pct", lambda v: f"{v:.1f}%"),
    ("_m2", _format_area_m2),
    ("_grad", lambda v: f"{int(v)}등급"),
    ("_years", lambda v: f"{int(v)}년"),
    ("_months", lambda v: f"{int(v)}개월"),
    ("_m", _format_distance_m),
]


def _leaf(path: str) -> str:
    return path.rsplit(".", 1)[-1]


# (리프 접미사, 단위 기호). format_value가 실제로 붙이는 기호와 반드시 같아야 한다 —
# render_text가 이 표로 "모델이 자리 표시 뒤에 같은 기호를 또 썼는지" 판단해서 하나를
# 지운다(계획 승인 메시지 2026-12-08 1번: 단위 중복은 재시도로 풀지 않고 렌더러가 처리).
_UNIT_SUFFIXES: list[tuple[str, str]] = [
    ("_per_m2", "만원/㎡"),
    ("_pp_abs", "%p"),
    ("_pp", "%p"),
    ("_pct", "%"),
    ("_m2", "㎡"),
    ("_grad", "등급"),
    ("_years", "년"),
    ("_months", "개월"),
    ("_m", "m"),
]


def unit_suffix_for(path: str) -> str | None:
    leaf = _leaf(path)
    if leaf == "count" or leaf.endswith("_count"):
        return "건"
    if leaf == "months":
        return "개월"
    for suffix, unit in _UNIT_SUFFIXES:
        if leaf.endswith(suffix):
            return unit
    return None


def format_value(path: str, value) -> str:
    if isinstance(value, bool):
        return "예" if value else "아니오"
    if not isinstance(value, (int, float)):
        return str(value)

    leaf = _leaf(path)
    if leaf == "count" or leaf.endswith("_count"):
        return f"{int(value)}건"
    if leaf == "months":
        return f"{int(value)}개월"
    for suffix, formatter in _NUMERIC_FORMATTERS:
        if leaf.endswith(suffix):
            return formatter(value)
    return _format_plain_number(value)


# 한자어 숫자 읽기의 받침 여부·ㄹ받침 여부(계획 승인 메시지 2026-12-08 3번: "숫자로 끝나면
# 숫자 읽기로 판단한다") — 영(0)·일(1)·삼(3)·육(6)·칠(7)·팔(8)은 받침이 있고, 그중 일·칠·팔은
# ㄹ받침이라 "로"가 "으로"로 안 바뀐다.
_DIGIT_READING_BATCHIM: dict[str, tuple[bool, bool]] = {
    "0": (True, False),
    "1": (True, True),
    "2": (False, False),
    "3": (True, False),
    "4": (False, False),
    "5": (False, False),
    "6": (True, False),
    "7": (True, True),
    "8": (True, True),
    "9": (False, False),
}

_HANGUL_BASE = 0xAC00
_HANGUL_LAST = 0xD7A3
_JONG_COUNT = 28
_JONG_RIEUL = 8  # 종성 인덱스: 0=받침 없음, 8=ㄹ(2026-12-08 3번: "로"는 ㄹ받침에서도 안 바뀜)


def _final_sound_batchim(text: str) -> tuple[bool, bool]:
    """문자열 끝소리의 (받침 있음?, ㄹ받침?) — 자리 표시 뒤 조사를 받침에 맞게 고치는 데
    쓴다. 한글 음절은 유니코드 분해로, 숫자로 끝나면 숫자 읽기로 판단하고, 그 외(%·㎡·m 같은
    기호·영문자로 끝나는 "퍼센트"·"제곱미터"·"미터")는 받침 없는 소리로 본다."""
    if not text:
        return False, False
    ch = text[-1]
    code = ord(ch)
    if _HANGUL_BASE <= code <= _HANGUL_LAST:
        jong = (code - _HANGUL_BASE) % _JONG_COUNT
        return jong != 0, jong == _JONG_RIEUL
    if ch.isdigit():
        return _DIGIT_READING_BATCHIM[ch]
    return False, False


# (받침 없음 형태, 받침 있음 형태) — 받침에 따라 둘 중 하나만 맞고 반대 방향도 고쳐야
# 하는 조사. "로"는 받침이 없거나 ㄹ받침일 때만 받침 없음 형태가 맞는 예외라 _fix_particle에서
# 따로 다룬다(계획 승인 메시지 2026-12-08 3번: "개월로").
_STRICT_PARTICLE_PAIRS: list[tuple[str, str]] = [
    ("는", "은"),
    ("가", "이"),
    ("를", "을"),
    ("와", "과"),
    ("로", "으로"),
]

# (받침 없음 형태, 받침 있음 형태) — 서술격 조사(이다·이며·예요·였어요, 계획 승인 메시지
# 2026-12-15 3번에서 예요·였어요 추가)는 받침이 있으면 "이-"형이 반드시 필요하지만, 받침이
# 없을 때는 "이-"형도 틀리지 않다("262.4만원/㎡이며"는 맞는 표현이다 — 계획 승인 메시지
# 2026-12-08 3번 재확인). 그래서 받침 있을 때 짧은 형태만 길게 고치고, 반대 방향(길게 쓴
# 걸 짧게)으로는 고치지 않는다.
_COPULA_PARTICLE_PAIRS: list[tuple[str, str]] = [
    ("며", "이며"),
    ("다", "이다"),
    ("예요", "이에요"),
    ("였어요", "이었어요"),
]


def _is_hangul_syllable(ch: str) -> bool:
    return bool(ch) and _HANGUL_BASE <= ord(ch) <= _HANGUL_LAST


def _followed_by_word_boundary(rest: str, consumed: int) -> bool:
    """조사라고 본 글자 바로 뒤가 한글 음절이면(공백·마침표가 아니면) "이고"·"가장"처럼
    조사로 시작하는 다른 낱말일 수 있어 조사로 보지 않는다(단순한 경계 판단)."""
    return not _is_hangul_syllable(rest[consumed : consumed + 1])


def _fix_particle(rest: str, has_batchim: bool, is_rieul: bool) -> tuple[str, int] | None:
    """rest(자리 표시 바로 뒤 문자열)가 조사로 시작하면 받침에 맞는 형태와, 원문에서
    그 조사가 차지하던 길이를 돌려준다. 조사로 시작하지 않거나(또는 이미 맞으면) None.

    서술격 조사(이며·이다)를 먼저 본다 — "이며"는 "이"(이/가 조사의 받침 있음 형태)로
    시작해서, "이/가"를 먼저 보면 "이며"를 "이"+나머지로 잘못 쪼갠다.

    "에요"는 받침 유무와 상관없이 항상 틀린 표기다(올바른 건 받침 없으면 "예요", 있으면
    "이에요") — 모델이 이 오용을 쓰면 받침에 맞게 고친다(계획 승인 메시지 2026-12-16
    3번). "예요"(ㅖ)와 "에요"(ㅔ)는 다른 글자라 아래 _COPULA_PARTICLE_PAIRS의 "예요" 판정과
    안 겹친다."""
    if rest.startswith("에요") and _followed_by_word_boundary(rest, 2):
        return ("이에요" if has_batchim else "예요"), 2

    for no_batchim_form, batchim_form in _COPULA_PARTICLE_PAIRS:
        if rest.startswith(batchim_form) and _followed_by_word_boundary(rest, len(batchim_form)):
            return None  # "이며"·"이다"는 받침 여부와 상관없이 항상 맞다
        if rest.startswith(no_batchim_form) and _followed_by_word_boundary(rest, len(no_batchim_form)):
            if has_batchim:
                return batchim_form, len(no_batchim_form)
            return None  # 받침 없으면 짧은 형태도 맞다

    for no_batchim_form, batchim_form in _STRICT_PARTICLE_PAIRS:
        if rest.startswith(batchim_form) and _followed_by_word_boundary(rest, len(batchim_form)):
            consumed = len(batchim_form)
        elif rest.startswith(no_batchim_form) and _followed_by_word_boundary(rest, len(no_batchim_form)):
            consumed = len(no_batchim_form)
        else:
            continue
        if no_batchim_form == "로":
            correct = "로" if (not has_batchim or is_rieul) else "으로"
        else:
            correct = batchim_form if has_batchim else no_batchim_form
        return correct, consumed
    return None


def extract_keys(text: str) -> list[str]:
    seen: list[str] = []
    for match in PLACEHOLDER_PATTERN.finditer(text):
        key = match.group(1)
        if key not in seen:
            seen.append(key)
    return seen


def has_list_index(key: str) -> bool:
    """trades.monthly.0처럼 목록 칸 번호를 쓴 자리 표시인지 — v3에서는 금지(spec 재시도
    피드백: "목록 값은 미리 계산된 필드를 써라"). monthly는 오래된 달부터 정렬돼 있어
    칸 번호로는 "최근 달"을 가리킬 수 없다(reports/snapshot.py의 latest_* 필드를 써야 함)."""
    return any(part.isdigit() for part in key.split("."))


def split_sentences(text: str) -> list[str]:
    """"." 기준으로 나누되, 자리 표시 키 안의 점(green.diff_pp_abs)에서는 쪼개지 않는다
    — 그냥 text.split(".")을 쓰면 자리 표시 자체가 두 조각으로 잘려 그 안의 키를
    못 찾는다. validator의 여러 문장 단위 검사와 여기(finalize_report_payload의 반복 문장
    자동 교정)가 같이 쓴다. "{{interp.X}} 뒤따르는 말"은(마침표가 없어도) 한 덩어리로
    본다 — drop_duplicate_interp_usages 등 이 함수에 기대는 소비자들이 "조각 뒤에 모델이
    덧붙인 말"까지 조각과 함께 다루게 하기 위해서다. validator._fragment_standalone_
    sentence_errors만 더 세밀한 경계가 필요해 split_sentences_with_interp_boundary를
    따로 쓴다(아래)."""
    placeholder_spans = [m.span() for m in PLACEHOLDER_PATTERN.finditer(text)]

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


def split_sentences_with_interp_boundary(text: str) -> list[str]:
    """split_sentences와 같지만, {{interp.*}} 토큰 바로 뒤에 공백이 오거나 거기서 글이
    끝나면 그 토큰 끝도 문장 경계로 본다(validator._fragment_standalone_sentence_errors
    전용, 사용자 지시 2026-12-20 2번, 5차 — 445 반복2: 조각 자신의 글(text)은 이미
    마침표로 끝나 있어, 모델이 토큰 뒤에 새 문장을 이어 쓰면서 마침표를 깜빡해도("{{interp.a}}
    건물 50m 이내 … 예요.") 조각이 알아서 끝맺는다고 여긴다 — 토큰과 뒤 문장을 제대로
    나눠야 단독 문장 검사가 뒤 문장까지 "조각에 다른 말이 붙었다"고 오탐하지 않는다).
    토큰 바로 뒤에 조사·글자가 공백 없이 붙으면("{{interp.a}}은 …") 경계로 보지 않는다 —
    토큰을 문장 일부 단어처럼 쓴 것이라 오히려 실패해야 한다(단독 문장 규칙과 같은 이유).
    일반 split_sentences는 다른 소비자들을 위해 그대로 둔다(위 주석 참고)."""
    placeholder_spans = [(m.span(), m.group(1)) for m in PLACEHOLDER_PATTERN.finditer(text)]

    def _inside_placeholder(pos: int) -> bool:
        return any(start <= pos < end for (start, end), _key in placeholder_spans)

    interp_boundaries = {
        end
        for (_start, end), key in placeholder_spans
        if key.startswith("interp.") and end < len(text) and text[end].isspace()
    }

    sentences = []
    start = 0
    for i, ch in enumerate(text):
        if i in interp_boundaries:
            sentences.append(text[start:i])
            start = i
            continue
        if ch == "." and not _inside_placeholder(i):
            sentences.append(text[start : i + 1])
            start = i + 1
    sentences.append(text[start:])
    return sentences


def _duplicate_unit_consumed_length(rest: str, unit: str) -> int | None:
    """rest 맨 앞부터 공백을 건너뛰며 unit과 같은 글자 수만큼 모아 비교한다. 같으면 그
    단위가 원문에서 실제로 차지한 길이(섞여 있던 공백 포함)를 돌려주고, 다르면 None —
    "307.1만원/㎡" 뒤에 모델이 "만 원/㎡"처럼 단위 글자 사이에 공백을 끼워 써도 그 길이만큼
    통째로 지울 수 있게 한다(계획 승인 메시지 2026-12-17 1번 — 공백 변형까지 조용히
    고치는 쪽으로 되살림)."""
    collected = []
    consumed = 0
    for ch in rest:
        consumed += 1
        if ch.isspace():
            continue
        collected.append(ch)
        if len(collected) == len(unit):
            break
    else:
        return None
    if "".join(collected) != unit:
        return None
    return consumed


_INTERP_DOUBLE_STOP_PATTERN = re.compile(r"^\s*\.")


def _substitute_single_level(text: str, input_snapshot: dict, *, resolve_interp: bool) -> str:
    """자리 표시 키가 전부 존재·non-null임을 검증기가 이미 확인했다는 전제로 치환한다.

    자리 표시 바로 뒤에 그 값과 같은 단위(만원/㎡·%p·%·㎡·등급·년·개월·m·건)를 띄어쓰기를
    섞어서라도 또 쓰면 그 중복을 지운다(계획 승인 메시지 2026-12-17 1번 — 예전엔 공백이
    안 섞인 경우만 조용히 지우다가 한 차례 검증 실패로 바꿨었는데, 공백 변형까지 넓혀 다시
    조용히 고치는 쪽으로 되살렸다. 말 단위(제곱미터·퍼센트 등, WORD_UNIT_ALIASES)는 문장에
    자연스럽게 섞여 있어 여기서 안전하게 지울 수 없으므로 그대로 validator의 검증 실패
    대상으로 남는다).

    자리 표시가 단위까지 붙은 값으로 바뀌면서 받침이 달라져 모델이 쓴 조사가 안 맞을 수
    있다("{{crime.max_grad}}로" → "7등급로"). 그 조사를 받침에 맞게 고친다(계획 승인
    메시지 2026-12-08 3번).

    자리 표시 바로 뒤에 괄호 설명이 오고 그 뒤에 조사가 붙는 경우("{{crime.max_grad}}(반경
    전체)와" → "9등급(반경 전체)와")도, 괄호 안 글자가 아니라 괄호 앞 값("9등급")의 받침
    으로 판단한다(계획 승인 메시지 2026-12-16 3번) — 괄호 설명 자체는 그대로 두고 그 뒤
    조사만 고친다.

    resolve_interp=True일 때만 interp.* 키를 그 조각의 text로 바꾸고, 그 안의(비-interp)
    자리 표시를 resolve_interp=False로 딱 한 단계만 더 치환한다(v5, 계획 승인 메시지
    2026-12-18 2번) — resolve_interp=False에서 만난 interp.* 참조는 중첩을 막기 위해
    손대지 않고 그대로 둔다(애초에 조각 글 안에 interp.* 참조를 넣지 않게 설계했으니
    실제로는 걸릴 일이 없는 방어 코드)."""
    pieces: list[str] = []
    pos = 0
    for match in PLACEHOLDER_PATTERN.finditer(text):
        if match.start() < pos:
            continue
        pieces.append(text[pos : match.start()])
        key = match.group(1)

        if key.startswith("interp."):
            pos = match.end()
            if not resolve_interp:
                pieces.append(match.group(0))
                continue
            fragment = lookup_path(key, input_snapshot)
            if fragment is MISSING or not isinstance(fragment, dict):
                pieces.append(match.group(0))
                continue
            resolved = _substitute_single_level(
                fragment["text"], input_snapshot, resolve_interp=False
            )
            pieces.append(resolved)
            if resolved.endswith("."):
                # v5 전용(계획 승인 메시지 2026-12-18 3번) — 조각 글 자체가 마침표로
                # 끝나는데 모델이 그 뒤에 자기 마침표를 또 붙이면("요.." / "요. .") 하나로
                # 줄인다. interp 조각이 없는 v3·v4에는 이 분기 자체가 안 걸린다.
                dup = _INTERP_DOUBLE_STOP_PATTERN.match(text[pos:])
                if dup:
                    pos += dup.end()
            continue

        formatted = format_value(key, lookup_path(key, input_snapshot))
        pieces.append(formatted)
        pos = match.end()

        unit = unit_suffix_for(key)
        if unit:
            unit_consumed = _duplicate_unit_consumed_length(text[pos:], unit)
            if unit_consumed is not None:
                pos += unit_consumed

        has_batchim, is_rieul = _final_sound_batchim(formatted)
        rest = text[pos:]
        paren_len = 0
        if rest.startswith("("):
            close_idx = rest.find(")")
            if close_idx != -1:
                paren_len = close_idx + 1
        particle_fix = _fix_particle(rest[paren_len:], has_batchim, is_rieul)
        if particle_fix is not None:
            corrected, consumed = particle_fix
            if paren_len:
                pieces.append(rest[:paren_len])
            pieces.append(corrected)
            pos += paren_len + consumed
    pieces.append(text[pos:])
    return "".join(pieces)


def render_text(text: str, input_snapshot: dict) -> str:
    return _substitute_single_level(text, input_snapshot, resolve_interp=True)


# v5(design/plans/report-v5.md §7-1-2, 사용자 지시 2026-12-19 3번) — 조각마다 쓸 필드를
# 하나로 정한다. living_view는 녹지·범죄, investment_view는 실거래·개발 징후로 나눠 둘이
# 겹치지 않는다 — 그래서 "같은 조각이 두 필드 모두의 유일한 선택지"인 경우 자체가 안 생긴다.
# 값이 빈 set()인 필드는 조각을 아예 못 쓴다(summary_3lines·title·limitations). 매핑에
# 없는 ("custom", "answer")는 제약 없음(전부 허용)이라는 뜻. validator.py의
# _disallowed_field_fragment_errors·_min_one_fragment_errors와 interp_catalog_text(아래)가
# 같이 쓴다 — 두 곳이 서로 다른 목록을 갖지 않도록 여기 하나로 둔다(사용자 지시
# 2026-12-20 2번). risks는 더 이상 모델이 쓰지 않아(사용자 지시 2026-12-20 3번, 5차 —
# backfill_risks가 채운다) 여기 없다 — risk_high_crime_grade·risk_change_present의
# 순서는 _RISK_FRAGMENT_ORDER(아래)가 정한다.
ALLOWED_FRAGMENTS_BY_FIELD: dict[tuple[str, str], set[str]] = {
    ("template", "living_view"): {
        "green_vs_region",
        "green_yoy",
        "green_change_timing",
        "crime_grade_compare",
        "crime_high_share",
    },
    ("template", "investment_view"): {
        "trades_price_trend",
        "trades_volume_trend",
        "change_share",
        "change_nearest",
    },
    ("template", "summary_3lines"): set(),
    ("custom", "title"): set(),
    ("custom", "limitations"): set(),
}

# _min_one_fragment_errors·interp_catalog_text가 "조각을 보여줄 필드"를 찾을 때 쓴다 —
# summary_3lines·title·limitations은 애초에 조각을 못 쓰는 필드라 목록에서 뺀다. risks는
# 모델이 쓰는 필드가 아니게 돼(사용자 지시 2026-12-20 3번, 5차) 여기서도 뺐다 — 최소
# 1개·허용 조각·단독 문장 검사가 전부 risks에는 더 이상 걸리지 않는다.
V5_FRAGMENT_FIELDS: dict[str, tuple[str, ...]] = {
    "template": ("living_view", "investment_view"),
    "custom": ("answer",),
}


def interp_catalog_text(input_snapshot: dict, report_type: str) -> str:
    """v5 프롬프트의 <<INTERP_CATALOG>> 자리에 넣을 목록(design/plans/report-v5.md
    §7-1-1) — 이 건물에서 조건이 맞아 켜진 조각 중, **그 필드에서 실제로 쓸 수 있는
    것만** 필드별로 묶어 보여준다(사용자 지시 2026-12-20 2번) — 전체 조각 이름을 필드마다
    고정 목록으로 프롬프트에 박아 두면, 이 건물에서 꺼진 조각(예: risk_* 전부 꺼진
    건물)까지 "쓸 수 있는 조각"으로 보여 모델이 없는 조각을 지어내는 원인이 됐다
    (112947 사례). 조각 이름 + 그 조각이 무슨 뜻인지 설명("desc", 숫자·자리 표시·완성
    문장 없음, 끝에 "(값: ...포함)"으로 그 조각이 말하는 값 이름도 적혀 있다) + 이 건물
    기준 치환 후 글자 수.

    "text"(완성 문장틀, {{...}} 토큰 포함)는 보여주지 않는다(사용자 지시 2026-12-20
    1번) — 문장틀을 그대로 보여주면 모델이 그 문장을 베끼며 입력 JSON의 실제 숫자를
    자리 표시 없이 직접 채워 넣는 실패로 이어졌다(13곳 1차 실험에서 가장 잦은 실패
    사유). "desc"만 보여주면 베낄 문장 자체가 없다."""
    fragments = input_snapshot.get("interp") or {}
    if not fragments:
        return "(이 입력에는 해석 조각이 없습니다)"

    def _fragment_line(name: str) -> str:
        fragment = fragments[name]
        rendered_length = len(render_text(fragment["text"], input_snapshot))
        return f"  - interp.{name}: {fragment['desc']} (치환 후 {rendered_length}자)"

    available = set(fragments.keys())
    blocks = []
    for field in V5_FRAGMENT_FIELDS.get(report_type, ()):
        allowed = ALLOWED_FRAGMENTS_BY_FIELD.get((report_type, field))
        usable = available if allowed is None else (available & allowed)
        blocks.append(f"- {field}에서 쓸 수 있는 조각:")
        if usable:
            blocks.extend(_fragment_line(name) for name in sorted(usable))
        else:
            blocks.append("  (이 필드에 쓸 수 있는 조각 없음)")
    return "\n".join(blocks)


# v5(사용자 지시 2026-12-20 3번) — 모델이 interp 조각을 가리키며 흔히 내는 기계적 실수 두
# 가지를 검증보다 먼저 고친다. 입력 JSON에서 조각이 {"text": ..., "keys": [...]} 모양이라
# {{interp.X.text}}처럼 그 모양을 그대로 베끼거나, interp. 접두사를 빼고 {{X}}라고만 쓰는
# 경우다 — 둘 다 재시도로 사람처럼 "다시 설명해 줘도" 또 틀리기 쉬운, 뜻은 명백한 오타라
# 재시도 대신 기계적으로 고친다. 이 입력에 없는 이름이면 고치지 않고 그대로 둬 기존 검사
# (_v5_placeholder_key_errors 등)가 실패시키게 한다.
_INTERP_TEXT_OR_KEYS_SUFFIX_PATTERN = re.compile(r"\{\{\s*interp\.(\w+)\.(?:text|keys)\s*\}\}")
_BARE_TOKEN_PATTERN = re.compile(r"\{\{\s*(\w+)\s*\}\}")


def _fix_interp_token_mistakes_in_text(text: str, input_snapshot: dict) -> str:
    text = _INTERP_TEXT_OR_KEYS_SUFFIX_PATTERN.sub(r"{{interp.\1}}", text)

    fragments = input_snapshot.get("interp") or {}
    if not fragments:
        return text

    def _fix_bare(match: re.Match) -> str:
        name = match.group(1)
        if name in fragments and lookup_path(name, input_snapshot) is MISSING:
            return "{{interp." + name + "}}"
        return match.group(0)

    return _BARE_TOKEN_PATTERN.sub(_fix_bare, text)


# v5(사용자 지시 2026-12-24, 10차) — {{interp.*}} 토큰 바로 앞, 마지막 문장 경계 이후의
# 글이 해요체로 끝나는 문장이 아니면(desc를 그대로 베꼈든, 59649 사례처럼 "반경 전체"를
# "반경 안"으로 바꿔 쓰는 식으로 베꼈든) 모델이 붙인 꼬리표로 보고 떼어 낸다. desc 글자
# 일치에 기대던 이전 규칙(fix_desc_copied_before_token, 9차)을 대체한다 — 글자가
# 다르면 못 잡던 문제(59649)가 구조(문장이냐 아니냐)만 보면 안 생긴다. 해요체로 끝나는
# 사실 문장(예: "...16.8m만큼 떨어져 있어요")은 그대로 두되, 토큰 앞 공백을 한 칸으로
# 맞춘다(마침표 없이 토큰에 바로 붙여 써도 둘을 떼어 놓는다).
def _fix_tag_before_interp_token_in_text(text: str, fragments: dict) -> str:
    placeholder_spans = [(m.span(), m.group(1)) for m in PLACEHOLDER_PATTERN.finditer(text)]

    def _inside_placeholder(pos: int) -> bool:
        return any(start <= pos < end for (start, end), _key in placeholder_spans)

    boundaries = [0]
    for i, ch in enumerate(text):
        if ch == "." and not _inside_placeholder(i):
            boundaries.append(i + 1)
    for (_start, end), key in placeholder_spans:
        if key.startswith("interp.") and end < len(text) and text[end].isspace():
            boundaries.append(end)
    boundaries.sort()

    pieces = []
    cursor = 0
    for (start, end), key in placeholder_spans:
        if not key.startswith("interp.") or key.split(".", 1)[1] not in fragments:
            continue
        if start < cursor:
            continue
        boundary = max((b for b in boundaries if b <= start), default=0)
        boundary = max(boundary, cursor)
        prefix = text[boundary:start]
        stripped = prefix.strip().rstrip(".!?")
        if not stripped:
            continue
        pieces.append(text[cursor:boundary])
        if stripped.endswith("요"):
            pieces.append(prefix.rstrip() + " ")
        elif boundary != 0:
            # 꼬리표를 통째로 지워도, 그 앞에 있던 내용(이전 조각·문장)과 이 토큰 사이에
            # 공백 하나는 남겨야 렌더 후 두 문장이 붙어 버리지 않는다.
            pieces.append(" ")
        cursor = start
    pieces.append(text[cursor:])
    return "".join(pieces)


def fix_tag_before_interp_token(payload: dict, report_type: str, input_snapshot: dict) -> dict:
    """{{interp.*}} 토큰 바로 앞에 해요체로 끝나지 않는 글(모델이 붙인 꼬리표 — desc를
    그대로 또는 바꿔 쓴 것)이 있으면 검증 전에 떼어 낸다(v5, 사용자 지시 2026-12-24,
    10차). generation.py가 fix_interp_token_mistakes 다음, validate_report보다 먼저
    불러야 한다(interp. 접두사가 바르게 붙은 토큰을 기준으로 찾는다)."""
    if not isinstance(payload, dict):
        return payload
    fragments = input_snapshot.get("interp") or {}
    if not fragments:
        return payload
    fixed = dict(payload)
    for field in V5_FRAGMENT_FIELDS.get(report_type, ()):
        fixed[field] = _fix_tag_before_interp_token_in_text(fixed.get(field) or "", fragments)
    return fixed


# v5(사용자 지시 2026-12-24, 10차) — limitations에 입력 JSON의 내부 필드 그룹 이름
# (spec·green·crime·trades·change)이 그대로 나오면(445 사례: "spec 정보가 없어요") 사람이
# 쓰는 말로 바꾼다. limitations는 custom에만 있다.
_INTERNAL_FIELD_GROUP_LABELS: dict[str, str] = {
    "spec": "건물 정보",
    "green": "녹지",
    "crime": "범죄 발생 밀도",
    "trades": "실거래",
    "change": "개발 징후",
}
_INTERNAL_FIELD_GROUP_PATTERN = re.compile(
    r"\b(" + "|".join(_INTERNAL_FIELD_GROUP_LABELS) + r")\b"
)
# "spec" → "건물 정보"처럼 매핑 자체에 "정보"가 들어 있으면, 모델이 이미 써 둔 "...정보가
# 없어요"와 겹쳐 "건물 정보 정보가 없어요"가 된다 — 바로 붙어 반복되면 하나로 합친다.
_REPEATED_INFO_WORD_PATTERN = re.compile(r"정보(?:\s*정보)+")


def fix_internal_field_names_in_limitations(payload: dict) -> dict:
    """limitations 문자열에 섞인 입력 JSON 내부 필드 그룹 이름을 사람이 쓰는 말로
    바꾼다(v5, 사용자 지시 2026-12-24, 10차). 바꾼 뒤 "정보"가 바로 이어 반복되면
    (사용자 지시 2026-12-24, 11차) 하나로 합친다."""
    if not isinstance(payload, dict):
        return payload
    limitations = payload.get("limitations")
    if not isinstance(limitations, list):
        return payload

    def _fix_line(line):
        if not isinstance(line, str):
            return line
        replaced = _INTERNAL_FIELD_GROUP_PATTERN.sub(
            lambda m: _INTERNAL_FIELD_GROUP_LABELS[m.group(1)], line
        )
        return _REPEATED_INFO_WORD_PATTERN.sub("정보", replaced)

    fixed = dict(payload)
    fixed["limitations"] = [_fix_line(line) for line in limitations]
    return fixed


def fix_interp_token_mistakes(payload: dict, report_type: str, input_snapshot: dict) -> dict:
    """payload의 모든 문장 필드에 _fix_interp_token_mistakes_in_text를 적용한다.
    validate_report보다 먼저 불러야 한다(generation.py)."""
    if not isinstance(payload, dict):
        return payload
    fixed = dict(payload)
    if report_type == "template":
        fixed["summary_3lines"] = [
            _fix_interp_token_mistakes_in_text(line, input_snapshot)
            for line in payload.get("summary_3lines") or []
        ]
        fixed["living_view"] = _fix_interp_token_mistakes_in_text(
            payload.get("living_view") or "", input_snapshot
        )
        fixed["investment_view"] = _fix_interp_token_mistakes_in_text(
            payload.get("investment_view") or "", input_snapshot
        )
        fixed["risks"] = [
            _fix_interp_token_mistakes_in_text(line, input_snapshot) for line in payload.get("risks") or []
        ]
    else:
        fixed["title"] = _fix_interp_token_mistakes_in_text(payload.get("title") or "", input_snapshot)
        fixed["answer"] = _fix_interp_token_mistakes_in_text(payload.get("answer") or "", input_snapshot)
        fixed["limitations"] = [
            _fix_interp_token_mistakes_in_text(line, input_snapshot)
            for line in payload.get("limitations") or []
        ]
    return fixed


# v5(사용자 지시 2026-12-20 1번, 5차) — summary_3lines가 배열이 아니라 문자열 1개로 오고
# 그 안에 문장이 정확히 3개면, 스키마 검사 전에 3개 줄로 나눈다(120441 사례 — 모델이 세
# 문장을 한 문자열에 이어 써서 스키마(배열 3개)를 어겼다). 문장 개수가 3개가 아니면 손대지
# 않고 그대로 둬 지금처럼 스키마 실패로 남긴다 — 몇 개인지 애매한 경우를 임의로 나누지
# 않는다. fix_interp_token_mistakes보다 먼저 불러야 한다(그 함수는 summary_3lines가 이미
# 목록이라고 전제하고 원소 단위로 돈다 — 문자열인 채로 넘기면 문자 단위로 쪼개진다).
def split_summary_if_single_string(payload: dict, report_type: str) -> dict:
    """validate_report보다 먼저 불러야 한다(generation.py, 다른 사전 보정보다도 먼저)."""
    if report_type != "template" or not isinstance(payload, dict):
        return payload
    summary = payload.get("summary_3lines")
    if not isinstance(summary, str):
        return payload
    sentences = [s.strip() for s in split_sentences(summary) if s.strip()]
    if len(sentences) != 3:
        return payload
    cleaned = dict(payload)
    cleaned["summary_3lines"] = sentences
    return cleaned


# v5(사용자 지시 2026-12-20 3번, 5차) — risks는 모델이 쓰지 않는다("risks는 빈 배열로
# 둔다(서버가 채운다)" — 프롬프트). 이 건물에서 조건이 맞아 켜진 risk_* 조각만, 정해진
# 순서로 조각 토큰 줄을 만든다 — 모델이 낸 risks는(스키마를 지켰든 안 지켰든) 전부 버린다.
# generation.py가 validate_report보다 먼저 불러야 한다.
_RISK_FRAGMENT_ORDER = ("risk_high_crime_grade", "risk_change_present")


def backfill_risks(payload: dict, report_type: str, input_snapshot: dict) -> dict:
    if report_type != "template" or not isinstance(payload, dict):
        return payload
    available = set((input_snapshot.get("interp") or {}).keys())
    cleaned = dict(payload)
    cleaned["risks"] = [
        f"{{{{interp.{name}}}}}" for name in _RISK_FRAGMENT_ORDER if name in available
    ]
    return cleaned


# v5(사용자 지시 2026-12-20 4번, 5차) — living_view·investment_view·answer에 쓸 수 있는
# 조각이 있는데 모델이 하나도 안 쓰면(_min_one_fragment_errors가 실패시킬 상황), 재시도
# 대신 정해진 순서로 후보를 하나씩 문장 끝에 덧붙여 본다. 치환 후 글자 수 한도를 넘기면
# 건너뛰고 다음 후보를 보고, 전부 안 맞으면 그대로 둬 지금처럼(_min_one_fragment_errors가)
# 실패시킨다. fix_interp_token_mistakes 다음, validate_report보다 먼저 불러야 한다(이미
# 쓴 조각을 정확히 세려면 토큰 오타가 먼저 고쳐져 있어야 한다). 값은 validator.py의
# _TEMPLATE_LENGTH_LIMITS·_CUSTOM_LENGTH_LIMITS와 같아야 한다 — validator가 이 모듈을
# import해 거꾸로 가져올 수 없어(순환 import) 따로 둔다.
_RENDERED_LENGTH_LIMITS: dict[str, int] = {"living_view": 400, "investment_view": 400, "answer": 1500}

# 필드별 자동 보충 우선순위(사용자 지시 2026-12-21 1번, 6차) — 이름 알파벳 순 대신 필드마다
# 정해진 순서를 쓴다. answer(custom)는 지금처럼 순서를 따로 정하지 않아(사용자가 이 필드는
# 지시하지 않음) _fill_candidates가 알파벳 순으로 대체한다.
_MIN_FRAGMENT_FILL_ORDER: dict[str, tuple[str, ...]] = {
    "living_view": (
        "green_vs_region",
        "crime_grade_compare",
        "crime_high_share",
        "green_yoy",
        "green_change_timing",
    ),
    "investment_view": (
        "trades_price_trend",
        "trades_volume_trend",
        "change_share",
        "change_nearest",
    ),
}


def _fill_candidates(field: str, usable: set[str]) -> list[str]:
    order = _MIN_FRAGMENT_FILL_ORDER.get(field)
    if order is None:
        return sorted(usable)
    ordered = [name for name in order if name in usable]
    ordered.extend(sorted(usable - set(order)))
    return ordered


def _append_fragment_token(text: str, name: str) -> str:
    token = f"{{{{interp.{name}}}}}"
    stripped = text.strip()
    if not stripped:
        return token
    if not stripped.endswith("."):
        stripped += "."
    return f"{stripped} {token}"


def auto_fill_missing_min_fragment(payload: dict, report_type: str, input_snapshot: dict) -> dict:
    # 질문형(custom)의 answer는 끈다(사용자 지시 2026-12-21 3번, 7차) — validator의
    # _min_one_fragment_errors를 custom에서 껐으므로 자동 보충도 같이 꺼야 한다. 그대로
    # 두면 질문과 무관한 조각이 끝에 붙는다(81527 "최근 시세 흐름" 질문에 change_nearest가
    # 붙은 사례).
    if report_type == "custom" or not isinstance(payload, dict):
        return payload
    available = set((input_snapshot.get("interp") or {}).keys())
    if not available:
        return payload
    cleaned = dict(payload)
    for field in V5_FRAGMENT_FIELDS.get(report_type, ()):
        allowed = ALLOWED_FRAGMENTS_BY_FIELD.get((report_type, field))
        usable = available if allowed is None else (allowed & available)
        if not usable:
            continue
        text = cleaned.get(field) or ""
        used = {key.split(".", 1)[1] for key in extract_keys(text) if key.startswith("interp.")}
        if usable & used:
            continue
        limit = _RENDERED_LENGTH_LIMITS.get(field)
        for name in _fill_candidates(field, usable):
            candidate = _append_fragment_token(text, name)
            if limit is not None and len(render_text(candidate, input_snapshot)) > limit:
                continue
            cleaned[field] = candidate
            break
    return cleaned


# "데이터 없음" 상용구 — v4 프롬프트는 해요체("없어요")만 쓰게 하지만, v3 문구("없습니다")가
# 섞여 나와도 근거 없는 해석이 아니라 데이터 없음으로 바로 인식되게 둘 다 인정한다(계획
# 승인 메시지 2026-12-15). validator의 해석 필드 검사들과 아래 반복 문장 자동 교정이
# 같이 쓴다.
NO_DATA_BOILERPLATE = (
    "정보 없음",
    "제공된 데이터에는 이 정보가 없습니다",
    "제공된 데이터에는 이 정보가 없어요",
)

# v4(계획 승인 메시지 2026-12-17 1번)에서 "같은 문장 반복" 자동 교정의 필드 순서 — 먼저
# 처리하는 필드의 문장이 "원본"으로 남고, 뒤에 처리하는 필드에서 같은 문장이 또 나오면
# 지운다. summary_3lines·title은 보호 필드(정확히 3개를 유지해야 하거나 그 자체가
# "원본" 역할)라 지우지 않고 "이미 나온 문장"으로만 등록한다.
_PROTECTED_DEDUP_FIELDS: dict[str, tuple[str, ...]] = {
    "template": ("summary_3lines",),
    "custom": ("title",),
}
_PRUNABLE_DEDUP_FIELDS: dict[str, tuple[str, ...]] = {
    "template": ("living_view", "investment_view", "risks"),
    "custom": ("answer", "limitations"),
}


def _normalize_sentence_for_dedup(sentence: str) -> str:
    return re.sub(r"[\s.,!?·]+", "", sentence)


def _register_seen_sentences(text: str, seen: set[str]) -> None:
    for sentence in split_sentences(text):
        stripped = sentence.strip()
        if stripped and not any(phrase in stripped for phrase in NO_DATA_BOILERPLATE):
            norm = _normalize_sentence_for_dedup(stripped)
            if norm:
                seen.add(norm)


def _text_without_repeated_sentences(text: str, seen: set[str]) -> str | None:
    """text의 문장 중 seen에 이미 있는(공백·문장부호 무시) 문장을 지우고 남은 문장만
    이어 붙인다. 새로 남긴 문장은 seen에 추가해 이후 필드가 또 겹치지 않게 한다. 다
    지워지면 None(필드가 통째로 빔)."""
    kept = []
    for sentence in split_sentences(text):
        stripped = sentence.strip()
        if not stripped:
            continue
        if any(phrase in stripped for phrase in NO_DATA_BOILERPLATE):
            kept.append(stripped)
            continue
        norm = _normalize_sentence_for_dedup(stripped)
        if norm and norm in seen:
            continue
        if norm:
            seen.add(norm)
        kept.append(stripped)
    if not kept:
        return None
    return " ".join(kept)


def drop_repeated_sentences(payload: dict, report_type: str) -> dict:
    """같은 문장(공백·문장부호 무시)이 뒤쪽 필드에 그대로 반복되면 지운다(계획 승인
    메시지 2026-12-17 1번) — 전에는 검증 실패로 재시도시켰지만, 기계적으로 고칠 수 있는
    문제라 렌더 단계에서 직접 지우는 쪽으로 바꿨다. summary_3lines(정확히 3개 유지)·
    title은 건드리지 않고(보호 필드), living_view·investment_view·risks(또는 answer·
    limitations) 쪽에서만 지운다. 지워서 필드가 통째로 비면 "정보 없음"으로 채우고(문자열
    필드), risks·limitations처럼 목록이면 그 줄 자체를 없앤다(빈 배열은 이미 유효한 값).
    v4 전용 — v3는 living_view·investment_view가 summary를 그대로 옮겨 적어도 되는 설계라
    호출하는 쪽(finalize_report_payload)에서 v4일 때만 부른다."""
    cleaned = dict(payload)
    seen: set[str] = set()

    for field in _PROTECTED_DEDUP_FIELDS.get(report_type, ()):
        value = cleaned.get(field)
        lines = value if isinstance(value, list) else [value]
        for line in lines:
            _register_seen_sentences(line or "", seen)

    for field in _PRUNABLE_DEDUP_FIELDS.get(report_type, ()):
        value = cleaned.get(field)
        if isinstance(value, list):
            new_list = []
            for line in value:
                deduped = _text_without_repeated_sentences(line or "", seen)
                if deduped is not None:
                    new_list.append(deduped)
            cleaned[field] = new_list
        else:
            deduped = _text_without_repeated_sentences(value or "", seen)
            cleaned[field] = deduped if deduped is not None else "정보 없음"
    return cleaned


def _text_without_repeated_interp_usages(text: str, seen: set[str]) -> str | None:
    kept = []
    for sentence in split_sentences(text):
        stripped = sentence.strip()
        if not stripped:
            continue
        interp_names = [key for key in extract_keys(stripped) if key.startswith("interp.")]
        if any(name in seen for name in interp_names):
            continue
        seen.update(interp_names)
        kept.append(stripped)
    if not kept:
        return None
    return " ".join(kept)


def drop_duplicate_interp_usages(payload: dict, report_type: str) -> dict:
    """같은 {{interp.*}} 조각이 리포트 안에서 두 번 이상 쓰이면 먼저 쓰인 것만 남기고
    뒤쪽 문장을 지운다(v5, 계획 승인 메시지 2026-12-18 2번) — 재시도 사유가 아니라 기계적
    으로 고칠 수 있는 중복이라 drop_repeated_sentences와 같은 방식(필드 순서대로, 먼저
    나온 쪽이 "원본")으로 렌더 단계에서 바로 고친다. 필드가 통째로 비면 "정보 없음"으로
    채운다. render_text보다 먼저 불러야 한다 — {{interp.*}} 문자열이 아직 남아 있어야
    extract_keys로 찾을 수 있다."""
    cleaned = dict(payload)
    seen: set[str] = set()

    for field in _PRUNABLE_DEDUP_FIELDS.get(report_type, ()):
        value = cleaned.get(field)
        if isinstance(value, list):
            new_list = []
            for line in value:
                deduped = _text_without_repeated_interp_usages(line or "", seen)
                if deduped is not None:
                    new_list.append(deduped)
            cleaned[field] = new_list
        else:
            deduped = _text_without_repeated_interp_usages(value or "", seen)
            cleaned[field] = deduped if deduped is not None else "정보 없음"
    return cleaned


# v5(사용자 지시 2026-12-20 1번) — drop_facts_covered_by_fragments가 지울지 판단할 필드만.
# living_view·investment_view·answer에서만 "직접 쓴 사실 문장이 조각 값과 겹치는지"를
# 본다. summary_3lines는 건드리지 않는다(사용자 지시 — 요약은 조각 자체를 못 쓰는
# 필드라 이 중복이 성립하지 않는다). risks·title·limitations도 범위 밖이다.
_FACT_FRAGMENT_OVERLAP_FIELDS: dict[str, tuple[str, ...]] = {
    "template": ("living_view", "investment_view"),
    "custom": ("answer",),
}


def _drop_sentences_covered_by_keys(sentences: list[str], covered_keys: set[str]) -> list[str]:
    """sentences 중 interp 토큰이 있는 문장은 그대로 두고(interp 조각은 지우지 않는다),
    interp 토큰이 없는("직접 쓴") 문장만 본다 — 그 문장의 real 자리 표시 키가 모두
    covered_keys에 들어 있으면 지운다(이미 다른 곳에서 같은 값을 말했으므로 중복). 자리
    표시가 하나도 없는 문장(예: "정보 없음")이나, covered_keys 밖의 키가 하나라도 있는
    문장은 남긴다. _text_without_facts_covered_by_fragments(같은 필드의 interp 조각과
    비교)·_text_without_facts_covered_by_summary(summary_3lines와 비교)가 공유한다."""
    kept = []
    for sentence in sentences:
        stripped = sentence.strip()
        if not stripped:
            continue
        keys = extract_keys(stripped)
        if any(key.startswith("interp.") for key in keys):
            kept.append(stripped)
            continue
        if keys and all(key in covered_keys for key in keys):
            continue
        kept.append(stripped)
    return kept


def _text_without_facts_covered_by_fragments(text: str, fragments: dict) -> str | None:
    """text 안에서 interp 토큰이 없는("직접 쓴") 문장의 real 자리 표시 키가 모두, 같은
    text 안에서 쓰인 interp 조각들의 "keys" 합집합에 들어 있으면 지운다(조각이 이미 그
    값을 포함해 말하므로 중복). 다 지워지면 None(필드가 통째로 빔).

    split_sentences(일반판) 대신 split_sentences_with_interp_boundary를 쓴다(사용자 지시
    2026-12-21 1번, 7차 — 81527 사례) — 모델이 "{{interp.X}} 그다음 직접 쓴 사실 문장."처럼
    토큰 뒤에 마침표 없이 바로 다음 문장을 이어 쓰면, 일반 split_sentences는 토큰과 그
    사실 문장을 한 덩어리로 묶어 그 사실 문장에 interp 키가 "섞여" 있다고 보고(바로 위
    분기에서) 무조건 남겨버려 중복이 안 지워졌다. 토큰 뒤 경계를 살려 쪼개야 그 사실
    문장을 따로 보고 covered_keys와 맞는지 판단할 수 있다. template·custom 둘 다 같은
    함수를 쓰므로 이 수정은 양쪽에 다 적용된다."""
    sentences = split_sentences_with_interp_boundary(text)
    used_fragment_names = {
        key.split(".", 1)[1]
        for sentence in sentences
        for key in extract_keys(sentence)
        if key.startswith("interp.")
    }
    covered_keys: set[str] = set()
    for name in used_fragment_names:
        covered_keys |= set(fragments.get(name, {}).get("keys") or [])

    kept = _drop_sentences_covered_by_keys(sentences, covered_keys)
    if not kept:
        return None
    return " ".join(kept)


# v5 템플릿 전용(사용자 지시 2026-12-25 1번) — drop_facts_covered_by_summary가 지울지
# 판단할 필드만. 질문형(custom)은 summary_3lines 자체가 없어 범위 밖이라 뺀다.
_FACTS_COVERED_BY_SUMMARY_FIELDS: dict[str, tuple[str, ...]] = {
    "template": ("living_view", "investment_view"),
}


def _text_without_facts_covered_by_summary(text: str, summary_keys: set[str]) -> str | None:
    """생활·투자 관점의 "직접 쓴" 사실 문장 중 자리 표시 키가 모두 summary_3lines에 이미
    나온 키(summary_keys)면 지운다 — summary가 이미 그 값을 말했으므로 중복이다. interp
    조각이 있는 문장은 손대지 않는다(_drop_sentences_covered_by_keys와 같은 보존 규칙).
    다 지워지면 None(필드가 통째로 빔)."""
    sentences = split_sentences_with_interp_boundary(text)
    kept = _drop_sentences_covered_by_keys(sentences, summary_keys)
    if not kept:
        return None
    return " ".join(kept)


def drop_facts_covered_by_summary(payload: dict, report_type: str) -> dict:
    """생활·투자 관점(living_view·investment_view)에서, interp 조각이 아닌 직접 쓴 사실
    문장의 자리 표시 키가 모두 summary_3lines에 이미 나온 키면 지운다(v5 템플릿 전용,
    사용자 지시 2026-12-25 1번) — 질문형(custom)·v3·v4에는 적용하지 않는다(호출하는 쪽
    finalize_report_payload가 version == "v5"일 때만 부르고, report_type별 허용 필드는
    이 함수의 _FACTS_COVERED_BY_SUMMARY_FIELDS가 custom을 아예 빼 둬 이중으로 막는다).
    drop_facts_covered_by_fragments 다음, render_text보다 먼저 호출해야 한다(아직
    {{...}} 토큰이 남아 있어야 extract_keys로 summary_3lines·living_view·investment_view
    양쪽의 키를 뽑을 수 있다)."""
    fields = _FACTS_COVERED_BY_SUMMARY_FIELDS.get(report_type, ())
    if not fields:
        return payload

    summary_keys: set[str] = set()
    for line in payload.get("summary_3lines") or []:
        summary_keys.update(extract_keys(line or ""))

    cleaned = dict(payload)
    for field in fields:
        value = cleaned.get(field) or ""
        pruned = _text_without_facts_covered_by_summary(value, summary_keys)
        cleaned[field] = pruned if pruned is not None else "정보 없음"
    return cleaned


def _text_without_redundant_fragments(text: str, fragments: dict) -> str | None:
    """같은 필드 안에서 조각 A의 keys가 다른 조각 B의 keys에 완전히 포함되면(부분집합)
    A를 지운다(v5, 사용자 지시 2026-12-24 1번) — 59649 질문형 "주변 개발 상황" 사례:
    change_share(keys: change.total_area_m2, change.area_share_pct)와 risk_change_present
    (keys: change.area_share_pct)를 answer에 둘 다 써서 "12.0%를 차지해요"를 두 번
    말했다. risk_change_present의 keys가 change_share의 keys에 완전히 들어있으므로(진
    부분집합) risk_change_present를 지우고 더 넓게 말하는 change_share만 남긴다.

    keys가 완전히 같으면(진 부분집합이 아니라 등호) risk_* 쪽을 남긴다 — risk_*는 유의할
    점으로 쓰라고 만든 조각이라 같은 값을 말하는 일반 해석 조각보다 우선한다. 둘 다
    risk_*이거나 둘 다 아니면(실제로는 안 생기지만 방어적으로) 이름이 사전순으로 더 뒤인
    쪽을 지워 어느 한쪽만 남긴다(둘 다 지워지는 일은 없게 한다).

    같은 필드에서 쓰인 조각들끼리만 비교한다 — 필드 간 비교는 drop_duplicate_interp_
    usages(같은 조각 재사용)가 이미 담당한다."""
    sentences = split_sentences_with_interp_boundary(text)
    names_in_order: list[str] = []
    for sentence in sentences:
        for key in extract_keys(sentence):
            if key.startswith("interp."):
                name = key.split(".", 1)[1]
                if name not in names_in_order:
                    names_in_order.append(name)

    keys_by_name = {
        name: frozenset(fragments.get(name, {}).get("keys") or []) for name in names_in_order
    }
    to_drop: set[str] = set()
    for a, b in combinations(names_in_order, 2):
        keys_a, keys_b = keys_by_name[a], keys_by_name[b]
        if not keys_a or not keys_b:
            continue
        if keys_a == keys_b:
            a_risk, b_risk = a.startswith("risk_"), b.startswith("risk_")
            if a_risk and not b_risk:
                to_drop.add(b)
            elif b_risk and not a_risk:
                to_drop.add(a)
            else:
                to_drop.add(max(a, b))
        elif keys_a < keys_b:
            to_drop.add(a)
        elif keys_b < keys_a:
            to_drop.add(b)

    if not to_drop:
        return text

    kept = []
    for sentence in sentences:
        stripped = sentence.strip()
        if not stripped:
            continue
        names = {
            key.split(".", 1)[1] for key in extract_keys(stripped) if key.startswith("interp.")
        }
        if names and names <= to_drop:
            continue
        kept.append(stripped)
    if not kept:
        return None
    return " ".join(kept)


def drop_redundant_interp_fragments(payload: dict, report_type: str, input_snapshot: dict) -> dict:
    """같은 필드 안 조각끼리 값(keys)이 겹치면(부분집합 관계) 더 좁은 쪽을 지운다(v5,
    사용자 지시 2026-12-24 1번). drop_duplicate_interp_usages(같은 조각 재사용 제거)
    다음, drop_facts_covered_by_fragments보다 먼저 불러야 한다(셋 다 render_text보다
    먼저 — {{interp.*}} 토큰이 아직 남아 있어야 keys를 비교할 수 있다). template은
    필드별 허용 조각(ALLOWED_FRAGMENTS_BY_FIELD)이 주제별로 나뉘어 있어 같은 필드 안에서
    두 조각의 keys가 겹칠 일이 설계상 거의 없다 — custom의 answer(제약 없음)에서 주로
    걸린다."""
    fragments = input_snapshot.get("interp") or {}
    cleaned = dict(payload)
    for field in V5_FRAGMENT_FIELDS.get(report_type, ()):
        value = cleaned.get(field) or ""
        pruned = _text_without_redundant_fragments(value, fragments)
        cleaned[field] = pruned if pruned is not None else "정보 없음"
    return cleaned


def drop_facts_covered_by_fragments(payload: dict, report_type: str, input_snapshot: dict) -> dict:
    """같은 필드 안에서, 모델이 직접 쓴 사실 문장이 그 필드에서 이미 쓴 interp 조각이
    말하는 값과 겹치면 그 사실 문장을 지운다(v5, 사용자 지시 2026-12-20 1번) — 프롬프트의
    중복 금지 지시만으로는 3차 실험에서 18건 중 54회나 중복이 남았다. drop_duplicate_
    interp_usages 다음, render_text보다 먼저 불러야 한다(아직 {{...}} 토큰이 남아 있어야
    extract_keys로 찾을 수 있다)."""
    fragments = input_snapshot.get("interp") or {}
    cleaned = dict(payload)
    for field in _FACT_FRAGMENT_OVERLAP_FIELDS.get(report_type, ()):
        value = cleaned.get(field) or ""
        pruned = _text_without_facts_covered_by_fragments(value, fragments)
        cleaned[field] = pruned if pruned is not None else "정보 없음"
    return cleaned


def build_evidence(
    raw_fields: list[tuple[str, int, str]], input_snapshot: dict | None = None
) -> list[dict]:
    """raw_fields: (section, index, 자리 표시가 남은 원문) 목록. 자리 표시가 없는 문장
    (예: "정보 없음")은 근거가 없으니 evidence에 넣지 않는다.

    interp.* 자리 표시는 그 자체가 real 데이터 키가 아니라, 그 조각이 담고 있는 keys
    목록을 대신 근거로 쓴다(v5, design/plans/report-v5.md §4 — 정적 매핑 테이블 없이 조각
    자신의 keys를 그대로 읽는다)."""
    evidence = []
    for section, index, text in raw_fields:
        keys: list[str] = []
        for key in extract_keys(text):
            if key.startswith("interp.") and input_snapshot is not None:
                fragment = lookup_path(key, input_snapshot)
                if isinstance(fragment, dict):
                    for fragment_key in fragment.get("keys") or []:
                        if fragment_key not in keys:
                            keys.append(fragment_key)
                    continue
            if key not in keys:
                keys.append(key)
        if keys:
            evidence.append({"section": section, "index": index, "keys": keys})
    return evidence


def finalize_report_payload(
    payload: dict, input_snapshot: dict, report_type: str, version: str | None = None
) -> dict:
    """검증을 통과한 v3 모델 출력(자리 표시 문장)을 실제 값으로 치환하고, evidence를
    자리 표시 키로 새로 만들어 저장용 payload를 완성한다. 모델이 낸 evidence(있다면)는
    버린다 — 스키마가 통과시켰어도 쓰지 않는다.

    version="v4"·"v5"일 때 drop_repeated_sentences로 반복 문장을 먼저 지운다(사용자 지시
    2026-12-20 2번 — v5에서도 112947처럼 "이 건물은 업무시설이에요."가 요약과 living_view에
    그대로 또 나오는 사례가 있었다. v3는 living_view·investment_view가 summary를 그대로
    옮겨 적어도 되는 설계라 빠진다). version="v5"일 때는 이어서 drop_duplicate_interp_
    usages로 같은 interp 조각의 중복 사용을 지우고, drop_redundant_interp_fragments로
    같은 필드 안 서로 다른 조각끼리 값이 겹치면(keys 부분집합) 더 좁은 쪽을 지우고(사용자
    지시 2026-12-24 1번), drop_facts_covered_by_fragments로 조각이 이미 말하는 값을
    직접 또 쓴 사실 문장을 지우고, 마지막으로 drop_facts_covered_by_summary로 summary_
    3lines가 이미 말한 값을 직접 또 쓴 사실 문장을 지운다(v5 템플릿 전용, 사용자 지시
    2026-12-25 1번 — 질문형은 summary_3lines가 없어 자동으로 빠진다. v3·v4엔 interp
    자체가 없어 앞의 셋은 해당 없고, 이 넷째 규칙도 v5에서만 부른다).

    넷의 순서: 조각 재사용 제거(드물지만 먼저 치워야 뒤 단계의 "같은 조각 또 씀" 오판을
    막는다) → 같은 필드 안 조각끼리 중복(부분집합) 제거 → 조각이 말하는 값과 겹치는
    사실 문장 제거(같은 필드, 조각 기준) → summary_3lines와 겹치는 사실 문장 제거
    (필드를 넘나듦, summary 기준). 사실 문장 쪽 둘(마지막 둘)은 서로 다른, 둘 다 고정된
    참조 집합(조각의 keys·summary_3lines의 키)만 보고 지울지 정하고 서로의 참조를 바꾸지
    않아 순서를 바꿔도 결과가 같다 — 그래도 "조각 기준 정리 다음 summary 기준 정리"로
    고정해 둔다(둘 다 "사실 문장이 ○○가 이미 말한 값과 겹치면 지운다"는 같은 종류라
    한 묶음으로 묶어 두는 편이 읽기 쉽다. test_finalize_report_payload_v5_drops_fact_
    covered_by_summary_after_fragment_in_pipeline로 고정)."""
    if version in ("v4", "v5"):
        payload = drop_repeated_sentences(payload, report_type)
    if version == "v5":
        payload = drop_duplicate_interp_usages(payload, report_type)
        payload = drop_redundant_interp_fragments(payload, report_type, input_snapshot)
        payload = drop_facts_covered_by_fragments(payload, report_type, input_snapshot)
        payload = drop_facts_covered_by_summary(payload, report_type)

    if report_type == "template":
        summary_lines = list(payload["summary_3lines"])
        risk_lines = list(payload["risks"])
        raw_fields = (
            [("summary", i, line) for i, line in enumerate(summary_lines)]
            + [("living", 0, payload["living_view"])]
            + [("investment", 0, payload["investment_view"])]
            + [("risks", i, line) for i, line in enumerate(risk_lines)]
        )
        return {
            "summary_3lines": [render_text(line, input_snapshot) for line in summary_lines],
            "living_view": render_text(payload["living_view"], input_snapshot),
            "investment_view": render_text(payload["investment_view"], input_snapshot),
            "risks": [render_text(line, input_snapshot) for line in risk_lines],
            "evidence": build_evidence(raw_fields, input_snapshot),
            "raw_template": {
                "summary_3lines": summary_lines,
                "living_view": payload["living_view"],
                "investment_view": payload["investment_view"],
                "risks": risk_lines,
            },
        }

    raw_fields = [("title", 0, payload["title"]), ("answer", 0, payload["answer"])]
    return {
        "title": render_text(payload["title"], input_snapshot),
        "answer": render_text(payload["answer"], input_snapshot),
        "limitations": list(payload.get("limitations") or []),
        "evidence": build_evidence(raw_fields, input_snapshot),
        "raw_template": {"title": payload["title"], "answer": payload["answer"]},
    }
