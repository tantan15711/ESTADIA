"""Nombre visible del seguimiento sin cambiar rutas ni permisos."""

from django.apps import AppConfig


class OversightConfig(AppConfig):
    name = 'oversight'
    verbose_name = 'Seguimiento de Planeación'
