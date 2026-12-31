import pytest

from core.jobs import SkipJob
from satellite.season_chain import run_season_chain_sync

pytestmark = pytest.mark.django_db


def _patch_all_ok(monkeypatch, calls):
    monkeypatch.setattr(
        "satellite.season_chain.run_season_composite",
        lambda *a: calls.append("season_composite"),
    )
    monkeypatch.setattr(
        "satellite.season_chain.run_change_analysis_v2",
        lambda *a: (calls.append("change_analysis"), {"areas": 0, "skipped_offsets": []})[1],
    )
    monkeypatch.setattr(
        "satellite.season_chain.run_region_stat", lambda *a: calls.append("region_stat")
    )
    monkeypatch.setattr(
        "satellite.season_chain.run_catalog_publish",
        lambda *a: (calls.append("catalog_publish"), {"published": 0, "rejected": 0})[1],
    )
    monkeypatch.setattr(
        "satellite.season_chain.run_change_baseline", lambda *a: calls.append("change_baseline")
    )


def test_steps_run_in_order_change_baseline_after_catalog_publish(monkeypatch):
    """change_baseline은 change_analysis와 같은 group이 아니라 catalog_publish 다음
    순서로 돈다 — 실행 순서로 확인한다."""
    calls = []
    _patch_all_ok(monkeypatch, calls)

    result = run_season_chain_sync(2026, "summer", "30")

    assert calls == [
        "season_composite",
        "change_analysis",
        "region_stat",
        "catalog_publish",
        "change_baseline",
    ]
    assert result == {
        "season_composite": "ok",
        "change_analysis": "ok",
        "region_stat": "ok",
        "catalog_publish": "ok",
        "catalog_summary": {"published": 0, "rejected": 0},
        "change_baseline": "ok",
    }


def test_change_analysis_skip_job_recorded_as_skipped_but_chain_continues(monkeypatch):
    """season이 여름이 아니면 run_change_analysis_v2가 SkipJob을 낸다 — change_analysis만
    skipped로 기록되고, 뒤의 독립 단계(region_stat·catalog_publish·change_baseline)는 계속
    실행돼야 한다."""
    calls = []
    _patch_all_ok(monkeypatch, calls)

    def _raise_skip(*a):
        raise SkipJob("spring — 변화 계산(v2)은 여름 계절에서만 돈다")

    monkeypatch.setattr("satellite.season_chain.run_change_analysis_v2", _raise_skip)

    result = run_season_chain_sync(2026, "spring", "30")

    assert result["change_analysis"] == "skipped"
    assert calls == ["season_composite", "region_stat", "catalog_publish", "change_baseline"]


def test_change_analysis_partial_periods_records_skipped_offsets_note(monkeypatch):
    calls = []
    _patch_all_ok(monkeypatch, calls)
    monkeypatch.setattr(
        "satellite.season_chain.run_change_analysis_v2",
        lambda *a: {"areas": 2, "skipped_offsets": ["2y", "3y"]},
    )

    from core.models import IndexRun

    result = run_season_chain_sync(2026, "summer", "30")

    assert result["change_analysis"] == "ok"
    run = IndexRun.objects.get(job="change_analysis", region_code="30:2026:summer")
    assert "2y" in run.error and "3y" in run.error


def test_change_baseline_skip_job_recorded_as_skipped(monkeypatch):
    calls = []
    _patch_all_ok(monkeypatch, calls)

    def _raise_skip(*a):
        raise SkipJob("30 — 게시된 change_mask(v2)가 아직 없음")

    monkeypatch.setattr("satellite.season_chain.run_change_baseline", _raise_skip)

    result = run_season_chain_sync(2026, "summer", "30")

    assert result["change_baseline"] == "skipped"
    assert result["catalog_publish"] == "ok"  # 앞 단계는 영향 없음
