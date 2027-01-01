"""배치 작업의 한국어 이름과 잠금 시간. 저장된 값(index_run.job)은 그대로 두고 화면에서만 쓴다.

잠금 시간은 각 작업의 lock_ttl_seconds와 같아야 한다(같은 작업을 여러 곳에서 부르면 가장
긴 값). test_admin_summary.py가 소스와 어긋나지 않는지 확인한다.
"""
from datetime import timedelta

DEFAULT_LOCK_HOURS = 1

# 작업: (한국어 이름, 잠금 시간)
JOBS = {
    "trade_sync": ("실거래 수집", 1),
    "trade_backfill": ("지난 실거래 채우기", 6),
    "satellite_collect": ("위성 장면 수집", 6),
    "satellite_backfill": ("지난 위성 장면 채우기", 12),
    "season_composite": ("계절 합성", 4),
    "change_analysis": ("개발 징후 분석", 2),
    "change_baseline": ("개발 징후 분포 계산", 1),
    "region_stat": ("지역 평균 녹지율 계산", 1),
    "catalog_publish": ("위성 결과 게시", 1),
    "safety_sync": ("최근 1년 범죄 발생 밀도 수집", 8),
    "building_load": ("건물 적재", 1),
    "load_regions": ("행정경계 적재", 1),
    "load_schools": ("학교 적재", 0.5),
    "areas_sync_boundary": ("지역 추가: 행정경계", 0.5),
    "areas_sync_buildings": ("지역 추가: 건물", 1),
    "areas_sync_trades": ("지역 추가: 실거래", 6),
    "areas_sync_satellite": ("지역 추가: 위성", 12),
    "areas_sync_crime": ("지역 추가: 최근 1년 범죄 발생 밀도", 8),
    "cleanup_index_runs": ("오래된 실행 기록 정리", 1),
    "cleanup_scene_cogs": ("위성 장면 파일 정리", 1),
    "flush_expired_refresh_tokens": ("만료된 로그인 기록 정리", 1),
    "healthcheck_ping": ("동작 확인", 1),
}

CLEANUP_SCENE_COGS_TASK = "satellite.tasks.cleanup_scene_cogs_task"

# 예약 작업(Celery task 경로)의 이름
TASK_NAMES = {
    "publicdata.tasks.trigger_trade_sync_for_enabled_regions": JOBS["trade_sync"][0],
    "satellite.tasks.trigger_satellite_collect_for_enabled_regions": JOBS["satellite_collect"][0],
    "satellite.tasks.trigger_season_chain_for_last_season": "계절 합성과 개발 징후 분석",
    "crime.tasks.trigger_safety_sync_for_enabled_regions": JOBS["safety_sync"][0],
    "core.tasks.healthcheck_ping": JOBS["healthcheck_ping"][0],
    "core.tasks.cleanup_index_runs_task": JOBS["cleanup_index_runs"][0],
    CLEANUP_SCENE_COGS_TASK: JOBS["cleanup_scene_cogs"][0],
    "accounts.tasks.flush_expired_refresh_tokens_task": JOBS["flush_expired_refresh_tokens"][0],
    "celery.backend_cleanup": "작업 결과 정리",
}


def job_display_name(job: str) -> str:
    return JOBS[job][0] if job in JOBS else job


def lock_duration(job: str) -> timedelta:
    return timedelta(hours=JOBS[job][1] if job in JOBS else DEFAULT_LOCK_HOURS)
