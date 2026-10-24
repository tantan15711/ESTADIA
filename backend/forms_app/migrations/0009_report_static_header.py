from django.db import migrations
from django.utils import timezone


def fill_report_headers(apps, schema_editor):
    Record = apps.get_model('forms_app', 'Record')
    for record in Record.objects.filter(form_id='informe-trimestral').select_related('department').iterator():
        area = record.department.name
        fields = {
            'area_trabajo': area,
            'work_area': area,
            'month_year': timezone.localdate(record.created_at).strftime('%Y-%m'),
        }
        data = record.data if isinstance(record.data, dict) else {}
        if any(data.get(key) != value for key, value in fields.items()):
            Record.objects.filter(pk=record.pk).update(data={**data, **fields})


class Migration(migrations.Migration):
    dependencies = [
        ('forms_app', '0008_report_received_date'),
    ]

    operations = [
        migrations.RunPython(fill_report_headers, migrations.RunPython.noop),
    ]
