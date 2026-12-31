"""gpu 워커가 어떤 이유로든(워커 재시작, LLM 응답 없음 등) 결론을 못 낸 채 generating으로
멈춰버린 리포트를 failed로 정리한다. 모든 update는 status=GENERATING 행에만 걸어, 그 사이
작업이 먼저 결론을 내 저장한 결과를 덮지 않는다(tasks.py와 같은 조건부 update 규칙)."""
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from .generation import MAX_ATTEMPTS
from .models import Report

STALE_GENERATING_GRACE_SECONDS = 5 * 60
STALE_GENERATING_MESSAGE = "생성이 너무 오래 걸려 중단됐어요."


def stale_generating_threshold_seconds() -> int:
    # created_at은 POST 요청(=generating 전환) 시각이라 gpu 큐에서 대기한 시간도 포함한다 —
    # MAX_ATTEMPTS번 전부 LLM_TIMEOUT_SECONDS를 꽉 채워 썼다고 가정해도 모자라지 않게 여유를 더한다.
    # 질문형 리포트는 쓰기 재시도 전에 도구 고르기를 한 번(재시도 없음) 더 하므로 그 제한
    # 시간도 한 번만 더한다.
    return (
        MAX_ATTEMPTS * settings.LLM_TIMEOUT_SECONDS
        + settings.LLM_TOOL_PLAN_TIMEOUT_SECONDS
        + STALE_GENERATING_GRACE_SECONDS
    )


def _stale_cutoff():
    return timezone.now() - timedelta(seconds=stale_generating_threshold_seconds())


def fail_if_stale(report: Report) -> Report:
    """report가 기준 시간을 넘긴 generating이면 failed로 저장하고, 갱신된 인스턴스를 돌려준다."""
    if report.status != Report.Status.GENERATING or report.created_at >= _stale_cutoff():
        return report

    updated = Report.objects.filter(id=report.id, status=Report.Status.GENERATING).update(
        status=Report.Status.FAILED, payload={"error": STALE_GENERATING_MESSAGE}
    )
    if updated:
        report.status = Report.Status.FAILED
        report.payload = {"error": STALE_GENERATING_MESSAGE}
    return report


def fail_stale_generating_reports_for_user(user) -> None:
    """check_quota·목록 GET에서 호출 — 그 사용자의 오래된 generating 전부를 일괄 정리한다."""
    Report.objects.filter(
        user=user, status=Report.Status.GENERATING, created_at__lt=_stale_cutoff()
    ).update(status=Report.Status.FAILED, payload={"error": STALE_GENERATING_MESSAGE})
