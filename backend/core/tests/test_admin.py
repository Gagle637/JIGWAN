import pytest
from django.contrib import admin
from django.contrib.admin.helpers import ACTION_CHECKBOX_NAME
from django.contrib.auth.models import Permission
from django.test import RequestFactory
from django.urls import reverse
from django.utils import timezone
from django_celery_beat.models import IntervalSchedule, PeriodicTask
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

from accounts.models import User
from buildings.models import Building, Region
from core.models import IndexRun, ServiceArea
from crime.models import CrimeFetchProgress, CrimeSegment
from favorites.models import FavoriteFolder, UserBuilding
from publicdata.models import School, SchoolZone, Trade
from reports.models import Report
from satellite.models import (
    ChangeActivityBaseline,
    ChangeArea,
    RasterProduct,
    RegionStat,
    SatelliteScene,
)

pytestmark = pytest.mark.django_db

READ_ONLY_MODELS = [
    Building, Region, Trade, School, SchoolZone, CrimeSegment, CrimeFetchProgress,
    SatelliteScene, RasterProduct, ChangeArea, RegionStat, ChangeActivityBaseline, IndexRun,
]
DELETE_ONLY_MODELS = [Report, UserBuilding, FavoriteFolder]

SQUARE = "((127.385 36.351, 127.386 36.351, 127.386 36.352, 127.385 36.352, 127.385 36.351))"
POLYGON = f"POLYGON{SQUARE}"
MULTIPOLYGON = f"MULTIPOLYGON({SQUARE})"
RAW_COORDINATE = "127.385 36.351"


def _url(model, page, *args):
    opts = model._meta
    return reverse(f"admin:{opts.app_label}_{opts.model_name}_{page}", args=args)


def _make_building(key="ADM1", **overrides):
    defaults = dict(
        building_key=key, gis_bldg_id=key, pnu="3011010300101530080", bjd_code="3011010300",
        source_date="2026-10-06", geom=POLYGON,
    )
    return Building.objects.create(**{**defaults, **overrides})


def _make_row(model):
    if model is Building:
        return _make_building()
    if model in (Region, RegionStat, ChangeActivityBaseline):
        region = Region.objects.create(
            region_code="30", level="sido", name="대전광역시", geom=MULTIPOLYGON
        )
        if model is Region:
            return region
    if model in (RasterProduct, ChangeArea, RegionStat, ChangeActivityBaseline):
        product = RasterProduct.objects.create(
            region_code="30", product_type="ndvi", year=2026, season="summer",
            period_start="2026-06-01", period_end="2026-08-31", bbox=POLYGON,
            cog_path="fake.tif", algo_version="v1", scene_ids=[],
        )
        if model is RasterProduct:
            return product
    if model is ChangeArea:
        return ChangeArea.objects.create(
            product=product, period="1y", area_m2=100, delta_ndvi=-0.3, geom=MULTIPOLYGON
        )
    if model is RegionStat:
        return RegionStat.objects.create(region=region, product=product, green_ratio=0.4)
    if model is ChangeActivityBaseline:
        return ChangeActivityBaseline.objects.create(
            region=region, product=product, radius_m=500, sample_count=10, pct_zero=0.5,
            p25_area_m2=0, p50_area_m2=0, p67_area_m2=0, p75_area_m2=1, p90_area_m2=2,
            computed_at=timezone.now(),
        )
    rows = {
        Trade: dict(
            sgg_code="30110", house_type="apartment", deal_type="sale", deal_ym="2026-12",
            geom="POINT(127.385 36.351)",
        ),
        School: dict(
            school_id="S1", name="한밭초등학교", level="elementary", geom="POINT(127.385 36.351)"
        ),
        SchoolZone: dict(zone_id="Z1", name="한밭초 통학구역", geom=MULTIPOLYGON),
        CrimeSegment: dict(
            objt_id="C1", grad=3, data_period="2025-01/2025-12", geom=MULTIPOLYGON
        ),
        CrimeFetchProgress: dict(region_code="30", cell_id="cell-1"),
        SatelliteScene: dict(
            region_code="30", scene_id="S2A", sensed_at=timezone.now(), mgrs_tile="52SCF",
            cloud_pct=1, processing_baseline="N0512", status="ready",
        ),
        IndexRun: dict(job="trade_sync", region_code="30", status="succeeded"),
    }
    return model.objects.create(**rows[model])


