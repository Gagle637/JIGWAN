from django import forms
from django.contrib import admin
from django_celery_beat.admin import PeriodicTaskAdmin as BeatPeriodicTaskAdmin
from django_celery_beat.models import PeriodicTask

from .admin_base import ReadOnlyAdmin
from .areas import is_area_ready
from .models import IndexRun, ServiceArea


@admin.register(IndexRun)
class IndexRunAdmin(ReadOnlyAdmin):
    list_display = ("id", "job", "region_code", "status", "started_at", "finished_at")
    list_filter = ("job", "status")


class ServiceAreaForm(forms.ModelForm):
    def clean_enabled(self):
        enabled = self.cleaned_data["enabled"]
        if enabled and not is_area_ready(self.instance):
            raise forms.ValidationError(
                "이 지역의 경계·격자가 아직 없습니다. areas sync 명령을 먼저 실행하세요."
            )
        return enabled


@admin.register(ServiceArea)
class ServiceAreaAdmin(admin.ModelAdmin):
    form = ServiceAreaForm
    list_display = ("sido_code", "name", "enabled", "added_at")
    fields = (
        "sido_code", "name", "enabled", "added_at",
        "bbox_minx", "bbox_miny", "bbox_maxx", "bbox_maxy", "grid",
    )
    readonly_fields = (
        "sido_code", "name", "added_at",
        "bbox_minx", "bbox_miny", "bbox_maxx", "bbox_maxy", "grid",
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        obj.save(update_fields=["enabled"])


admin.site.unregister(PeriodicTask)


@admin.register(PeriodicTask)
class PeriodicTaskAdmin(BeatPeriodicTaskAdmin):
    # 기본 목록의 run_tasks(바로 실행)를 뺀다 — 파일을 지우는 정리 작업을 실수로 누를 수 있다.
    actions = ("enable_tasks", "disable_tasks", "toggle_tasks")
