"""Punto de entrada para un servidor ASGI; no inicia un servidor por si solo."""

import os
from django.core.asgi import get_asgi_application
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
application = get_asgi_application()
