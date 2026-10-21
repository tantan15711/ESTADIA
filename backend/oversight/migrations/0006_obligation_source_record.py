from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ('forms_app', '0005_report_action_identity'),
        ('oversight', '0005_obligation_exempted_at_obligation_exempted_by_and_more'),
    ]
    operations = [
        migrations.AddField(
            model_name='obligation', name='source_record',
            field=models.OneToOneField(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT,
                                       related_name='official_delivery', to='forms_app.record', verbose_name='Informe DP-RG.02'),
        ),
    ]
