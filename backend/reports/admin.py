from django.contrib import admin

from core.admin_base import ViewOnlyAdmin

from .models import Report


@admin.register(Report)
class ReportAdmin(ViewOnlyAdmin):
    list_display = ("id", "user", "building", "report_type", "status", "created_at")
    list_filter = ("report_type", "status")
