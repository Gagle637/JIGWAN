from django.core.management.base import BaseCommand, CommandError

from core.areas import enabled_sido_codes
from satellite.change_baseline import RADII_M
from satellite.models import ChangeActivityBaseline


class Command(BaseCommand):
    help = (
        "change_baseline이 저장한 500m·1000m 반경 변화 면적 분포(표본 수, 변화 0 비율, "
        "25/50/67/75/90퍼센타일)를 보여준다. 읽기 전용 — 아무것도 바꾸지 않는다. "
        "\"활발한 편\" 분류 기준(p33/p67 등)은 아직 정해지지 않았다 — 이 분포를 보고 정한다."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--sido", default=None, help="시도 코드(생략하면 활성화된 지역 전체)"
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
            for radius_m in RADII_M:
                baseline = (
                    ChangeActivityBaseline.objects.filter(
                        region__region_code=sido_code, radius_m=radius_m
                    )
                    .order_by("-computed_at")
                    .first()
                )
                if baseline is None:
                    self.stdout.write(f"  {radius_m}m: 아직 계산된 분포가 없음")
                    continue
                self.stdout.write(
                    f"  {radius_m}m (표본 {baseline.sample_count}개, "
                    f"product#{baseline.product_id}, {baseline.computed_at:%Y-%m-%d %H:%M})"
                )
                self.stdout.write(f"    변화 0인 비율: {baseline.pct_zero * 100:.1f}%")
                self.stdout.write(
                    "    25/50/67/75/90퍼센타일(㎡): "
                    f"{baseline.p25_area_m2:.0f} / {baseline.p50_area_m2:.0f} / "
                    f"{baseline.p67_area_m2:.0f} / {baseline.p75_area_m2:.0f} / "
                    f"{baseline.p90_area_m2:.0f}"
                )
