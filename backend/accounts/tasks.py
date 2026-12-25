import logging

from celery import shared_task
from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from core.jobs import TrackedTask, tracked_job

from .models import User
from .retention import flush_expired_refresh_tokens

logger = logging.getLogger(__name__)

EMAIL_SUBJECT = "[지관] 비밀번호 재설정 안내"


@shared_task
def send_password_reset_email(email: str) -> None:
    """io 큐. 사용자 요청 1건을 다루는 부수효과 작업이라 index_run 기반 배치 잡이 아니다
    — core.jobs.tracked_job을 쓰지 않는다(reports.tasks.generate_report와 같은 이유).

    뷰가 가입 여부와 무관하게 이 태스크를 큐에 넣어 응답 시간으로 가입 여부가 새지 않게
    하므로, 사용자 조회·토큰 생성은 전부 여기서 한다 — 안 가입된 이메일이면 조용히 끝난다.
    """
    user = User.objects.filter(email__iexact=email).first()
    if user is None:
        return

    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    link = f"{settings.FRONTEND_BASE_URL}/reset-password?uid={uid}&token={token}"

    send_mail(
        subject=EMAIL_SUBJECT,
        message=(
            "안녕하세요, 지관입니다.\n\n"
            "아래 링크에서 새 비밀번호를 설정해 주세요. 이 링크는 1시간 동안만 쓸 수 있어요.\n\n"
            f"{link}\n\n"
            "본인이 요청하지 않았다면 이 메일을 무시해 주세요."
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
    )
    logger.info("password reset mail sent user_id=%s", user.id)


@shared_task(bind=True, base=TrackedTask, max_retries=3)
@tracked_job(job_name="flush_expired_refresh_tokens", lock_ttl_seconds=3600)
def flush_expired_refresh_tokens_task(self, region_code="global"):
    """spec 5-1·9-1: 만료된 리프레시 토큰 기록 정리, 주 1회(Beat, cpu 큐). 지역별 작업이
    아니다 — region_code는 실제 지역이 아니라 이 전역 잡의 잠금/index_run 식별자일
    뿐이다(core.tasks.cleanup_index_runs_task와 같은 패턴)."""
    return {"deleted": flush_expired_refresh_tokens()}
