"""map_layer의 '범죄 발생 밀도 등급' 행을 찾는 작은 헬퍼(safety_sync가 타일 캐시를 비울 때 쓴다)."""
from layers.models import MapLayer

CRIME_LAYER_SLUG = "crime_hotspot"


def crime_layer_id() -> int | None:
    return MapLayer.objects.filter(slug=CRIME_LAYER_SLUG).values_list("id", flat=True).first()
