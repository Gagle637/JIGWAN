from django.contrib import admin

from core.admin_base import ReadOnlyAdmin

from .models import School, SchoolZone, Trade


@admin.register(Trade)
class TradeAdmin(ReadOnlyAdmin):
    list_display = (
        "id", "house_type", "deal_type", "sgg_code", "deal_ym", "pnu",
        "price", "deposit", "monthly_rent", "match_failure_reason", "is_canceled",
    )
    column_labels = {
        "id": "번호",
        "sgg_code": "시군구 코드",
        "deal_ym": "거래 연월",
        "pnu": "필지 번호(PNU)",
        "price": "매매가(만원)",
        "deposit": "보증금(만원)",
        "monthly_rent": "월세(만원)",
        "match_failure_reason": "건물을 못 찾은 사유",
        "is_canceled": "거래 취소",
    }
    list_filter = ("house_type", "deal_type", "sgg_code", "is_canceled")
    search_fields = ("pnu", "apt_seq", "building_name", "raw_bjd_name")


@admin.register(School)
class SchoolAdmin(ReadOnlyAdmin):
    list_display = ("school_id", "name", "level", "establishment", "is_branch", "is_active")
    column_labels = {
        "school_id": "학교 번호",
        "name": "이름",
        "establishment": "설립",
        "is_branch": "분교",
        "is_active": "사용 중",
    }
    list_filter = ("level", "establishment", "is_branch", "is_active")
    search_fields = ("school_id", "name")


@admin.register(SchoolZone)
class SchoolZoneAdmin(ReadOnlyAdmin):
    list_display = ("zone_id", "name", "is_shared", "education_office", "is_active")
    column_labels = {
        "zone_id": "구역 번호",
        "name": "이름",
        "is_shared": "공동 구역",
        "education_office": "교육청",
        "is_active": "사용 중",
    }
    list_filter = ("is_shared", "is_active")
    search_fields = ("zone_id", "name")
