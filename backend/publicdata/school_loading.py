"""학교·통학구역 적재: data/raw의 전국 파일 3개 → school/school_zone/school_zone_school
upsert(2차 확장 4단계 F7). building/region과 달리 지역으로 나누지 않고 전국을 한 번에
적재한다(통학구역이 시도 경계를 넘나들어서)."""
import tempfile
import zipfile
from datetime import date
from pathlib import Path

import pandas as pd
import pyogrio
import shapely.wkb
from django.conf import settings
from django.db import connection, transaction

from core.gis_load import sync_geotable

from .models import School, SchoolZone, SchoolZoneSchool

DATA_RAW_DIR = Path(settings.BASE_DIR).parent / "data" / "raw"

# .prj가 EPSG 번호를 직접 못 내놓는 경우가 있어(실측 확인) 정의 파라미터로 5186인지 직접
# 확인한다 — 다르면 멈추고 실제 값을 알려준다(그대로 5186이라고 가정하지 않음).
EXPECTED_PROJECTION = {
    "proj": "tmerc",
    "lat_0": 38,
    "lon_0": 127,
    "x_0": 200000,
    "y_0": 600000,
}
EXPECTED_ELLIPS = {"GRS80", "GRS_1980", "GRS 1980"}
SOURCE_SRID = 5186

LEVEL_MAP = {"초등학교": "elementary", "중학교": "middle", "고등학교": "high"}

LOCATION_REQUIRED_COLUMNS = [
    "학교ID", "학교명", "학교급구분", "설립형태", "본교분교구분", "운영상태",
    "소재지도로명주소", "소재지지번주소", "위도", "경도", "데이터기준일자",
]
ZONE_REQUIRED_COLUMNS = ["HAKGUDO_ID", "HAKGUDO_NM", "HAKGUDO_GB", "EDU_NM", "BASE_DT"]
LINK_REQUIRED_COLUMNS = ["학구ID", "학교ID"]

SCHOOL_STAGING_COLUMNS = [
    ("school_id", "text"),
    ("name", "text"),
    ("level", "text"),
    ("establishment", "text"),
    ("is_branch", "boolean"),
    ("status", "text"),
    ("address", "text"),
    ("source_date", "date"),
    ("lon", "double precision"),
    ("lat", "double precision"),
]
SCHOOL_FINAL_COLUMNS = [
    "school_id", "name", "level", "establishment", "is_branch", "status", "address",
    "source_date", "is_active", "geom",
]
SCHOOL_FINAL_SELECT_SQL = """
SELECT
    school_id, name, level, establishment, is_branch, status, address, source_date,
    true AS is_active,
    ST_SetSRID(ST_MakePoint(lon, lat), 4326) AS geom
FROM school_staging
"""

ZONE_STAGING_COLUMNS = [
    ("zone_id", "text"),
    ("name", "text"),
    ("is_shared", "boolean"),
    ("education_office", "text"),
    ("source_date", "date"),
    ("geom_src", "geometry"),
]
ZONE_FINAL_COLUMNS = [
    "zone_id", "name", "is_shared", "education_office", "source_date", "is_active", "geom",
]
# ST_MakeValid가 폴리곤만 돌려준다는 보장이 없어(점·선이 섞인 GeometryCollection이 될 수
# 있음) ST_CollectionExtract(..., 3)으로 폴리곤만 뽑은 뒤 ST_Multi로 통일한다.
ZONE_FINAL_SELECT_SQL = """
SELECT
    zone_id, name, is_shared, education_office, source_date,
    true AS is_active,
    ST_Transform(
        ST_Multi(ST_CollectionExtract(ST_MakeValid(ST_Force2D(geom_src)), 3)),
        4326
    ) AS geom
FROM school_zone_staging
"""


class RowCountDropError(ValueError):
    """새 원본 행 수가 기존 활성 행 수보다 20% 넘게 줄면 — 아무것도 쓰지 않고 멈춘다."""


class InvalidZoneGeometryError(ValueError):
    """도형을 고친 뒤(ST_MakeValid -> ST_CollectionExtract) 빈 도형이 된 구역이 있다."""


class _DryRunRollback(Exception):
    """dry-run이 실제 경로를 전부 타되 끝에서 일부러 롤백하게 하는 내부 신호."""


def _resolve_single(glob_pattern: str, label: str) -> Path:
    candidates = sorted(DATA_RAW_DIR.glob(glob_pattern))
    if not candidates:
        raise FileNotFoundError(f"{DATA_RAW_DIR}에서 {label}({glob_pattern})을 찾지 못했습니다.")
    return candidates[-1]


