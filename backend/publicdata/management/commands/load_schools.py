from django.core.management.base import BaseCommand, CommandError

from core.jobs import JobSkipped, SkipJob, tracked_run
from publicdata.school_loading import (
    load_schools,
    resolve_link_csv_path,
    resolve_location_csv_path,
    resolve_zone_zip_path,
)

# 이 저장소에서 처음으로 전국 단위(시도로 나누지 않는) 배치라 region_code에 쓸 시도 코드가
# 없다 — tracked_run이 요구하는 문자열 자리에 새 관례로 "KR"(전국)을 쓴다.
NATIONWIDE_REGION_CODE = "KR"


class Command(BaseCommand):
    help = (
        "전국 학교 위치·초등학교 통학구역을 school/school_zone/school_zone_school에 "
        "upsert로 적재한다(2차 확장 4단계 F7, 지역 구분 없이 전국 한 번에). "
        "세 경로를 생략하면 data/raw/에서 파일명으로 찾는다."
    )

    def add_arguments(self, parser):
        parser.add_argument("--zone-zip", default=None, help="초등학교통학구역 SHP zip 경로")
        parser.add_argument("--link-csv", default=None, help="학교학구도연계정보 CSV 경로")
        parser.add_argument("--location-csv", default=None, help="전국초중등학교위치표준데이터 CSV 경로")
        parser.add_argument(
            "--dry-run", action="store_true", help="실제로 쓰지 않고 바뀔 건수만 보여준다"
        )

    def handle(self, *args, **options):
        try:
            zone_zip = resolve_zone_zip_path(options["zone_zip"])
            link_csv = resolve_link_csv_path(options["link_csv"])
            location_csv = resolve_location_csv_path(options["location_csv"])
        except FileNotFoundError as exc:
            raise CommandError(str(exc)) from exc

        self.stdout.write(f"통학구역 SHP: {zone_zip}")
        self.stdout.write(f"학구도연계정보 CSV: {link_csv}")
        self.stdout.write(f"학교위치 CSV: {location_csv}")
        if options["dry_run"]:
            self.stdout.write(self.style.WARNING("[dry-run] 실제로 쓰지 않습니다.\n"))

        summary = None
        try:
            with tracked_run("load_schools", NATIONWIDE_REGION_CODE, lock_ttl_seconds=1800):
                summary = load_schools(
                    zone_zip, link_csv, location_csv, dry_run=options["dry_run"]
                )
                if options["dry_run"]:
                    # dry-run은 아무것도 쓰지 않으므로 succeeded가 아니라 skipped로 남긴다
                    # (index_run만 보고 실제 적재와 구분할 수 있게).
                    raise SkipJob("dry-run")
        except JobSkipped:
            self.stdout.write(self.style.WARNING("다른 적재가 실행 중이라 건너뜀"))
            return
        except ValueError as exc:
            raise CommandError(str(exc)) from exc

        self.stdout.write(self.style.SUCCESS("적재 완료" if not options["dry_run"] else "dry-run 완료"))
        self.stdout.write(f"  학교 원본 행 수: {summary['school_rows']}")
        self.stdout.write(f"  통학구역 원본 행 수: {summary['zone_rows']}")
        self.stdout.write(f"  연결 원본 행 수: {summary['link_rows']}")
        self.stdout.write(
            f"  연결에는 있으나 위치 파일에 없는 학교(실패 아님): {summary['missing_school_links']}건"
        )
        self.stdout.write(
            f"  연계 파일에 행이 없는 구역: {summary['zones_without_link_rows']}개"
        )
        self.stdout.write(
            f"  연결된 학교가 모두 위치 파일에 없는 구역(폐교·휴교): "
            f"{summary['zones_with_only_missing_schools']}개"
        )
        self.stdout.write(
            f"  합계, 학교를 보여줄 수 없는 구역(실패 아님): "
            f"{summary['zones_without_usable_links']}개"
        )
        self.stdout.write(f"  학교 영향 받은 행(신규/갱신): {summary['school_result']['affected_rows']}")
        self.stdout.write(f"  통학구역 영향 받은 행(신규/갱신): {summary['zone_result']['affected_rows']}")
        self.stdout.write(
            f"  연결 삭제/추가: {summary['link_result']['deleted_rows']}/"
            f"{summary['link_result']['inserted_rows']}"
        )
