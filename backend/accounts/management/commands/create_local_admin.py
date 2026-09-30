"""Alta explicita de administrador LOCAL, sin claves fijas ni cambio de cuentas existentes."""

import json
import secrets
from pathlib import Path
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction


class Command(BaseCommand):
    help = 'Crea un superusuario local con clave aleatoria y acceso en archivo ignorado por Git.'

    def add_arguments(self, parser):
        parser.add_argument('--username', default='adminlocal')
        parser.add_argument('--department', required=True, help='UUID de departamento existente')

    def handle(self, *args, **options):
        from accounts.models import Department
        if not settings.DEBUG:
            raise CommandError('Solo disponible con DEBUG=True. En produccion usa createsuperuser.')
        User = get_user_model()
        path = Path(settings.BASE_DIR).parent / '.local-admin-access.json'
        if path.exists() or User.objects.filter(username=options['username']).exists():
            raise CommandError('Ya existe la cuenta o el archivo local; no se cambiaron credenciales.')
        department = Department.objects.get(pk=options['department'])
        # El manager no ejecuta validadores: comprobar tambien las claves generadas.
        while True:
            password = secrets.token_urlsafe(24)
            try:
                validate_password(password, User(username=options['username']))
            except ValidationError:
                continue
            break
        # El archivo exclusivo evita sobrescribir accesos; el alta revierte si falla la escritura.
        with transaction.atomic():
            User.objects.create_superuser(username=options['username'], password=password, department=department)
            with path.open('x', encoding='utf-8') as stream:
                json.dump({'username': options['username'], 'password': password, 'scope': 'Solo desarrollo local'}, stream, indent=2)
        self.stdout.write(self.style.SUCCESS(f'Administrador creado. Acceso local: {path}'))
