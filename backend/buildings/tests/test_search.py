import pytest

from buildings.models import Building
from buildings.search import (
    SEARCH_LIMIT,
    _PHASE1_SQL,
    _fetch_dicts,
    _nospace_lower,
    _split_words,
    _word_conditions,
    search_buildings,
)

pytestmark = pytest.mark.django_db


def _square_wkt(lon, lat, size=0.001):
    return (
        f"POLYGON(({lon} {lat}, {lon + size} {lat}, "
        f"{lon + size} {lat + size}, {lon} {lat + size}, {lon} {lat}))"
    )


_counter = [0]


def _make(**overrides):
    _counter[0] += 1
    key = f"B{_counter[0]}"
    defaults = dict(
        building_key=key, gis_bldg_id=key, pnu=f"{_counter[0]:019d}",
        bjd_code="3014011600", bjd_name="대전광역시 서구 둔산동", jibun=None,
        use_name=None, name=None, dong_name=None,
        source_date="2026-01-01", geom=_square_wkt(127.3 + _counter[0] * 0.002, 36.3),
    )
    defaults.update(overrides)
    return Building.objects.create(**defaults)


def _phase1_groups(q: str) -> list[dict]:
    words = _split_words(q)
    word_sql, word_params = _word_conditions(words, "p")
    params = {
        **word_params,
        "words_lower": [w.lower() for w in words],
        "nospace_query": _nospace_lower(q),
        "limit": SEARCH_LIMIT,
    }
    return _fetch_dicts(_PHASE1_SQL.format(word_conditions=word_sql), params)


def test_search_buildings_orders_by_similarity_score():
    Building.objects.create(
        building_key="EXACT", gis_bldg_id="EXACT", pnu="1" * 19,
        bjd_code="3011010300", bjd_name="대전광역시 동구 효동", jibun="153-3",
        source_date="2026-01-01", geom=_square_wkt(127.38, 36.35),
    )
    Building.objects.create(
        building_key="PARTIAL", gis_bldg_id="PARTIAL", pnu="2" * 19,
        bjd_code="3011010300", bjd_name="대전광역시 동구 효동", jibun="999-1",
        source_date="2026-01-01", geom=_square_wkt(127.39, 36.36),
    )

    results = search_buildings("효동 153-3")

    assert results[0]["address"] == "대전광역시 동구 효동 153-3"


def test_search_buildings_respects_limit():
    for i in range(5):
        Building.objects.create(
            building_key=f"L{i}", gis_bldg_id=f"L{i}", pnu=f"{i:019d}",
            bjd_code="3014011600", bjd_name="대전광역시 중구 은행동", jibun=f"{i}-1",
            source_date="2026-01-01", geom=_square_wkt(127.4 + i * 0.001, 36.3),
        )

    results = search_buildings("은행동", limit=3)

    assert len(results) == 3


def test_search_buildings_no_match_returns_empty_list():
    assert search_buildings("존재하지않는동네이름") == []


def test_search_finds_complex_and_dong_word():
    pnu = "9" * 19
    _make(pnu=pnu, name="크로바아파트", dong_name="101동", use_name="공동주택")
    _make(pnu=pnu, name="크로바아파트", dong_name="102동", use_name="공동주택")
    _make(pnu=pnu, name="크로바아파트", dong_name="상가", use_name="제2종근린생활시설")

    results = search_buildings("크로바 101동")

    assert len(results) == 1
    assert results[0]["building_count"] == 1
    assert results[0]["buildings"][0]["dong_name"] == "101동"


def test_search_finds_jibun_without_internal_space():
    _make(bjd_name="대전광역시 서구 둔산동", jibun="1240", use_name="단독주택")

    for q in ["둔산동1240", "둔산 1240"]:
        results = search_buildings(q)
        assert any(r["address"] == "대전광역시 서구 둔산동 1240" for r in results), q


def test_search_groups_buildings_whose_name_differs_only_by_spacing():
    pnu = "8" * 19
    _make(pnu=pnu, name="충남대학교병원", use_name="의료시설")
    _make(pnu=pnu, name="충남대학교 병원", use_name="의료시설")

    results = search_buildings("충남대학교병원")

    assert len(results) == 1
    assert results[0]["building_count"] == 2


def test_search_different_names_on_same_pnu_stay_separate_groups():
    pnu = "7" * 19
    _make(pnu=pnu, name="가동빌라", use_name="다세대주택")
    _make(pnu=pnu, name="나동빌라", use_name="다세대주택")

    results = search_buildings("빌라")

    names = {r["name"] for r in results}
    assert names == {"가동빌라", "나동빌라"}
    assert all(r["building_count"] == 1 for r in results)


def test_search_excludes_blank_building_when_pnu_has_informative_building():
    pnu = "6" * 19
    named = _make(pnu=pnu, bjd_name="대전광역시 중구 선화동", jibun="10-1", name="선화빌딩", use_name="업무시설")
    _make(pnu=pnu, bjd_name="대전광역시 중구 선화동", jibun="10-1")  # 정보 없음

    results = search_buildings("선화동 10-1")

    assert len(results) == 1
    assert results[0]["building_count"] == 1
    assert results[0]["id"] == named.id


def test_search_all_blank_pnu_picks_largest_footprint_as_sole_representative():
    pnu = "5" * 19
    small = _make(pnu=pnu, bjd_name="대전광역시 중구 대흥동", jibun="20-5", geom=_square_wkt(127.5, 36.3, size=0.001))
    big = _make(pnu=pnu, bjd_name="대전광역시 중구 대흥동", jibun="20-5", geom=_square_wkt(127.6, 36.3, size=0.004))

    results = search_buildings("대흥동 20-5")

    assert len(results) == 1
    assert results[0]["building_count"] == 1
    assert results[0]["id"] == big.id
    assert results[0]["id"] != small.id


