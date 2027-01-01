import ast
import html
import re
from datetime import timedelta
from pathlib import Path

import pytest
import redis
from django.conf import settings as django_settings
from django.contrib import admin
from django.contrib.admin.utils import label_for_field
from django.contrib.auth.models import Permission
from django.core.cache import caches
from django.test import RequestFactory
from django.urls import reverse
from django.utils import timezone
from django_celery_beat.models import CrontabSchedule, IntervalSchedule, PeriodicTask

from accounts.models import User
from buildings.models import Building
from core.admin_summary import BASE_DATE_CACHE, describe_schedule
from core.job_names import CLEANUP_SCENE_COGS_TASK, JOBS, TASK_NAMES, job_display_name
from core.management.commands import areas as areas_command
from core.models import IndexRun
from publicdata.models import Trade
from reports.models import Report
from satellite.models import RasterProduct

pytestmark = pytest.mark.django_db

POLYGON = (
    "POLYGON((127.385 36.351, 127.386 36.351, 127.386 36.352, 127.385 36.352, 127.385 36.351))"
)
DEFAULT_LOCK_SECONDS = 3600


@pytest.fixture(autouse=True)
def _empty_base_date_cache():
    caches[BASE_DATE_CACHE].clear()
    yield
    caches[BASE_DATE_CACHE].clear()


@pytest.fixture
def operator(client):
    client.force_login(
        User.objects.create_superuser(email="operator@example.com", password="correct-horse-battery")
    )
    return client


def _summary(client):
    """요약 부분의 글자만. 앱 목록과 섞이지 않게 잘라 낸다."""
    response = client.get(reverse("admin:index"))
    assert response.status_code == 200
    content = response.content.decode()
    start = content.index('id="jigwan-summary"')
    return content[start:content.index('id="content-main"', start)]


def _make_run(job, status, hours_ago, **overrides):
    at = timezone.now() - timedelta(hours=hours_ago)
    values = dict(job=job, region_code="30", status=status, started_at=at)
    if status != "running":
        values["finished_at"] = at
    return IndexRun.objects.create(**{**values, **overrides})


def _make_building():
    return Building.objects.create(
        building_key="S1", gis_bldg_id="S1", pnu="3011010300101530080", bjd_code="3011010300",
        source_date="2026-10-06", geom=POLYGON,
    )


def test_index_opens_with_empty_db(operator):
    summary = _summary(operator)

    assert summary.count("데이터 없음") == 5
    assert "없습니다." in summary


def test_index_opens_when_redis_is_down(operator, settings, monkeypatch):
    def refuse(*args, **kwargs):
        raise redis.exceptions.ConnectionError("redis down")

    monkeypatch.setattr(redis.connection.Connection, "connect", refuse)
    with pytest.raises(redis.exceptions.ConnectionError):
        caches["default"].get("x")

    assert "데이터 기준일" in _summary(operator)


def test_base_dates_and_last_collection(operator):
    _make_building()
    Trade.objects.create(
        sgg_code="30110", house_type="apartment", deal_type="sale", deal_ym="2026-12"
    )
    for year, season, start, published in (
        (2026, "spring", "2026-03-01", True), (2026, "summer", "2026-06-01", True),
        (2026, "fall", "2026-09-01", False),
    ):
        RasterProduct.objects.create(
            region_code="30", product_type="ndvi", year=year, season=season, period_start=start,
            period_end=start, bbox=POLYGON, cog_path="x.tif", algo_version="v1", scene_ids=[],
            is_published=published,
        )
    _make_run("trade_backfill", "succeeded", 48)
    latest = _make_run("trade_sync", "succeeded", 2)

    summary = _summary(operator)

    assert "2026-12 거래까지" in summary
    assert "2026년 여름" in summary and "가을" not in summary
    assert "2026-10-06" in summary
    assert timezone.localtime(latest.finished_at).strftime("%Y-%m-%d %H:%M") in summary


def test_failed_and_stuck_jobs(operator):
    _make_run("load_schools", "failed", 24, error="파일이 없습니다\n자세한 줄")
    _make_run("building_load", "failed", 24 * 31, error="오래된 실패")
    _make_run("safety_sync", "running", 9)
    _make_run("satellite_backfill", "running", 11)
    _make_run("unknown_job", "running", 2)

    summary = _summary(operator)

    assert "학교 적재" in summary and "파일이 없습니다" in summary
    assert "자세한 줄" not in summary and "오래된 실패" not in summary
    assert summary.count("끊긴 것으로 보임") == 2
    assert "최근 1년 범죄 발생 밀도 수집" in summary and "unknown_job" in summary
    assert "지난 위성 장면 채우기" not in summary


def test_enabled_schedules_and_cleanup_warning(operator):
    daily = CrontabSchedule.objects.create(minute="0", hour="4")
    PeriodicTask.objects.create(
        name="trade", crontab=daily,
        task="publicdata.tasks.trigger_trade_sync_for_enabled_regions",
    )
    cleanup = PeriodicTask.objects.create(
        name="cleanup", crontab=daily, task=CLEANUP_SCENE_COGS_TASK, enabled=False
    )

    summary = _summary(operator)
    assert "실거래 수집" in summary and "매일 04:00" in summary
    assert "위성 장면 파일 정리" not in summary and "errornote" not in summary

    cleanup.enabled = True
    cleanup.save()
    summary = _summary(operator)
    assert "위성 장면 파일 정리" in summary and "errornote" in summary


