import zipfile

import pytest

from publicdata import school_loading
from publicdata.models import School, SchoolZone, SchoolZoneSchool
from publicdata.school_loading import (
    InvalidZoneGeometryError,
    RowCountDropError,
    _check_row_count_drop,
    _clean,
    _require_columns,
    _verify_projection_is_5186,
    load_schools,
)

pytestmark = pytest.mark.django_db

VALID_5186_PRJ = (
    'PROJCS["Korea_2000_Korea_Central_Belt_2010",'
    'GEOGCS["GCS_Korea_2000",DATUM["D_Korea_2000",'
    'SPHEROID["GRS_1980",6378137.0,298.257222101]],'
    'PRIMEM["Greenwich",0.0],UNIT["Degree",0.0174532925199433]],'
    'PROJECTION["Transverse_Mercator"],'
    'PARAMETER["False_Easting",200000.0],'
    'PARAMETER["False_Northing",600000.0],'
    'PARAMETER["Central_Meridian",127.0],'
    'PARAMETER["Scale_Factor",1.0],'
    'PARAMETER["Latitude_Of_Origin",38.0],'
    'UNIT["Meter",1.0]]'
)

WRONG_PRJ = VALID_5186_PRJ.replace("Central_Meridian\",127.0", "Central_Meridian\",129.0")

LOCATION_CSV_HEADER = (
    "학교ID,학교명,학교급구분,설립형태,본교분교구분,운영상태,"
    "소재지지번주소,소재지도로명주소,위도,경도,데이터기준일자\n"
)
LINK_CSV_HEADER = "학구ID,학교ID,학교명,학교급구분,데이터기준일자\n"


# ---- 순수 함수 단위 테스트 ----


def test_clean_handles_none_nan_and_blank():
    assert _clean(None) is None
    assert _clean(float("nan")) is None
    assert _clean("  ") is None
    assert _clean(" 대전 ") == "대전"


def test_require_columns_raises_naming_file_and_missing_columns():
    with pytest.raises(ValueError, match="누락파일"):
        _require_columns(["a", "b"], ["a", "b", "c"], "누락파일")


def test_check_row_count_drop_raises_over_20_percent_decrease():
    with pytest.raises(RowCountDropError):
        _check_row_count_drop(79, 100, "학교")


def test_check_row_count_drop_allows_small_decrease():
    _check_row_count_drop(81, 100, "학교")  # 19% 감소, 통과


def test_check_row_count_drop_skips_guard_on_first_load():
    _check_row_count_drop(0, 0, "학교")


def test_verify_projection_accepts_matching_5186():
    _verify_projection_is_5186(VALID_5186_PRJ)  # 예외 없이 통과


def test_verify_projection_rejects_mismatch():
    with pytest.raises(ValueError, match="EPSG:5186"):
        _verify_projection_is_5186(WRONG_PRJ)


# ---- load_schools 통합 테스트(작은 가짜 파일) ----


def _write_location_csv(path, rows):
    lines = [LOCATION_CSV_HEADER]
    for r in rows:
        lines.append(",".join(str(v) for v in r) + "\n")
    path.write_text("".join(lines), encoding="cp949")


def _write_link_csv(path, rows):
    lines = [LINK_CSV_HEADER]
    for r in rows:
        lines.append(",".join(str(v) for v in r) + "\n")
    path.write_text("".join(lines), encoding="cp949")


def _write_zone_zip(path, prj_text=VALID_5186_PRJ):
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("zone.shp", b"x")
        zf.writestr("zone.dbf", b"x")
        zf.writestr("zone.shx", b"x")
        zf.writestr("zone.prj", prj_text)


