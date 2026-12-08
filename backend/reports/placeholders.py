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

from crime.radius_stats import HIGH_GRAD_THRESHOLD

from .jsonpath import lookup_path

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
    "change.largest_area_m2": "반경 안 가장 큰 개발 변화 구역의 면적",
    "change.largest_distance_m": "그 가장 큰 변화 구역과 건물 사이 거리",
    "trades.count": "집계 기간(trades.months개월) 전체의 거래 건수 합",
    "trades.months": "실거래를 집계한 기간(개월 수)",
    "trades.radius_m": "실거래를 집계한 반경(항상 500m 고정, radius_m과 다른 값일 수 있다)",
    "trades.latest_ym": "집계 기간 중 거래가 있던 가장 최근 달",
    "trades.latest_median_price_per_m2": "그 가장 최근 달의 실거래가 중앙값(㎡당 만원)",
    "trades.latest_count": "그 가장 최근 달의 거래 건수",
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

# (받침 없음 형태, 받침 있음 형태) — 서술격 조사(이다·이며)는 받침이 있으면 "이-"형이
# 반드시 필요하지만, 받침이 없을 때는 "이-"형도 틀리지 않다("262.4만원/㎡이며"는 맞는
# 표현이다 — 계획 승인 메시지 2026-12-08 3번 재확인). 그래서 받침 있을 때 짧은 형태만
# 길게 고치고, 반대 방향(길게 쓴 걸 짧게)으로는 고치지 않는다.
_COPULA_PARTICLE_PAIRS: list[tuple[str, str]] = [
    ("며", "이며"),
    ("다", "이다"),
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
    시작해서, "이/가"를 먼저 보면 "이며"를 "이"+나머지로 잘못 쪼갠다."""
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


def render_text(text: str, input_snapshot: dict) -> str:
    """자리 표시 키가 전부 존재·non-null임을 검증기가 이미 확인했다는 전제로 치환한다.

    형식 값에 이미 단위가 들어 있는데, 모델이 자리 표시 바로 뒤(공백 하나까지)에 같은
    단위 기호를 또 쓰는 경우가 있다("{{x_m2}}㎡" → 그대로 치환하면 "...㎡㎡"). 재시도로
    고치게 하지 않고, 여기서 뒤에 붙은 중복 기호를 조용히 지운다.

    자리 표시가 단위까지 붙은 값으로 바뀌면서 받침이 달라져 모델이 쓴 조사가 안 맞을 수
    있다("{{crime.max_grad}}로" → "7등급로"). 단위 중복을 지운 다음 남는 조사도 받침에
    맞게 고친다(계획 승인 메시지 2026-12-08 3번)."""
    pieces: list[str] = []
    pos = 0
    for match in PLACEHOLDER_PATTERN.finditer(text):
        pieces.append(text[pos : match.start()])
        key = match.group(1)
        formatted = format_value(key, lookup_path(key, input_snapshot))
        pieces.append(formatted)
        pos = match.end()

        unit = unit_suffix_for(key)
        if unit:
            rest = text[pos:]
            if rest.startswith(unit):
                pos += len(unit)
            elif rest.startswith(f" {unit}"):
                pos += len(unit) + 1

        has_batchim, is_rieul = _final_sound_batchim(formatted)
        particle_fix = _fix_particle(text[pos:], has_batchim, is_rieul)
        if particle_fix is not None:
            corrected, consumed = particle_fix
            pieces.append(corrected)
            pos += consumed
    pieces.append(text[pos:])
    return "".join(pieces)


def build_evidence(raw_fields: list[tuple[str, int, str]]) -> list[dict]:
    """raw_fields: (section, index, 자리 표시가 남은 원문) 목록. 자리 표시가 없는 문장
    (예: "정보 없음")은 근거가 없으니 evidence에 넣지 않는다."""
    evidence = []
    for section, index, text in raw_fields:
        keys = extract_keys(text)
        if keys:
            evidence.append({"section": section, "index": index, "keys": keys})
    return evidence


def finalize_report_payload(payload: dict, input_snapshot: dict, report_type: str) -> dict:
    """검증을 통과한 v3 모델 출력(자리 표시 문장)을 실제 값으로 치환하고, evidence를
    자리 표시 키로 새로 만들어 저장용 payload를 완성한다. 모델이 낸 evidence(있다면)는
    버린다 — 스키마가 통과시켰어도 쓰지 않는다."""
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
            "evidence": build_evidence(raw_fields),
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
        "evidence": build_evidence(raw_fields),
        "raw_template": {"title": payload["title"], "answer": payload["answer"]},
    }