def resolve_zone_zip_path(explicit_path: str | None = None) -> Path:
    if explicit_path:
        path = Path(explicit_path)
        if not path.exists():
            raise FileNotFoundError(f"파일을 찾을 수 없습니다: {path}")
        return path
    return _resolve_single("한국교육시설안전원_초등학교통학구역_*.zip", "통학구역 SHP zip")


def resolve_link_csv_path(explicit_path: str | None = None) -> Path:
    if explicit_path:
        path = Path(explicit_path)
        if not path.exists():
            raise FileNotFoundError(f"파일을 찾을 수 없습니다: {path}")
        return path
    return _resolve_single("한국교육시설안전원_학교학구도연계정보_*.csv", "학교학구도연계정보 CSV")


def resolve_location_csv_path(explicit_path: str | None = None) -> Path:
    if explicit_path:
        path = Path(explicit_path)
        if not path.exists():
            raise FileNotFoundError(f"파일을 찾을 수 없습니다: {path}")
        return path
    return _resolve_single("전국초중등학교위치표준데이터*.csv", "전국초중등학교위치표준데이터 CSV")


def _extract_shp(zip_path: Path, tmpdir: Path) -> Path:
    """zip 안 파일 이름이 CP949 바이트라 zipfile이 깨뜨려 보여주지만(cp437로 잘못 디코딩),
    확장자 기준으로 멤버를 찾아 임시 파일로 꺼내면 이름과 무관하게 읽을 수 있다(/vsizip/ 경로는
    이 깨진 이름으로 GDAL이 못 찾는 것을 실측으로 확인함)."""
    shp_path = None
    with zipfile.ZipFile(zip_path) as zf:
        for member in zf.namelist():
            suffix = member.rsplit(".", 1)[-1].lower()
            dest = tmpdir / f"zone.{suffix}"
            with zf.open(member) as src, open(dest, "wb") as out:
                out.write(src.read())
            if suffix == "shp":
                shp_path = dest
    if shp_path is None:
        raise ValueError(f"{zip_path} 안에서 .shp 파일을 찾지 못했습니다.")
    return shp_path


def _verify_projection_is_5186(prj_text: str) -> None:
    import pyproj

    crs = pyproj.CRS.from_wkt(prj_text)
    params = crs.to_dict()
    ellips = params.get("ellps") or params.get("datum") or ""
    mismatches = {
        key: (params.get(key), expected)
        for key, expected in EXPECTED_PROJECTION.items()
        if params.get(key) != expected
    }
    if mismatches or str(ellips).upper().replace(" ", "_") not in {
        e.upper().replace(" ", "_") for e in EXPECTED_ELLIPS
    }:
        raise ValueError(
            f"통학구역 SHP의 투영법이 EPSG:5186(중앙자오선 127, 원점위도 38, 가산X 200000, "
            f"가산Y 600000, GRS80)과 다릅니다 — 실제 값: {params}"
        )


