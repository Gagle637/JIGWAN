from django.contrib import admin

from core.admin_base import ViewOnlyAdmin

from .models import FavoriteFolder, UserBuilding


@admin.register(FavoriteFolder)
class FavoriteFolderAdmin(ViewOnlyAdmin):
    list_display = ("id", "user", "parent", "name", "is_hidden", "sort_order")
    column_labels = {
        "id": "번호",
        "parent": "상위 폴더",
        "sort_order": "순서",
    }
    list_filter = ("is_hidden",)


@admin.register(UserBuilding)
class UserBuildingAdmin(ViewOnlyAdmin):
    exclude = ("memo",)  # 회원의 개인 내용
    list_display = ("id", "user", "building", "is_favorite", "folder", "updated_at")
    column_labels = {
        "id": "번호",
    }
    list_filter = ("is_favorite",)

    def get_queryset(self, request):
        return super().get_queryset(request).defer("memo")
