import pytest

import publicdata.sync as sync_module
from core.models import IndexRun
from publicdata.models import Trade
from publicdata.sync import (
    aggregate_dry_run_by_type,
    current_and_previous_month,
    dry_run_rent_contract_type_totals,
    dry_run_trades_for_months,
    dry_run_warnings,
    months_back,
    persist_batch,
    sync_trades_for_months,
)


def _row(**overrides):
    base = dict(
        house_type=Trade.HouseType.OFFICETEL,
        deal_type=Trade.DealType.SALE,
        sgg_code="30110",
        bjd_name="효동",
        jibun_raw="153-3",
        apt_seq=None,
        building_name="테스트빌딩",
        area_m2=50.0,
        price=10000,
        deposit=None,
        monthly_rent=None,
        deal_ym="2026-09",
        deal_day=1,
        is_canceled=False,
        canceled_at=None,
        floor=3,
        build_year=2010,
        pnu_hint=None,
        contract_type=None,
    )
    base.update(overrides)
    return base


@pytest.mark.django_db
def test_persist_batch_computes_match_rate_and_failures():
    rows = [
        _row(jibun_raw="153-3"),  # region 미적재 -> region_not_found
        _row(jibun_raw="2024-01-05"),  # 날짜로 둔갑한 지번 -> jibun_parse_failed
        _row(house_type=Trade.HouseType.DETACHED, jibun_raw=None),  # 매칭 대상 아님
    ]
    summary = persist_batch(rows)

    assert summary[Trade.HouseType.OFFICETEL]["total"] == 2
    assert summary[Trade.HouseType.OFFICETEL]["matched"] == 0
    assert summary[Trade.HouseType.OFFICETEL]["failed"] == {
        "region_not_found": 1,
        "jibun_parse_failed": 1,
    }
    assert summary[Trade.HouseType.DETACHED]["matched"] is None
    assert summary[Trade.HouseType.DETACHED]["match_rate_pct"] is None
    assert Trade.objects.count() == 3


@pytest.mark.django_db
def test_persist_batch_replaces_same_group_idempotently():
    rows = [_row(jibun_raw="153-3")]
    persist_batch(rows)
    assert (
        Trade.objects.filter(house_type=Trade.HouseType.OFFICETEL, deal_ym="2026-09").count() == 1
    )

    persist_batch(rows)  # 재실행 — 같은 (house_type,deal_type,sgg_code,deal_ym)은 교체되어야 함
    assert (
        Trade.objects.filter(house_type=Trade.HouseType.OFFICETEL, deal_ym="2026-09").count() == 1
    )


@pytest.mark.django_db
def test_persist_batch_stores_contract_type_per_row():
    rows = [
        _row(deal_type=Trade.DealType.RENT, floor=1, contract_type=Trade.ContractType.NEW),
        _row(deal_type=Trade.DealType.RENT, floor=2, contract_type=Trade.ContractType.RENEWAL),
        _row(deal_type=Trade.DealType.RENT, floor=3, contract_type=None),
        _row(deal_type=Trade.DealType.SALE, floor=4, contract_type=None),
    ]
    persist_batch(rows)

    assert Trade.objects.get(floor=1).contract_type == Trade.ContractType.NEW
    assert Trade.objects.get(floor=2).contract_type == Trade.ContractType.RENEWAL
    assert Trade.objects.get(floor=3).contract_type is None
    assert Trade.objects.get(floor=4).contract_type is None


@pytest.mark.django_db
def test_persist_batch_skips_rows_without_deal_ym():
    rows = [_row(deal_ym=None)]
    summary = persist_batch(rows)
    assert summary == {}
    assert Trade.objects.count() == 0


def test_sync_trades_for_months_requires_api_key(settings):
    settings.DATA_GO_KR_API_KEY = ""
    with pytest.raises(ValueError):
        sync_trades_for_months(["202609"], sido_code="30")


@pytest.mark.django_db
def test_sync_trades_for_months_collects_and_persists(monkeypatch, settings):
    settings.DATA_GO_KR_API_KEY = "fake-key"
    monkeypatch.setattr(sync_module, "get_sgg_codes", lambda sido_code: ["30110"])

    async def fake_collect_month(sgg_codes, deal_ymd, service_key):
        return [_row(deal_ym="2026-09")]

    monkeypatch.setattr("publicdata.sync.collect_month", fake_collect_month)

    overall = sync_trades_for_months(["202609"], sido_code="30")

    assert "202609" in overall
    assert Trade.objects.filter(deal_ym="2026-09").count() == 1


