"""Carga inicial repetible que no modifica contratos ni cuentas ya existentes."""

from django.core.management.base import BaseCommand
from django.db import transaction
from accounts.models import Department
from forms_app.models import FormDefinition
from forms_app.registry import FORM_DEFINITIONS


class Command(BaseCommand):
    """Crea el departamento inicial y los formatos ausentes en una transaccion."""

    help = 'Create initial catalogs without changing existing schemas or accounts.'

    @transaction.atomic
    def handle(self, *args, **options):
        """Usa get_or_create para preservar datos incluso al ejecutar varias veces."""
        Department.objects.get_or_create(name='Planeación Educativa')
        for definition in FORM_DEFINITIONS:
            code, defaults = definition['code'], {k: v for k, v in definition.items() if k != 'code'}
            _, created = FormDefinition.objects.get_or_create(code=code, defaults=defaults)
            self.stdout.write(f'{code}: {"created" if created else "unchanged"}')
