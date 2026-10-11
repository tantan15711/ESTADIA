"""Corrige solo etiquetas iniciales conocidas, nunca texto capturado por usuarios."""
from django.db import migrations


def translate(apps, schema_editor):
    alias = schema_editor.connection.alias
    Department = apps.get_model('accounts', 'Department')
    departments = Department.objects.using(alias)
    # No fusionar departamentos si alguien ya creó la versión acentuada.
    if not departments.filter(name='Planeación Educativa').exists():
        departments.filter(name='Planeacion Educativa').update(name='Planeación Educativa')
    Form = apps.get_model('forms_app', 'FormDefinition')
    for code, old, new in (
        ('planeacion-cuatrimestral', 'Planeacion Cuatrimestral', 'Planeación Cuatrimestral'),
        ('capacitacion-anual', 'Capacitacion para el Trabajo Anual', 'Capacitación para el Trabajo Anual'),
    ):
        Form.objects.using(alias).filter(pk=code, name=old).update(name=new)
    form = Form.objects.using(alias).filter(pk='informe-trimestral').first()
    if form:
        changed = False
        for key, old, new in (
            ('area_trabajo', 'Area de trabajo', 'Área de trabajo'),
            ('descripcion_actividades', 'Descripcion de actividades', 'Descripción de actividades'),
        ):
            field = form.data_schema.get('properties', {}).get(key, {})
            if field.get('title') == old:
                field['title'] = new
                changed = True
        if changed:
            form.save(using=alias, update_fields=['data_schema'])


class Migration(migrations.Migration):
    dependencies = [('accounts', '0005_spanish_labels'), ('forms_app', '0002_spanish_labels')]
    # Revertir código no debe eliminar correcciones ortográficas de los catálogos.
    operations = [migrations.RunPython(translate, migrations.RunPython.noop)]
