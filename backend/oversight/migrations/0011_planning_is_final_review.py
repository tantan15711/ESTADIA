from django.db import migrations


def advance_completed_boss_reviews(apps, schema_editor):
    """Existing approvals remain in the event log; only the pending stage changes."""
    Obligation = apps.get_model('oversight', 'Obligation')
    Step = apps.get_model('oversight', 'ObligationReviewStep')
    database = schema_editor.connection.alias
    pending = Obligation.objects.using(database).filter(state='boss').select_related('supervisor')
    for item in pending.iterator():
        steps = Step.objects.using(database).filter(obligation_id=item.pk)
        if steps.exists():
            if not steps.filter(reviewer__is_superuser=True).exists():
                continue
            count = steps.exclude(reviewer__is_superuser=True).count()
        elif item.supervisor.is_superuser:
            count = 0
        else:
            continue
        if item.review_index >= count:
            Obligation.objects.using(database).filter(pk=item.pk, state='boss').update(
                state='planning', version=item.version + 1,
            )


class Migration(migrations.Migration):
    dependencies = [
        ('oversight', '0010_pat_evaluation_date_only'),
    ]

    operations = [
        migrations.RunPython(advance_completed_boss_reviews, migrations.RunPython.noop),
    ]
