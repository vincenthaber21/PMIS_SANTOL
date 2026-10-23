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


def ensure_head_and_autolink(apps, schema_editor):
    Role = apps.get_model('accounts', 'Role')
    User = apps.get_model('accounts', 'User')

    head_role, _created = Role.objects.get_or_create(
        name='Head',
        defaults={'status': 'Active'},
    )
    changed = False
    if head_role.status != 'Active':
        head_role.status = 'Active'
        changed = True
    for field, value in STAFF_PERMISSIONS.items():
        if getattr(head_role, field) != value:
            setattr(head_role, field, value)
            changed = True
    if changed:
        head_role.save()

    jo_cos_names = ('JO - Job Order', 'COS - Contract of Service')
    for head_user in User.objects.filter(
        is_active=True,
        role=head_role,
        department_id__isnull=False,
    ):
        User.objects.filter(
            is_active=True,
            department_id=head_user.department_id,
            role__name__in=jo_cos_names,
        ).exclude(pk=head_user.pk).update(head_id=head_user.pk)


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0013_user_head'),
    ]

    operations = [
        migrations.RunPython(ensure_head_and_autolink, migrations.RunPython.noop),
    ]