def _zone_gdf(rows, *, point_geometry=False):
    """rows: [(zone_id, name, gb, edu_nm, base_dt), ...]. point_geometry=True면 한
    행만 Point로 둬(ST_MakeValid 뒤에도 폴리곤이 아닌 경우를 재현)."""
    gpd = pytest.importorskip("geopandas")
    from shapely.geometry import Point, Polygon

    square = Polygon([(200000, 450000), (200100, 450000), (200100, 450100), (200000, 450100)])
    geoms = [Point(200000, 450000) if point_geometry and i == 0 else square for i in range(len(rows))]
    data = {
        "HAKGUDO_ID": [r[0] for r in rows],
        "HAKGUDO_NM": [r[1] for r in rows],
        "HAKGUDO_GB": [r[2] for r in rows],
        "EDU_NM": [r[3] for r in rows],
        "BASE_DT": [r[4] for r in rows],
    }
    return gpd.GeoDataFrame(data, geometry=geoms, crs="EPSG:5186")


def _default_location_rows():
    """5건 — 1건만 빼는 변화(20%)는 그대로 통과시키고 소프트삭제/링크변경을 따로 관찰하려고
    20% 감소 가드 기준(5건 중 1건 감소는 정확히 80%로 가드를 넘지 않음)에 맞춰 둔다."""
    return [
        ("S1", "가짜초등학교", "초등학교", "공립", "본교", "운영", "대전 어딘가 1", "대전 어딘가로 1", 36.35, 127.38, "2026-10-01"),
        ("S2", "가짜분교", "초등학교", "공립", "분교", "운영", "대전 어딘가 2", "대전 어딘가로 2", 36.36, 127.39, "2026-10-01"),
        ("S3", "가짜초등학교3", "초등학교", "공립", "본교", "운영", "대전 어딘가 3", "대전 어딘가로 3", 36.37, 127.40, "2026-10-01"),
        ("S4", "가짜초등학교4", "초등학교", "공립", "본교", "운영", "대전 어딘가 4", "대전 어딘가로 4", 36.38, 127.41, "2026-10-01"),
        ("S5", "가짜초등학교5", "초등학교", "공립", "본교", "운영", "대전 어딘가 5", "대전 어딘가로 5", 36.39, 127.42, "2026-10-01"),
    ]


def _default_link_rows():
    return [
        ("Z1", "S1", "가짜초등학교", "초등학교", "2026-09-20"),
        ("Z1", "S2", "가짜분교", "초등학교", "2026-09-20"),
        ("Z1", "S3", "가짜초등학교3", "초등학교", "2026-09-20"),
        ("Z1", "S4", "가짜초등학교4", "초등학교", "2026-09-20"),
        ("Z1", "S5", "가짜초등학교5", "초등학교", "2026-09-20"),
    ]


def _default_zone_rows():
    return [("Z1", "가짜통학구역", "1", "가짜교육지원청", "2026-09-20")]


def _setup(tmp_path, monkeypatch, *, location_rows=None, link_rows=None, zone_rows=None, point_geometry=False):
    location_csv = tmp_path / "location.csv"
    link_csv = tmp_path / "link.csv"
    zone_zip = tmp_path / "zone.zip"

    _write_location_csv(location_csv, location_rows if location_rows is not None else _default_location_rows())
    _write_link_csv(link_csv, link_rows if link_rows is not None else _default_link_rows())
    _write_zone_zip(zone_zip)

    gdf = _zone_gdf(zone_rows if zone_rows is not None else _default_zone_rows(), point_geometry=point_geometry)
    monkeypatch.setattr("pyogrio.read_dataframe", lambda *a, **k: gdf)

    return zone_zip, link_csv, location_csv


def test_load_schools_loads_school_zone_and_link(tmp_path, monkeypatch):
    zone_zip, link_csv, location_csv = _setup(tmp_path, monkeypatch)

    summary = load_schools(zone_zip, link_csv, location_csv)

    assert School.objects.count() == 5
    assert SchoolZone.objects.count() == 1
    assert SchoolZoneSchool.objects.count() == 5
    zone = SchoolZone.objects.get(zone_id="Z1")
    assert zone.is_shared is True
    branch = School.objects.get(school_id="S2")
    assert branch.is_branch is True
    assert summary["missing_school_links"] == 0
    assert summary["zones_without_link_rows"] == 0
    assert summary["zones_with_only_missing_schools"] == 0
    assert summary["zones_without_usable_links"] == 0


