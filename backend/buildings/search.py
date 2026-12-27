"""건물명·동명·'법정동명 지번' 검색(pg_trgm). 건물명은 6.9%만 있어 지번 검색이 기본 경로다.

같은 단지(pnu)의 여러 동을 하나의 결과로 묶는다. 2단계로 나눠 geometry는 최소한만 읽는다:
Phase 1(행 전부 대상, geom 없음)이 상위 20개 묶음을 SQL에서 직접 정하고, Phase 2가 그 20개
묶음의 건물 상세와 대표 건물의 center만 읽는다.
"""
import re

from django.db import connection

from buildings.address import format_building_address

SEARCH_LIMIT = 20

_WHITESPACE_RE = re.compile(r"\s+")
_TOKEN_RE = re.compile(r"\d+|\D+")

_IS_EXACT_EXPR = """(
        EXISTS (
            SELECT 1 FROM unnest(%(words_lower)s::text[]) AS w
            WHERE jibun IS NOT NULL AND lower(replace(jibun, ' ', '')) = w
        )
        OR (name IS NOT NULL AND lower(replace(name, ' ', '')) = %(nospace_query)s)
        OR (
            jibun IS NOT NULL AND jibun <> ''
            AND right(%(nospace_query)s, length(lower(replace(jibun, ' ', ''))))
                = lower(replace(jibun, ' ', ''))
            AND right(lower(replace(coalesce(bjd_name, '') || jibun, ' ', '')), length(%(nospace_query)s))
                = %(nospace_query)s
        )
    )"""

_IS_PREFIX_EXPR = """(
        name IS NOT NULL
        AND left(lower(replace(name, ' ', '')), length(%(nospace_query)s)) = %(nospace_query)s
    )"""

_MATCHED_CTE = """matched AS (
    SELECT
        id, pnu, name, dong_name, use_name, bjd_name, jibun,
        floors_above, total_floor_area_m2, is_blank,
        bool_or(NOT is_blank) OVER (PARTITION BY pnu) AS has_info{is_exact_column}
    FROM (
        SELECT
            id, pnu, name, dong_name, use_name, bjd_name, jibun,
            floors_above, total_floor_area_m2,
            (coalesce(name, '') = '' AND coalesce(dong_name, '') = '' AND coalesce(use_name, '') = '')
                AS is_blank
        FROM building
        WHERE is_active {pnu_filter} AND {word_conditions}
    ) base
)"""

_FILTERED_CTES = """,
filtered AS (
    SELECT
        *,
        CASE WHEN name IS NULL THEN NULL ELSE lower(replace(name, ' ', '')) END AS group_key
    FROM matched
    WHERE NOT (is_blank AND has_info)
)"""

_PHASE1_SQL = """
WITH """ + _MATCHED_CTE.format(
    is_exact_column=f",\n        {_IS_EXACT_EXPR} AS is_exact",
    pnu_filter="",
    word_conditions="{word_conditions}",
) + _FILTERED_CTES + f""",
grouped AS (
    SELECT
        pnu,
        group_key,
        count(*) AS building_count,
        sum(coalesce(total_floor_area_m2, 0)) AS area_sum,
        bool_or(is_exact) AS group_is_exact,
        bool_or{_IS_PREFIX_EXPR} AS group_is_prefix,
        bool_and(is_blank) AS group_all_blank,
        CASE
            WHEN bool_and(is_blank) THEN min(id)
            ELSE (array_agg(id ORDER BY coalesce(nullif(total_floor_area_m2, 0), -1) DESC, id))[1]
        END AS representative_id
    FROM filtered
    GROUP BY pnu, group_key
)
SELECT
    pnu, group_key, building_count, area_sum, representative_id, group_all_blank,
    CASE WHEN group_is_exact THEN 0 WHEN group_is_prefix THEN 1 ELSE 2 END AS tier
FROM grouped
ORDER BY tier ASC, area_sum DESC, representative_id ASC
LIMIT %(limit)s
"""

_PHASE2_SQL = """
WITH """ + _MATCHED_CTE.format(
    is_exact_column="",
    pnu_filter="AND pnu = ANY(%(top_pnus)s)",
    word_conditions="{word_conditions}",
) + _FILTERED_CTES + """,
normal_rows AS (
    SELECT id, pnu, group_key, name, bjd_name, jibun, dong_name, use_name,
           floors_above, total_floor_area_m2
    FROM filtered
    WHERE pnu <> ALL(%(all_blank_pnus)s)
),
blank_rows AS (
    SELECT DISTINCT ON (f.pnu)
        f.id, f.pnu, f.group_key, f.name, f.bjd_name, f.jibun, f.dong_name, f.use_name,
        f.floors_above, f.total_floor_area_m2
    FROM filtered f
    JOIN building b ON b.id = f.id
    WHERE f.pnu = ANY(%(all_blank_pnus)s)
    ORDER BY f.pnu, ST_Area(b.geom::geography) DESC, f.id
)
SELECT * FROM normal_rows
UNION ALL
SELECT * FROM blank_rows
"""

