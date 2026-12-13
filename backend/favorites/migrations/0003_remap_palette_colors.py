from django.db import migrations

# D-2c: 즐겨찾기 팔레트를 임시 색에서 오방색 팔레트로 바꾼 데이터 이관. 옛 빨강·주황은 새
# 적색 하나로, 옛 파랑·청록은 새 청색 하나로 합쳐져 그 두 쌍은 완전히 되돌릴 수 없다.
OLD_TO_NEW = {
    "#e8590c": "#b4584a",  # 주황 -> 적색(빨강과 합쳐짐)
    "#2f9e44": "#6e8b5e",  # 초록 -> 녹색
    "#1971c2": "#4f6d8a",  # 파랑 -> 청색(청록과 합쳐짐)
    "#e03131": "#b4584a",  # 빨강 -> 적색
    "#ae3ec9": "#7e6a8c",  # 보라 -> 자색
    "#f08c00": "#c9a447",  # 노랑 -> 황색
    "#0c8599": "#4f6d8a",  # 청록 -> 청색
    "#495057": "#4a4540",  # 회색 -> 흑색
}

# 역방향은 합쳐진 두 쌍 때문에 못 되돌리니 대표 색(옛 팔레트에서 먼저 나온 쪽)으로만 되돌린다.
# 옛 팔레트에 짝이 없던 백색·홍색은 그대로 둔다(noop) — 억지로 옛 색에 끼워 맞추지 않는다.
NEW_TO_OLD = {
    "#b4584a": "#e8590c",  # 적색 -> 주황(대표)
    "#6e8b5e": "#2f9e44",  # 녹색 -> 초록
    "#4f6d8a": "#1971c2",  # 청색 -> 파랑(대표)
    "#7e6a8c": "#ae3ec9",  # 자색 -> 보라
    "#c9a447": "#f08c00",  # 황색 -> 노랑
    "#4a4540": "#495057",  # 흑색 -> 회색
}


def _remap(apps, mapping):
    FavoriteFolder = apps.get_model("favorites", "FavoriteFolder")
    UserBuilding = apps.get_model("favorites", "UserBuilding")
    for model in (FavoriteFolder, UserBuilding):
        for old, new in mapping.items():
            model.objects.filter(color=old).update(color=new)


def remap_forward(apps, schema_editor):
    _remap(apps, OLD_TO_NEW)


def remap_backward(apps, schema_editor):
    _remap(apps, NEW_TO_OLD)


class Migration(migrations.Migration):

    dependencies = [
        ("favorites", "0002_shorten_folder_index_name"),
    ]

    operations = [
        migrations.RunPython(remap_forward, remap_backward),
    ]
