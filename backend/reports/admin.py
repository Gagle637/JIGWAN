from django.contrib import admin
from django.db.models.fields.json import KeyTextTransform
from django.utils.text import Truncator

from core.admin_base import ViewOnlyAdmin

from .models import Report

QUESTION_PREVIEW_CHARS = 40


@admin.register(Report)
class ReportAdmin(ViewOnlyAdmin):
    list_display = (
        "building", "report_type", "question", "status", "failure_reason",
        "model", "prompt_version", "created_at",
    )
    list_filter = ("created_at", "report_type", "status")

    def get_queryset(self, request):
        return (
            super().get_queryset(request)
            .annotate(
                payload_error=KeyTextTransform("error", "payload"),
                payload_error_detail=KeyTextTransform("error_detail", "payload"),
            )
            .defer("input_snapshot", "payload")
        )

    def get_fields(self, request, obj=None):
        fields = super().get_fields(request, obj)
        position = fields.index("status") + 1
        return [*fields[:position], "failure_reason", "failure_detail", *fields[position:]]

    @admin.display(description="질문", ordering="user_prompt")
    def question(self, report):
        if not report.user_prompt:
            return None
        return Truncator(report.user_prompt).chars(QUESTION_PREVIEW_CHARS)

    @admin.display(description="실패 사유")
    def failure_reason(self, report):
        return report.payload_error if report.status == Report.Status.FAILED else None

    @admin.display(description="실패 자세히")
    def failure_detail(self, report):
        return report.payload_error_detail if report.status == Report.Status.FAILED else None
