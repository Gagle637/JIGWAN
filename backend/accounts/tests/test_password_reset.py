import pytest
from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.test import override_settings
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from rest_framework.test import APIClient
from rest_framework.throttling import ScopedRateThrottle

from accounts import tasks as accounts_tasks
from accounts import views as accounts_views
from accounts.models import User
from accounts.throttling import PasswordResetEmailThrottle
from accounts.views import TOKEN_INVALID_MESSAGE

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _no_real_celery_dispatch(monkeypatch):
    """send_password_reset_email.delay가 실제 Celery/Redis로 안 나가게 막는다 — 각 테스트는
    필요하면 직접 다시 monkeypatch해서 호출 여부를 확인한다."""
    monkeypatch.setattr(accounts_views.send_password_reset_email, "delay", lambda email: None)


# ---- 요청 (뷰: 태스크 호출 여부만 — 메일 발송 자체는 태스크 테스트에서) ----


def test_request_dispatches_task_for_registered_email(monkeypatch):
    User.objects.create_user(email="registered@example.com", password="correct-horse-battery")
    dispatched = []
    monkeypatch.setattr(
        accounts_views.send_password_reset_email, "delay", lambda email: dispatched.append(email)
    )
    client = APIClient()

    response = client.post(
        "/api/auth/password-reset", {"email": "registered@example.com"}, format="json"
    )

    assert response.status_code == 202
    assert dispatched == ["registered@example.com"]


def test_request_dispatches_task_for_unregistered_email_with_same_response(monkeypatch):
    """가입 여부와 상관없이 같은 응답(202)과 같은 동작(태스크 호출)을 준다 — 가입 여부가
    새지 않게 하려는 게 핵심이라, 안 가입된 이메일도 똑같이 태스크에 넘긴다(조회는 태스크
    안에서 하고 조용히 끝난다)."""
    dispatched = []
    monkeypatch.setattr(
        accounts_views.send_password_reset_email, "delay", lambda email: dispatched.append(email)
    )
    client = APIClient()

    response = client.post(
        "/api/auth/password-reset", {"email": "nobody@example.com"}, format="json"
    )

    assert response.status_code == 202
    assert dispatched == ["nobody@example.com"]


def test_request_rejects_missing_email():
    client = APIClient()
    response = client.post("/api/auth/password-reset", {}, format="json")

    assert response.status_code == 400
    assert response.json()["error"]["fields"] == {"email": ["email은 필수입니다."]}


def test_request_rejects_invalid_email_format():
    client = APIClient()
    response = client.post("/api/auth/password-reset", {"email": "abc"}, format="json")

    assert response.status_code == 400
    assert response.json()["error"]["fields"] == {"email": ["올바른 이메일 형식이 아닙니다."]}


def test_request_throttled_by_ip(monkeypatch):
    from django.core.cache import cache

    cache.clear()
    monkeypatch.setattr(
        ScopedRateThrottle,
        "THROTTLE_RATES",
        {"password_reset": "2/hour", "password_reset_confirm": "20/hour"},
    )
    client = APIClient()

    r1 = client.post("/api/auth/password-reset", {"email": "a@example.com"}, format="json")
    r2 = client.post("/api/auth/password-reset", {"email": "b@example.com"}, format="json")
    r3 = client.post("/api/auth/password-reset", {"email": "c@example.com"}, format="json")

    assert r1.status_code == 202
    assert r2.status_code == 202
    assert r3.status_code == 429


def test_request_throttled_by_target_email(monkeypatch):
    from django.core.cache import cache

    cache.clear()
    monkeypatch.setattr(
        PasswordResetEmailThrottle, "THROTTLE_RATES", {"password_reset_email": "2/hour"}
    )
    client = APIClient()

    r1 = client.post(
        "/api/auth/password-reset", {"email": "target@example.com"}, format="json",
        REMOTE_ADDR="10.0.0.1",
    )
    r2 = client.post(
        "/api/auth/password-reset", {"email": "target@example.com"}, format="json",
        REMOTE_ADDR="10.0.0.2",
    )
    r3 = client.post(
        "/api/auth/password-reset", {"email": "target@example.com"}, format="json",
        REMOTE_ADDR="10.0.0.3",
    )

    assert r1.status_code == 202
    assert r2.status_code == 202
    assert r3.status_code == 429


# ---- 태스크 (locmem 메일함) ----


def test_task_sends_mail_with_reset_link_for_registered_user():
    user = User.objects.create_user(email="mailme@example.com", password="correct-horse-battery")

    accounts_tasks.send_password_reset_email(user.email)

    assert len(mail.outbox) == 1
    sent = mail.outbox[0]
    assert sent.to == ["mailme@example.com"]
    assert "/reset-password?uid=" in sent.body
    assert "token=" in sent.body


