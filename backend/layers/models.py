from django.db import models


class MapLayer(models.Model):
    """레이어 레지스트리(spec 10-2). 프론트는 /api/layers 목록만 받아 그린다."""

    class SourceType(models.TextChoices):
        VECTOR_TILE = "vector_tile", "벡터 타일"
        GEOJSON = "geojson", "GeoJSON"
        TITILER = "titiler", "위성 타일(TiTiler)"
        WMS = "wms", "WMS"
        # spec 10-2 표엔 4종만 있지만, "배경지도"(OSM 래스터 타일) 행을 등록하려면 하나가
        # 더 필요해서 추가했다(문서에 없는 값, 이번 플랜 리뷰에서 확정).
        RASTER_TILE = "raster_tile", "이미지 타일"

    class Kind(models.TextChoices):
        BACKGROUND = "background", "배경"
        ANALYSIS = "analysis", "분석"

    # name은 화면 표시용이라 바뀔 수 있다(예: "(10m 해상도)" 접미사 추가) — seed_map_layers의
    # upsert 키, crime_layer_id() 같은 다른 앱의 조회 키는 반드시 slug를 쓴다(0002~0004
    # 마이그레이션에서 기존 행에 name 기준으로 한 번 채워 넣는다).
    slug = models.SlugField(max_length=50, unique=True)
    name = models.CharField(max_length=100, unique=True)
    group = models.CharField(max_length=50)
    kind = models.CharField("종류", max_length=20, choices=Kind.choices, default=Kind.ANALYSIS)
    order = models.IntegerField(default=0)
    source_type = models.CharField("제공 방식", max_length=20, choices=SourceType.choices)
    source_params = models.JSONField(default=dict, blank=True)
    min_zoom = models.IntegerField(null=True, blank=True)
    max_zoom = models.IntegerField(null=True, blank=True)
    opacity = models.FloatField(default=1.0)
    default_visible = models.BooleanField(default=False)
    legend = models.JSONField(null=True, blank=True)
    notice = models.TextField(null=True, blank=True)
    attribution = models.CharField(max_length=255, null=True, blank=True)
    synced_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "map_layer"
        verbose_name = verbose_name_plural = "지도 레이어"
        ordering = ["order"]

    def __str__(self):
        return self.name
