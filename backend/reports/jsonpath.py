"""점으로 이어진 키 경로로 JSON 값을 찾는다(v1·v2 evidence 검사, v3 자리 표시 키 검사
공용). 리스트 인덱스(숫자 칸)도 지원한다 — v3 자리 표시는 칸 번호 자체를 금지하지만(spec
7-4 재시도 피드백 "목록 값은 미리 계산된 필드를 써라"), v1·v2 evidence 키 검사는 계속
리스트 인덱스를 허용해도 된다."""

MISSING = object()


def lookup_path(path: str, data):
    current = data
    for part in path.split("."):
        if isinstance(current, dict) and part in current:
            current = current[part]
        elif isinstance(current, list) and part.isdigit() and int(part) < len(current):
            current = current[int(part)]
        else:
            return MISSING
    return current