def _make_member(email, key):
    """폴더 안 폴더와 그 안의 건물까지 가진 회원 — PROTECT 때문에 기본 삭제가 막히는 모양."""
    member = User.objects.create_user(email=email, password="correct-horse-battery")
    building = _make_building(key)
    parent = FavoriteFolder.objects.create(user=member, name="부모")
    child = FavoriteFolder.objects.create(user=member, parent=parent, name="자식")
    mark = UserBuilding.objects.create(
        user=member, building=building, folder=child, memo="비밀 메모 내용"
    )
    report = Report.objects.create(
        user=member, building=building, radius_m=500, report_type="template", input_snapshot={}
    )
    return member, {UserBuilding: mark, FavoriteFolder: child, Report: report}


@pytest.fixture
def superuser():
    return User.objects.create_superuser(
        email="operator@example.com", password="correct-horse-battery"
    )


@pytest.fixture
def operator(client, superuser):
    client.force_login(superuser)
    return client


@pytest.mark.parametrize("model", READ_ONLY_MODELS, ids=lambda m: m.__name__)
def test_read_only_models_block_add_change_delete(operator, model):
    row = _make_row(model)

    assert operator.get(_url(model, "changelist")).status_code == 200
    detail = operator.get(_url(model, "change", row.pk))
    assert detail.status_code == 200
    assert RAW_COORDINATE not in detail.content.decode()

    assert operator.get(_url(model, "add")).status_code == 403
    assert operator.post(_url(model, "change", row.pk), {}).status_code == 403
    assert operator.post(_url(model, "delete", row.pk), {"post": "yes"}).status_code == 403
    operator.post(
        _url(model, "changelist"),
        {"action": "delete_selected", ACTION_CHECKBOX_NAME: [row.pk], "post": "yes"},
    )
    assert model.objects.filter(pk=row.pk).exists()


def test_geometry_is_shown_as_summary(operator):
    building = _make_building()

    content = operator.get(_url(Building, "change", building.pk)).content.decode()

    assert "Polygon, 점 5개" in content


@pytest.mark.parametrize("model", DELETE_ONLY_MODELS, ids=lambda m: m.__name__)
def test_member_data_can_only_be_viewed_and_deleted(operator, model):
    _, rows = _make_member("minji.kim@example.com", "ADM1")
    _make_building("OTHER-BUILDING")
    row = rows[model]
    if model is FavoriteFolder:
        rows[UserBuilding].delete()

    detail = operator.get(_url(model, "change", row.pk))
    content = detail.content.decode()
    assert detail.status_code == 200
    assert "OTHER-BUILDING" not in content
    assert "<select" not in content
    assert "비밀 메모 내용" not in content
    assert "비밀 메모 내용" not in operator.get(_url(model, "changelist")).content.decode()

    assert operator.get(_url(model, "add")).status_code == 403
    assert operator.post(_url(model, "change", row.pk), {}).status_code == 403
    assert operator.post(_url(model, "delete", row.pk), {"post": "yes"}).status_code == 302
    assert not model.objects.filter(pk=row.pk).exists()


def test_delete_one_member_with_nested_folders(operator):
    member, _ = _make_member("minji.kim@example.com", "ADM1")
    url = _url(User, "delete", member.pk)

    confirm = operator.get(url)
    assert confirm.status_code == 200
    assert not confirm.context["protected"]
    assert not confirm.context["perms_lacking"]
    assert 'name="post"' in confirm.content.decode()

    assert operator.post(url, {"post": "yes"}).status_code == 302
    assert not User.objects.filter(pk=member.pk).exists()
    assert not FavoriteFolder.objects.exists()
    assert not UserBuilding.objects.exists()
    assert not Report.objects.exists()
    assert Building.objects.count() == 1