def test_task_sends_nothing_for_unregistered_email():
    accounts_tasks.send_password_reset_email("nobody@example.com")

    assert len(mail.outbox) == 0


# ---- 확인 ----


def _issue_reset_link_parts(user):
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    return uid, token


def test_confirm_success_changes_password_and_returns_204():
    user = User.objects.create_user(email="confirm@example.com", password="old-password-123")
    uid, token = _issue_reset_link_parts(user)
    client = APIClient()

    response = client.post(
        "/api/auth/password-reset/confirm",
        {"uid": uid, "token": token, "new_password": "brand-new-password-456"},
        format="json",
    )

    assert response.status_code == 204
    user.refresh_from_db()
    assert user.check_password("brand-new-password-456")


def test_confirm_rejects_invalid_token():
    user = User.objects.create_user(email="badtoken@example.com", password="old-password-123")
    uid, _token = _issue_reset_link_parts(user)
    client = APIClient()

    response = client.post(
        "/api/auth/password-reset/confirm",
        {"uid": uid, "token": "not-a-real-token", "new_password": "brand-new-password-456"},
        format="json",
    )

    assert response.status_code == 400
    assert response.json()["error"]["fields"] == {"token": [TOKEN_INVALID_MESSAGE]}


def test_confirm_rejects_expired_token():
    user = User.objects.create_user(email="expired@example.com", password="old-password-123")
    uid, token = _issue_reset_link_parts(user)
    client = APIClient()

    with override_settings(PASSWORD_RESET_TIMEOUT=-1):
        response = client.post(
            "/api/auth/password-reset/confirm",
            {"uid": uid, "token": token, "new_password": "brand-new-password-456"},
            format="json",
        )

    assert response.status_code == 400
    assert response.json()["error"]["fields"] == {"token": [TOKEN_INVALID_MESSAGE]}


def test_confirm_rejects_reused_token():
    user = User.objects.create_user(email="reuse@example.com", password="old-password-123")
    uid, token = _issue_reset_link_parts(user)
    client = APIClient()
    first = client.post(
        "/api/auth/password-reset/confirm",
        {"uid": uid, "token": token, "new_password": "brand-new-password-456"},
        format="json",
    )
    assert first.status_code == 204

    second = client.post(
        "/api/auth/password-reset/confirm",
        {"uid": uid, "token": token, "new_password": "another-password-789"},
        format="json",
    )

    assert second.status_code == 400
    assert second.json()["error"]["fields"] == {"token": [TOKEN_INVALID_MESSAGE]}


def test_confirm_rejects_weak_new_password():
    user = User.objects.create_user(email="weak2@example.com", password="old-password-123")
    uid, token = _issue_reset_link_parts(user)
    client = APIClient()

    response = client.post(
        "/api/auth/password-reset/confirm",
        {"uid": uid, "token": token, "new_password": "123"},
        format="json",
    )

    assert response.status_code == 400
    assert "new_password" in response.json()["error"]["fields"]
    user.refresh_from_db()
    assert user.check_password("old-password-123")


def test_confirm_throttled_by_ip(monkeypatch):
    from django.core.cache import cache

    cache.clear()
    monkeypatch.setattr(
        ScopedRateThrottle,
        "THROTTLE_RATES",
        {"password_reset": "10/hour", "password_reset_confirm": "2/hour"},
    )
    client = APIClient()

    r1 = client.post("/api/auth/password-reset/confirm", {}, format="json")
    r2 = client.post("/api/auth/password-reset/confirm", {}, format="json")
    r3 = client.post("/api/auth/password-reset/confirm", {}, format="json")

    assert r1.status_code == 400
    assert r2.status_code == 400
    assert r3.status_code == 429


def test_confirm_blacklists_existing_refresh_tokens():
    user = User.objects.create_user(email="blacklist@example.com", password="old-password-123")
    client = APIClient()
    login = client.post(
        "/api/auth/login",
        {"email": "blacklist@example.com", "password": "old-password-123"},
        format="json",
    )
    old_refresh = login.json()["refresh"]

    uid, token = _issue_reset_link_parts(user)
    confirm = client.post(
        "/api/auth/password-reset/confirm",
        {"uid": uid, "token": token, "new_password": "brand-new-password-456"},
        format="json",
    )
    assert confirm.status_code == 204

    refresh_attempt = client.post("/api/auth/refresh", {"refresh": old_refresh}, format="json")
    assert refresh_attempt.status_code == 401
