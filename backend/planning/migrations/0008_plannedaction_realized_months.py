from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('planning', '0007_annualplan_department_text')]

    operations = [
        migrations.AddField(
            model_name='plannedaction',
            name='realized_months',
            field=models.JSONField(blank=True, default=list, verbose_name='Meses realizados en la evaluación'),
        ),
    ]
