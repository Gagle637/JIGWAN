from django.contrib import admin

from core.admin_base import KoreanListMixin

from .models import MapLayer


@admin.register(MapLayer)
class MapLayerAdmin(KoreanListMixin, admin.ModelAdmin):
    list_display = ("order", "name", "slug", "group", "kind", "source_type", "default_visible", "synced_at")
    column_labels = {
        "order": "순서",
        "name": "이름",
        "slug": "식별 이름",
        "group": "묶음",
        "default_visible": "처음부터 켜짐",
        "synced_at": "갱신한 때",
    }
    list_filter = ("group", "kind", "source_type", "default_visible")
