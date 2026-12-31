"""실거래 조회 기간 계산과 수집 기준일 — buildings.insight와 publicdata.trade_stats가
공유한다(복사하지 않음, 2026-12-31 질문형 답 재료 계획 1번)."""
from datetime import date, timedelta

from core.models import IndexRun

TRADES_MONTHS = 24  # buildings.insight가 이 값을 그대로 재노출한다


def months_window(today: date, months: int) -> tuple[str, str]:
    """(from_ym, to_ym). 이번 달은 신고 지연으로 중앙값이 흔들려 제외하고, 직전 달까지
    months개월을 쓴다 — to_ym은 직전 달, from_ym은 거기서 months - 1개월 더 전."""
    last_month_end = today.replace(day=1) - timedelta(days=1)
    to_ym = last_month_end.strftime("%Y-%m")
    cursor = last_month_end.replace(day=1)
    for _ in range(months - 1):
        cursor = (cursor - timedelta(days=1)).replace(day=1)
    from_ym = cursor.strftime("%Y-%m")
    return from_ym, to_ym


def latest_trade_sync_finished_at():
    # 매일 도는 trade_sync 외에, backfill_trades 관리 명령(job=trade_backfill)으로도 실거래가
    # 채워진다 — 둘 중 더 늦게 끝난 쪽을 기준일로 본다(사용자 지시 2026-12-24, 12차 2번).
    run = (
        IndexRun.objects.filter(
            job__in=["trade_sync", "trade_backfill"], status=IndexRun.Status.SUCCEEDED
        )
        .exclude(finished_at__isnull=True)
        .order_by("-finished_at")
        .first()
    )
    return run.finished_at if run else None
