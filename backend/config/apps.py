from django.contrib.admin.apps import AdminConfig
from django_celery_beat.apps import BeatConfig


class JigwanAdminConfig(AdminConfig):
    default_site = "config.admin_site.JigwanAdminSite"


class JigwanBeatConfig(BeatConfig):
    verbose_name = "예약 작업"
