from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework_simplejwt.token_blacklist.models import OutstandingToken

from accounts.models import User
from accounts.retention import flush_expired_refresh_tokens
from accounts.tasks import flush_expired_refresh_tokens_task
from core.models import IndexRun

pytestmark = pytest.mark.django_db


def _outstanding_token(user, *, expires_at, jti):
    return OutstandingToken.objects.create(
        user=user,
        jti=jti,
        token="opaque",
        created_at=timezone.now(),
        expires_at=expires_at,
    )


def test_flush_deletes_only_expired_tokens():
    user = User.objects.create_user(email="flush@example.com", password="correct-horse-battery")
    now = timezone.now()
    expired = _outstanding_token(user, expires_at=now - timedelta(days=1), jti="expired")
    valid = _outstanding_token(user, expires_at=now + timedelta(days=1), jti="valid")

    deleted = flush_expired_refresh_tokens(now=now)

    assert deleted == 1
    assert not OutstandingToken.objects.filter(id=expired.id).exists()
    assert OutstandingToken.objects.filter(id=valid.id).exists()


def test_flush_is_idempotent_on_repeated_runs():
    user = User.objects.create_user(email="flush-repeat@example.com", password="correct-horse-battery")
    now = timezone.now()
    _outstanding_token(user, expires_at=now - timedelta(days=1), jti="expired-repeat")

    first = flush_expired_refresh_tokens(now=now)
    second = flush_expired_refresh_tokens(now=now)

    assert first == 1
    assert second == 0


def test_flush_task_records_succeeded_index_run():
    user = User.objects.create_user(email="flush-task@example.com", password="correct-horse-battery")
    _outstanding_token(user, expires_at=timezone.now() - timedelta(days=1), jti="expired-task")

    flush_expired_refresh_tokens_task.run(region_code="global")

    run = IndexRun.objects.get(job="flush_expired_refresh_tokens", region_code="global")
    assert run.status == IndexRun.Status.SUCCEEDED
