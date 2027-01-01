"""관리자 첫 화면의 요약. 큰 표를 세지 않고, Redis 없이도 열려야 한다."""
from dataclasses import dataclass
from datetime import timedelta
from urllib.parse import urlencode

from django.core.cache import caches
from django.db.models import Count, Max
from django.db.models.fields.json import KeyTextTransform
from django.urls import reverse
from django.utils import timezone
from django.utils.text import Truncator
from django_celery_beat.models import PeriodicTask

from buildings.models import Building
from crime.models import CrimeSegment
from publicdata.models import School, Trade
from reports.models import Report
from satellite.models import RasterProduct

from .job_names import CLEANUP_SCENE_COGS_TASK, TASK_NAMES, job_display_name, lock_duration
from .models import IndexRun

FAILED_JOB_DAYS = 30
REPORT_DAYS = 7
MAX_JOB_ROWS = 20
ERROR_PREVIEW_CHARS = 100
WEEKDAYS = "일월화수목금토일"

# Redis(기본 캐시)가 꺼져도 첫 화면이 열리도록 프로세스 메모리에 둔다.
BASE_DATE_CACHE = "local"
BASE_DATE_CACHE_KEY = "admin_summary:base_dates"
BASE_DATE_CACHE_SECONDS = 600

COLLECT_JOBS = {
    Trade: ("trade_sync", "trade_backfill", "areas_sync_trades"),
    RasterProduct: (
        "satellite_collect", "satellite_backfill", "season_composite", "areas_sync_satellite",
    ),
    CrimeSegment: ("safety_sync", "areas_sync_crime"),
    Building: ("building_load", "areas_sync_buildings"),
    School: ("load_schools",),
}


@dataclass
class DataRow:
    name: str
    base_date: str
    collected_at: object
    url: str


@dataclass
class JobRow:
    name: str
    region_code: str
    state: str
    at: object
    detail: str
    url: str


@dataclass
class ScheduleRow:
    name: str
    schedule: str
    last_run_at: object
    url: str
    deletes_files: bool


@dataclass
class CountRow:
    name: str
    count: int
    url: str


def _list_url(model, **params) -> str:
    opts = model._meta
    url = reverse(f"admin:{opts.app_label}_{opts.model_name}_changelist")
    return f"{url}?{urlencode(params)}" if params else url


def _max_value(model, field):
    return model.objects.aggregate(value=Max(field))["value"]


def _base_dates() -> dict:
    cache = caches[BASE_DATE_CACHE]
    dates = cache.get(BASE_DATE_CACHE_KEY)
    if dates is None:
        product = (
            RasterProduct.objects.filter(is_published=True)
            .order_by("-period_start")
            .only("year", "season")
            .first()
        )
        dates = {
            "trade": _max_value(Trade, "deal_ym"),
            "satellite": (
                (product.year, product.season, product.get_season_display()) if product else None
            ),
            "crime": _max_value(CrimeSegment, "data_period"),
            "building": _max_value(Building, "source_date"),
            "school": _max_value(School, "source_date"),
        }
        cache.set(BASE_DATE_CACHE_KEY, dates, BASE_DATE_CACHE_SECONDS)
    return dates


def data_rows(can_view) -> list[DataRow]:
    dates = _base_dates()
    finished = dict(
        IndexRun.objects.filter(
            status=IndexRun.Status.SUCCEEDED,
            job__in=[job for jobs in COLLECT_JOBS.values() for job in jobs],
        )
        .values_list("job")
        .annotate(last=Max("finished_at"))
    )
    satellite = dates["satellite"]
    satellite_params = (
        {"year__exact": satellite[0], "season__exact": satellite[1]} if satellite else {}
    )
    rows = [
        (Trade, "실거래", f"{dates['trade']} 거래까지" if dates["trade"] else None, {}),
        (
            RasterProduct, "위성",
            f"{satellite[0]}년 {satellite[2]}" if satellite else None, satellite_params,
        ),
        (CrimeSegment, "최근 1년 범죄 발생 밀도", dates["crime"], {}),
        (Building, "건물", dates["building"], {}),
        (School, "학교", dates["school"], {}),
    ]
    return [
        DataRow(
            name=name,
            base_date=str(base_date) if base_date else "데이터 없음",
            collected_at=max(
                (finished[job] for job in COLLECT_JOBS[model] if finished.get(job)), default=None
            ),
            url=_list_url(model, **params),
        )
        for model, name, base_date, params in rows
        if can_view(model)
    ]


def _first_line(text: str | None) -> str:
    lines = (text or "").strip().splitlines()
    return Truncator(lines[0]).chars(ERROR_PREVIEW_CHARS) if lines else ""


