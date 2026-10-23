from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0012_rename_jo_cos_role_labels'),
    ]

    operations = [
        migrations.AddField(
            model_name='user',
            name='head',
            field=models.ForeignKey(
                blank=True,
                help_text='Department head for JO / COS staff.',
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='jo_cos_staff',
                to=settings.AUTH_USER_MODEL,
            ),
        ),
    ]
