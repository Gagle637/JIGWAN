from django.contrib.gis.db import models as gis_models
from django.db import models


class SatelliteScene(models.Model):
    """Sentinel-2 L2A 장면(spec 2장, plan.md 8-2 기본 목록 + 추가 컬럼, 6단계 플랜에서 확정)."""

    class Status(models.TextChoices):
        LISTED = "listed", "내려받기 전"  # 백필 dry run이 STAC 검색만 하고 아직 다운로드 전(spec 4장)
        READY = "ready", "완료"
        EXCLUDED = "excluded", "제외"  # 유효 화소 20% 미만(spec 2-3)
        FAILED = "failed", "실패"
        # 같은 (타일, 촬영일)이 더 높은 processing_baseline으로 재수집돼 대체된 행(버그 수정,
        # 0007). 합성 쿼리(status=ready)에서 자동으로 빠지고, COG 파일은 기간 조건 없이
        # 다음 정리 때 지워진다(행은 유지).
        SUPERSEDED = "superseded", "새 장면으로 대체"

    # 기본값을 일부러 안 둔다(다지역 지원 6단계, raster_product.region_code와 같은 이유).
    # scene_id는 더 이상 혼자 유일하지 않다 — 같은 MGRS 타일이 두 지역 모두에 걸치면
    # (대전·세종처럼) 같은 STAC scene_id를 두 지역이 각자 자기 격자로 다시 투영해 따로
    # 저장해야 하므로, 유일 제약을 (scene_id, region_code)로 바꿨다.
    region_code = models.CharField(max_length=2)
    scene_id = models.CharField(max_length=80)  # STAC item.id
    sensed_at = models.DateTimeField()
    mgrs_tile = models.CharField(max_length=10)
    cloud_pct = models.FloatField()
    processing_baseline = models.CharField(max_length=10)  # 예: "N0512"

    # MTD_MSIL2A.xml에서 읽은 반사율 변환 파라미터(spec 2-2). 구형 제품은 band_offsets가 전부 0.
    # listed 상태(다운로드 전)는 아직 MTD를 안 읽어서 null이다.
    band_offsets = models.JSONField(null=True, blank=True)  # {"B02": -1000, "B03": -1000, ...}
    boa_quantification_value = models.IntegerField(null=True, blank=True)

    valid_ratio = models.FloatField(null=True, blank=True)
    status = models.CharField("상태", max_length=10, choices=Status.choices)
    cog_path = models.CharField(max_length=255, null=True, blank=True)  # 반사율 5밴드(B02,B03,B04,B08,B11)
    scl_cog_path = models.CharField(max_length=255, null=True, blank=True)  # SCL 단일 밴드
    error = models.TextField(null=True, blank=True)
    # 실제로 다운로드·처리를 마친 시각(0007) — sensed_at(촬영일)과 다르다. 백필로 몇 년 전
    # 장면을 지금 받을 수도 있어 "수집 후 N일" 보관 규칙은 반드시 이걸 써야 한다. listed
    # 행(아직 다운로드 전)은 null.
    collected_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "satellite_scene"
        verbose_name = verbose_name_plural = "위성 장면"
        indexes = [
            models.Index(fields=["mgrs_tile", "sensed_at"], name="satellite_tile_sensed_idx")
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["scene_id", "region_code"], name="satellite_scene_id_region_uniq"
            )
        ]

    def __str__(self):
        return f"{self.scene_id} ({self.region_code})"


class RasterProduct(models.Model):
    """결과 카탈로그(spec 3-1). 계절 합성·변화 분석이 만드는 모든 결과 COG를 여기 등록한다."""

    class ProductType(models.TextChoices):
        NDVI = "ndvi", "식생지수(NDVI)"
        NDBI = "ndbi", "건물지수(NDBI)"
        GREEN_MASK = "green_mask", "녹지"
        TRUECOLOR = "truecolor", "위성사진"
        CHANGE_MASK = "change_mask", "개발 징후"

    class Season(models.TextChoices):
        SPRING = "spring", "봄"
        SUMMER = "summer", "여름"
        FALL = "fall", "가을"
        WINTER = "winter", "겨울"

    # 기본값을 일부러 안 둔다(다지역 지원 5단계) — 지역 코드 없이 저장하면 안 되므로, 기존
    # 행을 채우는 "30"은 마이그레이션에만 있고(preserve_default=False) 모델에는 없다.
    region_code = models.CharField(max_length=2)
    product_type = models.CharField("종류", max_length=20, choices=ProductType.choices)
    year = models.IntegerField()
    season = models.CharField("계절", max_length=10, choices=Season.choices)
    period_start = models.DateField()
    period_end = models.DateField()
    compare_period = models.CharField(max_length=5, null=True, blank=True)  # "1y"/"2y"/"3y", change_mask만
    bbox = gis_models.PolygonField(srid=4326)
    crs = models.CharField(max_length=20, default="EPSG:32652")
    resolution_m = models.IntegerField(default=10)
    cog_path = models.CharField(max_length=255)
    algo_version = models.CharField(max_length=20)
    scene_ids = models.JSONField()
    valid_ratio = models.FloatField(null=True, blank=True)
    is_published = models.BooleanField(default=False)
    # 이 합성이 실제로 완료된 시각(0008) — period_end(계절 달력상 끝)와 다르다. 몰아서
    # 백필하면(예: 2023년 여름을 지금 합성) period_end는 몇 년 전인데 합성은 방금 끝난다 —
    # 장면 COG "합성 후 90일" 보관 규칙은 반드시 이걸 써야 한다(실측 사고로 확인됨:
    # period_end 기준으로 백필 직후 장면을 바로 지워버렸다).
    composited_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "raster_product"
        verbose_name = verbose_name_plural = "위성 결과"
        indexes = [
            models.Index(
                fields=["region_code", "product_type", "period_start"],
                name="raster_product_type_period_idx",
            )
        ]

    def __str__(self):
        return (
            f"{self.get_product_type_display()} {self.year}년 {self.get_season_display()} "
            f"({self.algo_version})"
        )


