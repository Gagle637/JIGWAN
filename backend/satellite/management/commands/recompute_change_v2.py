from django.core.management.base import BaseCommand, CommandError

from core.areas import enabled_sido_codes
from core.jobs import JobSkipped, tracked_run
from satellite.catalog import run_catalog_publish
from satellite.change_baseline import run_change_baseline
from satellite.change_detection import ALGO_VERSION, COMPARE_OFFSETS, run_change_analysis_v2
from satellite.models import RasterProduct


def _latest_published_summer_year(sido_code: str) -> int | None:
    return (
        RasterProduct.objects.filter(
            region_code=sido_code, product_type="ndvi", season="summer", is_published=True,
            algo_version=ALGO_VERSION,
        )
        .order_by("-year")
        .values_list("year", flat=True)
        .first()
    )


def _available_offsets(sido_code: str, year: int) -> list[str]:
    available = []
    for offset in COMPARE_OFFSETS:
        past_year = year - offset
        exists = RasterProduct.objects.filter(
            region_code=sido_code, product_type="ndvi", season="summer", year=past_year,
            is_published=True, algo_version=ALGO_VERSION,
        ).exists()
        if exists:
            available.append(f"{offset}y({past_year})")
    return available


class Command(BaseCommand):
    help = (
        "가장 최근 게시된 여름 하나를 대상으로 change_analysis(v2) -> catalog_publish -> "
        "change_baseline만 다시 돈다(season_composite은 건드리지 않음). 기본은 --dry-run처럼 "
        "미리보기만 하고 아무것도 바꾸지 않는다 — 실제로 실행하려면 --apply를 줘야 한다."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--sido", default=None, help="시도 코드(생략하면 활성화된 지역 전체)"
        )
        parser.add_argument(
            "--year", type=int, default=None,
            help="대상 연도(생략하면 그 지역의 가장 최근 게시된 여름)",
        )
        parser.add_argument(
            "--apply", action="store_true",
            help="실제로 실행한다. 주지 않으면 미리보기만 하고 끝낸다(기본값).",
        )

    def handle(self, *args, **options):
        if options["sido"]:
            sido_codes = [options["sido"]]
        else:
            sido_codes = enabled_sido_codes()
            if not sido_codes:
                raise CommandError("활성화된 지역(service_area, enabled=True)이 없습니다.")

        for sido_code in sido_codes:
            self.stdout.write(self.style.SUCCESS(f"\n######## 지역: {sido_code} ########"))
            year = options["year"] or _latest_published_summer_year(sido_code)
            if year is None:
                self.stdout.write(
                    self.style.WARNING("게시된 여름 ndvi가 없어 건너뜁니다(season_composite 먼저 필요).")
                )
                continue

            offsets = _available_offsets(sido_code, year)
            self.stdout.write(f"대상: {year}년 여름, 비교 가능한 과거: {offsets or '없음'}")

            if not options["apply"]:
                self.stdout.write(
                    "(미리보기) change_analysis(v2) -> catalog_publish -> change_baseline을 "
                    f"{year}년 여름 기준으로 실행합니다. --apply로 실제 실행하세요."
                )
                continue

            self._apply(sido_code, year)

    def _apply(self, sido_code: str, year: int) -> None:
        from core.models import IndexRun

        region_code = f"{sido_code}:{year}:summer"

        try:
            with tracked_run("change_analysis", region_code, lock_ttl_seconds=3600 * 2) as run:
                run_change_analysis_v2(year, "summer", sido_code)
            self._report("change_analysis", run)
            # tracked_run은 본문의 SkipJob을 스스로 삼키므로(core/jobs.py) 예외가 아니라
            # run.status로 건너뜀을 보고 뒤 단계로 넘어갈지 정한다.
            if run.status == IndexRun.Status.SKIPPED:
                return
        except JobSkipped:
            self.stdout.write(self.style.WARNING("  change_analysis: 다른 실행 중이라 건너뜀"))
            return
        except Exception as exc:  # noqa: BLE001 — 아래 단계로 못 넘어가게 여기서 멈춤
            self.stdout.write(self.style.ERROR(f"  change_analysis 실패: {exc}"))
            return

        try:
            with tracked_run("catalog_publish", region_code) as run:
                summary = run_catalog_publish(year, "summer", sido_code)
            self.stdout.write(self.style.SUCCESS(f"  catalog_publish: ok {summary}"))
        except JobSkipped:
            self.stdout.write(self.style.WARNING("  catalog_publish: 다른 실행 중이라 건너뜀"))
            return
        except Exception as exc:  # noqa: BLE001
            self.stdout.write(self.style.ERROR(f"  catalog_publish 실패: {exc}"))
            return

        try:
            with tracked_run("change_baseline", region_code) as run:
                run_change_baseline(sido_code)
            self._report("change_baseline", run)
        except JobSkipped:
            self.stdout.write(self.style.WARNING("  change_baseline: 다른 실행 중이라 건너뜀"))
        except Exception as exc:  # noqa: BLE001
            self.stdout.write(self.style.ERROR(f"  change_baseline 실패: {exc}"))

    def _report(self, step: str, run) -> None:
        from core.models import IndexRun

        if run.status == IndexRun.Status.SKIPPED:
            self.stdout.write(self.style.WARNING(f"  {step}: skipped ({run.error})"))
        else:
            self.stdout.write(self.style.SUCCESS(f"  {step}: ok"))
