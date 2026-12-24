from datetime import date, timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from buildings.insight import _trades_window
from buildings.models import Building
from core.models import IndexRun
from publicdata.models import Trade

pytestmark = pytest.mark.django_db


def _shift_ym(base: date, months: int) -> str:
    """base가 속한 달에서 months만큼(음수면 과거로) 이동한 달의 'YYYY-MM'(테스트 전용 헬퍼)."""
    total = base.year * 12 + (base.month - 1) + months
    year, month0 = divmod(total, 12)
    return f"{year}-{month0 + 1:02d}"


def _square_wkt(lon, lat, size=0.001):
    return (
        f"POLYGON(({lon} {lat}, {lon + size} {lat}, "
        f"{lon + size} {lat + size}, {lon} {lat + size}, {lon} {lat}))"
    )


def _make_building(**overrides):
    defaults = dict(
        building_key="TB1",
        gis_bldg_id="TB1",
        pnu="3011010300101530003",
        bjd_code="3011010300",
        use_code="01000",
        use_name="공동주택",
        source_date="2026-10-06",
        geom=_square_wkt(127.385, 36.351),
    )
    defaults.update(overrides)
    return Building.objects.create(**defaults)


def _make_trade(**overrides):
    defaults = dict(
        sgg_code="30110",
        pnu="OTHER_PNU",
        house_type=Trade.HouseType.APARTMENT,
        deal_type=Trade.DealType.SALE,
        deal_ym="2026-09",
        area_m2=100.0,
        price=50000,  # 만원
        is_canceled=False,
        geom="SRID=4326;POINT(127.3851 36.3511)",  # 건물과 거의 같은 위치
    )
    defaults.update(overrides)
    return Trade.objects.create(**defaults)


def test_trades_house_type_unmapped():
    building = _make_building(use_name="종교시설")
    client = APIClient()
    response = client.get(f"/api/buildings/{building.id}/insight", {"radius": 500})

    body = response.json()
    assert body["trades"] is None
    reasons = {m["field"]: m["reason"] for m in body["missing"]}
    assert reasons["trades"] == "house_type_unmapped"


def test_trades_detached_not_implemented():
    building = _make_building(use_name="단독주택")
    client = APIClient()
    response = client.get(f"/api/buildings/{building.id}/insight", {"radius": 500})

    body = response.json()
    assert body["trades"] is None
    reasons = {m["field"]: m["reason"] for m in body["missing"]}
    assert reasons["trades"] == "detached_house_district_not_implemented"


def test_trades_aggregates_nearby_matched_sales():
    building = _make_building()
    _make_trade(price=50000, area_m2=100.0)  # 500만원/㎡
    _make_trade(price=60000, area_m2=100.0)  # 600만원/㎡

    client = APIClient()
    response = client.get(f"/api/buildings/{building.id}/insight", {"radius": 500})
    body = response.json()

    assert body["trades"] is not None
    assert body["trades"]["months"] == 24
    assert body["trades"]["count"] == 2
    monthly = body["trades"]["monthly"]
    assert len(monthly) == 1
    assert monthly[0]["ym"] == "2026-09"
    assert monthly[0]["median_price_per_m2"] == 550.0
    assert "trades" not in {m["field"] for m in body["missing"]}


def test_trades_excludes_far_away_sales():
    building = _make_building()
    _make_trade(geom="SRID=4326;POINT(127.5 36.5)")  # 수 km 떨어짐

    client = APIClient()
    response = client.get(f"/api/buildings/{building.id}/insight", {"radius": 500})
    body = response.json()

    assert body["trades"]["count"] == 0


def test_trades_excludes_unmatched_and_canceled_and_rent():
    building = _make_building()
    _make_trade(pnu=None)  # 매칭 실패
    _make_trade(is_canceled=True)  # 해제
    _make_trade(deal_type=Trade.DealType.RENT, deposit=10000, monthly_rent=0)  # 전월세(단가 집계 제외)

    client = APIClient()
    response = client.get(f"/api/buildings/{building.id}/insight", {"radius": 500})
    body = response.json()

    assert body["trades"]["count"] == 0


def test_trades_apartment_building_also_includes_row_house_when_unmatched_directly():
    building = _make_building(use_name="공동주택")  # 매칭된 거래 없음 -> 대분류 추정
    _make_trade(house_type=Trade.HouseType.ROW_HOUSE)

    client = APIClient()
    response = client.get(f"/api/buildings/{building.id}/insight", {"radius": 500})
    body = response.json()

    assert body["trades"]["count"] == 1


def test_trades_window_excludes_this_month_and_spans_24_months():
    from_ym, to_ym = _trades_window(date(2026, 12, 6))
    assert to_ym == "2026-11"
    assert from_ym == "2024-12"


