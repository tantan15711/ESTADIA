from django.db import migrations
from django.utils.dateparse import parse_datetime


def reclassify_submissions(apps, schema_editor):
    Obligation = apps.get_model('oversight', 'Obligation')
    WorkflowEvent = apps.get_model('oversight', 'WorkflowEvent')
    for item in Obligation.objects.select_related('window').filter(submitted_at__isnull=False).iterator():
        first_send = WorkflowEvent.objects.filter(obligation_id=item.pk, action='submit').order_by(
            'created_at', 'pk').values('created_at', 'snapshot').first()
        submitted_at = (parse_datetime(first_send['snapshot'].get('submitted_at') or '') or first_send['created_at']) if first_send else item.submitted_at
        late = submitted_at > item.window.closes_at
        if item.late != late:
            Obligation.objects.filter(pk=item.pk).update(late=late)


class Migration(migrations.Migration):
    dependencies = [
        ('oversight', '0008_obligation_review_index_obligationreviewstep'),
    ]

    operations = [
        migrations.RunPython(reclassify_submissions, migrations.RunPython.noop),
        migrations.RemoveField(model_name='reportingwindow', name='report_max_days'),
    ]
