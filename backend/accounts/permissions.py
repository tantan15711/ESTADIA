"""Reglas compartidas de captura para los dos formatos institucionales."""

from .models import User


def can_capture_documents(user):
    return not user.is_superuser and user.role in {User.Role.WORKER, User.Role.DIRECTOR}
