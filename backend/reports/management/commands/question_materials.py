import json

from django.core.management.base import BaseCommand, CommandError

from buildings.insight import ALLOWED_RADIUS_M
from buildings.models import Building
from reports.materials import build_question_materials


class Command(BaseCommand):
    help = (
        "건물 id와 반경으로 질문형 답 재료 전체를 JSON으로 출력한다(확인용, 읽기 전용 — "
        "DB·index_run에 쓰지 않는다)."
    )

    def add_arguments(self, parser):
        parser.add_argument("building_id", type=int)
        parser.add_argument(
            "--radius-m", type=int, default=500, choices=ALLOWED_RADIUS_M, dest="radius_m"
        )

    def handle(self, *args, **options):
        building = Building.objects.filter(is_active=True, pk=options["building_id"]).first()
        if building is None:
            raise CommandError(f"건물 {options['building_id']}을 찾을 수 없습니다.")

        materials = build_question_materials(building, options["radius_m"])
        self.stdout.write(json.dumps(materials, ensure_ascii=False, indent=2, default=str))