@pytest.mark.parametrize(
    ("fields", "expected"),
    [
        (dict(minute="0", hour="4"), "매일 04:00"),
        (dict(minute="30", hour="3", day_of_week="1"), "매주 월요일 03:30"),
        (dict(minute="0", hour="2", day_of_month="*/5"), "5일마다 02:00"),
        (
            dict(minute="0", hour="3", day_of_month="15", month_of_year="3,6,9,12"),
            "매년 3·6·9·12월 15일 03:00",
        ),
        (dict(minute="*/10", hour="*"), "*/10 * * * * (분 시 일 월 요일)"),
    ],
)
def test_crontab_is_described_in_korean(fields, expected):
    assert describe_schedule(PeriodicTask(crontab=CrontabSchedule(**fields))) == expected


def test_interval_is_described_in_korean():
    task = PeriodicTask(interval=IntervalSchedule(every=10, period="minutes"))

    assert describe_schedule(task) == "10분마다"


def test_recent_reports_and_links(operator):
    user = User.objects.create_user(email="minji.kim@example.com", password="correct-horse-battery")
    building = _make_building()

    def make(status, days_ago=0, **overrides):
        report = Report.objects.create(
            user=user, building=building, radius_m=500, report_type="template",
            input_snapshot={}, status=status, **overrides,
        )
        created = timezone.now() - timedelta(days=days_ago)
        Report.objects.filter(pk=report.pk).update(created_at=created)

    make("ready")
    make("failed", payload={"error": "응답이 오래 걸렸어요"})
    make("failed", payload={"error": "응답이 오래 걸렸어요"})
    make("failed", days_ago=8, payload={"error": "지난주 실패"})
    _make_run("trade_sync", "failed", 1)
    _make_run("building_load", "failed", 1)

    summary = _summary(operator)
    assert "실패 사유: 응답이 오래 걸렸어요" in summary and "지난주 실패" not in summary

    links = {
        name: html.unescape(url)
        for url, name in re.findall(r'<a href="([^"]+)">([^<]+)</a>', summary)
    }
    expected_counts = {"성공": 1, "실패": 2, "실거래 수집": 1, "건물 적재": 1, "건물": 1}
    for name, url in links.items():
        response = operator.get(url)
        assert response.status_code == 200, (name, url)
        if name in expected_counts:
            assert response.context["cl"].result_count == expected_counts[name], (name, url)
    assert set(expected_counts) <= set(links)


def test_summary_hides_what_staff_cannot_view(client):
    staff = User.objects.create_user(
        email="staff.choi@example.com", password="correct-horse-battery", is_staff=True
    )
    staff.user_permissions.add(Permission.objects.get(codename="view_trade"))
    client.force_login(staff)

    summary = _summary(client)

    assert "실거래" in summary
    for text in ("건물", "실패했거나", "예약 작업", "리포트"):
        assert text not in summary


def test_index_query_count_does_not_grow(operator, django_assert_max_num_queries):
    with django_assert_max_num_queries(25) as first:
        _summary(operator)
    for number in range(5):
        _make_run("trade_sync", "failed", number + 1)
        _make_run("safety_sync", "running", 24 + number)

    with django_assert_max_num_queries(len(first)):
        _summary(operator)


def test_job_names_in_run_list_and_filter(operator):
    _make_run("trade_sync", "succeeded", 1)
    _make_run("unknown_job", "succeeded", 1)
    url = reverse("admin:core_indexrun_changelist")

    content = operator.get(url).content.decode()
    assert "실거래 수집" in content and "unknown_job" in content

    filtered = operator.get(url, {"job": "trade_sync"})
    assert [run.job for run in filtered.context["cl"].result_list] == ["trade_sync"]
    assert job_display_name("unknown_job") == "unknown_job"


def _jobs_in_source():
    """소스의 tracked_job·tracked_run 호출에서 (작업, 잠금 초)를 모은다."""
    for path in Path(django_settings.BASE_DIR).rglob("*.py"):
        if "tests" in path.parts or path.name == "jobs.py":
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(node, ast.Call):
                continue
            if getattr(node.func, "id", None) not in ("tracked_job", "tracked_run"):
                continue
            keywords = {keyword.arg: keyword.value for keyword in node.keywords}
            job = node.args[0] if node.args else keywords["job_name"]
            name = job.value if isinstance(job, ast.Constant) else getattr(areas_command, job.id)
            ttl = keywords.get("lock_ttl_seconds")
            seconds = (
                eval(compile(ast.Expression(ttl), "ttl", "eval"), {"__builtins__": {}})
                if ttl else DEFAULT_LOCK_SECONDS
            )
            yield name, seconds


def test_job_table_matches_source():
    longest = {}
    for name, seconds in _jobs_in_source():
        longest[name] = max(seconds, longest.get(name, 0))

    assert {name: hours * 3600 for name, (_, hours) in JOBS.items()} == longest


def test_every_scheduled_task_has_korean_name():
    sources = Path(django_settings.BASE_DIR).glob("*/management/commands/seed_*_schedule.py")
    tasks = {
        task
        for path in sources
        for task in re.findall(r'"(\w+\.tasks\.\w+)"', path.read_text(encoding="utf-8"))
    }

    assert tasks and tasks <= set(TASK_NAMES)


@pytest.mark.parametrize("model", list(admin.site._registry), ids=lambda m: m.__name__)
def test_every_list_column_is_korean(model):
    request = RequestFactory().get("/")
    request.user = User(is_staff=True, is_superuser=True, is_active=True)
    model_admin = admin.site.get_model_admin(model)

    for name in model_admin.get_list_display(request):
        label = str(label_for_field(name, model, model_admin))
        assert re.search("[가-힣]", label), (name, label)
