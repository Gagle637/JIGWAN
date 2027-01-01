from django.contrib import admin

from core.admin_base import ReadOnlyAdmin

from .models import School, SchoolZone, Trade


@admin.register(Trade)
class TradeAdmin(ReadOnlyAdmin):
    list_display = (
        "id", "house_type", "deal_type", "sgg_code", "deal_ym", "pnu",
        "price", "deposit", "monthly_rent", "match_failure_reason", "is_canceled",
    )
    list_filter = ("house_type", "deal_type", "sgg_code", "is_canceled")
    search_fields = ("pnu", "apt_seq", "building_name", "raw_bjd_name")


@admin.register(School)
class SchoolAdmin(ReadOnlyAdmin):
    list_display = ("school_id", "name", "level", "establishment", "is_branch", "is_active")
    list_filter = ("level", "establishment", "is_branch", "is_active")
    search_fields = ("school_id", "name")


@admin.register(SchoolZone)
class SchoolZoneAdmin(ReadOnlyAdmin):
    list_display = ("zone_id", "name", "is_shared", "education_office", "is_active")
    list_filter = ("is_shared", "is_active")
    search_fields = ("zone_id", "name")
