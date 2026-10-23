from django.db import migrations, models


def clear_legacy_hardcoded_signatories(apps, schema_editor):
    """Drop the old default names so role users drive the printed block."""
    SiteSettings = apps.get_model('core', 'SiteSettings')
    legacy_prepared = 'HANS CHRISTOPHER S. TAHADLANGIT'
    legacy_noted = 'JOANALYN A. MAON, CPA'
    for site in SiteSettings.objects.all():
        changed = False
        if (site.ppe_prepared_by_name or '').strip() == legacy_prepared:
            site.ppe_prepared_by_name = ''
            changed = True
        if (site.ppe_prepared_by_position or '').strip() == 'Accounting Clerk I':
            site.ppe_prepared_by_position = ''
            changed = True
        if (site.ppe_noted_by_name or '').strip() == legacy_noted:
            site.ppe_noted_by_name = ''
            changed = True
        if (site.ppe_noted_by_position or '').strip() == 'Municipal Accountant':
            site.ppe_noted_by_position = ''
            changed = True
        if changed:
            site.save()


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0024_ppe_residual_value_help'),
    ]

    operations = [
        migrations.AlterField(
            model_name='sitesettings',
            name='ppe_prepared_by_name',
            field=models.CharField(
                blank=True,
                default='',
                help_text=(
                    'Used only when no active Accounting Clerk I user exists. '
                    'Normally the PPE ledger prints the clerk’s name from Users.'
                ),
                max_length=200,
                verbose_name='Prepared by (fallback)',
            ),
        ),
        migrations.AlterField(
            model_name='sitesettings',
            name='ppe_prepared_by_position',
            field=models.CharField(
                blank=True,
                default='',
                help_text=(
                    'Used only when no active Accounting Clerk I user exists. '
                    'Otherwise the role name “Accounting Clerk I” is printed.'
                ),
                max_length=200,
                verbose_name='Prepared by position (fallback)',
            ),
        ),
        migrations.AlterField(
            model_name='sitesettings',
            name='ppe_noted_by_name',
            field=models.CharField(
                blank=True,
                default='',
                help_text=(
                    'Used only when no active Municipal Accountant user exists. '
                    'Normally the PPE ledger prints the accountant’s name from Users.'
                ),
                max_length=200,
                verbose_name='Noted by (fallback)',
            ),
        ),
        migrations.AlterField(
            model_name='sitesettings',
            name='ppe_noted_by_position',
            field=models.CharField(
                blank=True,
                default='',
                help_text=(
                    'Used only when no active Municipal Accountant user exists. '
                    'Otherwise the role name “Municipal Accountant” is printed.'
                ),
                max_length=200,
                verbose_name='Noted by position (fallback)',
            ),
        ),
        migrations.RunPython(clear_legacy_hardcoded_signatories, migrations.RunPython.noop),
    ]