def job_rows(now) -> list[JobRow]:
    """최근 실패와, 잠금 시간을 넘겨 running으로 남은 기록. 잠금이 풀린 뒤에는 같은 작업이
    또 시작될 수 있으므로 그때까지 끝나지 않은 기록은 끊긴 것으로 본다."""
    rows = [
        JobRow(
            name=job_display_name(run.job), region_code=run.region_code, state="끊긴 것으로 보임",
            at=run.started_at, detail="끝난 기록이 없습니다.",
            url=_list_url(IndexRun, job=run.job, status__exact=run.status),
        )
        for run in IndexRun.objects.filter(
            status=IndexRun.Status.RUNNING, started_at__isnull=False
        ).order_by("-started_at")
        if run.started_at + lock_duration(run.job) < now
    ]
    failed = IndexRun.objects.filter(
        status=IndexRun.Status.FAILED, finished_at__gte=now - timedelta(days=FAILED_JOB_DAYS)
    ).order_by("-finished_at")
    rows += [
        JobRow(
            name=job_display_name(run.job), region_code=run.region_code, state="실패",
            at=run.finished_at, detail=_first_line(run.error),
            url=_list_url(IndexRun, job=run.job, status__exact=run.status),
        )
        for run in failed[: MAX_JOB_ROWS + 1]
    ]
    return rows


def _time_text(crontab) -> str | None:
    if crontab.hour.isdigit() and crontab.minute.isdigit():
        return f"{int(crontab.hour):02d}:{int(crontab.minute):02d}"
    return None


def describe_schedule(task) -> str:
    crontab = task.crontab
    if crontab is None:
        if task.interval:
            units = {
                "days": "일", "hours": "시간", "minutes": "분", "seconds": "초",
                "microseconds": "마이크로초",
            }
            return f"{task.interval.every}{units[task.interval.period]}마다"
        return str(task.schedule)

    time = _time_text(crontab)
    month, day, weekday = crontab.month_of_year, crontab.day_of_month, crontab.day_of_week
    months = month.replace(" ", "").split(",")
    if time and weekday == "*":
        if (month, day) == ("*", "*"):
            return f"매일 {time}"
        if month == "*" and day.startswith("*/") and day[2:].isdigit():
            return f"{day[2:]}일마다 {time}"
        if month == "*" and day.isdigit():
            return f"매월 {day}일 {time}"
        if day.isdigit() and all(value.isdigit() for value in months):
            return f"매년 {'·'.join(months)}월 {day}일 {time}"
    if time and (month, day) == ("*", "*") and weekday.isdigit() and int(weekday) < len(WEEKDAYS):
        return f"매주 {WEEKDAYS[int(weekday)]}요일 {time}"
    return f"{crontab.minute} {crontab.hour} {day} {month} {weekday} (분 시 일 월 요일)"


def schedule_rows() -> list[ScheduleRow]:
    tasks = (
        PeriodicTask.objects.filter(enabled=True)
        .select_related("crontab", "interval", "clocked", "solar")
        .order_by("name")
    )
    rows = [
        ScheduleRow(
            name=TASK_NAMES.get(task.task, task.name),
            schedule=describe_schedule(task),
            last_run_at=task.last_run_at,
            url=_list_url(PeriodicTask, q=task.name),
            deletes_files=task.task == CLEANUP_SCENE_COGS_TASK,
        )
        for task in tasks
    ]
    return sorted(rows, key=lambda row: not row.deletes_files)


def report_rows(now) -> list[CountRow]:
    since = now - timedelta(days=REPORT_DAYS)
    recent = Report.objects.filter(created_at__gte=since)
    counts = dict(recent.values_list("status").annotate(count=Count("id")))

    def row(name, status, count):
        url = _list_url(Report, status__exact=status, created_at__gte=since.isoformat())
        return CountRow(name=name, count=count, url=url)

    ready, failed = Report.Status.READY, Report.Status.FAILED
    reasons = (
        recent.filter(status=failed)
        .annotate(reason=KeyTextTransform("error", "payload"))
        .values_list("reason")
        .annotate(count=Count("id"))
        .order_by("-count", "reason")
    )
    return [
        row("성공", ready, counts.get(ready, 0)),
        row("실패", failed, counts.get(failed, 0)),
        *(row(f"실패 사유: {reason or '기록 없음'}", failed, count) for reason, count in reasons),
    ]


def build_summary(can_view) -> dict:
    """can_view(model)이 False인 데이터는 요약에도 넣지 않는다."""
    now = timezone.now()
    summary = {"data_rows": data_rows(can_view)}
    if can_view(IndexRun):
        rows = job_rows(now)
        summary.update(
            show_jobs=True, job_rows=rows[:MAX_JOB_ROWS], more_jobs=len(rows) > MAX_JOB_ROWS,
            failed_job_days=FAILED_JOB_DAYS, jobs_url=_list_url(IndexRun),
        )
    if can_view(PeriodicTask):
        rows = schedule_rows()
        summary.update(
            show_schedules=True, schedule_rows=rows,
            cleanup_enabled=any(row.deletes_files for row in rows),
        )
    if can_view(Report):
        summary.update(show_reports=True, report_rows=report_rows(now), report_days=REPORT_DAYS)
    return summary
