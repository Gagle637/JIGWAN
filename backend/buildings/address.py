"""건물 주소 표시 문자열 조립(spec: bjd_name + jibun). search·insight·favorites가 공유한다."""


def format_building_address(bjd_name: str | None, jibun: str | None) -> str | None:
    text = f"{bjd_name or ''} {jibun or ''}".strip()
    return text or None
