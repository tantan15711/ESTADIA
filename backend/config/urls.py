"""Rutas publicas de salud/CSRF/login, sesion, API v1 y administrador.

El router deriva listado/detalle de los viewsets. Conservar el slash final
en llamadas del cliente, especialmente en POST y PATCH.
"""

from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter

from accounts.views import CsrfView, LoginView, LogoutView, MeView, HealthView
from forms_app.views import FormDefinitionViewSet, RecordViewSet
from planning.views import AlignmentViewSet, AnnualPlanViewSet
from oversight.views import ControlViewSet

router = DefaultRouter()
router.register('forms', FormDefinitionViewSet, basename='form')
router.register('records', RecordViewSet, basename='record')
router.register('alignments', AlignmentViewSet, basename='alignment')
router.register('annual-plans', AnnualPlanViewSet, basename='annual-plan')
router.register('control', ControlViewSet, basename='control')
urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/v1/health/', HealthView.as_view()),
    path('api/v1/auth/csrf/', CsrfView.as_view()),
    path('api/v1/auth/login/', LoginView.as_view()),
    path('api/v1/auth/logout/', LogoutView.as_view()),
    path('api/v1/auth/me/', MeView.as_view()),
    path('api/v1/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/v1/docs/', SpectacularSwaggerView.as_view(url_name='schema')),
    path('api/v1/', include(router.urls)),
]
