from django.db import migrations


ROLE_RENAMES = (
    ('JO', 'JO - Job Order'),
    ('COS', 'COS - Contract of Service'),
)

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


def rename_jo_cos_roles(apps, schema_editor):
    Role = apps.get_model('accounts', 'Role')
    for old_name, new_name in ROLE_RENAMES:
        existing_new = Role.objects.filter(name=new_name).first()
        old_role = Role.objects.filter(name=old_name).first()

        if existing_new and old_role:
            # Prefer the labeled role; remove the short duplicate.
            User = apps.get_model('accounts', 'User')
            User.objects.filter(role=old_role).update(role=existing_new)
            old_role.delete()
            role = existing_new
        elif old_role:
            role = old_role
        else:
            role, _created = Role.objects.get_or_create(
                name=new_name,
                defaults={'status': 'Active'},
            )

        changed = False
        if role.name != new_name:
            role.name = new_name
            changed = True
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
        ('accounts', '0011_jo_cos_roles'),
    ]

    operations = [
        migrations.RunPython(rename_jo_cos_roles, migrations.RunPython.noop),
    ]
