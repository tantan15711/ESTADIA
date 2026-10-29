"""Allow one report row per planned month while preserving older report content."""

from copy import deepcopy
from django.db import migrations


def upgrade(apps, schema_editor):
    alias = schema_editor.connection.alias
    FormDefinition = apps.get_model('forms_app', 'FormDefinition')
    Record = apps.get_model('forms_app', 'Record')
    form = FormDefinition.objects.using(alias).filter(pk='informe-trimestral').first()
    if form is None or form.schema_version >= 4:
        return
    schema = deepcopy(form.data_schema)
    properties = schema['properties']
    properties['reporting_mode'] = {'type': 'string', 'enum': ['monthly'], 'title': 'Seguimiento por mes programado'}
    action = properties['actions']['items']['properties']
    properties['actions']['maxItems'] = 1000
    action['scheduled_month'] = {'type': 'string', 'maxLength': 2, 'title': 'Mes programado de la actividad'}
    action['completion'] = {'type': 'string', 'enum': ['', 'si', 'no'], 'title': 'Cumplido o incumplido'}
    form.data_schema = schema
    form.schema_version = 4
    form.save(update_fields=['data_schema', 'schema_version'])
    # Los expedientes anteriores conservan exactamente su contenido y se leen en modo histórico.
    Record.objects.using(alias).filter(form_id='informe-trimestral', schema_version=3).update(schema_version=4)


class Migration(migrations.Migration):
    dependencies = [('forms_app', '0009_report_static_header')]
    operations = [migrations.RunPython(upgrade, migrations.RunPython.noop)]
