"""리프레시 토큰 보관 정리(spec 5-1). SimpleJWT flushexpiredtokens 관리 명령과 같은
삭제 조건(만료된 OutstandingToken)을 직접 쓴다 — Celery 태스크 안에서 삭제 건수를
돌려받아 index_run에 남기려면 관리 명령을 call_command로 부르는 것보다 이쪽이 자연스럽다."""

import logging

from django.utils import timezone
from rest_framework_simplejwt.token_blacklist.models import OutstandingToken

logger = logging.getLogger(__name__)


def flush_expired_refresh_tokens(now=None) -> int:
    """만료된 OutstandingToken을 지운다(연결된 BlacklistedToken은 FK CASCADE로 같이
    지워짐). cutoff보다 이전에 만료된 행만 지우므로 몇 번을 다시 돌려도 같은 결과(멱등)."""
    cutoff = now or timezone.now()
    deleted, _ = OutstandingToken.objects.filter(expires_at__lte=cutoff).delete()
    logger.info("flush_expired_refresh_tokens: %s개 삭제(cutoff=%s)", deleted, cutoff)
    return deleted
