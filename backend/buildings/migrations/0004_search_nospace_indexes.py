from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("buildings", "0003_region_parent_to_field"),
    ]

    operations = [
        migrations.RunSQL(
            sql=(
                "CREATE INDEX building_name_dong_nospace_trgm_idx ON building USING GIN "
                "((replace(coalesce(name, '') || coalesce(dong_name, ''), ' ', '')) gin_trgm_ops);"
            ),
            reverse_sql="DROP INDEX IF EXISTS building_name_dong_nospace_trgm_idx;",
        ),
        migrations.RunSQL(
            sql=(
                "CREATE INDEX building_bjd_jibun_nospace_trgm_idx ON building USING GIN "
                "((replace(coalesce(bjd_name, '') || coalesce(jibun, ''), ' ', '')) gin_trgm_ops);"
            ),
            reverse_sql="DROP INDEX IF EXISTS building_bjd_jibun_nospace_trgm_idx;",
        ),
        migrations.RunSQL(
            sql="ANALYZE building;",
            reverse_sql=migrations.RunSQL.noop,
        ),
    ]
