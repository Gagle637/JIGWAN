from django.contrib import admin
from django.contrib.admin.utils import lookup_field
from django.contrib.gis.db.models import GeometryField
from django.core.exceptions import FieldDoesNotExist
from django.db.models import BooleanField

from config.admin_site import model_display_name

GEOMETRY_SUMMARY_SUFFIX = "_summary"
COLUMN_SUFFIX = "_column"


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


def _labeled_filter(label):
    def create(*args, **kwargs):
        list_filter = admin.FieldListFilter.create(*args, **kwargs)
        list_filter.title = label
        return list_filter

    return create


def _geometry_names(model) -> list[str]:
    return [field.name for field in model._meta.fields if isinstance(field, GeometryField)]


class KoreanListMixin:
    """목록 제목을 "리포트 목록"처럼 짧게 쓰고, 목록에 보이는 칸 이름을 한국어로 바꾼다.

    칸 이름을 모델의 verbose_name에 넣으면 마이그레이션이 생기므로 column_labels에 적는다.
    """

    column_labels = {}

    def __init__(self, model, admin_site):
        super().__init__(model, admin_site)
        for name, label in self.column_labels.items():
            if name in self.list_display:
                setattr(self, name + COLUMN_SUFFIX, self._labeled_column(name, label))

    def _labeled_column(self, name, label):
        try:
            field = self.model._meta.get_field(name)
        except FieldDoesNotExist:
            field = None
        source = getattr(self, name, None) or getattr(self.model, name, None)
        ordering = name if field else getattr(source, "admin_order_field", None)

        @admin.display(
            description=label, ordering=ordering, boolean=isinstance(field, BooleanField) or None
        )
        def column(obj):
            value = lookup_field(name, obj, self)[2]
            return dict(field.flatchoices).get(value, value) if field else value

        return column

    def get_list_display(self, request):
        return [
            name + COLUMN_SUFFIX if name in self.column_labels else name
            for name in super().get_list_display(request)
        ]

    def get_list_filter(self, request):
        return [
            (name, _labeled_filter(self.column_labels[name]))
            if isinstance(name, str) and name in self.column_labels else name
            for name in super().get_list_filter(request)
        ]

    def changelist_view(self, request, extra_context=None):
        title = f"{model_display_name(self.model)} 목록"
        return super().changelist_view(request, {"title": title, **(extra_context or {})})


class ViewOnlyAdmin(KoreanListMixin, admin.ModelAdmin):
    """추가와 수정을 막고 보기와 삭제만 둔다."""

    def __init__(self, model, admin_site):
        super().__init__(model, admin_site)
        for field in model._meta.fields:
            if isinstance(field, GeometryField):
                setattr(self, field.name + GEOMETRY_SUMMARY_SUFFIX, _geometry_summary(field))

    def get_queryset(self, request):
        """목록의 연결 칸을 한 번에 읽되, 목록에 안 쓰는 큰 도형은 읽지 않는다."""
        relations = [
            field for field in self.model._meta.fields
            if field.is_relation and field.name in self.list_display
        ]
        deferred = _geometry_names(self.model) + [
            f"{field.name}__{name}"
            for field in relations
            for name in _geometry_names(field.related_model)
        ]
        queryset = super().get_queryset(request)
        if relations:
            queryset = queryset.select_related(*(field.name for field in relations))
        return queryset.defer(*deferred) if deferred else queryset

    def change_view(self, request, object_id, form_url="", extra_context=None):
        title = f"{model_display_name(self.model)} 보기"
        return super().change_view(
            request, object_id, form_url, {"title": title, **(extra_context or {})}
        )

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
