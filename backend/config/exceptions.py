from rest_framework.exceptions import (
    AuthenticationFailed,
    NotAuthenticated,
    NotFound,
    PermissionDenied,
    Throttled,
    ValidationError,
)
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

# spec 6-3 공용 에러 코드. 도메인별 코드(BUILDING_NOT_FOUND 등)는 해당 기능 구현 시
# 예외 클래스에 error_code 속성을 붙여 이 매핑 없이도 그대로 쓸 수 있다.
_CODE_BY_EXCEPTION_TYPE = {
    NotAuthenticated: "UNAUTHORIZED",
    AuthenticationFailed: "UNAUTHORIZED",
    PermissionDenied: "FORBIDDEN",
    NotFound: "NOT_FOUND",
    ValidationError: "INVALID_PARAM",
    Throttled: "RATE_LIMITED",
}


def _error_code(exc):
    custom_code = getattr(exc, "error_code", None)
    if custom_code:
        return custom_code
    for exc_type, code in _CODE_BY_EXCEPTION_TYPE.items():
        if isinstance(exc, exc_type):
            return code
    return "INTERNAL"


def _flatten(errors):
    return [str(item) for item in (errors if isinstance(errors, list) else [errors])]


def _error_message(data):
    if isinstance(data, dict):
        detail = data.get("detail")
        if detail is not None:
            return str(detail)
        return "; ".join(item for errors in data.values() for item in _flatten(errors))
    if isinstance(data, list):
        return "; ".join(str(item) for item in data)
    return str(data)


def _error_fields(data):
    """ValidationError를 필드 이름이 붙은 dict로 던진 경우(예: {"email": [...]})만 필드별
    오류를 돌려준다. {"detail": ...} 형태(비-ValidationError 또는 문자열 하나짜리)는 None."""
    if not isinstance(data, dict) or "detail" in data:
        return None
    return {field: _flatten(errors) for field, errors in data.items()}


def jigwan_exception_handler(exc, context):
    """모든 에러 응답을 {"error": {"code", "message"}}로 통일한다(spec 6-3)."""
    response = drf_exception_handler(exc, context)
    if response is None:
        return Response(
            {"error": {"code": "INTERNAL", "message": "서버 오류가 발생했습니다."}},
            status=500,
        )
    error = {
        "code": _error_code(exc),
        "message": _error_message(response.data),
    }
    fields = _error_fields(response.data)
    if fields is not None:
        error["fields"] = fields
    response.data = {"error": error}
    return response
