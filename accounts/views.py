from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
    TokenVerifyView,
)
from drf_yasg.utils import swagger_auto_schema

from . import password_reset
from .serializers import (
    RegisterSerializer,
    CustomTokenObtainPairSerializer,
    LogoutSerializer,
    MeSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
)


class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]
    throttle_scope = 'auth'  # не больше THROTTLE_AUTH регистраций с одного IP


# ----- refresh-токен в HttpOnly cookie (для сайта) -----
#
# Сайт отправляет заголовок "X-Refresh-Cookie: 1". Тогда refresh-токен
# кладётся в cookie, которую не видит JavaScript, и не возвращается в JSON.
# Без заголовка (Swagger, тесты, мобильные приложения) всё работает как раньше:
# refresh приходит и отправляется в теле запроса.

def wants_cookie(request):
    return request.headers.get('X-Refresh-Cookie') == '1'


def set_refresh_cookie(response, refresh):
    response.set_cookie(
        settings.REFRESH_COOKIE_NAME,
        refresh,
        max_age=int(settings.SIMPLE_JWT['REFRESH_TOKEN_LIFETIME'].total_seconds()),
        httponly=True,
        secure=settings.REFRESH_COOKIE_SECURE,
        samesite=settings.REFRESH_COOKIE_SAMESITE,
        path=settings.REFRESH_COOKIE_PATH,
    )


def delete_refresh_cookie(response):
    response.delete_cookie(
        settings.REFRESH_COOKIE_NAME,
        path=settings.REFRESH_COOKIE_PATH,
        samesite=settings.REFRESH_COOKIE_SAMESITE,
    )


def refresh_from_request(request):
    """refresh-токен из тела запроса, а если его нет — из cookie."""
    return request.data.get('refresh') or request.COOKIES.get(settings.REFRESH_COOKIE_NAME)


def move_refresh_to_cookie(request, response):
    if wants_cookie(request) and response.status_code == 200 and 'refresh' in response.data:
        set_refresh_cookie(response, response.data.pop('refresh'))
    return response


class LoginView(TokenObtainPairView):
    serializer_class = CustomTokenObtainPairSerializer
    permission_classes = [AllowAny]
    throttle_scope = 'auth'  # защита от перебора паролей

    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        return move_refresh_to_cookie(request, response)


class RefreshView(TokenRefreshView):
    """
    Новый access-токен. refresh берётся из тела запроса или из cookie.
    Если refresh недействителен — 401 и cookie удаляется.
    """

    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        refresh = refresh_from_request(request)

        if not refresh:
            raise InvalidToken('Сессия истекла. Войдите снова.')

        serializer = self.get_serializer(data={'refresh': refresh})

        try:
            serializer.is_valid(raise_exception=True)
        except TokenError as error:
            raise InvalidToken(error.args[0])

        response = Response(serializer.validated_data, status=status.HTTP_200_OK)
        return move_refresh_to_cookie(request, response)

    def handle_exception(self, exc):
        response = super().handle_exception(exc)
        if isinstance(exc, InvalidToken):
            delete_refresh_cookie(response)
        return response


class VerifyView(TokenVerifyView):
    permission_classes = [AllowAny]


class LogoutView(APIView):
    """
    Выход: refresh-токен (из тела или cookie) отзывается и больше не работает.
    Access-токен не нужен — выйти можно, даже если он уже истёк.
    """

    permission_classes = [AllowAny]

    @swagger_auto_schema(
        request_body=LogoutSerializer,
        responses={205: 'Вы вышли. Refresh-токен больше не действует.'}
    )
    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        refresh = refresh_from_request(request)

        if not refresh:
            return Response(
                {'refresh': 'Передайте refresh-токен.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            RefreshToken(refresh).blacklist()
        except TokenError:
            # Для сайта (cookie) выход всё равно удался: просто удаляем cookie
            if not wants_cookie(request):
                return Response(
                    {'refresh': 'Токен недействителен или уже использован.'},
                    status=status.HTTP_400_BAD_REQUEST
                )

        response = Response(status=status.HTTP_205_RESET_CONTENT)
        delete_refresh_cookie(response)
        return response


class MeView(generics.RetrieveUpdateAPIView):
    """Текущий пользователь вместе с профилем."""

    serializer_class = MeSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ['get', 'patch', 'head', 'options']

    def get_object(self):
        return self.request.user


class PasswordResetRequestView(APIView):
    """
    Шаг 1: отправить код по SMS. Ответ одинаковый для любого номера,
    чтобы по нему нельзя было узнать, зарегистрирован ли номер.
    """

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = 'password_reset'

    @swagger_auto_schema(
        request_body=PasswordResetRequestSerializer,
        responses={200: 'Если номер зарегистрирован, код отправлен. resend_in — через сколько секунд можно запросить снова.'},
    )
    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        wait = password_reset.request_code(serializer.validated_data['phone'])
        return Response({
            'detail': 'Если этот номер зарегистрирован, мы отправили на него SMS с кодом.',
            'resend_in': wait,
        })


class PasswordResetConfirmView(APIView):
    """Шаг 2: код из SMS и новый пароль. После смены — выход на всех устройствах."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = 'password_reset_confirm'

    @swagger_auto_schema(
        request_body=PasswordResetConfirmSerializer,
        responses={200: 'Пароль изменён', 400: 'Неверный код или слабый пароль'},
    )
    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        try:
            user, record = password_reset.check_code(data['phone'], data['code'])
        except password_reset.CodeError as error:
            return Response({'code': [str(error)]}, status=status.HTTP_400_BAD_REQUEST)

        try:
            validate_password(data['new_password'], user=user)
        except DjangoValidationError as error:
            return Response({'new_password': list(error.messages)}, status=status.HTTP_400_BAD_REQUEST)

        password_reset.set_new_password(user, record, data['new_password'])
        return Response({'detail': 'Пароль изменён. Войдите с новым паролем.'})