def test_trades_window_year_boundary():
    from_ym, to_ym = _trades_window(date(2026, 1, 15))
    assert to_ym == "2025-12"
    assert from_ym == "2024-01"


def test_trades_excludes_this_month_includes_from_ym_excludes_month_before_from_ym():
    building = _make_building()
    today = timezone.localdate()
    from_ym, to_ym = _trades_window(today)
    this_month = _shift_ym(today, 0)
    month_before_from_ym = _shift_ym(today, -25)

    _make_trade(deal_ym=this_month, price=90000, area_m2=100.0)  # 이번 달 - 빠져야 함
    _make_trade(deal_ym=from_ym, price=50000, area_m2=100.0)  # 하한 경계 - 포함돼야 함
    _make_trade(deal_ym=month_before_from_ym, price=10000, area_m2=100.0)  # 하한 바로 전달 - 빠져야 함

    client = APIClient()
    response = client.get(f"/api/buildings/{building.id}/insight", {"radius": 500})
    body = response.json()
    trades = body["trades"]

    assert trades["from_ym"] == from_ym
    assert trades["to_ym"] == to_ym
    assert trades["count"] == 1
    assert [m["ym"] for m in trades["monthly"]] == [from_ym]


# ---- as_of.trade_synced_at(사용자 지시 2026-12-24, 12차 2번) — 매일 도는 trade_sync뿐
# 아니라 backfill_trades 관리 명령(job=trade_backfill)이 채운 실거래도 기준일에 반영돼야
# 한다. 112947에서 trade_backfill만 있고 trade_sync가 한 번도 없어 기준일이 null로
# 보이던 문제를 재현·확인한다. ----


def test_as_of_trade_synced_at_reflects_trade_sync_run():
    building = _make_building()
    finished = timezone.now() - timedelta(hours=1)
    IndexRun.objects.create(
        job="trade_sync",
        region_code="daejeon",
        status=IndexRun.Status.SUCCEEDED,
        finished_at=finished,
    )

    client = APIClient()
    body = client.get(f"/api/buildings/{building.id}/insight", {"radius": 500}).json()

    assert body["as_of"]["trade_synced_at"] == finished.isoformat()


def test_as_of_trade_synced_at_reflects_trade_backfill_run():
    """112947 재현 — trade_sync는 한 번도 없고 trade_backfill만 있는 지금 로컬 상황."""
    building = _make_building()
    finished = timezone.now() - timedelta(hours=1)
    IndexRun.objects.create(
        job="trade_backfill",
        region_code="daejeon",
        status=IndexRun.Status.SUCCEEDED,
        finished_at=finished,
    )

    client = APIClient()
    body = client.get(f"/api/buildings/{building.id}/insight", {"radius": 500}).json()

    assert body["as_of"]["trade_synced_at"] == finished.isoformat()


def test_as_of_trade_synced_at_uses_later_of_trade_sync_and_trade_backfill():
    building = _make_building()
    older = timezone.now() - timedelta(days=1)
    newer = timezone.now() - timedelta(hours=1)
    IndexRun.objects.create(
        job="trade_sync", region_code="daejeon", status=IndexRun.Status.SUCCEEDED, finished_at=older
    )
    IndexRun.objects.create(
        job="trade_backfill",
        region_code="daejeon",
        status=IndexRun.Status.SUCCEEDED,
        finished_at=newer,
    )

    client = APIClient()
    body = client.get(f"/api/buildings/{building.id}/insight", {"radius": 500}).json()

    assert body["as_of"]["trade_synced_at"] == newer.isoformat()


def test_as_of_trade_synced_at_ignores_failed_runs():
    building = _make_building()
    succeeded = timezone.now() - timedelta(days=1)
    failed_later = timezone.now() - timedelta(hours=1)
    IndexRun.objects.create(
        job="trade_backfill",
        region_code="daejeon",
        status=IndexRun.Status.SUCCEEDED,
        finished_at=succeeded,
    )
    IndexRun.objects.create(
        job="trade_sync",
        region_code="daejeon",
        status=IndexRun.Status.FAILED,
        finished_at=failed_later,
    )

    client = APIClient()
    body = client.get(f"/api/buildings/{building.id}/insight", {"radius": 500}).json()

    assert body["as_of"]["trade_synced_at"] == succeeded.isoformat()


def test_as_of_trade_synced_at_null_without_any_successful_run():
    building = _make_building()

    client = APIClient()
    body = client.get(f"/api/buildings/{building.id}/insight", {"radius": 500}).json()

    assert body["as_of"]["trade_synced_at"] is None
