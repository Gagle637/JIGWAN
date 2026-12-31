from datetime import date

import pytest
from django.core.cache import cache
from django.utils import timezone

from buildings.models import Building, Region
from core.models import IndexRun
from publicdata import trade_stats as trade_stats_module
from publicdata.models import Trade
from publicdata.trade_stats import (
    jeonse_ratio_by_area,
    judge_percentile_level,
    price_by_area_same_complex,
    region_apartment_percentiles,
)

pytestmark = pytest.mark.django_db

TODAY = date(2026, 12, 15)  # months_window(TODAY, 24) -> ("2024-12", "2026-11")


def _square_wkt(lon, lat, size=0.001):
    return (
        f"POLYGON(({lon} {lat}, {lon + size} {lat}, "
        f"{lon + size} {lat + size}, {lon} {lat + size}, {lon} {lat}))"
    )


def _region_multipolygon_wkt(lon, lat, size=0.01):
    maxx, maxy = lon + size, lat + size
    return (
        f"MULTIPOLYGON((({lon} {lat}, {maxx} {lat}, "
        f"{maxx} {maxy}, {lon} {maxy}, {lon} {lat})))"
    )


def _make_building(**overrides):
    pnu = overrides.get("pnu", "TESTPNU1")
    defaults = dict(
        building_key=f"TB-{pnu}",
        gis_bldg_id="TB1",
        pnu=pnu,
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
        pnu="TESTPNU1",
        house_type=Trade.HouseType.APARTMENT,
        deal_type=Trade.DealType.SALE,
        deal_ym="2026-10",
        area_m2=85.0,
        price=50000,
        is_canceled=False,
        contract_type=None,
    )
    defaults.update(overrides)
    return Trade.objects.create(**defaults)


def test_jeonse_ratio_excludes_renewal_blank_canceled_wolse_and_this_month():
    building = _make_building(pnu="PNU_A")
    for price in (50000, 51000, 52000):
        _make_trade(pnu="PNU_A", deal_type=Trade.DealType.SALE, price=price)
    for deposit in (30000, 31000, 32000):
        _make_trade(
            pnu="PNU_A",
            deal_type=Trade.DealType.RENT,
            monthly_rent=0,
            deposit=deposit,
            contract_type=Trade.ContractType.NEW,
        )
    _make_trade(  # 갱신 — 빠져야 함
        pnu="PNU_A", deal_type=Trade.DealType.RENT, monthly_rent=0, deposit=10000,
        contract_type=Trade.ContractType.RENEWAL,
    )
    _make_trade(  # 빈칸 — 빠져야 함
        pnu="PNU_A", deal_type=Trade.DealType.RENT, monthly_rent=0, deposit=10000,
        contract_type=None,
    )
    _make_trade(  # 월세 — 빠져야 함
        pnu="PNU_A", deal_type=Trade.DealType.RENT, monthly_rent=50, deposit=10000,
        contract_type=Trade.ContractType.NEW,
    )
    _make_trade(  # 해제 거래 — 빠져야 함
        pnu="PNU_A", deal_type=Trade.DealType.SALE, price=99999, is_canceled=True,
    )
    _make_trade(  # 이번 달 — 빠져야 함
        pnu="PNU_A", deal_type=Trade.DealType.SALE, price=1, deal_ym="2026-12",
    )

    result, reason = jeonse_ratio_by_area(building, today=TODAY)

    assert reason is None
    assert len(result["by_area"]) == 1
    area = result["by_area"][0]
    assert area["sale_count"] == 3
    assert area["jeonse_count"] == 3
    assert area["ratio_pct"] == round(31000 / 51000 * 100, 1)


