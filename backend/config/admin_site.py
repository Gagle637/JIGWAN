from django.contrib import admin

# 패키지의 모델 이름은 모델에서 바꾸면 그 패키지의 마이그레이션이 생기므로 화면에서만 바꾼다.
PACKAGE_MODEL_NAMES = {
    "django_celery_beat.PeriodicTask": "예약 작업",
    "django_celery_beat.CrontabSchedule": "주기(요일·시각)",
    "django_celery_beat.IntervalSchedule": "주기(간격)",
    "django_celery_beat.ClockedSchedule": "주기(한 번)",
    "django_celery_beat.SolarSchedule": "주기(해 뜨고 지는 때)",
}


def model_display_name(model) -> str:
    return PACKAGE_MODEL_NAMES.get(model._meta.label, str(model._meta.verbose_name))


class JigwanAdminSite(admin.AdminSite):
    site_title = "지관 관리"
    site_header = "지관 관리"
    index_title = "관리 항목"
    index_template = "core/admin_index.html"

    def index(self, request, extra_context=None):
        from core.admin_summary import build_summary  # 모델이 준비된 뒤에 불러야 한다

        def can_view(model):
            return self.get_model_admin(model).has_view_permission(request)

        return super().index(request, {"summary": build_summary(can_view), **(extra_context or {})})

    def get_app_list(self, request, app_label=None):
        app_list = super().get_app_list(request, app_label)
        for app in app_list:
            for entry in app["models"]:
                entry["name"] = model_display_name(entry["model"])
        return app_list