def test_load_schools_is_idempotent(tmp_path, monkeypatch):
    zone_zip, link_csv, location_csv = _setup(tmp_path, monkeypatch)

    load_schools(zone_zip, link_csv, location_csv)
    summary2 = load_schools(zone_zip, link_csv, location_csv)

    assert School.objects.count() == 5
    assert SchoolZone.objects.count() == 1
    assert SchoolZoneSchool.objects.count() == 5
    assert summary2["link_result"]["deleted_rows"] == 0


def test_load_schools_soft_deletes_missing_school_and_zone(tmp_path, monkeypatch):
    zone_zip, link_csv, location_csv = _setup(tmp_path, monkeypatch)
    load_schools(zone_zip, link_csv, location_csv)

    # 다음 파일에서 S2(분교)만 빠짐(5건 중 1건 — 가드(20%)를 넘지 않는 정도)
    (tmp_path / "round2").mkdir(exist_ok=True)
    remaining_locations = [r for r in _default_location_rows() if r[0] != "S2"]
    remaining_links = [r for r in _default_link_rows() if r[1] != "S2"]
    zone_zip2, link_csv2, location_csv2 = _setup(
        tmp_path / "round2",
        monkeypatch,
        location_rows=remaining_locations,
        link_rows=remaining_links,
    )

    load_schools(zone_zip2, link_csv2, location_csv2)

    assert School.objects.get(school_id="S1").is_active is True
    assert School.objects.get(school_id="S2").is_active is False


def test_load_schools_link_matches_file_exactly(tmp_path, monkeypatch):
    zone_zip, link_csv, location_csv = _setup(tmp_path, monkeypatch)
    load_schools(zone_zip, link_csv, location_csv)
    assert SchoolZoneSchool.objects.count() == 5

    # 다음 파일에서 S2 링크만 빠짐(S2 학교 자체는 그대로, 5건 중 1건만 변화)
    (tmp_path / "round2").mkdir(exist_ok=True)
    remaining_links = [r for r in _default_link_rows() if r[1] != "S2"]
    zone_zip2, link_csv2, location_csv2 = _setup(
        tmp_path / "round2", monkeypatch, link_rows=remaining_links
    )

    load_schools(zone_zip2, link_csv2, location_csv2)

    assert SchoolZoneSchool.objects.count() == 4
    assert SchoolZoneSchool.objects.filter(school_id="S1").exists()
    assert not SchoolZoneSchool.objects.filter(school_id="S2").exists()


def test_load_schools_counts_link_to_missing_school_without_failing(tmp_path, monkeypatch):
    link_rows = _default_link_rows() + [("Z1", "GHOST", "유령학교", "초등학교", "2026-09-20")]
    zone_zip, link_csv, location_csv = _setup(tmp_path, monkeypatch, link_rows=link_rows)

    summary = load_schools(zone_zip, link_csv, location_csv)

    assert summary["missing_school_links"] == 1
    assert not SchoolZoneSchool.objects.filter(school_id="GHOST").exists()


def test_load_schools_counts_zone_without_any_link_row(tmp_path, monkeypatch):
    """연계 파일에 그 구역의 행 자체가 없는 경우(사용자가 말한 "7개"형)."""
    zone_rows = _default_zone_rows() + [("Z2", "링크없는구역", "0", "교육지원청", "2026-09-20")]
    zone_zip, link_csv, location_csv = _setup(tmp_path, monkeypatch, zone_rows=zone_rows)

    summary = load_schools(zone_zip, link_csv, location_csv)

    assert summary["zones_without_link_rows"] == 1
    assert summary["zones_with_only_missing_schools"] == 0
    assert summary["zones_without_usable_links"] == 1
    assert SchoolZone.objects.filter(zone_id="Z2").exists()


