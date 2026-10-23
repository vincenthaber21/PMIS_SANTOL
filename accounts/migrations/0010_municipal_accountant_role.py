from django.db import migrations


ACCOUNTANT_PERMISSIONS = {
    'can_access_site': True,
    'can_manage_users': False,
    'can_manage_equipment': False,
    'can_view_all_equipment': True,
    'can_manage_borrowing': False,
    'can_manage_maintenance': False,
    'can_view_reports': True,
    'acts_as_supply_officer': False,
}


def create_municipal_accountant_role(apps, schema_editor):
    Role = apps.get_model('accounts', 'Role')
    role, _created = Role.objects.get_or_create(
        name='Municipal Accountant',
        defaults={'status': 'Active'},
    )
    changed = False
    if role.status != 'Active':
        role.status = 'Active'
        changed = True
    for field, value in ACCOUNTANT_PERMISSIONS.items():
        if getattr(role, field) != value:
            setattr(role, field, value)
            changed = True
    if changed:
        role.save()


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0009_restore_supply_officer_full_access'),
    ]

    operations = [
        migrations.RunPython(create_municipal_accountant_role, migrations.RunPython.noop),
    ]
