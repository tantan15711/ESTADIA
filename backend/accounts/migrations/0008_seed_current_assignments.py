from django.conf import settings
from django.db import migrations


def seed_current_assignments(apps, schema_editor):
    User = apps.get_model(*settings.AUTH_USER_MODEL.split('.'))
    AssignmentHistory = apps.get_model('accounts', 'AssignmentHistory')
    for person in User.objects.all().iterator():
        if person.department_id or person.immediate_supervisor_id:
            AssignmentHistory.objects.create(
                person_id=person.pk, department_id=person.department_id,
                supervisor_id=person.immediate_supervisor_id,
                effective_from=None, reason='Relación vigente antes de registrar fechas de vigencia',
            )


class Migration(migrations.Migration):
    dependencies = [('accounts', '0007_user_employment_started_on_assignmenthistory')]

    operations = [migrations.RunPython(seed_current_assignments, migrations.RunPython.noop)]
