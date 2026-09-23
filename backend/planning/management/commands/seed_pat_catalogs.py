"""Solo carga N/A y N/E definidos por DP-RG.01, no catalogos oficiales inventados."""

from django.core.management.base import BaseCommand
from django.db import transaction
from planning.models import AlignmentReference


class Command(BaseCommand):
    help = 'Crea referencias N/A y N/E del PAT sin cambiar entradas existentes.'

    @transaction.atomic
    def handle(self, *args, **options):
        for framework in AlignmentReference.Framework.values:
            for code, label in [('N/A', 'No aplica'), ('N/E', 'No especificado')]:
                _, created = AlignmentReference.objects.get_or_create(
                    framework=framework, code=code, edition='Convenciones DP-RG.01', defaults={'label': label},
                )
                self.stdout.write(f'{framework} {code}: {"created" if created else "unchanged"}')
