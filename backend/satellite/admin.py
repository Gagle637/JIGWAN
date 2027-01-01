from django.contrib import admin

from core.admin_base import ReadOnlyAdmin

from .models import ChangeActivityBaseline, ChangeArea, RasterProduct, RegionStat, SatelliteScene


@admin.register(SatelliteScene)
class SatelliteSceneAdmin(ReadOnlyAdmin):
    list_display = (
        "scene_id", "mgrs_tile", "sensed_at", "cloud_pct", "processing_baseline",
        "valid_ratio", "status",
    )
    column_labels = {
        "scene_id": "장면 이름",
        "mgrs_tile": "촬영 구역",
        "sensed_at": "촬영한 때",
        "cloud_pct": "구름(%)",
        "processing_baseline": "처리 버전",
        "valid_ratio": "유효 비율",
    }
    list_filter = ("status", "mgrs_tile")
    search_fields = ("scene_id",)


@admin.register(RasterProduct)
class RasterProductAdmin(ReadOnlyAdmin):
    list_display = (
        "id", "product_type", "year", "season", "compare_period",
        "algo_version", "valid_ratio", "is_published",
    )
    column_labels = {
        "id": "번호",
        "year": "연도",
        "compare_period": "비교 기간",
        "algo_version": "계산 방법 버전",
        "valid_ratio": "유효 비율",
        "is_published": "게시됨",
    }
    list_filter = ("product_type", "year", "season", "is_published", "algo_version")


@admin.register(ChangeArea)
class ChangeAreaAdmin(ReadOnlyAdmin):
    list_display = ("id", "product", "period", "area_m2", "delta_ndbi", "delta_ndvi")
    column_labels = {
        "id": "번호",
        "product": "위성 결과",
        "period": "비교 기간",
        "area_m2": "면적(㎡)",
        "delta_ndbi": "건물지수 변화",
        "delta_ndvi": "식생지수 변화",
    }
    list_filter = ("period",)


@admin.register(RegionStat)
class RegionStatAdmin(ReadOnlyAdmin):
    list_display = ("id", "region", "product", "green_ratio")
    column_labels = {
        "id": "번호",
        "region": "지역",
        "product": "위성 결과",
        "green_ratio": "녹지율",
    }


@admin.register(ChangeActivityBaseline)
class ChangeActivityBaselineAdmin(ReadOnlyAdmin):
    list_display = (
        "id", "region", "radius_m", "product", "sample_count", "pct_zero", "computed_at",
    )
    column_labels = {
        "id": "번호",
        "region": "지역",
        "radius_m": "반경(m)",
        "product": "위성 결과",
        "sample_count": "표본 수",
        "pct_zero": "변화 없는 비율",
        "computed_at": "계산한 때",
    }
