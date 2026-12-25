from datetime import timedelta

import pytest
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import User

pytestmark = pytest.mark.django_db


def _login(client, email="logout@example.com", password="correct-horse-battery"):
    User.objects.create_user(email=email, password=password)
    response = client.post("/api/auth/login", {"email": email, "password": password}, format="json")
    return response.json()["refresh"]


def test_logout_blacklists_refresh_token():
    client = APIClient()
    refresh = _login(client)

    response = client.post("/api/auth/logout", {"refresh": refresh}, format="json")

    assert response.status_code == 204
    retry = client.post("/api/auth/refresh", {"refresh": refresh}, format="json")
    assert retry.status_code == 401


def test_logout_already_blacklisted_token_is_still_204():
    client = APIClient()
    refresh = _login(client, email="logout-twice@example.com")
    client.post("/api/auth/logout", {"refresh": refresh}, format="json")

    response = client.post("/api/auth/logout", {"refresh": refresh}, format="json")

    assert response.status_code == 204


def test_logout_expired_token_is_204():
    user = User.objects.create_user(email="logout-expired@example.com", password="correct-horse-battery")
    expired = RefreshToken.for_user(user)
    expired.set_exp(lifetime=timedelta(seconds=-10))
    client = APIClient()

    response = client.post("/api/auth/logout", {"refresh": str(expired)}, format="json")

    assert response.status_code == 204


def test_logout_forged_token_is_204():
    client = APIClient()
    refresh = _login(client, email="logout-forged@example.com")
    forged = refresh[:-5] + "xxxxx"

    response = client.post("/api/auth/logout", {"refresh": forged}, format="json")

    assert response.status_code == 204


def test_logout_missing_refresh_field_is_400():
    client = APIClient()

    response = client.post("/api/auth/logout", {}, format="json")

    assert response.status_code == 400


def test_logout_works_without_access_token():
    client = APIClient()
    refresh = _login(client, email="logout-no-access@example.com")

    response = client.post("/api/auth/logout", {"refresh": refresh}, format="json")

    assert response.status_code == 204
