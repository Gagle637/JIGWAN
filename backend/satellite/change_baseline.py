""""활발한 편" 판정에 쓸 분포만 계산·저장한다 — 분류 기준(p33/p67 등)은 아직 안 정한다
(재계산 뒤 분포를 보고 사람이 기준을 정한다). 건물별 결과는 저장하지 않는다(CLAUDE.md) —
region 단위로 반경마다 한 행이다."""
import logging

from django.db import connection, transaction
from django.utils import timezone

from buildings.models import Region
from core.jobs import SkipJob

from .change_detection import CHANGE_ALGO_VERSION
from .models import ChangeActivityBaseline, RasterProduct

logger = logging.getLogger(__name__)

RADII_M = (500, 1000)

# GEOS 3.9.0(PostGIS 3.4.3)의 OverlayNG가 완전 포함 관계에서 ST_Intersection을 빈
# 지오메트리로 돌리는 버그가 있어 gridSize를 준다(radius_stats.py와 같은 상수·이유).
_OVERLAY_GRID_SIZE_DEG = 0.0000001

_DISTRIBUTION_SQL = """
WITH apartment AS (
    SELECT DISTINCT ON (pnu)
        id,
        ST_Buffer(geom::geography, %(radius_m)s)::geometry AS buffer_geom
    FROM building
    WHERE is_active = true
      AND bjd_code LIKE %(bjd_prefix)s
      AND use_name LIKE %(use_name_pattern)s
    ORDER BY pnu, id
),
per_building AS (
    SELECT
        a.id,
        COALESCE(
            SUM(ST_Area(ST_Intersection(ca.geom, a.buffer_geom, %(grid_size)s)::geography)),
            0
        ) AS total_area_m2
    FROM apartment a
    LEFT JOIN change_area ca
        ON ca.product_id = %(product_id)s
       AND ST_Intersects(ca.geom, a.buffer_geom)
    GROUP BY a.id
)
SELECT
    COUNT(*) AS sample_count,
    AVG((total_area_m2 <= 0)::int) AS pct_zero,
    percentile_cont(0.25) WITHIN GROUP (ORDER BY total_area_m2) AS p25,
    percentile_cont(0.50) WITHIN GROUP (ORDER BY total_area_m2) AS p50,
    percentile_cont(0.67) WITHIN GROUP (ORDER BY total_area_m2) AS p67,
    percentile_cont(0.75) WITHIN GROUP (ORDER BY total_area_m2) AS p75,
    percentile_cont(0.90) WITHIN GROUP (ORDER BY total_area_m2) AS p90
FROM per_building
"""


def run_change_baseline(sido_code: str) -> dict:
    """공동주택 전체(필지=PNU마다 한 번만, 동 많은 단지가 여러 번 안 들어가게)를 표본으로,
    가장 최근 게시된 여름 change_mask(v2) 기준 500m·1000m 반경의 변화 면적 분포를 구해
    ChangeActivityBaseline에 저장한다. 게시된 change_mask(v2)가 전혀 없으면(아직 한 번도
    변화 계산이 안 끝남) SkipJob으로 건너뛴다."""
    product = (
        RasterProduct.objects.filter(
            region_code=sido_code,
            product_type="change_mask",
            season="summer",
            is_published=True,
            algo_version=CHANGE_ALGO_VERSION,
        )
        .order_by("-year")
        .first()
    )
    if product is None:
        raise SkipJob(f"{sido_code} — 게시된 change_mask(v2)가 아직 없음")

    region = Region.objects.get(region_code=sido_code)
    now = timezone.now()
    computed_radii = []

    with transaction.atomic():
        for radius_m in RADII_M:
            with connection.cursor() as cur:
                cur.execute(
                    _DISTRIBUTION_SQL,
                    {
                        "bjd_prefix": f"{sido_code}%",
                        "use_name_pattern": "%공동주택%",
                        "radius_m": radius_m,
                        "product_id": product.id,
                        "grid_size": _OVERLAY_GRID_SIZE_DEG,
                    },
                )
                row = cur.fetchone()
            sample_count, pct_zero, p25, p50, p67, p75, p90 = row
            if not sample_count:
                continue
            ChangeActivityBaseline.objects.update_or_create(
                region=region,
                radius_m=radius_m,
                product=product,
                defaults={
                    "sample_count": sample_count,
                    "pct_zero": float(pct_zero or 0.0),
                    "p25_area_m2": float(p25 or 0.0),
                    "p50_area_m2": float(p50 or 0.0),
                    "p67_area_m2": float(p67 or 0.0),
                    "p75_area_m2": float(p75 or 0.0),
                    "p90_area_m2": float(p90 or 0.0),
                    "computed_at": now,
                },
            )
            computed_radii.append(radius_m)

    logger.info(
        "change_baseline sido=%s product=%s radii=%s", sido_code, product.id, computed_radii
    )
    return {"product_id": product.id, "radii": computed_radii}
