import pytest
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db


def test_plain_string_validation_error_has_no_fields_key():
    """fields는 ValidationError를 {"필드": [...]} 형태로 던졌을 때만 붙는다. 기존처럼
    문자열 하나로 던지는 다른 뷰(여기서는 건물 검색)의 응답 모양은 그대로여야 한다."""
    client = APIClient()

    response = client.get("/api/buildings/search")

    assert response.status_code == 400
    body = response.json()
    assert body["error"]["code"] == "INVALID_PARAM"
    assert body["error"]["message"] == "q는 필수입니다."
    assert "fields" not in body["error"]