def test_delete_selected_members_keeps_others(operator):
    first, _ = _make_member("minji.kim@example.com", "ADM1")
    second, _ = _make_member("jh.park@example.com", "ADM2")
    kept, kept_rows = _make_member("sora.lee@example.com", "ADM3")
    data = {"action": "delete_selected", ACTION_CHECKBOX_NAME: [first.pk, second.pk]}

    confirm = operator.post(_url(User, "changelist"), data)
    assert confirm.status_code == 200
    assert not confirm.context["protected"]
    assert not confirm.context["perms_lacking"]

    done = operator.post(_url(User, "changelist"), {**data, "post": "yes"})
    assert done.status_code == 302
    assert not User.objects.filter(pk__in=[first.pk, second.pk]).exists()
    assert User.objects.filter(pk=kept.pk).exists()
    for model, row in kept_rows.items():
        assert list(model.objects.filter(pk=row.pk)) == [row]
    assert Building.objects.count() == 3


def test_member_delete_is_blocked_when_another_member_uses_the_folder(operator):
    member, rows = _make_member("minji.kim@example.com", "ADM1")
    other = User.objects.create_user(email="jh.park@example.com", password="correct-horse-battery")
    UserBuilding.objects.create(
        user=other, building=rows[UserBuilding].building, folder=rows[FavoriteFolder]
    )

    confirm = operator.get(_url(User, "delete", member.pk))

    assert confirm.context["protected"]
    operator.post(_url(User, "delete", member.pk), {"post": "yes"})
    assert User.objects.filter(pk=member.pk).exists()


def test_member_delete_needs_permission_for_related_data(client):
    member, _ = _make_member("minji.kim@example.com", "ADM1")
    staff = User.objects.create_user(
        email="staff.choi@example.com", password="correct-horse-battery", is_staff=True
    )
    staff.user_permissions.add(
        *Permission.objects.filter(codename__in=["view_user", "delete_user"])
    )
    client.force_login(staff)

    assert client.get(_url(User, "delete", member.pk)).context["perms_lacking"]
    assert client.post(_url(User, "delete", member.pk), {"post": "yes"}).status_code == 403
    assert User.objects.filter(pk=member.pk).exists()


def test_token_models_are_not_in_admin():
    assert not admin.site.is_registered(OutstandingToken)
    assert not admin.site.is_registered(BlacklistedToken)


def test_periodic_task_has_no_run_action_but_can_be_edited(superuser):
    request = RequestFactory().get("/")
    request.user = superuser
    task_admin = admin.site.get_model_admin(PeriodicTask)

    actions = task_admin.get_actions(request)

    assert "run_tasks" not in actions
    assert {"enable_tasks", "disable_tasks", "toggle_tasks"} <= set(actions)
    assert task_admin.has_change_permission(request)


def test_periodic_task_pages_open(operator):
    schedule = IntervalSchedule.objects.create(every=1, period="days")
    task = PeriodicTask.objects.create(name="t", task="core.tasks.x", interval=schedule)

    assert operator.get(_url(PeriodicTask, "changelist")).status_code == 200
    assert operator.get(_url(PeriodicTask, "change", task.pk)).status_code == 200


def test_service_area_only_enabled_can_change(operator):
    Region.objects.create(region_code="36", level="sido", name="세종", geom=MULTIPOLYGON)
    area = ServiceArea.objects.create(sido_code="36", name="세종", enabled=False, grid={"w": 1})
    url = _url(ServiceArea, "change", area.pk)

    response = operator.post(url, {"enabled": "on", "name": "바꾼 이름", "bbox_minx": "1"})

    assert response.status_code == 302
    area.refresh_from_db()
    assert (area.enabled, area.name, area.bbox_minx) == (True, "세종", None)
    assert operator.get(_url(ServiceArea, "add")).status_code == 403
    assert operator.post(_url(ServiceArea, "delete", area.pk), {"post": "yes"}).status_code == 403


def test_service_area_without_grid_cannot_be_enabled(operator):
    area = ServiceArea.objects.create(sido_code="36", name="세종", enabled=False)

    response = operator.post(_url(ServiceArea, "change", area.pk), {"enabled": "on"})

    assert response.status_code == 200
    assert "경계·격자가 아직 없습니다" in response.content.decode()
    area.refresh_from_db()
    assert area.enabled is False
