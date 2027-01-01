from django.apps import AppConfig


class CrimeConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "crime"
    verbose_name = "최근 1년 범죄 발생 밀도"
