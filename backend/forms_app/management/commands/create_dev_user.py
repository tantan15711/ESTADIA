"""Alta explicita de un trabajador local; la clave entra por variable de entorno."""

import os
from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from accounts.models import Department, User


class Command(BaseCommand):
    """Disponible solo con DEBUG; nunca sobreescribe una cuenta existente."""

    help = 'Create a development worker from SGOE_DEV_PASSWORD. Never overwrite an account.'

    def add_arguments(self, parser):
        """Permite elegir el nombre con --username; por defecto usa desarrollo."""
        parser.add_argument('--username', default='desarrollo')

    def handle(self, *args, **options):
        """Valida SGOE_DEV_PASSWORD, guarda su hash y asigna Planeacion Educativa.

        La contrasena no se imprime ni se persiste como texto en archivos.
        Los fallos de configuracion, duplicidad o validacion abortan el alta.
        """
        if not settings.DEBUG:
            raise CommandError('This command is development-only.')
        username = options['username']
        if User.objects.filter(username=username).exists():
            raise CommandError('Account already exists. Use admin to manage it.')
        password = os.environ.get('SGOE_DEV_PASSWORD', '')
        try:
            validate_password(password, User(username=username))
        except ValidationError as error:
            raise CommandError('; '.join(error.messages))
        department, _ = Department.objects.get_or_create(name='Planeación Educativa')
        User.objects.create_user(username=username, password=password, department=department)
        self.stdout.write(self.style.SUCCESS(f'Created development worker: {username}'))