def _clean(value) -> str | None:
    """pyogrio/pandas가 결측 텍스트를 None 대신 NaN(float)이나 빈 문자열로 줄 때가 있다."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    text = str(value).strip()
    return text or None


def _require_columns(columns, required: list[str], label: str) -> None:
    missing = [c for c in required if c not in columns]
    if missing:
        raise ValueError(f"{label}에 필요한 컬럼이 없습니다: {missing}")


def _check_row_count_drop(new_count: int, existing_count: int, label: str) -> None:
    if existing_count and new_count < existing_count * 0.8:
        raise RowCountDropError(
            f"{label} 원본 행 수가 20% 넘게 줄었습니다 — 기존 활성 {existing_count}건, "
            f"이번 {new_count}건. 멈추고 아무것도 쓰지 않았습니다."
        )


def _validate_zone_geometries_not_empty(zone_rows: list[tuple]) -> None:
    """ZONE_FINAL_SELECT_SQL과 같은 도형 수정을 임시 테이블에서 미리 해 보고, 결과가 빈
    도형이 된 구역이 있으면 zone_id와 함께 멈춘다(쓰기 시작 전에 확인). 테스트처럼 바깥
    트랜잭션이 이미 열려 있을 수 있어(ON COMMIT DROP은 그 바깥 트랜잭션이 끝나야 지워짐)
    DROP IF EXISTS로 직접 정리한다."""
    with connection.cursor() as cur:
        cur.execute("DROP TABLE IF EXISTS zone_geom_precheck")
        cur.execute("CREATE TEMP TABLE zone_geom_precheck (zone_id text, geom_src geometry)")
        with cur.copy(
            "COPY zone_geom_precheck (zone_id, geom_src) FROM STDIN"
        ) as copy:
            for zone_id, geom_hex in zone_rows:
                copy.write_row((zone_id, geom_hex))
        cur.execute(
            "SELECT zone_id FROM zone_geom_precheck "
            "WHERE ST_IsEmpty(ST_Multi(ST_CollectionExtract("
            "ST_MakeValid(ST_Force2D(geom_src)), 3)))"
        )
        empty_zone_ids = [row[0] for row in cur.fetchall()]
        cur.execute("DROP TABLE zone_geom_precheck")
    if empty_zone_ids:
        raise InvalidZoneGeometryError(
            f"도형을 고친 뒤 빈 도형이 된 구역: {empty_zone_ids}"
        )


def _sync_school_zone_school(rows: list[tuple]) -> dict:
    """zone_id·school_id만 있는 순수 연결 테이블 — sync_geotable은 '갱신할 컬럼'이 없으면
    UPDATE SET이 빈 문자열이 되어 못 쓴다. 대신 staging에 올린 뒤 ① 없어진 링크는 그대로
    삭제(이 테이블엔 is_active가 없다 — 소프트 삭제가 아니라 파일 내용과 정확히 맞춘다),
    ② 새 링크만 ON CONFLICT DO NOTHING으로 추가한다."""
    with connection.cursor() as cur:
        cur.execute("DROP TABLE IF EXISTS school_zone_school_staging")
        cur.execute(
            "CREATE TABLE school_zone_school_staging (zone_id text, school_id text)"
        )
        with cur.copy(
            "COPY school_zone_school_staging (zone_id, school_id) FROM STDIN"
        ) as copy:
            for zone_id, school_id in rows:
                copy.write_row((zone_id, school_id))
        cur.execute(
            "CREATE INDEX ON school_zone_school_staging (zone_id, school_id)"
        )

        cur.execute(
            """
            DELETE FROM school_zone_school f
            WHERE NOT EXISTS (
                SELECT 1 FROM school_zone_school_staging s
                WHERE s.zone_id = f.zone_id AND s.school_id = f.school_id
            )
            """
        )
        deleted_rows = cur.rowcount

        cur.execute(
            """
            INSERT INTO school_zone_school (zone_id, school_id)
            SELECT zone_id, school_id FROM school_zone_school_staging
            ON CONFLICT ON CONSTRAINT school_zone_school_unique DO NOTHING
            """
        )
        inserted_rows = cur.rowcount

        cur.execute("DROP TABLE school_zone_school_staging")

    return {
        "loaded_rows": len(rows),
        "deleted_rows": deleted_rows,
        "inserted_rows": inserted_rows,
    }


def load_schools(
    zone_zip_path: Path,
    link_csv_path: Path,
    location_csv_path: Path,
    *,
    dry_run: bool = False,
) -> dict:
    # ---- 1. 읽기(쓰기 전 — 여기서 실패하면 아무것도 안 바뀐다) ----
    location_df = pd.read_csv(location_csv_path, encoding="cp949")
    _require_columns(location_df.columns, LOCATION_REQUIRED_COLUMNS, "전국초중등학교위치표준데이터 CSV")

    link_df = pd.read_csv(link_csv_path, encoding="cp949")
    _require_columns(link_df.columns, LINK_REQUIRED_COLUMNS, "학교학구도연계정보 CSV")

    with tempfile.TemporaryDirectory() as tmp:
        shp_path = _extract_shp(zone_zip_path, Path(tmp))
        prj_path = shp_path.with_suffix(".prj")
        _verify_projection_is_5186(prj_path.read_text(encoding="utf-8", errors="replace"))
        zone_gdf = pyogrio.read_dataframe(str(shp_path), encoding="cp949")
    _require_columns(zone_gdf.columns, ZONE_REQUIRED_COLUMNS, "초등학교통학구역 SHP")

    if len(zone_gdf) == 0:
        raise ValueError(f"{zone_zip_path}에서 읽은 구역이 없습니다.")
    if len(location_df) == 0:
        raise ValueError(f"{location_csv_path}에서 읽은 학교가 없습니다.")

    # ---- 2. 변환 ----
    school_rows = []
    for _, row in location_df.iterrows():
        source_date = (
            date.fromisoformat(str(row["데이터기준일자"]))
            if pd.notna(row["데이터기준일자"])
            else None
        )
        address = _clean(row["소재지도로명주소"]) or _clean(row.get("소재지지번주소"))
        school_rows.append(
            (
                _clean(row["학교ID"]),
                _clean(row["학교명"]),
                LEVEL_MAP.get(_clean(row["학교급구분"])),
                _clean(row["설립형태"]),
                _clean(row["본교분교구분"]) == "분교",
                _clean(row["운영상태"]),
                address,
                source_date,
                float(row["경도"]),
                float(row["위도"]),
            )
        )

    zone_rows = []
    zone_ids = set()
    for _, row in zone_gdf.iterrows():
        zone_id = _clean(row["HAKGUDO_ID"])
        zone_ids.add(zone_id)
        base_dt = _clean(row["BASE_DT"])
        zone_source_date = date.fromisoformat(base_dt) if base_dt else None
        geom_hex = shapely.wkb.dumps(row.geometry, hex=True, srid=SOURCE_SRID)
        zone_rows.append(
            (
                zone_id,
                _clean(row["HAKGUDO_NM"]),
                _clean(row["HAKGUDO_GB"]) == "1",
                _clean(row["EDU_NM"]),
                zone_source_date,
                geom_hex,
            )
        )

    school_ids = {r[0] for r in school_rows}
    link_in_zone = link_df[link_df["학구ID"].isin(zone_ids)]
    missing_school_links = int((~link_in_zone["학교ID"].isin(school_ids)).sum())
    link_rows = [
        (str(zone_id).strip(), str(school_id).strip())
        for zone_id, school_id in zip(link_in_zone["학구ID"], link_in_zone["학교ID"])
        if str(school_id).strip() in school_ids
    ]
    # "연결된 학교가 없는 구역"을 겹치지 않는 두 가지로 나눠 센다: 연계 파일에 그 구역의
    # 행 자체가 없는 경우, 그리고 행은 있지만 전부 폐교·휴교라 쓸 수 있는 링크가 0이 되는 경우.
    zones_with_any_link_row = set(link_in_zone["학구ID"].astype(str).str.strip())
    zones_with_usable_link = set(r[0] for r in link_rows)
    zones_without_link_rows = zone_ids - zones_with_any_link_row
    zones_with_only_missing_schools = zones_with_any_link_row - zones_with_usable_link
    zones_without_usable_links = zones_without_link_rows | zones_with_only_missing_schools

    # ---- 3. 쓰기 전 확인 3종(세 가지 모두 끝낸 뒤에만 쓴다) ----
    existing_school_count = School.objects.filter(is_active=True).count()
    existing_zone_count = SchoolZone.objects.filter(is_active=True).count()
    existing_link_count = SchoolZoneSchool.objects.count()
    _check_row_count_drop(len(school_rows), existing_school_count, "학교")
    _check_row_count_drop(len(zone_rows), existing_zone_count, "통학구역")
    _check_row_count_drop(len(link_rows), existing_link_count, "통학구역-학교 연결")

    _validate_zone_geometries_not_empty([(r[0], r[5]) for r in zone_rows])

    # ---- 4. 한 트랜잭션으로 셋 다 쓴다(하나라도 실패하면 셋 다 되돌림) ----
    summary = {
        "school_rows": len(school_rows),
        "zone_rows": len(zone_rows),
        "link_rows": len(link_rows),
        "missing_school_links": missing_school_links,
        "zones_without_link_rows": len(zones_without_link_rows),
        "zones_with_only_missing_schools": len(zones_with_only_missing_schools),
        "zones_without_usable_links": len(zones_without_usable_links),
        "dry_run": dry_run,
    }
    try:
        with transaction.atomic():
            summary["school_result"] = sync_geotable(
                staging_table="school_staging",
                staging_columns=SCHOOL_STAGING_COLUMNS,
                rows=school_rows,
                final_table="school",
                final_select_sql=SCHOOL_FINAL_SELECT_SQL,
                final_columns=SCHOOL_FINAL_COLUMNS,
                conflict_columns=["school_id"],
                soft_delete_column="is_active",
            )
            summary["zone_result"] = sync_geotable(
                staging_table="school_zone_staging",
                staging_columns=ZONE_STAGING_COLUMNS,
                rows=zone_rows,
                final_table="school_zone",
                final_select_sql=ZONE_FINAL_SELECT_SQL,
                final_columns=ZONE_FINAL_COLUMNS,
                conflict_columns=["zone_id"],
                soft_delete_column="is_active",
            )
            summary["link_result"] = _sync_school_zone_school(link_rows)
            if dry_run:
                raise _DryRunRollback()
    except _DryRunRollback:
        pass

    return summary
