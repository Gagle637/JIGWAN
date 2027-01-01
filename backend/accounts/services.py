from django.db import transaction

from favorites.models import FavoriteFolder, UserBuilding

from .models import User


def delete_users(users) -> None:
    """회원과 그 회원의 표시·폴더·리포트를 함께 지운다(spec 9-1).

    UserBuilding.folder·FavoriteFolder.parent가 PROTECT라 User 삭제의 기본 CASCADE에
    맡기면 Django의 삭제 수집기가 "이 폴더를 참조하는 UserBuilding/하위 폴더가 같은
    트랜잭션에서 같이 지워진다"는 걸 못 보고 ProtectedError를 낸다. PROTECT로 막히는
    참조를 먼저 직접 끊고 지운다.
    """
    user_ids = [user.pk for user in users]
    with transaction.atomic():
        UserBuilding.objects.filter(user__in=user_ids).delete()
        FavoriteFolder.objects.filter(user__in=user_ids).update(parent=None)
        FavoriteFolder.objects.filter(user__in=user_ids).delete()
        User.objects.filter(pk__in=user_ids).delete()