class ChangeArea(models.Model):
    """변화 분석이 만드는 변화 폴리곤(spec 3-1·5-4, plan.md 8-2).

    v1(algo_version="green_v1")과 v2(algo_version="change_v2")가 같은 테이블에 공존한다.
    v1 행은 kind·delta_brightness·soil_tone_median이 null이고 delta_ndbi가 채워져 있다.
    v2 행은 반대로 delta_ndbi가 null이고 나머지가 채워진다 — 어느 쪽도 지우지 않는다
    (되돌리기는 radius_stats의 조회 필터를 바꾸는 것만으로 되고, 이 테이블 자체는 안
    건드린다).
    """

    class Kind(models.TextChoices):
        CLEARED = "cleared", "헐린 땅"  # 헐린 땅
        FILLED = "filled", "채워진 땅"  # 채워진 땅

    product = models.ForeignKey(
        RasterProduct, on_delete=models.CASCADE, related_name="change_areas"
    )
    # "1y"/"2y"/"3y". v1은 "이 비교에서 나온 결과"의 뜻이었고, v2는 "구역 안 화소 중 가장
    # 많은 화소가 걸린(가장 가까운) 비교 기간"의 뜻이다(각 화소의 최솟값 offset의 최빈값).
    period = models.CharField(max_length=5)
    area_m2 = models.FloatField()
    delta_ndvi = models.FloatField()
    # v1 전용(ΔNDBI). v2는 안 쓰고 null로 둔다 — 지우지 않고 비울 수 있게만 한다.
    delta_ndbi = models.FloatField(null=True, blank=True)
    # v2 전용. v1 행은 null.
    kind = models.CharField("종류", max_length=10, choices=Kind.choices, null=True, blank=True)
    delta_brightness = models.FloatField(null=True, blank=True)
    soil_tone_median = models.FloatField(null=True, blank=True)
    geom = gis_models.MultiPolygonField(srid=4326)

    class Meta:
        db_table = "change_area"
        verbose_name = verbose_name_plural = "개발 징후 구역"
        indexes = [models.Index(fields=["kind"], name="change_area_kind_idx")]

    def __str__(self):
        return f"change_area#{self.pk} ({self.period})"


class RegionStat(models.Model):
    """구·시 평균 녹지율(지역 기준선, plan.md 8-2). region은 buildings 앱의 Region을 참조한다."""

    region = models.ForeignKey(
        "buildings.Region",
        on_delete=models.CASCADE,
        db_column="region_code",
        to_field="region_code",
    )
    product = models.ForeignKey(RasterProduct, on_delete=models.CASCADE)
    green_ratio = models.FloatField()

    class Meta:
        db_table = "region_stat"
        verbose_name = verbose_name_plural = "지역 평균 녹지율"
        constraints = [
            models.UniqueConstraint(
                fields=["region", "product"], name="uq_region_stat_region_product"
            )
        ]

    def __str__(self):
        return f"{self.region_id} / {self.product_id}: {self.green_ratio}"


class ChangeActivityBaseline(models.Model):
    """"활발한 편" 판정에 쓸 분포 스냅샷.

    대전 공동주택 전체(필지=PNU마다 한 번)를 표본으로, 반경 안 변화 면적 합계의 분포를
    담는다. 건물별 결과는 저장하지 않는다(CLAUDE.md 원칙) — 지역(region) 단위로 반경마다
    한 행뿐이다. p33/p67 같은 고정 분류 기준은 아직 없다 — 이 분포를 보고 사람이 기준을
    정한다. product는 이 분포를 낼 때 쓴 최신 여름 change_mask 산출물(v2, compare_period
    구분 없는 단일 행)이다.
    """

    region = models.ForeignKey(
        "buildings.Region",
        on_delete=models.CASCADE,
        db_column="region_code",
        to_field="region_code",
    )
    radius_m = models.IntegerField()
    product = models.ForeignKey(RasterProduct, on_delete=models.CASCADE)
    sample_count = models.IntegerField()
    pct_zero = models.FloatField()  # 변화가 0인 표본 비율(0~1)
    p25_area_m2 = models.FloatField()
    p50_area_m2 = models.FloatField()
    p67_area_m2 = models.FloatField()
    p75_area_m2 = models.FloatField()
    p90_area_m2 = models.FloatField()
    computed_at = models.DateTimeField()

    class Meta:
        db_table = "change_activity_baseline"
        verbose_name = verbose_name_plural = "개발 징후 분포"
        constraints = [
            models.UniqueConstraint(
                fields=["region", "radius_m", "product"],
                name="uq_change_baseline_region_radius_product",
            )
        ]

    def __str__(self):
        return f"change_activity_baseline({self.region_id}, {self.radius_m}m, product={self.product_id})"
