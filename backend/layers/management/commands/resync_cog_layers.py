from django.core.management.base import BaseCommand

from layers.registry import sync_cog_layer
from satellite.models import RasterProduct

PRODUCT_TYPES = ["green_mask", "truecolor"]


class Command(BaseCommand):
    help = (
        "seed_map_layers 재실행 버그로 지워진 map_layer.source_params.regions를 이미 게시된 "
        "RasterProduct로 되살린다. 기본은 dry-run, 실제로 쓰려면 --apply."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--apply", action="store_true", help="실제로 sync_cog_layer를 호출한다(기본은 dry-run)."
        )

    def handle(self, *args, **options):
        apply_changes = options["apply"]
        if not apply_changes:
            self.stdout.write(
                self.style.WARNING("[dry-run] 실제로 바꾸지 않습니다. 바꾸려면 --apply를 주세요.\n")
            )

        pairs = (
            RasterProduct.objects.filter(product_type__in=PRODUCT_TYPES, is_published=True)
            .values("region_code", "product_type")
            .distinct()
        )
        for pair in pairs:
            latest = (
                RasterProduct.objects.filter(is_published=True, **pair)
                .order_by("-period_start")
                .first()
            )
            self.stdout.write(
                f"{latest.product_type} region={latest.region_code} "
                f"season={latest.year}-{latest.season} period_start={latest.period_start}"
            )
            if apply_changes:
                synced = sync_cog_layer(latest)
                self.stdout.write(
                    self.style.SUCCESS(f"  -> {'동기화됨' if synced else '건너뜀(이미 최신)'}")
                )