@pytest.mark.django_db
def test_sync_trades_for_months_uses_get_sgg_codes_for_the_given_sido(monkeypatch, settings):
    """SGG_CODES 고정 목록 대신 core.areas.get_sgg_codes(sido_code)로 대상 시군구를
    구해야 한다(다지역 지원 3단계) — 어떤 sido를 넘겼는지, 그 결과가 collect_month에
    그대로 전달되는지 확인한다."""
    settings.DATA_GO_KR_API_KEY = "fake-key"
    requested_sido = []
    monkeypatch.setattr(
        sync_module,
        "get_sgg_codes",
        lambda sido_code: requested_sido.append(sido_code) or ["99110", "99140"],
    )

    received_sgg_codes = []

    async def fake_collect_month(sgg_codes, deal_ymd, service_key):
        received_sgg_codes.append(sgg_codes)
        return []

    monkeypatch.setattr("publicdata.sync.collect_month", fake_collect_month)

    sync_trades_for_months(["202609"], sido_code="99")

    assert requested_sido == ["99"]
    assert received_sgg_codes == [["99110", "99140"]]


@pytest.mark.django_db
def test_sync_trades_for_months_stores_contract_type_values(monkeypatch, settings):
    """신규/갱신/빈칸이 섞인 응답을 저장한 뒤 건수가 아니라 행별 contract_type 값을 직접 확인한다."""
    settings.DATA_GO_KR_API_KEY = "fake-key"
    monkeypatch.setattr(sync_module, "get_sgg_codes", lambda sido_code: ["30110"])

    async def fake_collect_month(sgg_codes, deal_ymd, service_key):
        return [
            _row(deal_type=Trade.DealType.RENT, floor=1, contract_type=Trade.ContractType.NEW),
            _row(deal_type=Trade.DealType.RENT, floor=2, contract_type=Trade.ContractType.RENEWAL),
            _row(deal_type=Trade.DealType.RENT, floor=3, contract_type=None),
        ]

    monkeypatch.setattr("publicdata.sync.collect_month", fake_collect_month)

    sync_trades_for_months(["202609"], sido_code="30")

    assert Trade.objects.get(floor=1).contract_type == Trade.ContractType.NEW
    assert Trade.objects.get(floor=2).contract_type == Trade.ContractType.RENEWAL
    assert Trade.objects.get(floor=3).contract_type is None


@pytest.mark.django_db
def test_sync_trades_for_months_idempotent_with_contract_type(monkeypatch, settings):
    settings.DATA_GO_KR_API_KEY = "fake-key"
    monkeypatch.setattr(sync_module, "get_sgg_codes", lambda sido_code: ["30110"])

    async def fake_collect_month(sgg_codes, deal_ymd, service_key):
        return [
            _row(deal_type=Trade.DealType.RENT, floor=1, contract_type=Trade.ContractType.NEW),
            _row(deal_type=Trade.DealType.RENT, floor=2, contract_type=Trade.ContractType.RENEWAL),
        ]

    monkeypatch.setattr("publicdata.sync.collect_month", fake_collect_month)

    sync_trades_for_months(["202609"], sido_code="30")
    sync_trades_for_months(["202609"], sido_code="30")  # 재실행 — 같은 결과가 되어야 함

    assert Trade.objects.filter(deal_ym="2026-09", deal_type=Trade.DealType.RENT).count() == 2
    assert Trade.objects.get(floor=1).contract_type == Trade.ContractType.NEW
    assert Trade.objects.get(floor=2).contract_type == Trade.ContractType.RENEWAL


@pytest.mark.django_db
def test_dry_run_trades_for_months_writes_nothing(monkeypatch, settings):
    settings.DATA_GO_KR_API_KEY = "fake-key"
    monkeypatch.setattr(sync_module, "get_sgg_codes", lambda sido_code: ["30110"])

    async def fake_collect_month(sgg_codes, deal_ymd, service_key):
        return [_row(deal_ym="2026-09")]

    monkeypatch.setattr("publicdata.sync.collect_month", fake_collect_month)

    cell_stats_by_month = dry_run_trades_for_months(["202609"], sido_code="30")

    assert "202609" in cell_stats_by_month
    assert Trade.objects.count() == 0
    assert IndexRun.objects.count() == 0


