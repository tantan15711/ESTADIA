from django.contrib.auth import authenticate, login, logout
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from drf_spectacular.utils import extend_schema
from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from .serializers import AuthResponseSerializer, CsrfSerializer, HealthSerializer, LoginSerializer, UserSerializer


def csrf_failure(request, reason=''):
    return JsonResponse({'detail': 'La sesion de seguridad expiro. Recarga e intenta de nuevo.'}, status=403)


class HealthView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(responses=HealthSerializer)
    def get(self, request):
        return Response({'status': 'ok'})


@method_decorator(never_cache, name='dispatch')
class CsrfView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=CsrfSerializer)
    def get(self, request):
        return Response({'csrf_token': get_token(request)})


@method_decorator(never_cache, name='dispatch')
class LoginView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = 'login'

    @extend_schema(request=LoginSerializer, responses={200: AuthResponseSerializer})
    def post(self, request):
        # Anonymous login also needs CSRF protection; DRF sessions only enforce it for logged-in users.
        SessionAuthentication().enforce_csrf(request)
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = authenticate(request=request, **serializer.validated_data)
        if user is None:
            return Response({'detail': 'Usuario o contrasena incorrectos.'}, status=400)
        login(request, user)
        return Response({'user': UserSerializer(user).data, 'csrf_token': get_token(request)})


@method_decorator(never_cache, name='dispatch')
class LogoutView(APIView):
    @extend_schema(request=None, responses={204: None})
    def post(self, request):
        logout(request)
        return Response(status=204)


@method_decorator(never_cache, name='dispatch')
class MeView(APIView):
    @extend_schema(responses=UserSerializer)
    def get(self, request):
        return Response(UserSerializer(request.user).data)
