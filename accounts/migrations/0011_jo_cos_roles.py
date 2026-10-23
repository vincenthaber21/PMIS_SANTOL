from django.db import migrations


STAFF_PERMISSIONS = {
    'can_access_site': True,
    'can_manage_users': False,
    'can_manage_equipment': False,
    'can_view_all_equipment': False,
    'can_manage_borrowing': False,
    'can_manage_maintenance': False,
    'can_view_reports': True,
    'acts_as_supply_officer': False,
}

ROLE_NAMES = ('JO', 'COS')


def create_jo_cos_roles(apps, schema_editor):
    Role = apps.get_model('accounts', 'Role')
    for name in ROLE_NAMES:
        role, _created = Role.objects.get_or_create(
            name=name,
            defaults={'status': 'Active'},
        )
        changed = False
        if role.status != 'Active':
            role.status = 'Active'
            changed = True
        for field, value in STAFF_PERMISSIONS.items():
            if getattr(role, field) != value:
                setattr(role, field, value)
                changed = True
        if changed:
            role.save()


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0010_municipal_accountant_role'),
    ]

    operations = [
        migrations.RunPython(create_jo_cos_roles, migrations.RunPython.noop),
    ]
