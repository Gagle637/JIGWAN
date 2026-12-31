import pytest
from django.core.management import call_command

from core.models import IndexRun
from publicdata.tests.test_school_loading import _setup

pytestmark = pytest.mark.django_db


def test_dry_run_leaves_index_run_skipped_with_dry_run_error(tmp_path, monkeypatch):
    """--dry-run은 아무것도 쓰지 않으므로 succeeded가 아니라 skipped로 남아야 실제 적재와
    구분된다(index_run만 보고는 succeeded가 진짜 적재인지 dry-run인지 알 수 없었던 문제)."""
    zone_zip, link_csv, location_csv = _setup(tmp_path, monkeypatch)

    call_command(
        "load_schools",
        "--dry-run",
        zone_zip=str(zone_zip),
        link_csv=str(link_csv),
        location_csv=str(location_csv),
    )

    run = IndexRun.objects.get(job="load_schools")
    assert run.status == IndexRun.Status.SKIPPED
    assert run.error == "dry-run"


def test_real_run_leaves_index_run_succeeded(tmp_path, monkeypatch):
    zone_zip, link_csv, location_csv = _setup(tmp_path, monkeypatch)

    call_command(
        "load_schools",
        zone_zip=str(zone_zip),
        link_csv=str(link_csv),
        location_csv=str(location_csv),
    )

    run = IndexRun.objects.get(job="load_schools")
    assert run.status == IndexRun.Status.SUCCEEDED
    assert run.error is None