def test_jeonse_ratio_requires_at_least_three_each():
    building = _make_building(pnu="PNU_B")
    for price in (50000, 51000):  # 2건 — 모자람
        _make_trade(pnu="PNU_B", deal_type=Trade.DealType.SALE, price=price, area_m2=60.0)
    for deposit in (30000, 31000):
        _make_trade(
            pnu="PNU_B", deal_type=Trade.DealType.RENT, monthly_rent=0, deposit=deposit,
            contract_type=Trade.ContractType.NEW, area_m2=60.0,
        )
    for price in (50000, 51000, 52000):  # 3건 — 충족
        _make_trade(pnu="PNU_B", deal_type=Trade.DealType.SALE, price=price, area_m2=70.0)
    for deposit in (30000, 31000, 32000):
        _make_trade(
            pnu="PNU_B", deal_type=Trade.DealType.RENT, monthly_rent=0, deposit=deposit,
            contract_type=Trade.ContractType.NEW, area_m2=70.0,
        )

    result, reason = jeonse_ratio_by_area(building, today=TODAY)

    assert reason is None
    assert [a["area_m2_rounded"] for a in result["by_area"]] == [70]


def test_jeonse_ratio_all_areas_insufficient_returns_reason():
    building = _make_building(pnu="PNU_C")
    _make_trade(pnu="PNU_C", deal_type=Trade.DealType.SALE, price=50000)
    _make_trade(
        pnu="PNU_C", deal_type=Trade.DealType.RENT, monthly_rent=0, deposit=30000,
        contract_type=Trade.ContractType.NEW,
    )

    result, reason = jeonse_ratio_by_area(building, today=TODAY)

    assert result is None
    assert reason == "insufficient_trades"


def test_judge_percentile_level_boundaries():
    assert judge_percentile_level(66.0, 66.0, 80.0) == "중간쯤"
    assert judge_percentile_level(80.0, 66.0, 80.0) == "중간쯤"
    assert judge_percentile_level(65.9, 66.0, 80.0) == "낮은 편"
    assert judge_percentile_level(80.1, 66.0, 80.0) == "높은 편"


def test_reason_code_detached_not_linkable():
    building = _make_building(pnu="PNU_D", use_name="단독주택")

    result, reason = jeonse_ratio_by_area(building, today=TODAY)
    assert result is None
    assert reason == "detached_not_linkable"

    result, reason = price_by_area_same_complex(building, today=TODAY)
    assert result is None
    assert reason == "detached_not_linkable"


def test_reason_code_housing_use_unconfirmed_for_office_building_with_no_trades():
    """업무시설 용도명은 백화점·일반 사무실도 포함한다 — 이 pnu에 매칭된 거래가 전혀
    없으면 '오피스텔'로 추정할 근거가 없다."""
    building = _make_building(pnu="PNU_E", use_name="업무시설")

    result, reason = jeonse_ratio_by_area(building, today=TODAY)
    assert result is None
    assert reason == "housing_use_unconfirmed"


def test_reason_code_insufficient_trades_for_officetel_with_one_matched_trade():
    """매칭된 거래가 1건이라도 있으면 실제 오피스텔로 확인된 것이라 insufficient_trades다."""
    building = _make_building(pnu="PNU_F", use_name="업무시설")
    _make_trade(pnu="PNU_F", house_type=Trade.HouseType.OFFICETEL, deal_type=Trade.DealType.SALE)

    result, reason = jeonse_ratio_by_area(building, today=TODAY)
    assert result is None
    assert reason == "insufficient_trades"


def test_reason_code_housing_use_unconfirmed_for_neighborhood_facility():
    building = _make_building(pnu="PNU_G", use_name="근린생활시설")

    result, reason = jeonse_ratio_by_area(building, today=TODAY)
    assert result is None
    assert reason == "housing_use_unconfirmed"


