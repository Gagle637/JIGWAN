from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from buildings.building_loading import load_buildings, resolve_building_zip_path
from buildings.models import Building, Region
from buildings.region_loading import load_regions
from core.areas import discover_available_areas, list_available_areas, resolve_al_d001_zip_path
from core.jobs import JobSkipped, tracked_run
from core.models import IndexRun, ServiceArea
from crime.collect import FeatureCapNotConfigured
from crime.collect import run_safety_sync as run_crime_sync
from crime.models import CrimeFetchProgress, CrimeSegment
from publicdata.models import SchoolZone, Trade
from publicdata.sync import months_back, sync_trades_for_months
from satellite.backfill import _season_already_published, run_backfill, target_seasons
from satellite.models import RasterProduct, SatelliteScene

STAGE_BOUNDARY = "areas_sync_boundary"
STAGE_BUILDINGS = "areas_sync_buildings"
STAGE_TRADES = "areas_sync_trades"
STAGE_SATELLITE = "areas_sync_satellite"
STAGE_CRIME = "areas_sync_crime"


class Command(BaseCommand):
    help = "서비스 지역(service_area) 관리: list/status/available/add/enable/disable/sync."

    def add_arguments(self, parser):
        sub = parser.add_subparsers(dest="action", required=False)

        sub.add_parser("list", help="등록된 지역 전체를 보여준다.")

        p_status = sub.add_parser("status", help="지역별 단계 진행 상황을 보여준다.")
        p_status.add_argument("sido", nargs="?", default=None)

        p_available = sub.add_parser(
            "available", help="AL_D001_00 zip에서 추가 가능한 지역 목록을 보여준다."
        )
        p_available.add_argument(
            "--path", default=None, help="AL_D001_00_*.zip 경로(생략하면 data/raw에서 최신 파일)"
        )

        p_add = sub.add_parser("add", help="새 지역을 비활성 상태로 등록한다.")
        p_add.add_argument("sido")
        p_add.add_argument(
            "--path", default=None, help="AL_D001_00_*.zip 경로(생략하면 data/raw에서 최신 파일)"
        )

        p_enable = sub.add_parser("enable", help="지역을 활성화한다(경계·격자가 있어야 함).")
        p_enable.add_argument("sido")

        p_disable = sub.add_parser("disable", help="지역을 비활성화한다.")
        p_disable.add_argument("sido")

        p_sync = sub.add_parser("sync", help="지역 전체 백필 파이프라인(경계~범죄)을 실행한다.")
        p_sync.add_argument("--area", required=True, help="대상 시도 코드")
        p_sync.add_argument(
            "--dry-run", action="store_true", help="아무것도 하지 않고 할 일/이미 끝난 일만 출력"
        )

    def handle(self, *args, **options):
        action = options["action"]
        if action is None:
            self._interactive_menu()
        elif action == "list":
            self._list()
        elif action == "status":
            self._status(options["sido"])
        elif action == "available":
            self._available(options["path"])
        elif action == "add":
            self._add(options["sido"], options["path"])
        elif action == "enable":
            self._set_enabled(options["sido"], True)
        elif action == "disable":
            self._set_enabled(options["sido"], False)
        elif action == "sync":
            self._sync(options["area"], options["dry_run"])

    # ---- list ----

    def _list(self):
        areas = ServiceArea.objects.order_by("sido_code")
        if not areas:
            self.stdout.write("등록된 지역이 없습니다.")
            return
        for area in areas:
            state = "활성" if area.enabled else "비활성"
            grid_state = "grid 있음" if area.grid else "grid 없음"
            self.stdout.write(f"{area.sido_code}  {area.name}  [{state}, {grid_state}]")

    # ---- available ----

    def _available(self, explicit_path):
        try:
            entries = list_available_areas(explicit_path)
        except FileNotFoundError as exc:
            raise CommandError(str(exc)) from exc

        if not entries:
            self.stdout.write("추가 가능한 지역을 찾지 못했습니다.")
            return
        for entry in entries:
            self.stdout.write(
                f"{entry['sido_code']}  {entry['name']}  "
                f"(시군구 {entry['sigungu_count']}개)  [{entry['status']}]"
            )

    # ---- add ----

    def _add(self, sido_code, explicit_path):
        if ServiceArea.objects.filter(sido_code=sido_code).exists():
            raise CommandError(f"'{sido_code}'는 이미 등록돼 있습니다.")

        try:
            path = resolve_al_d001_zip_path(explicit_path)
        except FileNotFoundError as exc:
            raise CommandError(str(exc)) from exc

        entry = next(
            (e for e in discover_available_areas(path) if e["sido_code"] == sido_code), None
        )
        if entry is None:
            raise CommandError(f"'{sido_code}'를 {path}에서 찾지 못했습니다.")

        ServiceArea.objects.create(sido_code=sido_code, name=entry["name"], enabled=False)
        self.stdout.write(
            self.style.SUCCESS(
                f"'{sido_code}' {entry['name']}을 비활성 상태로 추가했습니다. "
                "경계·건물 적재 등은 따로 실행하세요(areas sync 또는 load_regions/load_buildings)."
            )
        )

    # ---- enable / disable ----

    def _set_enabled(self, sido_code, enabled):
        area = ServiceArea.objects.filter(sido_code=sido_code).first()
        if area is None:
            raise CommandError(f"'{sido_code}'는 등록된 지역이 아닙니다.")

        if enabled:
            has_region = Region.objects.filter(level="sido", region_code=sido_code).exists()
            if not has_region or area.grid is None:
                raise CommandError(
                    f"'{sido_code}' 지역의 경계·격자가 아직 없습니다 — 먼저 경계를 적재하세요"
                    f"(areas sync 또는 load_regions --sido {sido_code})."
                )

        area.enabled = enabled
        area.save(update_fields=["enabled"])
        verb = "활성화" if enabled else "비활성화"
        self.stdout.write(self.style.SUCCESS(f"'{sido_code}' {area.name}을 {verb}했습니다."))

    # ---- status ----

    def _status(self, sido_code):
        if sido_code:
            area = ServiceArea.objects.filter(sido_code=sido_code).first()
            if area is None:
                raise CommandError(f"'{sido_code}'는 등록된 지역이 아닙니다.")
            areas = [area]
        else:
            areas = list(ServiceArea.objects.order_by("sido_code"))
            if not areas:
                self.stdout.write("등록된 지역이 없습니다.")
                return

        for area in areas:
            self._print_status(area)

    def _print_status(self, area: ServiceArea):
        code = area.sido_code
        self.stdout.write(self.style.SUCCESS(f"== {code} {area.name} =="))
        self.stdout.write(f"  활성화: {'예' if area.enabled else '아니오'}")
        self.stdout.write(f"  grid/bbox: {'있음' if area.grid else '없음'}")

        region_counts = {
            level: Region.objects.filter(level=level, region_code__startswith=code).count()
            for level in ("sido", "sigungu", "bjd")
        }
        self.stdout.write(
            f"  행정경계: 시도 {region_counts['sido']}, 시군구 {region_counts['sigungu']}, "
            f"법정동 {region_counts['bjd']}"
        )

        building_count = Building.objects.filter(
            bjd_code__startswith=code, is_active=True
        ).count()
        self.stdout.write(f"  건물: {building_count}개(활성)")

        scene_ready = SatelliteScene.objects.filter(
            region_code=code, status=SatelliteScene.Status.READY
        ).count()
        product_published = RasterProduct.objects.filter(
            region_code=code, is_published=True
        ).count()
        self.stdout.write(
            f"  위성: 장면(ready) {scene_ready}개, raster_product(게시) {product_published}개"
        )

        trade_count = Trade.objects.filter(sgg_code__startswith=code).count()
        self.stdout.write(f"  실거래: {trade_count}건")

        progress_counts = {
            status: CrimeFetchProgress.objects.filter(region_code=code, status=status).count()
            for status in (
                CrimeFetchProgress.Status.DONE,
                CrimeFetchProgress.Status.PENDING,
                CrimeFetchProgress.Status.FAILED,
                CrimeFetchProgress.Status.SPLIT,
            )
        }
        total_cells = sum(progress_counts.values())
        region_sido = Region.objects.filter(level="sido", region_code=code).first()
        if region_sido is not None:
            segment_count = CrimeSegment.objects.filter(geom__intersects=region_sido.geom).count()
            segment_note = f"{segment_count}개"
        else:
            segment_note = "경계 없음, 측정 불가"
        self.stdout.write(
            f"  범죄: 셀 done {progress_counts[CrimeFetchProgress.Status.DONE]}/{total_cells}"
            f"(failed {progress_counts[CrimeFetchProgress.Status.FAILED]}), 구간 {segment_note}"
        )

        if not SchoolZone.objects.exists():
            school_note = "아직 적재 안 됨"
        elif region_sido is not None:
            zone_count = SchoolZone.objects.filter(
                is_active=True, geom__intersects=region_sido.geom
            ).count()
            school_note = f"전국 적재, 이 지역과 겹치는 통학구역 {zone_count}개"
        else:
            school_note = "전국 적재, 경계 없음, 측정 불가"
        self.stdout.write(f"  학교: {school_note}")

    # ---- sync: 완료 판단은 전부 실제 데이터 기준(IndexRun은 실행 기록용) ----

    @staticmethod
    def _boundary_done(sido_code: str) -> bool:
        area = ServiceArea.objects.filter(sido_code=sido_code).first()
        has_sido_region = Region.objects.filter(level="sido", region_code=sido_code).exists()
        return bool(area and area.grid is not None and has_sido_region)

    @staticmethod
    def _building_done(sido_code: str) -> bool:
        return Building.objects.filter(bjd_code__startswith=sido_code, is_active=True).exists()

    @staticmethod
    def _missing_trade_months(sido_code: str) -> list[str]:
        """최근 24개월(YYYYMM) 중, 그 지역 Trade가 하나도 없는 달만 돌려준다."""
        missing = []
        for month in months_back(24):
            deal_ym = f"{month[:4]}-{month[4:]}"
            if not Trade.objects.filter(sgg_code__startswith=sido_code, deal_ym=deal_ym).exists():
                missing.append(month)
        return missing

    @staticmethod
    def _missing_seasons(sido_code: str) -> list[tuple[int, str]]:
        """target_seasons() 중, 그 지역에 4종(ndvi·ndbi·green_mask·truecolor)이 전부
        게시되지 않은 계절만 돌려준다(계절 단위로 이어하기)."""
        return [
            (year, season)
            for year, season in target_seasons()
            if not _season_already_published(year, season, sido_code)
        ]

    @staticmethod
    def _crime_done(sido_code: str) -> bool:
        progress_qs = CrimeFetchProgress.objects.filter(region_code=sido_code)
        if not progress_qs.exists():
            return False
        if progress_qs.exclude(
            status__in=[CrimeFetchProgress.Status.DONE, CrimeFetchProgress.Status.SPLIT]
        ).exists():
            return False
        period = settings.CRIME_DATA_PERIOD
        region = Region.objects.filter(level="sido", region_code=sido_code).first()
        if region is None or not period:
            return False
        return CrimeSegment.objects.filter(
            geom__intersects=region.geom, data_period=period
        ).exists()

    @staticmethod
    def _record_skipped(job: str, sido_code: str, reason: str) -> None:
        """잠금 충돌이 아닌 건너뜀(파일 없음·설정 없음)도 SUCCEEDED가 아니라 skipped로
        기록한다 — IndexRun은 실행 기록용일 뿐, 다음 실행의 완료 판단은 실제 데이터로 한다."""
        IndexRun.objects.create(
            job=job, region_code=sido_code, status=IndexRun.Status.SKIPPED, error=reason
        )

    @staticmethod
    def _boundary_file_guidance() -> str:
        return (
            '국가공간정보포털/브이월드에서 "법정구역정보"(전국)를 내려받아 '
            "data/raw/AL_D001_00_YYYYMMDD.zip 형식으로 넣으세요."
        )

    @staticmethod
    def _building_file_guidance(sido_code: str) -> str:
        return (
            '브이월드에서 "GIS건물통합정보"를 내려받아 '
            f"data/raw/AL_D010_{sido_code}_YYYYMMDD.zip 형식으로 넣으세요. "
            "건물 파일을 넣고 다시 실행하면 실거래부터 이어서 진행됩니다."
        )

    def _sync(self, sido_code, dry_run):
        area = ServiceArea.objects.filter(sido_code=sido_code).first()
        if area is None:
            raise CommandError(f"'{sido_code}'는 등록된 지역이 아닙니다 — 먼저 areas add를 실행하세요.")

        if dry_run:
            self._sync_dry_run_report(sido_code)
            return

        results = {}
        results["경계"] = self._stage1_boundary(sido_code)

        if not self._boundary_done(sido_code):
            # 경계가 안 끝났으면(지금 막혔든 전부터 안 됐든) 뒤 단계는 손대지 않는다 —
            # 다들 경계(시군구 코드·bbox·grid)에 의존한다.
            for label in ("건물", "실거래", "위성", "범죄"):
                results[label] = "not attempted: 경계가 끝나지 않음"
            self._finish_sync(area, sido_code, results)
            return

        results["건물"] = self._stage2_buildings(sido_code)

        # 경계+건물이 (이번 실행이든 이전이든) 끝나 있으면 자동 활성화
        if self._building_done(sido_code) and not area.enabled:
            area.enabled = True
            area.save(update_fields=["enabled"])
            self.stdout.write(
                self.style.SUCCESS(f"'{sido_code}' 자동 활성화됨(경계·건물 적재 완료)")
            )

        results["실거래"] = self._stage3_trades(sido_code)
        results["위성"] = self._stage4_satellite(sido_code)
        results["범죄"] = self._stage5_crime(sido_code)

        self._finish_sync(area, sido_code, results)

    def _finish_sync(self, area, sido_code, results):
        """단계별 결과를 요약해 보여준다. 하나라도 failed면 CommandError로 종료 코드 1 —
        그 외(ok/skipped/not attempted)는 정상 종료(스펙: "건너뜀"은 실패가 아니다)."""
        self.stdout.write("")
        self.stdout.write(self.style.SUCCESS(f"=== {sido_code} {area.name} 결과 요약 ==="))
        any_failed = False
        for label, outcome in results.items():
            self.stdout.write(f"  {label}: {outcome}")
            if outcome.startswith("failed"):
                any_failed = True
        if any_failed:
            raise CommandError(
                f"'{sido_code}' 동기화 중 일부 단계가 실패했습니다 — 위 요약을 확인하세요."
            )

    def _stage1_boundary(self, sido_code) -> str:
        if self._boundary_done(sido_code):
            self.stdout.write("[1/5] 경계: 이미 끝남, 건너뜀")
            return "ok(이미 끝남)"

        try:
            al_d001_path = resolve_al_d001_zip_path(None)
        except FileNotFoundError as exc:
            reason = str(exc)
            self._record_skipped(STAGE_BOUNDARY, sido_code, reason)
            self.stdout.write(
                self.style.ERROR(f"[1/5] 경계 중단: {reason}\n  {self._boundary_file_guidance()}")
            )
            return f"skipped: {reason}"

        try:
            with tracked_run(STAGE_BOUNDARY, sido_code, lock_ttl_seconds=1800):
                load_regions(al_d001_path, level="sigungu", sido_prefix=sido_code)
                load_regions(al_d001_path, level="bjd", sido_prefix=sido_code)
                load_regions(None, level="sido", sido_prefix=sido_code)
            self.stdout.write(self.style.SUCCESS("[1/5] 경계 완료"))
            return "ok"
        except JobSkipped:
            self.stdout.write(self.style.WARNING("[1/5] 경계: 다른 실행 중이라 건너뜀"))
            return "skipped: 다른 실행 중"
        except Exception as exc:  # noqa: BLE001 — sync 전체를 안 죽이려고 넓게 잡음
            self.stdout.write(self.style.ERROR(f"[1/5] 경계 실패: {exc}"))
            return f"failed: {exc}"

    def _stage2_buildings(self, sido_code) -> str:
        if self._building_done(sido_code):
            self.stdout.write("[2/5] 건물: 이미 끝남, 건너뜀")
            return "ok(이미 끝남)"

        try:
            al_d010_path = resolve_building_zip_path(None, sido_code=sido_code)
        except FileNotFoundError as exc:
            reason = str(exc)
            self._record_skipped(STAGE_BUILDINGS, sido_code, reason)
            self.stdout.write(
                self.style.WARNING(
                    f"[2/5] 건물 건너뜀: {reason}\n  {self._building_file_guidance(sido_code)}"
                )
            )
            return f"skipped: {reason}"

        try:
            with tracked_run(STAGE_BUILDINGS, sido_code, lock_ttl_seconds=3600):
                load_buildings(al_d010_path, sido_code=sido_code)
            self.stdout.write(self.style.SUCCESS("[2/5] 건물 완료"))
            return "ok"
        except JobSkipped:
            self.stdout.write(self.style.WARNING("[2/5] 건물: 다른 실행 중이라 건너뜀"))
            return "skipped: 다른 실행 중"
        except Exception as exc:  # noqa: BLE001
            self.stdout.write(self.style.ERROR(f"[2/5] 건물 실패: {exc}"))
            return f"failed: {exc}"

    def _stage3_trades(self, sido_code) -> str:
        # 건물이 안 끝났으면 건너뜀(거래 위치가 건물 중심점이라 비어서 쌓임)
        if not self._building_done(sido_code):
            reason = "건물 적재가 안 끝나서 건너뜀"
            self._record_skipped(STAGE_TRADES, sido_code, reason)
            self.stdout.write(
                self.style.WARNING(
                    "[3/5] 실거래 건너뜀: 건물 적재가 안 끝났습니다(거래 위치가 건물 중심점이라 "
                    "비어서 쌓입니다). 건물 파일을 넣고 다시 실행하면 실거래부터 이어서 진행됩니다."
                )
            )
            return f"skipped: {reason}"

        missing_months = self._missing_trade_months(sido_code)
        if not missing_months:
            self.stdout.write("[3/5] 실거래: 이미 끝남, 건너뜀")
            return "ok(이미 끝남)"

        if not settings.DATA_GO_KR_API_KEY:
            reason = "DATA_GO_KR_API_KEY가 설정되지 않음"
            self._record_skipped(STAGE_TRADES, sido_code, reason)
            self.stdout.write(
                self.style.WARNING(
                    f"[3/5] 실거래 건너뜀: {reason} — 공공데이터포털에서 실거래가 공개시스템 "
                    "API 키를 발급받아 .env에 넣고 다시 실행하세요."
                )
            )
            return f"skipped: {reason}"

        try:
            with tracked_run(STAGE_TRADES, sido_code, lock_ttl_seconds=3600 * 6):
                sync_trades_for_months(missing_months, sido_code=sido_code)
            self.stdout.write(
                self.style.SUCCESS(f"[3/5] 실거래 완료({len(missing_months)}개월 수집)")
            )
            return "ok"
        except JobSkipped:
            self.stdout.write(self.style.WARNING("[3/5] 실거래: 다른 실행 중이라 건너뜀"))
            return "skipped: 다른 실행 중"
        except Exception as exc:  # noqa: BLE001
            self.stdout.write(self.style.ERROR(f"[3/5] 실거래 실패: {exc}"))
            return f"failed: {exc}"

    def _stage4_satellite(self, sido_code) -> str:
        if not (
            settings.CDSE_S3_ACCESS_KEY and settings.CDSE_S3_SECRET_KEY and settings.CDSE_S3_ENDPOINT
        ):
            reason = "CDSE_S3_ACCESS_KEY·CDSE_S3_SECRET_KEY·CDSE_S3_ENDPOINT가 설정되지 않음"
            self._record_skipped(STAGE_SATELLITE, sido_code, reason)
            self.stdout.write(
                self.style.WARNING(
                    f"[4/5] 위성 건너뜀: {reason} — Copernicus Data Space Ecosystem에서 S3 "
                    "자격 증명을 발급받아 .env에 넣고 다시 실행하세요."
                )
            )
            return f"skipped: {reason}"

        missing_seasons = self._missing_seasons(sido_code)
        if not missing_seasons:
            self.stdout.write("[4/5] 위성: 모든 계절 이미 게시됨, 건너뜀")
            return "ok(이미 끝남)"

        self.stdout.write(f"[4/5] 위성: {len(missing_seasons)}개 계절 처리 시작")
        done = skipped = failed = 0
        for year, season in missing_seasons:
            self.stdout.write(f"  - {year}-{season}: 처리 중...")
            try:
                with tracked_run(STAGE_SATELLITE, sido_code, lock_ttl_seconds=3600 * 12):
                    run_backfill([(year, season)], sido_code=sido_code)
                self.stdout.write(self.style.SUCCESS(f"  - {year}-{season}: 완료"))
                done += 1
            except JobSkipped:
                self.stdout.write(self.style.WARNING(f"  - {year}-{season}: 다른 실행 중이라 건너뜀"))
                skipped += 1
            except Exception as exc:  # noqa: BLE001
                self.stdout.write(self.style.ERROR(f"  - {year}-{season}: 실패({exc})"))
                failed += 1

        summary = f"완료 {done}개, 건너뜀 {skipped}개, 실패 {failed}개"
        self.stdout.write(self.style.SUCCESS(f"[4/5] 위성 처리 끝({summary})"))
        if failed:
            return f"failed: {summary}"
        if skipped:
            return f"skipped: {summary}"
        return f"ok: {summary}"

    def _stage5_crime(self, sido_code) -> str:
        if self._crime_done(sido_code):
            self.stdout.write("[5/5] 범죄: 이미 끝남, 건너뜀")
            return "ok(이미 끝남)"

        if not settings.CRIME_FEATURE_CAP or not settings.CRIME_DATA_PERIOD:
            reason = "CRIME_FEATURE_CAP·CRIME_DATA_PERIOD가 설정되지 않음"
            self._record_skipped(STAGE_CRIME, sido_code, reason)
            self.stdout.write(
                self.style.WARNING(
                    f"[5/5] 범죄 건너뜀: {reason} — probe_crime_feature_cap --sido "
                    f"{sido_code}를 먼저 실행해 .env를 채우세요."
                )
            )
            return f"skipped: {reason}"

        try:
            with tracked_run(STAGE_CRIME, sido_code, lock_ttl_seconds=3600 * 8):
                run_crime_sync(settings.CRIME_DATA_PERIOD, sido_code=sido_code)
            self.stdout.write(self.style.SUCCESS("[5/5] 범죄 완료"))
            return "ok"
        except JobSkipped:
            self.stdout.write(self.style.WARNING("[5/5] 범죄: 다른 실행 중이라 건너뜀"))
            return "skipped: 다른 실행 중"
        except FeatureCapNotConfigured as exc:
            self._record_skipped(STAGE_CRIME, sido_code, str(exc))
            self.stdout.write(self.style.WARNING(f"[5/5] 범죄 건너뜀: {exc}"))
            return f"skipped: {exc}"
        except Exception as exc:  # noqa: BLE001
            self.stdout.write(self.style.ERROR(f"[5/5] 범죄 실패: {exc}"))
            return f"failed: {exc}"

    def _sync_dry_run_report(self, sido_code):
        """아무것도 바꾸지 않고, 5단계 전부의 "이미 끝남"/"할 일"(파일 없으면 받을 곳까지)을
        보여준다 — 대화형 메뉴도 이 메서드를 그대로 쓴다."""
        # 1/5 경계
        if self._boundary_done(sido_code):
            self.stdout.write("[1/5] 경계: 이미 끝남")
        else:
            try:
                resolve_al_d001_zip_path(None)
                self.stdout.write("[1/5] 경계: 할 일(파일 있음)")
            except FileNotFoundError as exc:
                self.stdout.write(
                    self.style.WARNING(
                        f"[1/5] 경계: 할 일(파일 없음: {exc})\n    {self._boundary_file_guidance()}"
                    )
                )

        # 2/5 건물
        if self._building_done(sido_code):
            self.stdout.write("[2/5] 건물: 이미 끝남")
        else:
            try:
                resolve_building_zip_path(None, sido_code=sido_code)
                self.stdout.write("[2/5] 건물: 할 일(파일 있음)")
            except FileNotFoundError as exc:
                self.stdout.write(
                    self.style.WARNING(
                        f"[2/5] 건물: 할 일(파일 없음: {exc})\n"
                        f"    {self._building_file_guidance(sido_code)}"
                    )
                )

        # 3/5 실거래
        if not self._building_done(sido_code):
            self.stdout.write(
                self.style.WARNING("[3/5] 실거래: 건물 적재가 안 끝나서 건너뛸 예정")
            )
        else:
            missing_months = self._missing_trade_months(sido_code)
            if not missing_months:
                self.stdout.write("[3/5] 실거래: 이미 끝남")
            elif not settings.DATA_GO_KR_API_KEY:
                self.stdout.write(
                    self.style.WARNING(
                        f"[3/5] 실거래: 할 일({len(missing_months)}개월) — 하지만 "
                        "DATA_GO_KR_API_KEY가 설정되지 않아 건너뛸 예정(공공데이터포털에서 "
                        "발급받아 .env에 넣으세요)"
                    )
                )
            else:
                self.stdout.write(f"[3/5] 실거래: 할 일({len(missing_months)}개월)")

        # 4/5 위성
        missing_seasons = self._missing_seasons(sido_code)
        if not missing_seasons:
            self.stdout.write("[4/5] 위성: 모든 계절 이미 게시됨")
        elif not (
            settings.CDSE_S3_ACCESS_KEY and settings.CDSE_S3_SECRET_KEY and settings.CDSE_S3_ENDPOINT
        ):
            self.stdout.write(
                self.style.WARNING(
                    f"[4/5] 위성: 할 일({len(missing_seasons)}개 계절) — 하지만 "
                    "CDSE_S3_ACCESS_KEY·CDSE_S3_SECRET_KEY·CDSE_S3_ENDPOINT가 설정되지 않아 "
                    "건너뛸 예정(Copernicus Data Space Ecosystem에서 발급받아 .env에 넣으세요)"
                )
            )
        else:
            self.stdout.write(
                f"[4/5] 위성: 할 일({len(missing_seasons)}개 계절: "
                + ", ".join(f"{y}-{s}" for y, s in missing_seasons)
                + ")"
            )

        # 5/5 범죄
        if self._crime_done(sido_code):
            self.stdout.write("[5/5] 범죄: 이미 끝남")
        elif not settings.CRIME_FEATURE_CAP or not settings.CRIME_DATA_PERIOD:
            self.stdout.write(
                self.style.WARNING(
                    "[5/5] 범죄: 할 일(CRIME_FEATURE_CAP·CRIME_DATA_PERIOD 설정 필요 — "
                    f"probe_crime_feature_cap --sido {sido_code}를 먼저 실행하세요)"
                )
            )
        else:
            self.stdout.write("[5/5] 범죄: 할 일")

    # ---- 대화형 메뉴 (인자 없이 실행) ----

    def _stage_flags(self, sido_code: str) -> str:
        boundary = "✓" if self._boundary_done(sido_code) else "✗"
        building = "✓" if self._building_done(sido_code) else "✗"
        trades = "✓" if self._building_done(sido_code) and not self._missing_trade_months(
            sido_code
        ) else "✗"
        satellite = "✓" if not self._missing_seasons(sido_code) else "✗"
        crime = "✓" if self._crime_done(sido_code) else "✗"
        return f"경계{boundary} 건물{building} 실거래{trades} 위성{satellite} 범죄{crime}"

    def _selectable_entries(self):
        """추가 가능한 지역 목록(zip 기준) — 없으면 이미 등록된 지역만이라도 고를 수 있게
        돌려준다."""
        try:
            return list_available_areas(), None
        except FileNotFoundError as exc:
            entries = [
                {
                    "sido_code": area.sido_code,
                    "name": area.name,
                    "sigungu_count": None,
                    "status": "사용 중" if area.enabled else "비활성",
                }
                for area in ServiceArea.objects.order_by("sido_code")
            ]
            return entries, str(exc)

    def _interactive_menu(self):
        self.stdout.write(self.style.SUCCESS("=== 지금 서비스 중인 지역 ==="))
        areas = list(ServiceArea.objects.order_by("sido_code"))
        if not areas:
            self.stdout.write("  (없음)")
        for area in areas:
            state = "활성" if area.enabled else "비활성"
            self.stdout.write(
                f"  {area.sido_code} {area.name} [{state}] {self._stage_flags(area.sido_code)}"
            )

        self.stdout.write("")
        self.stdout.write(self.style.SUCCESS("=== 추가 가능한 지역 ==="))
        entries, discover_error = self._selectable_entries()
        if discover_error:
            self.stdout.write(self.style.WARNING(f"  (zip에서 목록을 못 가져옴: {discover_error})"))
        if not entries:
            self.stdout.write("  (없음)")
            return
        for i, entry in enumerate(entries, start=1):
            sigungu = f"시군구 {entry['sigungu_count']}개, " if entry["sigungu_count"] is not None else ""
            self.stdout.write(
                f"  {i}) {entry['sido_code']} {entry['name']} ({sigungu}[{entry['status']}])"
            )

        self.stdout.write("")
        choice = input("번호를 선택하세요(그냥 Enter로 종료): ").strip()
        if not choice:
            return
        try:
            entry = entries[int(choice) - 1]
        except (ValueError, IndexError):
            self.stdout.write(self.style.ERROR("잘못된 번호입니다."))
            return

        sido_code = entry["sido_code"]
        if not ServiceArea.objects.filter(sido_code=sido_code).exists():
            self._add(sido_code, None)

        self.stdout.write("")
        self.stdout.write(self.style.SUCCESS(f"=== {sido_code} {entry['name']} 동기화 상태 ==="))
        self._sync_dry_run_report(sido_code)

        self.stdout.write("")
        decision = input("[1] 지금 실행  [2] 백그라운드 실행  [3] 취소: ").strip()
        if decision == "1":
            self._sync(sido_code, dry_run=False)
        elif decision == "2":
            self.stdout.write(
                "호스트 셸에서 다음을 실행하세요(컨테이너 안에서 분리 실행):\n"
                f"  ./scripts/areas.sh sync --area {sido_code} --background"
                "   (Git Bash/WSL/맥/리눅스)\n"
                f"  .\\scripts\\areas.ps1 sync --area {sido_code} --background"
                "   (PowerShell)\n"
                "진행 상황은 다음으로 봅니다:\n"
                f"  ./scripts/areas.sh logs {sido_code}   또는   "
                f".\\scripts\\areas.ps1 logs {sido_code}"
            )
        else:
            self.stdout.write("취소했습니다.")
