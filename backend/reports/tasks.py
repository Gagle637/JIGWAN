import logging

from celery import shared_task

from .generation import ReportGenerationFailed, run_generation
from .llm_client import LLMTimeoutError
from .models import Report
from .stale import fail_if_stale
from .tool_planning import plan_and_run_tools

logger = logging.getLogger(__name__)

VALIDATION_FAILED_MESSAGE = "형식에 맞는 리포트를 만들지 못했어요. 다시 시도해 주세요."
CONNECTION_FAILED_MESSAGE = "리포트 서버에 연결하지 못했어요. 잠시 후 다시 시도해 주세요."
TIMEOUT_FAILED_MESSAGE = "응답이 너무 오래 걸려 중단됐어요. 잠시 후 다시 시도해 주세요."


def _save_failed_if_still_generating(report_id: int, user_message: str, detail: str) -> None:
    updated = Report.objects.filter(id=report_id, status=Report.Status.GENERATING).update(
        status=Report.Status.FAILED, payload={"error": user_message, "error_detail": detail}
    )
    if not updated:
        logger.info("report#%s가 그사이 상태가 바뀌어 실패 결과를 저장하지 않음", report_id)


@shared_task
def generate_report(report_id: int):
    """gpu 큐. 재시도는 generation.py 안에서 셀(시도) 단위로 처리하므로 Celery 자동재시도는
    쓰지 않는다 — index_run 기반 배치 잡이 아니라 사용자 요청 1건을 다루는 작업이라
    core.jobs.tracked_job도 쓰지 않는다(플랜 리뷰에서 결정)."""
    report = Report.objects.filter(id=report_id).first()
    if report is None:
        logger.info("report#%s가 이미 삭제돼 생성을 건너뜀", report_id)
        return

    # 대기 중에 오래됨으로 이미 failed 처리됐을 수 있다(created_at은 gpu 큐 대기 시간도
    # 포함) — 그 경우 뒤늦게 생성해 ready로 덮지 않는다.
    report = fail_if_stale(report)
    if report.status != Report.Status.GENERATING:
        logger.info("report#%s가 이미 %s 상태라 생성을 건너뜀", report_id, report.status)
        return

    if report.report_type == Report.ReportType.CUSTOM:
        tools_result = plan_and_run_tools(report)
        merged_snapshot = {**report.input_snapshot, "tools": tools_result}
        updated = Report.objects.filter(id=report_id, status=Report.Status.GENERATING).update(
            input_snapshot=merged_snapshot
        )
        if not updated:
            logger.info("report#%s가 그사이 상태가 바뀌어 도구 실행 결과를 저장하지 않음", report_id)
            return
        report.input_snapshot = merged_snapshot

    try:
        payload, model_name = run_generation(report)
    except ReportGenerationFailed as exc:
        _save_failed_if_still_generating(report_id, VALIDATION_FAILED_MESSAGE, str(exc))
        logger.warning("report#%s 생성 실패(검증): %s", report_id, exc)
        return
    except LLMTimeoutError as exc:
        _save_failed_if_still_generating(report_id, TIMEOUT_FAILED_MESSAGE, repr(exc))
        logger.error("report#%s 생성 중 LLM 타임아웃: %r", report_id, exc)
        return
    except Exception as exc:  # noqa: BLE001 — 무엇이 나든 generating에 갇히지 않고 failed로 남긴다
        _save_failed_if_still_generating(report_id, CONNECTION_FAILED_MESSAGE, repr(exc))
        logger.error("report#%s 생성 중 예외: %r", report_id, exc)
        return

    updated = Report.objects.filter(id=report_id, status=Report.Status.GENERATING).update(
        status=Report.Status.READY, model=model_name, payload=payload
    )
    if not updated:
        logger.info("report#%s가 그사이 상태가 바뀌어(삭제·오래됨 등) 결과를 저장하지 않음", report_id)
        return
    logger.info("report#%s 생성 완료", report_id)
