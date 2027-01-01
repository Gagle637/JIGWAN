from django.conf import settings
from django.contrib import admin
from django.utils.html import format_html

from core.admin_base import ReadOnlyAdmin

from .address import format_building_address
from .models import Building, Region


@admin.register(Building)
class BuildingAdmin(ReadOnlyAdmin):
    list_display = ("name", "dong_name", "address", "use_name", "approval_date")
    list_display_links = ("name", "address")
    list_filter = ("is_active", "source_date")
    # 검색어는 띄어쓰기로 나뉘어 모두 맞아야 하므로 "둔산동 1234"처럼 동과 지번을 함께 찾을 수 있다.
    search_fields = ("name", "bjd_name", "jibun", "pnu__startswith", "building_key__exact")
    search_help_text = "건물 이름, 동과 지번, PNU로 찾기"
    show_full_result_count = False

    def get_fields(self, request, obj=None):
        return ["jigwan_link", *super().get_fields(request, obj)]

    @admin.display(description="주소", ordering="bjd_name")
    def address(self, building):
        return format_building_address(building.bjd_name, building.jibun)

    @admin.display(description="지관 화면")
    def jigwan_link(self, building):
        return format_html(
            '<a href="{}/?b={}" target="_blank" rel="noopener">지관에서 보기</a>',
            settings.FRONTEND_BASE_URL.rstrip("/"), building.pk,
        )


@admin.register(Region)
class RegionAdmin(ReadOnlyAdmin):
    list_display = ("region_code", "level", "name", "parent", "source_date")
    column_labels = {
        "region_code": "행정구역 코드",
        "name": "이름",
        "parent": "상위 구역",
        "source_date": "기준일",
    }
    list_filter = ("level",)
    search_fields = ("region_code", "name")
