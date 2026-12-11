from datetime import timedelta

from django.db import migrations, models
from django.utils import timezone


def give_existing_codes_a_grace_period(apps, schema_editor):
    profile = apps.get_model('core', 'Profile')
    profile.objects.using(schema_editor.connection.alias).exclude(recovery_hash='').update(
        recovery_expires_at=timezone.now() + timedelta(days=30),
    )


class Migration(migrations.Migration):
    dependencies = [('core', '0001_initial')]

    operations = [
        migrations.AddField(
            model_name='profile',
            name='recovery_expires_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.RunPython(give_existing_codes_a_grace_period, migrations.RunPython.noop),
    ]
