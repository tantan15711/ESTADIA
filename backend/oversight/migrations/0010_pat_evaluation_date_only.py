from django.db import migrations, models


def clear_report_dates(apps, schema_editor):
    ReportingWindow = apps.get_model('oversight', 'ReportingWindow')
    ReportingWindow.objects.filter(kind='report').update(evaluation_date=None)


class Migration(migrations.Migration):
    dependencies = [
        ('oversight', '0009_remove_activity_deadline'),
    ]

    operations = [
        migrations.AlterField(
            model_name='reportingwindow',
            name='evaluation_date',
            field=models.DateField(blank=True, null=True, verbose_name='Fecha de evaluación del PAT'),
        ),
        migrations.RunPython(clear_report_dates, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name='reportingwindow',
            constraint=models.CheckConstraint(
                condition=models.Q(kind='report') | models.Q(evaluation_date__isnull=False),
                name='oversight_pat_evaluation_date',
            ),
        ),
    ]
