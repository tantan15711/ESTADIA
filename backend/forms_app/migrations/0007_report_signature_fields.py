from django.db import migrations
from django.utils import timezone


def fill_report_signatures(apps, schema_editor):
    Record = apps.get_model('forms_app', 'Record')
    Obligation = apps.get_model('oversight', 'Obligation')
    records = Record.objects.filter(form_id='informe-trimestral').select_related(
        'owner', 'owner__immediate_supervisor').iterator()
    for record in records:
        delivery = Obligation.objects.filter(owner_id=record.owner_id, window__kind='report',
            window__year=record.year, window__quarter=record.period).select_related('supervisor').first()
        boss = delivery.supervisor if delivery else record.owner.immediate_supervisor
        fields = {
            'prepared_by': f'{record.owner.first_name} {record.owner.last_name}'.strip(),
            'report_date': timezone.localdate(record.created_at).isoformat(),
            'approved_by': f'{boss.first_name} {boss.last_name}'.strip() if boss else '',
        }
        data = record.data if isinstance(record.data, dict) else {}
        if any(data.get(key) != value for key, value in fields.items()):
            Record.objects.filter(pk=record.pk).update(data={**data, **fields})


class Migration(migrations.Migration):
    dependencies = [
        ('forms_app', '0006_record_department_text'),
        ('oversight', '0010_pat_evaluation_date_only'),
    ]

    operations = [
        migrations.RunPython(fill_report_signatures, migrations.RunPython.noop),
    ]
