from django.contrib import admin

from core.admin_base import ListTitleMixin

from .models import MapLayer


@admin.register(MapLayer)
class MapLayerAdmin(ListTitleMixin, admin.ModelAdmin):
    list_display = ("order", "name", "slug", "group", "kind", "source_type", "default_visible", "synced_at")
    list_filter = ("group", "kind", "source_type", "default_visible")
