from django import forms
from django.contrib import admin
from django.contrib.auth.models import Group
from django.utils.text import Truncator
from django_celery_beat.admin import PeriodicTaskAdmin as BeatPeriodicTaskAdmin
from django_celery_beat.models import (
    ClockedSchedule,
    CrontabSchedule,
    IntervalSchedule,
    PeriodicTask,
    SolarSchedule,
)

from .admin_base import ListTitleMixin, ReadOnlyAdmin
from .areas import is_area_ready
from .models import IndexRun, ServiceArea

ERROR_PREVIEW_CHARS = 100


def format_duration(delta) -> str:
    seconds = int(delta.total_seconds())
    hours, rest = divmod(seconds, 3600)
    minutes, seconds = divmod(rest, 60)
    if hours:
        return f"{hours}시간 {minutes}분"
    if minutes:
        return f"{minutes}분 {seconds}초"
    return f"{seconds}초"


@admin.register(IndexRun)
class IndexRunAdmin(ReadOnlyAdmin):
    list_display = ("job", "region_code", "status", "started_at", "duration", "error_first_line")
    list_filter = ("started_at", "status", "job")

    @admin.display(description="걸린 시간")
    def duration(self, run):
        if run.started_at is None or run.finished_at is None:
            return None
        return format_duration(run.finished_at - run.started_at)

    @admin.display(description="오류 첫 줄")
    def error_first_line(self, run):
        lines = (run.error or "").strip().splitlines()
        return Truncator(lines[0]).chars(ERROR_PREVIEW_CHARS) if lines else None


class ServiceAreaForm(forms.ModelForm):
    def clean_enabled(self):
        enabled = self.cleaned_data["enabled"]
        if enabled and not is_area_ready(self.instance):
            raise forms.ValidationError(
                "이 지역의 경계·격자가 아직 없습니다. areas sync 명령을 먼저 실행하세요."
            )
        return enabled


@admin.register(ServiceArea)
class ServiceAreaAdmin(ListTitleMixin, admin.ModelAdmin):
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
class PeriodicTaskAdmin(ListTitleMixin, BeatPeriodicTaskAdmin):
    # 기본 목록의 run_tasks(바로 실행)를 뺀다 — 파일을 지우는 정리 작업을 실수로 누를 수 있다.
    actions = ("enable_tasks", "disable_tasks", "toggle_tasks")


for package_model in (Group, ClockedSchedule, CrontabSchedule, IntervalSchedule, SolarSchedule):
    package_admin = type(admin.site.get_model_admin(package_model))
    admin.site.unregister(package_model)
    admin.site.register(
        package_model, type(package_admin.__name__, (ListTitleMixin, package_admin), {})
    )
