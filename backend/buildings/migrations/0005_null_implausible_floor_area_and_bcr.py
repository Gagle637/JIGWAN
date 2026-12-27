from django.db import migrations

from buildings.mapping import _is_bcr_pct_implausible, _is_total_floor_area_implausible


def null_implausible_floor_area_and_bcr(apps, schema_editor):
    Building = apps.get_model("buildings", "Building")

    floor_area_ids = [
        building.id
        for building in Building.objects.only(
            "id", "total_floor_area_m2", "building_area_m2", "floors_above", "floors_below"
        ).iterator()
        if _is_total_floor_area_implausible(
            building.total_floor_area_m2,
            building.building_area_m2,
            building.floors_above,
            building.floors_below,
        )
    ]
    if floor_area_ids:
        Building.objects.filter(id__in=floor_area_ids).update(total_floor_area_m2=None)

    bcr_pct_ids = [
        building.id
        for building in Building.objects.only("id", "bcr_pct").iterator()
        if _is_bcr_pct_implausible(building.bcr_pct)
    ]
    if bcr_pct_ids:
        Building.objects.filter(id__in=bcr_pct_ids).update(bcr_pct=None)


def noop_reverse(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("buildings", "0004_search_nospace_indexes"),
    ]

    operations = [
        migrations.RunPython(null_implausible_floor_area_and_bcr, noop_reverse),
    ]
