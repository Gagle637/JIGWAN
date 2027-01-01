from django.contrib import admin, messages
from django.contrib.admin.actions import delete_selected as default_delete_selected
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.core.exceptions import PermissionDenied
from django.db.models import CASCADE
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

from core.admin_base import KoreanListMixin
from favorites.models import FavoriteFolder, UserBuilding

from .models import User
from .services import delete_users


class UserAdmin(KoreanListMixin, DjangoUserAdmin):
    model = User
    ordering = ("email",)
    list_display = ("email", "is_staff", "is_active", "privacy_consent_at")
    column_labels = {
        "email": "이메일",
        "is_staff": "관리자 화면 사용",
        "privacy_consent_at": "개인정보 동의한 때",
    }
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("권한", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        (
            "기타",
            {
                "fields": (
                    "first_name",
                    "last_name",
                    "last_login",
                    "date_joined",
                    "privacy_consent_at",
                )
            },
        ),
    )
    add_fieldsets = (
        (None, {"fields": ("email", "password1", "password2")}),
    )
    search_fields = ("email",)

    actions = ("delete_selected",)

    def has_delete_permission(self, request, obj=None):
        if obj is not None and obj.pk == request.user.pk:
            return False
        return super().has_delete_permission(request, obj)

    @admin.action(permissions=["delete"], description=default_delete_selected.short_description)
    def delete_selected(self, request, queryset):
        if queryset.filter(pk=request.user.pk).exists():
            self.message_user(
                request,
                "지금 로그인한 계정은 지울 수 없습니다. 선택에서 빼고 다시 시도하세요.",
                messages.ERROR,
            )
            return None
        return default_delete_selected(self, request, queryset)

    def get_deleted_objects(self, objs, request):
        # 기본 구현은 delete_users가 먼저 끊는 폴더 연결까지 PROTECT로 보고 확인 화면에서
        # 삭제를 막는다. 함께 지워질 데이터를 직접 세고, 다른 회원이 걸린 연결만 막는다.
        users = list(objs)
        to_delete = [f"{User._meta.verbose_name}: {user}" for user in users]
        model_count = {User._meta.verbose_name_plural: len(users)}
        perms_needed = set()
        if not self.has_delete_permission(request):
            perms_needed.add(User._meta.verbose_name)

        for relation in User._meta.related_objects:
            if getattr(relation, "on_delete", None) is not CASCADE:
                continue
            related_model = relation.related_model
            count = related_model._base_manager.filter(
                **{f"{relation.field.name}__in": users}
            ).count()
            if not count:
                continue
            opts = related_model._meta
            to_delete.append(f"{opts.verbose_name}: {count}건")
            model_count[opts.verbose_name_plural] = count
            if self.admin_site.is_registered(related_model):
                related_admin = self.admin_site.get_model_admin(related_model)
                if not related_admin.has_delete_permission(request):
                    perms_needed.add(opts.verbose_name)

        protected = [
            f"{model._meta.verbose_name}: {obj}"
            for model, owner_lookup in ((UserBuilding, "folder"), (FavoriteFolder, "parent"))
            for obj in model.objects.filter(
                **{f"{owner_lookup}__user__in": users}
            ).exclude(user__in=users)
        ]
        return to_delete, model_count, perms_needed, protected

    def delete_model(self, request, obj):
        delete_users([obj])

    def delete_queryset(self, request, queryset):
        if queryset.filter(pk=request.user.pk).exists():
            raise PermissionDenied
        delete_users(queryset)


admin.site.register(User, UserAdmin)

admin.site.unregister([BlacklistedToken, OutstandingToken])
