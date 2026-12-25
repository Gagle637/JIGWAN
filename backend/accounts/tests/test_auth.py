import pytest
from django.contrib.auth.tokens import default_token_generator
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from rest_framework.test import APIClient

from accounts.models import User
from buildings.models import Building
from favorites.models import FavoriteFolder, UserBuilding

pytestmark = pytest.mark.django_db


def _square_wkt(lon, lat, size=0.001):
    return (
        f"POLYGON(({lon} {lat}, {lon + size} {lat}, "
        f"{lon + size} {lat + size}, {lon} {lat + size}, {lon} {lat}))"
    )


def _make_building(**overrides):
    defaults = dict(
        building_key="AUB1",
        gis_bldg_id="AUB1",
        pnu="3011010300101530080",
        bjd_code="3011010300",
        use_code="01000",
        use_name="공동주택",
        source_date="2026-10-06",
        geom=_square_wkt(127.385, 36.351),
    )
    defaults.update(overrides)
    return Building.objects.create(**defaults)


def test_register_success():
    client = APIClient()
    response = client.post(
        "/api/auth/register",
        {"email": "new@example.com", "password": "correct-horse-battery", "privacy_consent": True},
        format="json",
    )

    assert response.status_code == 201
    user = User.objects.get(email="new@example.com")
    assert user.privacy_consent_at is not None
    assert user.check_password("correct-horse-battery")


def test_register_rejects_missing_consent():
    client = APIClient()
    response = client.post(
        "/api/auth/register",
        {"email": "noconsent@example.com", "password": "correct-horse-battery"},
        format="json",
    )

    assert response.status_code == 400
    assert response.json()["error"]["fields"] == {
        "privacy_consent": ["개인정보 수집 동의가 필요합니다."]
    }
    assert not User.objects.filter(email="noconsent@example.com").exists()


def test_register_rejects_weak_password():
    client = APIClient()
    response = client.post(
        "/api/auth/register",
        {"email": "weak@example.com", "password": "123", "privacy_consent": True},
        format="json",
    )

    assert response.status_code == 400
    assert "password" in response.json()["error"]["fields"]
    assert not User.objects.filter(email="weak@example.com").exists()


def test_register_rejects_password_similar_to_email():
    client = APIClient()
    response = client.post(
        "/api/auth/register",
        {
            "email": "similaruser@example.com",
            "password": "similaruser1",
            "privacy_consent": True,
        },
        format="json",
    )

    assert response.status_code == 400
    assert "password" in response.json()["error"]["fields"]
    assert not User.objects.filter(email="similaruser@example.com").exists()


def test_register_rejects_invalid_email_format():
    client = APIClient()
    response = client.post(
        "/api/auth/register",
        {"email": "abc", "password": "correct-horse-battery", "privacy_consent": True},
        format="json",
    )

    assert response.status_code == 400
    assert response.json()["error"]["fields"] == {"email": ["올바른 이메일 형식이 아닙니다."]}
    assert not User.objects.filter(email="abc").exists()


def test_register_rejects_duplicate_email():
    User.objects.create_user(email="dup@example.com", password="correct-horse-battery")
    client = APIClient()

    response = client.post(
        "/api/auth/register",
        {"email": "dup@example.com", "password": "correct-horse-battery-2", "privacy_consent": True},
        format="json",
    )

    assert response.status_code == 400
    assert response.json()["error"]["fields"] == {"email": ["이미 가입된 이메일입니다."]}


def test_login_returns_access_and_refresh_tokens():
    User.objects.create_user(email="login@example.com", password="correct-horse-battery")
    client = APIClient()

    response = client.post(
        "/api/auth/login",
        {"email": "login@example.com", "password": "correct-horse-battery"},
        format="json",
    )

    assert response.status_code == 200
    assert "access" in response.json()
    assert "refresh" in response.json()


def test_login_rejects_wrong_password():
    User.objects.create_user(email="login2@example.com", password="correct-horse-battery")
    client = APIClient()

    response = client.post(
        "/api/auth/login",
        {"email": "login2@example.com", "password": "wrong"},
        format="json",
    )

    assert response.status_code == 401


def test_refresh_returns_new_access_token():
    User.objects.create_user(email="refresh@example.com", password="correct-horse-battery")
    client = APIClient()
    login = client.post(
        "/api/auth/login",
        {"email": "refresh@example.com", "password": "correct-horse-battery"},
        format="json",
    )
    refresh_token = login.json()["refresh"]

    response = client.post("/api/auth/refresh", {"refresh": refresh_token}, format="json")

    assert response.status_code == 200
    assert "access" in response.json()


