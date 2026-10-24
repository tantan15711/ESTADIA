from django.db import migrations
from django.utils import timezone


def sync_report_received_dates(apps, schema_editor):
    Record = apps.get_model('forms_app', 'Record')
    Obligation = apps.get_model('oversight', 'Obligation')
    for record in Record.objects.filter(form_id='informe-trimestral').iterator():
        delivery = Obligation.objects.filter(source_record_id=record.pk, window__kind='report').first()
        approval = None
        if delivery and delivery.state == 'accepted':
            approval = next((event for event in delivery.events.filter(action='approve').order_by('-id')
                             if event.snapshot.get('state') == 'accepted'), None)
        received_date = timezone.localdate(approval.created_at).isoformat() if approval else ''
        data = record.data if isinstance(record.data, dict) else {}
        if data.get('received_date') != received_date:
            Record.objects.filter(pk=record.pk).update(data={**data, 'received_date': received_date})


class Migration(migrations.Migration):
    dependencies = [
        ('forms_app', '0007_report_signature_fields'),
        ('oversight', '0010_pat_evaluation_date_only'),
    ]

    operations = [
        migrations.RunPython(sync_report_received_dates, migrations.RunPython.noop),
    ]
