from decimal import Decimal

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0022_ppe_ledger_card_settings'),
    ]

    operations = [
        migrations.AddField(
            model_name='sitesettings',
            name='ppe_depreciation_rate',
            field=models.DecimalField(
                blank=True,
                decimal_places=2,
                help_text=(
                    'One straight-line rate applied to every PPE ledger card. '
                    'Leave blank to use 100 ÷ each item’s useful life.'
                ),
                max_digits=5,
                null=True,
                validators=[MinValueValidator(Decimal('0')), MaxValueValidator(Decimal('100'))],
                verbose_name='Rate of Depreciation (%)',
            ),
        ),
    ]
