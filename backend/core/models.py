from django.db import models


class IndexRun(models.Model):
    """모든 배치 잡의 실행 기록(spec 5-2, 8-2)."""

    class Status(models.TextChoices):
        QUEUED = "queued", "대기"
        RUNNING = "running", "실행 중"
        SUCCEEDED = "succeeded", "성공"
        FAILED = "failed", "실패"
        SKIPPED = "skipped", "건너뜀"

    job = models.CharField("작업", max_length=100)
    region_code = models.CharField("지역", max_length=50)
    status = models.CharField(
        "상태", max_length=20, choices=Status.choices, default=Status.QUEUED
    )
    started_at = models.DateTimeField("시작", null=True, blank=True)
    finished_at = models.DateTimeField("끝", null=True, blank=True)
    error = models.TextField("오류", null=True, blank=True)

    class Meta:
        db_table = "index_run"
        verbose_name = verbose_name_plural = "실행 기록"
        indexes = [
            models.Index(fields=["job", "region_code"], name="index_run_job_region_code_idx")
        ]

    def __str__(self):
        return f"{self.job}:{self.region_code} [{self.get_status_display()}]"


class ServiceArea(models.Model):
    """지금 서비스하는 시도 단위 지역(docs/tasks/multi_area.md 1단계). bbox(4326)·grid
    (EPSG:32652 고정 격자)는 지역을 추가할 때 한 번만 계산해 저장하고, 그 뒤로는
    region을 다시 적재해도 재계산하지 않는다(core.areas.compute_and_store_grid) —
    이미 그 격자로 써 둔 위성 COG가 있을 수 있어서다."""

    sido_code = models.CharField(max_length=2, primary_key=True)
    name = models.CharField("이름", max_length=50)
    enabled = models.BooleanField("켜짐", default=True)
    added_at = models.DateTimeField(auto_now_add=True)
    bbox_minx = models.FloatField(null=True, blank=True)
    bbox_miny = models.FloatField(null=True, blank=True)
    bbox_maxx = models.FloatField(null=True, blank=True)
    bbox_maxy = models.FloatField(null=True, blank=True)
    grid = models.JSONField(null=True, blank=True)

    class Meta:
        db_table = "service_area"
        verbose_name = verbose_name_plural = "서비스 지역"

    def __str__(self):
        return f"{self.sido_code} {self.name}"
