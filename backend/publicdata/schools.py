"""건물 -> 배정 초등학교(2차 확장 4단계 F7) raw SQL 헬퍼. crime/radius_stats.py와 같은 결."""
from django.db import connection

_ASSIGNED_SCHOOL_SQL = """
WITH b AS (SELECT ST_PointOnSurface(geom) AS pt FROM building WHERE id = %(building_id)s),
zone AS (
    SELECT sz.zone_id, sz.name, sz.is_shared, sz.source_date
    FROM school_zone sz, b
    WHERE sz.is_active = true AND ST_Contains(sz.geom, b.pt)
    ORDER BY sz.zone_id
    LIMIT 1
)
SELECT
    zone.name, zone.is_shared, zone.source_date,
    s.school_id, s.name AS school_name, s.is_branch,
    ST_Distance(s.geom::geography, b.pt::geography) AS distance_m
FROM zone
LEFT JOIN school_zone_school zs ON zs.zone_id = zone.zone_id
LEFT JOIN school s ON s.school_id = zs.school_id AND s.is_active = true, b
ORDER BY distance_m NULLS LAST
"""


def find_assigned_elementary_school(building) -> dict | None:
    """들어가는 통학구역이 없으면 None(가까운 구역으로 대신하지 않음). 공동 구역이면 학교를
    전부 거리순으로 돌려준다(하나를 고르지 않음). 구역은 있는데 쓸 수 있는 학교가 없으면
    (연결은 있지만 위치 파일에 없는 학교뿐인 경우) schools는 빈 리스트다."""
    with connection.cursor() as cur:
        cur.execute(_ASSIGNED_SCHOOL_SQL, {"building_id": building.id})
        rows = cur.fetchall()

    if not rows:
        return None

    zone_name, is_shared, source_date, *_ = rows[0]
    schools = [
        {
            "school_id": school_id,
            "name": name,
            "is_branch": is_branch,
            "distance_m": round(distance_m, 1),
        }
        for _, _, _, school_id, name, is_branch, distance_m in rows
        if school_id is not None
    ]
    return {
        "zone_name": zone_name,
        "is_shared": is_shared,
        "source_date": source_date,
        "schools": schools,
    }
