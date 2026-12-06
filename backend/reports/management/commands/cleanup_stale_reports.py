from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from reports.models import Report
from reports.stale import STALE_GENERATING_MESSAGE, stale_generating_threshold_seconds


class Command(BaseCommand):
    help = (
        "워커가 죽거나 재시작돼 영영 generating으로 남은 리포트를 failed로 정리한다. "
        "check_quota·목록·상세 GET이 이미 그 자리에서 정리하므로, 이 명령은 아무도 다시 "
        "건드리지 않는 고아 row를 치우는 DB 위생용 보조 수단이다. 기본은 dry-run — 대상만 "
        "보여주고 아무것도 바꾸지 않는다. 실제로 바꾸려면 --apply를 준다."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--apply", action="store_true", help="실제로 failed로 바꾼다(기본은 dry-run)."
        )

    def handle(self, *args, **options):
        apply_changes = options["apply"]
        now = timezone.now()
        cutoff = now - timedelta(seconds=stale_generating_threshold_seconds())
        stale = Report.objects.filter(status=Report.Status.GENERATING, created_at__lt=cutoff)

        if not apply_changes:
            self.stdout.write(
                self.style.WARNING("[dry-run] 실제로 바꾸지 않습니다. 바꾸려면 --apply를 주세요.\n")
            )

        count = 0
        for report in stale.select_related("user").order_by("created_at"):
            elapsed = now - report.created_at
            self.stdout.write(
                f"report#{report.id} user={report.user.email} "
                f"생성 후 경과={elapsed} (만든 시각={report.created_at.isoformat()})"
            )
            count += 1

        if apply_changes:
            updated = Report.objects.filter(
                status=Report.Status.GENERATING, created_at__lt=cutoff
            ).update(status=Report.Status.FAILED, payload={"error": STALE_GENERATING_MESSAGE})
            self.stdout.write(self.style.SUCCESS(f"\n{updated}건을 failed로 정리했습니다."))
        else:
            self.stdout.write(self.style.SUCCESS(f"\n{count}건이 대상입니다(--apply 없이는 바꾸지 않음)."))
