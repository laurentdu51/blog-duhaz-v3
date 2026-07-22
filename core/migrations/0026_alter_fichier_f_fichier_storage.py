# Generated manually for storage migration

from django.db import migrations, models
import core.storage.backends


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0025_auto_20240730_2241'),
    ]

    operations = [
        migrations.AlterField(
            model_name='fichier',
            name='f_fichier',
            field=models.FileField(
                storage=core.storage.backends.UploadStorage(),
                upload_to='uploads/',
                verbose_name='Fichier',
            ),
        ),
    ]
