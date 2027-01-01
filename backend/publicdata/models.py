from django.contrib.gis.db import models as gis_models
from django.db import models


class Trade(models.Model):
    """국토부 실거래가(plan.md 8-2 기본 컬럼 + 매칭/모니터링에 필요한 컬럼, spec 8-1·8-7)."""

    class HouseType(models.TextChoices):
        APARTMENT = "apartment", "아파트"
        OFFICETEL = "officetel", "오피스텔"
        ROW_HOUSE = "row_house", "연립다세대"
        DETACHED = "detached", "단독다가구"

    class DealType(models.TextChoices):
        SALE = "sale", "매매"
        RENT = "rent", "전월세"

    class ContractType(models.TextChoices):
        NEW = "new", "신규"
        RENEWAL = "renewal", "갱신"

    sgg_code = models.CharField(max_length=5)
    pnu = models.CharField(max_length=19, null=True, blank=True, db_index=True)
    house_type = models.CharField("집 종류", max_length=20, choices=HouseType.choices)
    deal_type = models.CharField("거래 종류", max_length=10, choices=DealType.choices)
    deal_ym = models.CharField(max_length=7)  # "YYYY-MM"
    deal_day = models.SmallIntegerField(null=True, blank=True)
    area_m2 = models.FloatField(null=True, blank=True)
    price = models.IntegerField(null=True, blank=True)  # 매매, 만원
    deposit = models.IntegerField(null=True, blank=True)  # 전월세 보증금, 만원
    monthly_rent = models.IntegerField(null=True, blank=True)  # 전월세 월세, 만원
    # 매매는 항상 null. 원본 contractType이 빈칸이거나 모르는 값이어도 null(추측하지 않음).
    contract_type = models.CharField(
        "계약 종류", max_length=10, choices=ContractType.choices, null=True, blank=True
    )

    # 매칭·모니터링용(plan.md 8-2 기본 목록에 없던 추가 컬럼, 4단계 플랜에서 확정)
    apt_seq = models.CharField(max_length=20, null=True, blank=True, db_index=True)
    building_name = models.CharField(max_length=150, null=True, blank=True)
    floor = models.SmallIntegerField(null=True, blank=True)
    build_year = models.SmallIntegerField(null=True, blank=True)
    is_canceled = models.BooleanField(default=False)
    canceled_at = models.DateField(null=True, blank=True)
    match_failure_reason = models.CharField(max_length=50, null=True, blank=True)
    raw_bjd_name = models.CharField(max_length=100, null=True, blank=True)
    raw_jibun = models.CharField(max_length=50, null=True, blank=True)

    geom = gis_models.PointField(srid=4326, null=True, blank=True)

    class Meta:
        db_table = "trade"
        verbose_name = verbose_name_plural = "실거래"
        indexes = [
            models.Index(fields=["pnu", "deal_ym"], name="trade_pnu_deal_ym_idx"),
            models.Index(
                fields=["house_type", "deal_type", "sgg_code", "deal_ym"],
                name="trade_type_sgg_ym_idx",
            ),
        ]

    def __str__(self):
        return f"{self.house_type}:{self.deal_type} {self.sgg_code} {self.deal_ym}"


class School(models.Model):
    """전국초중등학교위치표준데이터(한국교육시설안전원, 2차 확장 4단계 F7). 전국을 한 번에
    적재한다(지역 구분 없음 — 통학구역이 시도 경계를 넘을 수 있어서)."""

    class Level(models.TextChoices):
        ELEMENTARY = "elementary", "초등학교"
        MIDDLE = "middle", "중학교"
        HIGH = "high", "고등학교"

    school_id = models.CharField(max_length=20, primary_key=True)
    name = models.CharField(max_length=100)
    level = models.CharField("학교급", max_length=10, choices=Level.choices)
    establishment = models.CharField(max_length=20, null=True, blank=True)
    is_branch = models.BooleanField(default=False)
    status = models.CharField(max_length=20, null=True, blank=True)
    address = models.CharField(max_length=200, null=True, blank=True)
    geom = gis_models.PointField(srid=4326)
    is_active = models.BooleanField(default=True)
    source_date = models.DateField(null=True, blank=True)

    class Meta:
        db_table = "school"
        verbose_name = verbose_name_plural = "학교"

    def __str__(self):
        return f"{self.school_id} {self.name}"


class SchoolZone(models.Model):
    """한국교육시설안전원_초등학교통학구역(2차 확장 4단계 F7). is_shared=True면 그 구역에
    배정 학교가 여러 곳(공동 구역)이라는 뜻 — 하나로 추려내지 않는다."""

    zone_id = models.CharField(max_length=20, primary_key=True)
    # 실측: 보통 10자 안팎이나 특수구역은 변경 적용 시기 안내문이 그대로 붙어 100자를 넘는다(최대 114자).
    name = models.CharField(max_length=255, null=True, blank=True)
    is_shared = models.BooleanField(default=False)
    education_office = models.CharField(max_length=100, null=True, blank=True)
    geom = gis_models.MultiPolygonField(srid=4326)
    is_active = models.BooleanField(default=True)
    source_date = models.DateField(null=True, blank=True)

    class Meta:
        db_table = "school_zone"
        verbose_name = verbose_name_plural = "통학구역"

    def __str__(self):
        return f"{self.zone_id} {self.name}"


class SchoolZoneSchool(models.Model):
    """통학구역 ↔ 학교 연결(한국교육시설안전원_학교학구도연계정보). is_active 같은 추적
    컬럼이 없다 — 적재할 때마다 원본 파일 내용과 정확히 일치시킨다(소프트 삭제 아님)."""

    zone = models.ForeignKey(
        SchoolZone,
        on_delete=models.CASCADE,
        db_column="zone_id",
        to_field="zone_id",
        related_name="zone_schools",
    )
    school = models.ForeignKey(
        School,
        on_delete=models.CASCADE,
        db_column="school_id",
        to_field="school_id",
        related_name="zone_links",
    )

    class Meta:
        db_table = "school_zone_school"
        verbose_name = verbose_name_plural = "통학구역과 학교 연결"
        constraints = [
            models.UniqueConstraint(fields=["zone", "school"], name="school_zone_school_unique")
        ]

    def __str__(self):
        return f"{self.zone_id}:{self.school_id}"
