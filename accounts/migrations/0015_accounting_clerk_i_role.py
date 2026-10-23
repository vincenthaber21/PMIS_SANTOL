from django.db import migrations


CLERK_PERMISSIONS = {
    'can_access_site': True,
    'can_manage_users': False,
    'can_manage_equipment': False,
    'can_view_all_equipment': True,
    'can_manage_borrowing': False,
    'can_manage_maintenance': False,
    'can_view_reports': True,
    'acts_as_supply_officer': False,
}


def create_accounting_clerk_i_role(apps, schema_editor):
    Role = apps.get_model('accounts', 'Role')
    role, _created = Role.objects.get_or_create(
        name='Accounting Clerk I',
        defaults={'status': 'Active'},
    )
    changed = False
    if role.status != 'Active':
        role.status = 'Active'
        changed = True
    for field, value in CLERK_PERMISSIONS.items():
        if getattr(role, field) != value:
            setattr(role, field, value)
            changed = True
    if changed:
        role.save()


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0014_ensure_head_role_and_autolink'),
    ]

    operations = [
        migrations.RunPython(create_accounting_clerk_i_role, migrations.RunPython.noop),
    ]
