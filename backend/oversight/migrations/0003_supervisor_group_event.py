from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('oversight', '0002_spanish_labels')]

    operations = [migrations.AlterField(
        model_name='workflowevent', name='action',
        field=models.CharField('Acción', max_length=40, choices=[
            ('assigned', 'Asignación de entrega'), ('saved', 'Guardado'),
            ('submit', 'Envío'), ('approve', 'Aprobación'),
            ('return', 'Devolución'), ('reopen', 'Reapertura'),
            ('window_saved', 'Configuración del periodo'),
            ('report_access_changed', 'Cambio del permiso de envío'),
            ('extension_requested', 'Solicitud de prórroga'),
            ('extension_decided', 'Resolución de prórroga'),
            ('government_decided', 'Dictamen para gobierno'),
            ('supervisor_group_changed', 'Cambio de grupo de jefatura'),
        ]),
    )]