def test_refresh_rotates_and_invalidates_old_token():
    User.objects.create_user(email="rotate@example.com", password="correct-horse-battery")
    client = APIClient()
    login = client.post(
        "/api/auth/login",
        {"email": "rotate@example.com", "password": "correct-horse-battery"},
        format="json",
    )
    refresh1 = login.json()["refresh"]

    rotated = client.post("/api/auth/refresh", {"refresh": refresh1}, format="json")

    assert rotated.status_code == 200
    refresh2 = rotated.json()["refresh"]
    assert refresh2 != refresh1

    reuse = client.post("/api/auth/refresh", {"refresh": refresh1}, format="json")
    assert reuse.status_code == 401


def test_pre_rotation_refresh_token_still_works():
    """배포 전에 발급된(아직 한 번도 회전 안 된) 리프레시 토큰도 회전 설정을 켠 뒤
    첫 갱신에서 정상 동작해야 한다 — 토큰 생성·검증 방식 자체는 안 바뀌고 갱신 성공
    시의 부수효과(블랙리스트+새 토큰 발급)만 추가됐기 때문이다."""
    User.objects.create_user(email="pre-rotation@example.com", password="correct-horse-battery")
    client = APIClient()
    login = client.post(
        "/api/auth/login",
        {"email": "pre-rotation@example.com", "password": "correct-horse-battery"},
        format="json",
    )
    refresh = login.json()["refresh"]

    response = client.post("/api/auth/refresh", {"refresh": refresh}, format="json")

    assert response.status_code == 200
    assert "access" in response.json()
    assert "refresh" in response.json()


def test_rotated_refresh_token_is_blacklisted_by_password_reset():
    """회전된 최신 refresh가 OutstandingToken에 안 남으면 비밀번호 재설정이 이 토큰을
    놓친다(회귀 테스트) — 로그인 → 갱신(회전) → 비밀번호 재설정 → 회전된 최신 refresh로
    갱신하면 반드시 401이어야 한다."""
    user = User.objects.create_user(email="rotate-reset@example.com", password="correct-horse-battery")
    client = APIClient()
    login = client.post(
        "/api/auth/login",
        {"email": "rotate-reset@example.com", "password": "correct-horse-battery"},
        format="json",
    )
    refresh1 = login.json()["refresh"]

    rotated = client.post("/api/auth/refresh", {"refresh": refresh1}, format="json")
    refresh2 = rotated.json()["refresh"]

    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    confirm = client.post(
        "/api/auth/password-reset/confirm",
        {"uid": uid, "token": token, "new_password": "new-correct-horse-battery"},
        format="json",
    )
    assert confirm.status_code == 204

    retry = client.post("/api/auth/refresh", {"refresh": refresh2}, format="json")
    assert retry.status_code == 401


def test_get_me_requires_auth():
    client = APIClient()
    response = client.get("/api/auth/me")

    assert response.status_code == 401


def test_get_me_returns_id_and_email():
    user = User.objects.create_user(email="me@example.com", password="correct-horse-battery")
    client = APIClient()
    client.force_authenticate(user=user)

    response = client.get("/api/auth/me")

    assert response.status_code == 200
    assert response.json() == {"id": user.id, "email": "me@example.com"}


def test_delete_me_cascades_favorites_and_marks():
    """중첩 폴더(parent/child 둘 다 PROTECT)까지 있어야 실제 버그(ProtectedError->500)가
    재현된다 — 폴더 하나뿐이면 Django 삭제 수집기가 우연히 통과시킬 수 있어서 일부러 자식
    폴더·그 자식에 속한 마크까지 만든다(감사 중 실제 Postgres로 재현된 시나리오)."""
    user = User.objects.create_user(email="withdraw@example.com", password="correct-horse-battery")
    building1 = _make_building()
    building2 = _make_building(
        building_key="WDB2", gis_bldg_id="WDB2", pnu="3011010300101530090"
    )
    parent_folder = FavoriteFolder.objects.create(user=user, name="부모 폴더")
    child_folder = FavoriteFolder.objects.create(user=user, parent=parent_folder, name="자식 폴더")
    UserBuilding.objects.create(
        user=user, building=building1, is_favorite=True, folder=parent_folder
    )
    UserBuilding.objects.create(
        user=user, building=building2, is_favorite=True, folder=child_folder
    )

    client = APIClient()
    client.force_authenticate(user=user)

    response = client.delete("/api/auth/me")

    assert response.status_code == 204
    assert not User.objects.filter(email="withdraw@example.com").exists()
    assert not FavoriteFolder.objects.filter(id__in=[parent_folder.id, child_folder.id]).exists()
    assert not UserBuilding.objects.filter(building__in=[building1, building2]).exists()
