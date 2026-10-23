from decimal import Decimal

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('equipment', '0026_equipmentrepair'),
    ]

    operations = [
        migrations.AddField(
            model_name='equipment',
            name='depreciation_rate',
            field=models.DecimalField(
                blank=True,
                decimal_places=2,
                help_text=(
                    'Straight-line rate printed on the PPE ledger card (Appendix 70). '
                    'Leave blank to use 100 ÷ useful life. '
                    'Annual depreciation is the depreciable amount multiplied by this rate.'
                ),
                max_digits=5,
                null=True,
                validators=[MinValueValidator(Decimal('0')), MaxValueValidator(Decimal('100'))],
                verbose_name='Rate of Depreciation (%)',
            ),
        ),
    ]
