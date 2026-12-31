from django.core.management.base import BaseCommand, CommandError

from core.areas import enabled_sido_codes
from core.jobs import JobSkipped, tracked_run
from publicdata.models import Trade
from publicdata.sync import (
    aggregate_dry_run_by_type,
    dry_run_rent_contract_type_totals,
    dry_run_trades_for_months,
    dry_run_warnings,
    months_back,
    sync_trades_for_months,
)


class Command(BaseCommand):
    help = (
        "실거래 백필: 이번 달부터 --months 개월 전까지 재수집한다. "
        "--sido를 생략하면 활성화된 지역(service_area) 전체를 돈다. "
        "--dry-run이면 API는 부르되 DB에는 아무것도 쓰지 않고 비교만 보여준다."
    )

    def add_arguments(self, parser):
        parser.add_argument("--months", type=int, default=24)
        parser.add_argument(
            "--sido", default=None, help="수집 대상 시도 코드(생략하면 활성화된 지역 전체)"
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="API만 호출하고 저장·index_run 기록은 하지 않는다",
        )

    def handle(self, *args, **options):
        if options["sido"]:
            sido_codes = [options["sido"]]
        else:
            sido_codes = enabled_sido_codes()
            if not sido_codes:
                raise CommandError("활성화된 지역(service_area, enabled=True)이 없습니다.")

        months = months_back(options["months"])
        self.stdout.write(f"대상 월: {months[-1]} ~ {months[0]} ({len(months)}개월)")

        if options["dry_run"]:
            for sido_code in sido_codes:
                self._handle_dry_run(sido_code, months)
            return

        for sido_code in sido_codes:
            self.stdout.write(f"=== 지역: {sido_code} ===")
            try:
                with tracked_run("trade_backfill", sido_code, lock_ttl_seconds=3600 * 6):
                    overall = sync_trades_for_months(months, sido_code=sido_code)
            except JobSkipped:
                self.stdout.write(self.style.WARNING("  다른 백필이 실행 중이라 건너뜀"))
                continue

            for deal_ymd, month_stats in overall.items():
                self.stdout.write(f"  [{deal_ymd}]")
                for house_type, stat in month_stats.items():
                    if stat.get("match_rate_pct") is None and stat.get("matched") is None:
                        self.stdout.write(f"    {house_type}: 총 {stat['total']}건 (매칭 대상 아님)")
                    else:
                        self.stdout.write(
                            f"    {house_type}: 총 {stat['total']}건, "
                            f"매칭 {stat['matched']}건({stat['match_rate_pct']}%), "
                            f"실패 사유 {stat['failed']}"
                        )

    def _handle_dry_run(self, sido_code: str, months: list[str]) -> None:
        self.stdout.write(f"=== 지역: {sido_code} (dry-run) ===")
        cell_stats_by_month = dry_run_trades_for_months(months, sido_code=sido_code)

        for deal_ymd, cell_stats in cell_stats_by_month.items():
            self.stdout.write(f"  [{deal_ymd}]")
            by_type = aggregate_dry_run_by_type(cell_stats)
            for (house_type, deal_type), stat in sorted(by_type.items()):
                line = (
                    f"    {house_type}/{deal_type}: 저장 {stat['stored']}건 → "
                    f"새로 받음 {stat['new_count']}건"
                )
                if deal_type == Trade.DealType.RENT:
                    c = stat["contract_type"]
                    line += f" (신규 {c['new']} · 갱신 {c['renewal']} · 빈칸 {c['blank']})"
                self.stdout.write(line)

        warnings = dry_run_warnings(cell_stats_by_month)
        if warnings:
            self.stdout.write(self.style.WARNING("  ⚠ 경고(저장 대비 절반 미만 또는 0건):"))
            for w in sorted(warnings, key=lambda w: (w["deal_ymd"], w["sgg_code"])):
                self.stdout.write(
                    self.style.WARNING(
                        f"    [{w['deal_ymd']}] {w['sgg_code']} {w['house_type']}/{w['deal_type']}: "
                        f"저장 {w['stored']}건 → 새로 받음 {w['new_count']}건"
                    )
                )

        totals = dry_run_rent_contract_type_totals(cell_stats_by_month)
        total_rent = sum(totals.values())
        self.stdout.write("  === 전체 합계(전월세) ===")
        if total_rent == 0:
            self.stdout.write("    전월세 거래 없음")
        else:
            pct = {k: round(v / total_rent * 100, 1) for k, v in totals.items()}
            self.stdout.write(
                f"    신규 {totals['new']}건({pct['new']}%) · "
                f"갱신 {totals['renewal']}건({pct['renewal']}%) · "
                f"빈칸 {totals['blank']}건({pct['blank']}%)"
            )
