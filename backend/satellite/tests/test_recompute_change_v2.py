import io

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from core.jobs import SkipJob
from satellite.composite import ALGO_VERSION
from satellite.models import RasterProduct

pytestmark = pytest.mark.django_db


def _make_published_ndvi(sido_code, year):
    from django.contrib.gis.geos import Polygon

    return RasterProduct.objects.create(
        region_code=sido_code, product_type="ndvi", year=year, season="summer",
        period_start=f"{year}-06-01", period_end=f"{year}-08-31",
        bbox=Polygon.from_bbox((127.0, 36.0, 127.5, 36.5)), cog_path="/tmp/fake_ndvi.tif",
        algo_version=ALGO_VERSION, scene_ids=[], is_published=True,
    )


def test_no_sido_and_no_enabled_region_raises():
    from core.models import ServiceArea

    # migration 0004가 "30"을 enabled=True로 시딩해 둔다 — 활성 지역이 하나도 없는
    # 상태를 만들려면 그걸 꺼야 한다(test_tasks.py의 같은 전제와 동일).
    ServiceArea.objects.filter(sido_code="30").update(enabled=False)

    with pytest.raises(CommandError):
        call_command("recompute_change_v2")


def test_skips_region_with_no_published_summer():
    out = io.StringIO()
    call_command("recompute_change_v2", "--sido", "30", stdout=out)
    assert "게시된 여름 ndvi가 없어" in out.getvalue()


def test_dry_run_by_default_does_not_execute(monkeypatch):
    _make_published_ndvi("30", 2026)
    calls = []
    monkeypatch.setattr(
        "satellite.management.commands.recompute_change_v2.run_change_analysis_v2",
        lambda *a: calls.append("change_analysis"),
    )

    out = io.StringIO()
    call_command("recompute_change_v2", "--sido", "30", stdout=out)

    assert calls == []
    assert "미리보기" in out.getvalue()
    assert "--apply" in out.getvalue()


def test_apply_runs_all_three_steps_in_order(monkeypatch):
    _make_published_ndvi("30", 2026)
    calls = []
    monkeypatch.setattr(
        "satellite.management.commands.recompute_change_v2.run_change_analysis_v2",
        lambda *a: calls.append("change_analysis"),
    )
    monkeypatch.setattr(
        "satellite.management.commands.recompute_change_v2.run_catalog_publish",
        lambda *a: (calls.append("catalog_publish"), {"published": 0, "rejected": 0})[1],
    )
    monkeypatch.setattr(
        "satellite.management.commands.recompute_change_v2.run_change_baseline",
        lambda *a: calls.append("change_baseline"),
    )

    out = io.StringIO()
    call_command("recompute_change_v2", "--sido", "30", "--apply", stdout=out)

    assert calls == ["change_analysis", "catalog_publish", "change_baseline"]


def test_apply_stops_after_change_analysis_skip_job(monkeypatch):
    _make_published_ndvi("30", 2026)
    calls = []

    def _raise_skip(*a):
        raise SkipJob("과거 산출물 전혀 없음")

    monkeypatch.setattr(
        "satellite.management.commands.recompute_change_v2.run_change_analysis_v2", _raise_skip
    )
    monkeypatch.setattr(
        "satellite.management.commands.recompute_change_v2.run_catalog_publish",
        lambda *a: calls.append("catalog_publish"),
    )
    monkeypatch.setattr(
        "satellite.management.commands.recompute_change_v2.run_change_baseline",
        lambda *a: calls.append("change_baseline"),
    )

    out = io.StringIO()
    call_command("recompute_change_v2", "--sido", "30", "--apply", stdout=out)

    assert calls == []  # change_analysis가 skipped면 뒤 단계로 안 넘어간다
    assert "skipped" in out.getvalue()


def test_explicit_year_overrides_latest():
    _make_published_ndvi("30", 2024)
    _make_published_ndvi("30", 2026)

    out = io.StringIO()
    call_command("recompute_change_v2", "--sido", "30", "--year", "2024", stdout=out)

    assert "2024년 여름" in out.getvalue()
