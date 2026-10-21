"""Give existing DP-RG.02 rows stable IDs before linking them to official reviews."""

from copy import deepcopy
from uuid import uuid4
from django.db import migrations


def upgrade(apps, schema_editor):
    alias = schema_editor.connection.alias
    FormDefinition = apps.get_model('forms_app', 'FormDefinition')
    Record = apps.get_model('forms_app', 'Record')
    form = FormDefinition.objects.using(alias).filter(pk='informe-trimestral').first()
    if form is None or form.schema_version >= 3:
        return
    schema = deepcopy(form.data_schema)
    schema['properties']['actions']['items']['properties']['entry_id'] = {
        'type': 'string', 'maxLength': 36, 'title': 'Identificador estable de la acción',
    }
    for record in Record.objects.using(alias).filter(form_id='informe-trimestral').iterator():
        data = deepcopy(record.data)
        for action in data.get('actions', []):
            action.setdefault('entry_id', str(uuid4()))
        record.data = data
        record.schema_version = 3
        record.save(update_fields=['data', 'schema_version'])
    form.data_schema = schema
    form.schema_version = 3
    form.save(update_fields=['data_schema', 'schema_version'])


class Migration(migrations.Migration):
    dependencies = [('forms_app', '0004_informe_trimestral_acciones')]
    operations = [migrations.RunPython(upgrade)]
