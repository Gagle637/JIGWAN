from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.utils import timezone
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.settings import api_settings as jwt_api_settings
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.utils import datetime_from_epoch
from rest_framework_simplejwt.views import TokenBlacklistView, TokenObtainPairView, TokenRefreshView

from favorites.models import FavoriteFolder, UserBuilding

from .models import User
from .tasks import send_password_reset_email
from .throttling import PasswordResetEmailThrottle

TOKEN_INVALID_MESSAGE = "링크가 만료되었거나 이미 사용했어요. 다시 요청해 주세요."


def _user_from_uid(uid):
    try:
        pk = force_str(urlsafe_base64_decode(uid))
        return User.objects.get(pk=pk)
    except (TypeError, ValueError, OverflowError, UnicodeDecodeError, User.DoesNotExist):
        return None


def _blacklist_all_refresh_tokens(user):
    for outstanding in OutstandingToken.objects.filter(user=user):
        BlacklistedToken.objects.get_or_create(token=outstanding)


class TrackedTokenRefreshSerializer(TokenRefreshSerializer):
    """회전으로 새로 나온 리프레시 토큰을 OutstandingToken에 기록한다. SimpleJWT의 회전은
    기존 토큰 객체의 jti·exp·iat만 바꿀 뿐 for_user()를 다시 부르지 않아, 기본 동작으로는
    회전된 토큰이 OutstandingToken에 안 남는다 — _blacklist_all_refresh_tokens(비밀번호
    재설정)가 OutstandingToken을 순회하므로 그대로 두면 회전된 최신 토큰을 놓친다."""

    def validate(self, attrs):
        data = super().validate(attrs)
        if "refresh" in data:
            refresh = self.token_class(data["refresh"])
            OutstandingToken.objects.get_or_create(
                jti=refresh[jwt_api_settings.JTI_CLAIM],
                defaults={
                    "user_id": refresh[jwt_api_settings.USER_ID_CLAIM],
                    "token": str(refresh),
                    "created_at": refresh.current_time,
                    "expires_at": datetime_from_epoch(refresh["exp"]),
                },
            )
        return data


class LoginView(TokenObtainPairView):
    """POST /api/auth/login — SimpleJWT 뷰 그대로, DEFAULT_PERMISSION_CLASSES가
    IsAuthenticated로 바뀌었어도 로그인 전에 막히지 않게 AllowAny로 명시한다."""

    permission_classes = [AllowAny]
    authentication_classes = []


class RefreshView(TokenRefreshView):
    """POST /api/auth/refresh — 위와 같은 이유로 AllowAny."""

    permission_classes = [AllowAny]
    authentication_classes = []
    serializer_class = TrackedTokenRefreshSerializer


