from django.contrib import admin
from django.contrib.gis.db.models import GeometryField

GEOMETRY_SUMMARY_SUFFIX = "_summary"


def describe_geometry(geom) -> str:
    if geom is None:
        return "-"
    minx, miny, maxx, maxy = geom.extent
    return (
        f"{geom.geom_type}, 점 {geom.num_coords:,}개, "
        f"경도 {minx:.5f}~{maxx:.5f}, 위도 {miny:.5f}~{maxy:.5f}"
    )


def _geometry_summary(field):
    @admin.display(description=field.verbose_name)
    def summary(obj):
        return describe_geometry(getattr(obj, field.name))

    return summary


class ViewOnlyAdmin(admin.ModelAdmin):
    """추가와 수정을 막고 보기와 삭제만 둔다."""

    def __init__(self, model, admin_site):
        super().__init__(model, admin_site)
        for field in model._meta.fields:
            if isinstance(field, GeometryField):
                setattr(self, field.name + GEOMETRY_SUMMARY_SUFFIX, _geometry_summary(field))

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def get_fields(self, request, obj=None):
        if self.fields:
            return self.fields
        excluded = self.exclude or ()
        return [
            field.name + GEOMETRY_SUMMARY_SUFFIX if isinstance(field, GeometryField) else field.name
            for field in self.model._meta.fields
            if field.name not in excluded
        ]

    def get_readonly_fields(self, request, obj=None):
        return self.get_fields(request, obj)


class ReadOnlyAdmin(ViewOnlyAdmin):
    """수집하거나 계산한 데이터용. 삭제까지 막는다.

    Django admin은 함께 지워질 모델의 삭제 권한도 검사한다. 회원처럼 지울 수 있어야 하는
    모델에 딸린 데이터에는 이 클래스를 쓰지 않는다(ViewOnlyAdmin을 쓴다).
    """

    def has_delete_permission(self, request, obj=None):
        return False
