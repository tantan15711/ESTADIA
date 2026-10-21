"""Nombres visibles en español; las etiquetas internas no cambian."""

from django.apps import AppConfig


class AccountsConfig(AppConfig):
    name = 'accounts'
    verbose_name = 'Usuarios y áreas de adscripción'
