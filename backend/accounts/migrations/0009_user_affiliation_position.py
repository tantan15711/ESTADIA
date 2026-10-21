from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('accounts', '0008_seed_current_assignments')]
    operations = [
        migrations.AddField(
            model_name='user', name='affiliation',
            field=models.CharField(blank=True, help_text='Puede ser distinta del departamento; se copia a los nuevos PAT.',
                                   max_length=150, verbose_name='Área de adscripción'),
        ),
        migrations.AddField(
            model_name='user', name='position',
            field=models.CharField(blank=True, max_length=150, verbose_name='Cargo institucional'),
        ),
    ]
