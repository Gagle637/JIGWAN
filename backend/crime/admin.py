from django.contrib import admin

from core.admin_base import ReadOnlyAdmin

from .models import CrimeFetchProgress, CrimeSegment


@admin.register(CrimeSegment)
class CrimeSegmentAdmin(ReadOnlyAdmin):
    list_display = ("objt_id", "grad", "data_period")
    list_filter = ("grad", "data_period")
    search_fields = ("objt_id",)


@admin.register(CrimeFetchProgress)
class CrimeFetchProgressAdmin(ReadOnlyAdmin):
    list_display = ("cell_id", "status", "feature_count", "fetched_at")
    list_filter = ("status",)
