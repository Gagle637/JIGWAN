from django.contrib import admin

from core.admin_base import ReadOnlyAdmin

from .models import CrimeFetchProgress, CrimeSegment


@admin.register(CrimeSegment)
class CrimeSegmentAdmin(ReadOnlyAdmin):
    list_display = ("objt_id", "grad", "data_period")
    column_labels = {
        "objt_id": "구역 번호",
    }
    list_filter = ("grad", "data_period")
    search_fields = ("objt_id",)


@admin.register(CrimeFetchProgress)
class CrimeFetchProgressAdmin(ReadOnlyAdmin):
    list_display = ("cell_id", "status", "feature_count", "fetched_at")
    column_labels = {
        "cell_id": "격자 번호",
        "feature_count": "구역 수",
        "fetched_at": "받은 때",
    }
    list_filter = ("status",)
