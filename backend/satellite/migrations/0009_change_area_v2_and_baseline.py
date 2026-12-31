# v1 행을 지우거나 값을 바꾸지 않고, v2가 쓸 필드만 null 허용으로 더한다. geom은
# AlterField의 자동 캐스팅에 기대지 않고 ST_Multi로 명시적으로 바꾼다 — 그래서 이 타입
# 변경만 SeparateDatabaseAndState로 분리해 SQL을 직접 쓴다.
import django.contrib.gis.db.models.fields
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("buildings", "0001_initial"),
        ("satellite", "0008_rasterproduct_composited_at"),
    ]

    operations = [
        migrations.AddField(
            model_name="changearea",
            name="kind",
            field=models.CharField(
                blank=True,
                choices=[("cleared", "cleared"), ("filled", "filled")],
                max_length=10,
                null=True,
            ),
        ),
        migrations.AddField(
            model_name="changearea",
            name="delta_brightness",
            field=models.FloatField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="changearea",
            name="soil_tone_median",
            field=models.FloatField(blank=True, null=True),
        ),
        migrations.AlterField(
            model_name="changearea",
            name="delta_ndbi",
            field=models.FloatField(blank=True, null=True),
        ),
        migrations.RunSQL(
            # v1 행은 delta_ndbi가 항상 채워져 있어 안 지워진다. v2 행(delta_ndbi가 null)을
            # 되돌릴 때 먼저 지워야 바로 다음(역방향) 단계가 delta_ndbi를 다시 NOT NULL로
            # 바꿀 수 있다 — 안 지우면 null인 v2 행 때문에 그 ALTER가 실패한다(실제로
            # 재현됨).
            sql=migrations.RunSQL.noop,
            reverse_sql="DELETE FROM change_area WHERE delta_ndbi IS NULL;",
        ),
        migrations.AddIndex(
            model_name="changearea",
            index=models.Index(fields=["kind"], name="change_area_kind_idx"),
        ),
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AlterField(
                    model_name="changearea",
                    name="geom",
                    field=django.contrib.gis.db.models.fields.MultiPolygonField(srid=4326),
                ),
            ],
            database_operations=[
                migrations.RunSQL(
                    sql=(
                        "ALTER TABLE change_area "
                        "ALTER COLUMN geom TYPE geometry(MultiPolygon,4326) "
                        "USING ST_Multi(geom);"
                    ),
                    reverse_sql=(
                        # 되돌리면 v2가 만든, 조각이 여럿인 MultiPolygon은 첫 조각만 남고
                        # 나머지는 손실된다 — v1 행은 원래 조각이 하나뿐이라 영향이 없다.
                        "ALTER TABLE change_area "
                        "ALTER COLUMN geom TYPE geometry(Polygon,4326) "
                        "USING ST_GeometryN(geom, 1);"
                    ),
                ),
            ],
        ),
        migrations.CreateModel(
            name="ChangeActivityBaseline",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                ("radius_m", models.IntegerField()),
                ("sample_count", models.IntegerField()),
                ("pct_zero", models.FloatField()),
                ("p25_area_m2", models.FloatField()),
                ("p50_area_m2", models.FloatField()),
                ("p67_area_m2", models.FloatField()),
                ("p75_area_m2", models.FloatField()),
                ("p90_area_m2", models.FloatField()),
                ("computed_at", models.DateTimeField()),
                (
                    "product",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE, to="satellite.rasterproduct"
                    ),
                ),
                (
                    "region",
                    models.ForeignKey(
                        db_column="region_code",
                        on_delete=django.db.models.deletion.CASCADE,
                        to="buildings.region",
                    ),
                ),
            ],
            options={
                "db_table": "change_activity_baseline",
            },
        ),
        migrations.AddConstraint(
            model_name="changeactivitybaseline",
            constraint=models.UniqueConstraint(
                fields=("region", "radius_m", "product"),
                name="uq_change_baseline_region_radius_product",
            ),
        ),
    ]