def test_load_schools_counts_zone_with_only_missing_school_links(tmp_path, monkeypatch):
    """연계 파일에 행은 있지만 전부 폐교·휴교라 쓸 수 있는 링크가 0이 되는 경우(10개형).
    "행 자체가 없는" 구역과는 다른 숫자로 센다."""
    zone_rows = _default_zone_rows() + [("Z2", "폐교만있는구역", "0", "교육지원청", "2026-09-20")]
    link_rows = _default_link_rows() + [("Z2", "GHOST", "폐교", "초등학교", "2026-09-20")]
    zone_zip, link_csv, location_csv = _setup(
        tmp_path, monkeypatch, zone_rows=zone_rows, link_rows=link_rows
    )

    summary = load_schools(zone_zip, link_csv, location_csv)

    assert summary["zones_without_link_rows"] == 0
    assert summary["zones_with_only_missing_schools"] == 1
    assert summary["zones_without_usable_links"] == 1
    assert SchoolZone.objects.filter(zone_id="Z2").exists()
    assert not SchoolZoneSchool.objects.filter(zone_id="Z2").exists()


def test_load_schools_dry_run_writes_nothing(tmp_path, monkeypatch):
    zone_zip, link_csv, location_csv = _setup(tmp_path, monkeypatch)

    summary = load_schools(zone_zip, link_csv, location_csv, dry_run=True)

    assert summary["school_result"]["affected_rows"] == 5
    assert School.objects.count() == 0
    assert SchoolZone.objects.count() == 0
    assert SchoolZoneSchool.objects.count() == 0


def test_load_schools_rolls_back_all_three_on_failure(tmp_path, monkeypatch):
    zone_zip, link_csv, location_csv = _setup(tmp_path, monkeypatch)

    def _boom(rows):
        raise RuntimeError("일부러 낸 실패")

    monkeypatch.setattr(school_loading, "_sync_school_zone_school", _boom)

    with pytest.raises(RuntimeError):
        load_schools(zone_zip, link_csv, location_csv)

    assert School.objects.count() == 0
    assert SchoolZone.objects.count() == 0
    assert SchoolZoneSchool.objects.count() == 0


def test_load_schools_raises_on_row_count_drop_without_writing(tmp_path, monkeypatch):
    zone_zip, link_csv, location_csv = _setup(tmp_path, monkeypatch)
    load_schools(zone_zip, link_csv, location_csv)
    assert School.objects.count() == 5

    # 두 번째 파일이 학교 1곳(5곳 중 1곳, 80% 감소)으로 줄어듦 — 20% 넘게 감소라 멈춰야 함
    (tmp_path / "round2").mkdir(exist_ok=True)
    zone_zip2, link_csv2, location_csv2 = _setup(
        tmp_path / "round2",
        monkeypatch,
        location_rows=[_default_location_rows()[0]],
        link_rows=[_default_link_rows()[0]],
    )

    with pytest.raises(RowCountDropError):
        load_schools(zone_zip2, link_csv2, location_csv2)

    # 멈췄으므로 기존 상태 그대로(S2도 그대로 활성)
    assert School.objects.get(school_id="S2").is_active is True


def test_load_schools_raises_when_fixed_zone_geometry_is_empty(tmp_path, monkeypatch):
    zone_zip, link_csv, location_csv = _setup(tmp_path, monkeypatch, point_geometry=True)

    with pytest.raises(InvalidZoneGeometryError, match="Z1"):
        load_schools(zone_zip, link_csv, location_csv)

    assert SchoolZone.objects.count() == 0


def test_load_schools_raises_naming_file_when_column_missing(tmp_path, monkeypatch):
    location_csv = tmp_path / "location.csv"
    link_csv = tmp_path / "link.csv"
    zone_zip = tmp_path / "zone.zip"

    # 학교급구분 컬럼을 일부러 뺌
    location_csv.write_text(
        "학교ID,학교명,설립형태,본교분교구분,운영상태,소재지지번주소,소재지도로명주소,위도,경도,데이터기준일자\n"
        "S1,가짜초등학교,공립,본교,운영,대전 1,대전로 1,36.35,127.38,2026-10-01\n",
        encoding="cp949",
    )
    _write_link_csv(link_csv, _default_link_rows())
    _write_zone_zip(zone_zip)
    monkeypatch.setattr("pyogrio.read_dataframe", lambda *a, **k: _zone_gdf(_default_zone_rows()))

    with pytest.raises(ValueError, match="학교급구분"):
        load_schools(zone_zip, link_csv, location_csv)