@pytest.mark.django_db
def test_dry_run_warning_is_per_sgg_code(monkeypatch, settings):
    """경고는 구 단위로 판단해야 한다 — 다른 구가 충분히 받아도 이 구가 절반 미만이면 걸린다."""
    settings.DATA_GO_KR_API_KEY = "fake-key"
    monkeypatch.setattr(sync_module, "get_sgg_codes", lambda sido_code: ["30110", "30140"])

    for sgg in ("30110", "30140"):
        for i in range(10):
            Trade.objects.create(
                sgg_code=sgg,
                house_type=Trade.HouseType.OFFICETEL,
                deal_type=Trade.DealType.SALE,
                deal_ym="2026-09",
                floor=i,
            )

    async def fake_collect_month(sgg_codes, deal_ymd, service_key):
        rows = [_row(sgg_code="30110", floor=i) for i in range(10)]  # 충분
        rows += [_row(sgg_code="30140", floor=i) for i in range(2)]  # 절반 미만
        return rows

    monkeypatch.setattr("publicdata.sync.collect_month", fake_collect_month)

    cell_stats_by_month = dry_run_trades_for_months(["202609"], sido_code="30")
    warnings = dry_run_warnings(cell_stats_by_month)

    assert len(warnings) == 1
    assert warnings[0]["sgg_code"] == "30140"
    assert warnings[0]["stored"] == 10
    assert warnings[0]["new_count"] == 2


@pytest.mark.django_db
def test_dry_run_warning_includes_zero_new_count(monkeypatch, settings):
    settings.DATA_GO_KR_API_KEY = "fake-key"
    monkeypatch.setattr(sync_module, "get_sgg_codes", lambda sido_code: ["30110"])
    Trade.objects.create(
        sgg_code="30110",
        house_type=Trade.HouseType.DETACHED,
        deal_type=Trade.DealType.RENT,
        deal_ym="2026-09",
    )

    async def fake_collect_month(sgg_codes, deal_ymd, service_key):
        return []

    monkeypatch.setattr("publicdata.sync.collect_month", fake_collect_month)

    cell_stats_by_month = dry_run_trades_for_months(["202609"], sido_code="30")
    warnings = dry_run_warnings(cell_stats_by_month)

    assert len(warnings) == 1
    assert warnings[0]["new_count"] == 0


@pytest.mark.django_db
def test_dry_run_rent_contract_type_totals_sums_across_sgg_and_month(monkeypatch, settings):
    settings.DATA_GO_KR_API_KEY = "fake-key"
    monkeypatch.setattr(sync_module, "get_sgg_codes", lambda sido_code: ["30110", "30140"])

    async def fake_collect_month(sgg_codes, deal_ymd, service_key):
        return [
            _row(
                sgg_code="30110",
                deal_type=Trade.DealType.RENT,
                floor=1,
                contract_type=Trade.ContractType.NEW,
            ),
            _row(
                sgg_code="30140",
                deal_type=Trade.DealType.RENT,
                floor=2,
                contract_type=Trade.ContractType.RENEWAL,
            ),
            _row(sgg_code="30110", deal_type=Trade.DealType.SALE, floor=3, contract_type=None),
        ]

    monkeypatch.setattr("publicdata.sync.collect_month", fake_collect_month)

    cell_stats_by_month = dry_run_trades_for_months(["202609"], sido_code="30")
    totals = dry_run_rent_contract_type_totals(cell_stats_by_month)

    assert totals == {"new": 1, "renewal": 1, "blank": 0}


@pytest.mark.django_db
def test_aggregate_dry_run_by_type_sums_across_sgg_codes(monkeypatch, settings):
    settings.DATA_GO_KR_API_KEY = "fake-key"
    monkeypatch.setattr(sync_module, "get_sgg_codes", lambda sido_code: ["30110", "30140"])

    async def fake_collect_month(sgg_codes, deal_ymd, service_key):
        return [
            _row(sgg_code="30110", deal_type=Trade.DealType.RENT, floor=1),
            _row(sgg_code="30140", deal_type=Trade.DealType.RENT, floor=2),
        ]

    monkeypatch.setattr("publicdata.sync.collect_month", fake_collect_month)

    cell_stats_by_month = dry_run_trades_for_months(["202609"], sido_code="30")
    by_type = aggregate_dry_run_by_type(cell_stats_by_month["202609"])

    assert by_type[(Trade.HouseType.OFFICETEL, Trade.DealType.RENT)]["new_count"] == 2


def test_current_and_previous_month_format():
    months = current_and_previous_month()
    assert len(months) == 2
    assert all(len(m) == 6 and m.isdigit() for m in months)


def test_months_back_count_and_order():
    months = months_back(3)
    assert len(months) == 3
    assert months == sorted(months, reverse=True)