class LogoutView(TokenBlacklistView):
    """POST /api/auth/logout — spec 9-1: 리프레시 토큰을 블랙리스트에 넣는다. 액세스
    토큰이 만료됐어도 로그아웃할 수 있어야 하므로 AllowAny. TokenBlacklistView는 만료·
    위조 토큰이면 TokenError를 401로 바꿔 올리는데, spec은 이 경우도 204를 요구하므로
    여기서 TokenError를 삼킨다. refresh 필드 자체가 없는 경우는 일반 ValidationError라
    여기서 안 잡히고 DRF가 그대로 400으로 처리한다."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        try:
            serializer.is_valid(raise_exception=True)
        except TokenError:
            pass
        return Response(status=204)


class RegisterView(APIView):
    """POST /api/auth/register — spec 9-1: 이메일만 수집, 수집 동의를 받는다.

    가입만 하고 토큰은 주지 않는다 — 가입 후 /api/auth/login을 따로 호출한다.
    """

    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        email = (request.data.get("email") or "").strip()
        password = request.data.get("password") or ""
        privacy_consent = request.data.get("privacy_consent")

        if not email:
            raise ValidationError({"email": ["email은 필수입니다."]})
        try:
            validate_email(email)
        except DjangoValidationError:
            raise ValidationError({"email": ["올바른 이메일 형식이 아닙니다."]})
        if privacy_consent is not True:
            raise ValidationError({"privacy_consent": ["개인정보 수집 동의가 필요합니다."]})
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError({"email": ["이미 가입된 이메일입니다."]})

        try:
            # user를 넘겨야 UserAttributeSimilarityValidator가 이메일과 비밀번호의
            # 유사도를 검사한다(안 넘기면 이 검증기가 조용히 건너뛰어진다).
            validate_password(password, user=User(email=email))
        except DjangoValidationError as exc:
            raise ValidationError({"password": list(exc.messages)})

        user = User.objects.create_user(
            email=email, password=password, privacy_consent_at=timezone.now()
        )
        return Response({"id": user.id, "email": user.email}, status=201)


class MeView(APIView):
    """GET /api/auth/me — 로그인한 내 정보. DELETE /api/auth/me — 본인 탈퇴(spec 9-1: 탈퇴
    시 표시·폴더를 함께 삭제).

    UserBuilding.folder·FavoriteFolder.parent가 PROTECT라 user.delete()의 기본 CASCADE에
    맡기면 Django의 삭제 수집기가 "이 폴더를 참조하는 UserBuilding/하위 폴더가 같은
    트랜잭션에서 같이 지워진다"는 걸 못 보고 ProtectedError(500)를 낸다(감사 중 실제
    Postgres로 재현됨). PROTECT로 막히는 참조를 먼저 직접 끊고 지운다.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({"id": request.user.id, "email": request.user.email})

    def delete(self, request):
        user = request.user
        with transaction.atomic():
            UserBuilding.objects.filter(user=user).delete()
            FavoriteFolder.objects.filter(user=user).update(parent=None)
            FavoriteFolder.objects.filter(user=user).delete()
            user.delete()
        return Response(status=204)


class RequestPasswordResetView(APIView):
    """POST /api/auth/password-reset — spec '비밀번호 재설정': 가입 여부와 상관없이
    항상 같은 응답을 준다. 사용자 조회·토큰 생성·메일 발송은 전부 accounts.tasks의
    태스크 안에서 하고, 여기서는 가입 여부를 아예 조회하지 않는다 — 응답 시간 차이로도
    가입 여부가 새지 않게 하기 위해서다."""

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle, PasswordResetEmailThrottle]
    throttle_scope = "password_reset"

    def post(self, request):
        email = (request.data.get("email") or "").strip()
        if not email:
            raise ValidationError({"email": ["email은 필수입니다."]})
        try:
            validate_email(email)
        except DjangoValidationError:
            raise ValidationError({"email": ["올바른 이메일 형식이 아닙니다."]})

        send_password_reset_email.delay(email)
        return Response(status=202)


class ConfirmPasswordResetView(APIView):
    """POST /api/auth/password-reset/confirm — spec '비밀번호 재설정': 잘못된 uid,
    잘못된 토큰, 만료, 재사용을 전부 같은 메시지로 묶는다 — 사유를 구분해 알려주면
    공격자에게 어느 부분이 틀렸는지 알려주는 오라클이 되기 때문이다."""

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "password_reset_confirm"

    def post(self, request):
        uid = request.data.get("uid") or ""
        token = request.data.get("token") or ""
        new_password = request.data.get("new_password") or ""

        user = _user_from_uid(uid)
        if user is None or not default_token_generator.check_token(user, token):
            raise ValidationError({"token": [TOKEN_INVALID_MESSAGE]})

        if not new_password:
            raise ValidationError({"new_password": ["새 비밀번호를 입력해 주세요."]})
        try:
            validate_password(new_password, user=user)
        except DjangoValidationError as exc:
            raise ValidationError({"new_password": list(exc.messages)})

        user.set_password(new_password)
        user.save()
        _blacklist_all_refresh_tokens(user)
        return Response(status=204)