_CENTER_SQL = """
SELECT id, ST_X(ST_Centroid(geom)) AS lon, ST_Y(ST_Centroid(geom)) AS lat
FROM building
WHERE id = ANY(%(ids)s)
"""


def _escape_like(word: str) -> str:
    return word.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _split_words(q: str) -> list[str]:
    return [w for w in _WHITESPACE_RE.split(q.strip()) if w]


def _nospace_lower(value: str) -> str:
    return value.replace(" ", "").lower()


def _null_if_zero(value):
    return None if value == 0 else value


def _natural_key(text: str) -> list:
    return [int(token) if token.isdigit() else token for token in _TOKEN_RE.findall(text)]


def _dong_sort_key(building: dict):
    dong_name = building["dong_name"]
    if not dong_name:
        area = building["total_floor_area_m2"] or 0
        return (2, [], -area, building["id"])
    tier = 0 if dong_name[0].isdigit() else 1
    return (tier, _natural_key(dong_name), 0, building["id"])


def _word_conditions(words: list[str], prefix: str) -> tuple[str, dict]:
    clauses = []
    params = {}
    for i, word in enumerate(words):
        key = f"{prefix}{i}"
        params[key] = "%" + _escape_like(word) + "%"
        clauses.append(
            f"(replace(coalesce(name, '') || coalesce(dong_name, ''), ' ', '') ILIKE %({key})s "
            f"OR replace(coalesce(bjd_name, '') || coalesce(jibun, ''), ' ', '') ILIKE %({key})s)"
        )
    return " AND ".join(clauses), params


def _fetch_dicts(sql: str, params: dict) -> list[dict]:
    with connection.cursor() as cur:
        cur.execute(sql, params)
        columns = [col[0] for col in cur.description]
        return [dict(zip(columns, row)) for row in cur.fetchall()]


def search_buildings(q: str, limit: int = SEARCH_LIMIT) -> list[dict]:
    words = _split_words(q)
    if not words:
        return []

    nospace_query = _nospace_lower(q)
    word_sql, word_params = _word_conditions(words, "p")
    base_params = {
        **word_params,
        "words_lower": [w.lower() for w in words],
        "nospace_query": nospace_query,
    }

    phase1_params = {**base_params, "limit": limit}
    groups = _fetch_dicts(_PHASE1_SQL.format(word_conditions=word_sql), phase1_params)
    if not groups:
        return []

    top_pnus = list({g["pnu"] for g in groups})
    all_blank_pnus = list({g["pnu"] for g in groups if g["group_all_blank"]})
    phase2_params = {
        **base_params,
        "top_pnus": top_pnus,
        "all_blank_pnus": all_blank_pnus,
    }
    detail_rows = _fetch_dicts(_PHASE2_SQL.format(word_conditions=word_sql), phase2_params)

    buckets: dict[tuple, list[dict]] = {}
    for row in detail_rows:
        buckets.setdefault((row["pnu"], row["group_key"]), []).append(row)

    groups_with_members = []
    for g in groups:
        members = buckets.get((g["pnu"], g["group_key"]), [])
        if not members:
            continue
        representative_id = members[0]["id"] if g["group_all_blank"] else g["representative_id"]
        groups_with_members.append((g, members, representative_id))

    centers = {
        row["id"]: {"lon": row["lon"], "lat": row["lat"]}
        for row in _fetch_dicts(_CENTER_SQL, {"ids": [rep_id for _, _, rep_id in groups_with_members]})
    }

    results = []
    for g, members, representative_id in groups_with_members:
        representative = next((m for m in members if m["id"] == representative_id), members[0])
        members_sorted = sorted(members, key=_dong_sort_key)
        results.append(
            {
                "id": representative["id"],
                "pnu": g["pnu"],
                "address": format_building_address(representative["bjd_name"], representative["jibun"]),
                "name": representative["name"],
                "center": centers.get(representative["id"], {"lon": None, "lat": None}),
                "building_count": len(members_sorted),
                "buildings": [
                    {
                        "id": m["id"],
                        "dong_name": m["dong_name"],
                        "use_name": m["use_name"],
                        "floors_above": _null_if_zero(m["floors_above"]),
                        "total_floor_area_m2": _null_if_zero(m["total_floor_area_m2"]),
                    }
                    for m in members_sorted
                ],
            }
        )
    return results