def test_search_group_limit_counts_groups_not_buildings():
    pnu = "4" * 19
    for i in range(25):
        _make(pnu=pnu, name="많은동건물", dong_name=f"{i + 1}동", use_name="공동주택")

    results = search_buildings("많은동건물")

    assert len(results) == 1
    assert results[0]["building_count"] == 25
    assert len(results[0]["buildings"]) == 25


def test_search_more_than_20_distinct_groups_are_capped_at_20():
    for i in range(25):
        _make(name=f"스물다섯단지{i}", use_name="공동주택")

    groups = _phase1_groups("스물다섯단지")

    assert len(groups) <= SEARCH_LIMIT


def test_search_exact_jibun_word_ranks_before_longer_jibun_containing_it():
    exact = _make(bjd_name="대전광역시 중구 은행동", jibun="1-1", use_name="단독주택")
    longer = _make(bjd_name="대전광역시 중구 은행동", jibun="1-14", use_name="단독주택")

    results = search_buildings("은행동 1-1")

    ids = [r["id"] for r in results]
    assert ids.index(exact.id) < ids.index(longer.id)


def test_search_exact_name_match_ranks_before_prefix_match():
    exact = _make(name="크로바", use_name="공동주택")
    prefix_only = _make(name="크로바빌라트", use_name="공동주택")

    results = search_buildings("크로바")

    ids = [r["id"] for r in results]
    assert ids.index(exact.id) < ids.index(prefix_only.id)


def test_search_jibun_suffix_exact_match_requires_full_suffix():
    target = _make(bjd_name="대전광역시 서구 둔산동", jibun="1240", use_name="단독주택")
    other = _make(bjd_name="대전광역시 서구 둔산동", jibun="12", use_name="단독주택")

    results = search_buildings("둔산동1240")
    ids = [r["id"] for r in results]
    assert target.id in ids
    assert other.id not in ids

    results_12 = search_buildings("둔산동12")
    ids_12 = [r["id"] for r in results_12]
    assert ids_12.index(other.id) < ids_12.index(target.id)


def test_search_jibun_exact_condition_skipped_when_jibun_is_empty():
    _make(bjd_name="대전광역시 서구 둔산동", jibun=None, name="둔산동커뮤니티센터", use_name="업무시설")

    results = search_buildings("둔산동")

    assert len(results) == 1


def test_search_dong_name_natural_order():
    pnu = "3" * 19
    for dong in ["10동", "2동", "1동", "101동", "102동"]:
        _make(pnu=pnu, name="자연정렬단지", dong_name=dong, use_name="공동주택")

    results = search_buildings("자연정렬단지")

    dongs = [b["dong_name"] for b in results[0]["buildings"]]
    assert dongs == ["1동", "2동", "10동", "101동", "102동"]


def test_search_dong_name_natural_order_for_non_numeric_prefixes():
    pnu = "2" * 19
    for dong in ["부속10동", "부속1동", "부속3동"]:
        _make(pnu=pnu, name="부속단지", dong_name=dong, use_name="공동주택")

    results = search_buildings("부속단지")

    assert [b["dong_name"] for b in results[0]["buildings"]] == ["부속1동", "부속3동", "부속10동"]

    pnu2 = "1" + "2" * 18
    for dong in ["주10", "주1", "주2"]:
        _make(pnu=pnu2, name="주차단지", dong_name=dong, use_name="주차장")

    results2 = search_buildings("주차단지")

    assert [b["dong_name"] for b in results2[0]["buildings"]] == ["주1", "주2", "주10"]


def test_search_dong_name_missing_sorts_last_by_area_then_id():
    pnu = "1" * 19
    first = _make(pnu=pnu, name="동없음단지", dong_name=None, use_name="공동주택", total_floor_area_m2=100.0)
    second = _make(pnu=pnu, name="동없음단지", dong_name="1동", use_name="공동주택")
    third = _make(pnu=pnu, name="동없음단지", dong_name=None, use_name="공동주택", total_floor_area_m2=50.0)

    results = search_buildings("동없음단지")

    ids = [b["id"] for b in results[0]["buildings"]]
    assert ids == [second.id, first.id, third.id]


def test_search_percent_and_underscore_are_matched_literally():
    percent = _make(name="상가%101", use_name="제2종근린생활시설")
    _make(name="상가X101", use_name="제2종근린생활시설")

    results = search_buildings("상가%101")

    assert [r["id"] for r in results] == [percent.id]

    underscore = _make(name="A_B동", use_name="공동주택")
    _make(name="AXB동", use_name="공동주택")

    results2 = search_buildings("A_B동")

    assert [r["id"] for r in results2] == [underscore.id]


def test_search_zero_total_floor_area_and_floors_above_become_null():
    _make(name="영표시단지", use_name="공동주택", dong_name="1동", total_floor_area_m2=0, floors_above=0)

    results = search_buildings("영표시단지")

    building = results[0]["buildings"][0]
    assert building["total_floor_area_m2"] is None
    assert building["floors_above"] is None


def test_search_is_deterministic_across_repeated_calls():
    pnu = "2" * 19
    _make(pnu=pnu, bjd_name="대전광역시 중구 용두동", jibun="5-5")
    _make(pnu=pnu, bjd_name="대전광역시 중구 용두동", jibun="5-5")

    first = search_buildings("용두동 5-5")
    second = search_buildings("용두동 5-5")

    assert first == second