def _make_apartment_group(pnu, sgg_code, area_m2, sale_prices, jeonse_deposits, deal_ym="2026-10"):
    for price in sale_prices:
        _make_trade(
            pnu=pnu, sgg_code=sgg_code, deal_type=Trade.DealType.SALE, price=price,
            area_m2=area_m2, deal_ym=deal_ym,
        )
    for deposit in jeonse_deposits:
        _make_trade(
            pnu=pnu, sgg_code=sgg_code, deal_type=Trade.DealType.RENT, monthly_rent=0,
            deposit=deposit, contract_type=Trade.ContractType.NEW, area_m2=area_m2, deal_ym=deal_ym,
        )


def test_region_apartment_percentiles_not_apartment_returns_reason():
    building = _make_building(pnu="PNU_H", use_name="단독주택")
    result, reason = region_apartment_percentiles(building, today=TODAY)
    assert result is None
    assert reason == "not_apartment"


def test_region_apartment_percentiles_excludes_other_sido(monkeypatch):
    cache.clear()
    monkeypatch.setattr(trade_stats_module, "REGION_SAMPLE_MIN", 1)
    Region.objects.create(
        region_code="30110", level="sigungu", name="대전 가구", geom=_region_multipolygon_wkt(127.0, 36.0)
    )
    _make_apartment_group("PNU_SAME_SIDO", "30110", 85.0, (50000, 51000, 52000), (30000, 31000, 32000))
    # 다른 시도(99) — 섞이면 안 된다.
    _make_apartment_group("PNU_OTHER_SIDO", "99110", 85.0, (90000, 91000, 92000), (10000, 11000, 12000))

    building = _make_building(pnu="PNU_SAME_SIDO", building_key="B2", use_name="공동주택")
    result, reason = region_apartment_percentiles(building, today=TODAY)

    assert reason is None
    assert result["sample_size"] == 1


def test_region_apartment_percentiles_sample_too_small_by_default():
    cache.clear()
    Region.objects.create(
        region_code="30110", level="sigungu", name="대전 가구", geom=_region_multipolygon_wkt(127.0, 36.0)
    )
    _make_apartment_group("PNU_I", "30110", 85.0, (50000, 51000, 52000), (30000, 31000, 32000))
    building = _make_building(pnu="PNU_I", use_name="공동주택")

    result, reason = region_apartment_percentiles(building, today=TODAY)

    assert result is None
    assert reason == "region_sample_too_small"


def test_region_apartment_percentiles_missing_region_returns_reason():
    cache.clear()
    building = _make_building(pnu="PNU_J", use_name="공동주택", bjd_code="9900000000")
    result, reason = region_apartment_percentiles(building, today=TODAY)
    assert result is None
    assert reason == "region_not_found"


def test_region_apartment_percentiles_caches_and_invalidates(monkeypatch):
    cache.clear()
    monkeypatch.setattr(trade_stats_module, "REGION_SAMPLE_MIN", 1)
    Region.objects.create(
        region_code="30110", level="sigungu", name="대전 가구", geom=_region_multipolygon_wkt(127.0, 36.0)
    )
    _make_apartment_group("PNU_K", "30110", 85.0, (50000, 51000, 52000), (30000, 31000, 32000))
    building = _make_building(pnu="PNU_K", use_name="공동주택")

    calls = []
    original = trade_stats_module._compute_region_apartment_percentiles

    def spy(*args, **kwargs):
        calls.append(1)
        return original(*args, **kwargs)

    monkeypatch.setattr(trade_stats_module, "_compute_region_apartment_percentiles", spy)

    region_apartment_percentiles(building, today=TODAY)
    region_apartment_percentiles(building, today=TODAY)  # 캐시 — 다시 계산 안 함
    assert len(calls) == 1

    IndexRun.objects.create(
        job="trade_sync", region_code="30", status=IndexRun.Status.SUCCEEDED,
        finished_at=timezone.now(),
    )
    region_apartment_percentiles(building, today=TODAY)  # trade_synced_at 바뀜 — 다시 계산
    assert len(calls) == 2

    region_apartment_percentiles(building, today=date(2027, 1, 15))  # 달이 바뀜 — 다시 계산
    assert len(calls) == 3
