"""Custom User model with role-based access control."""
from django.contrib.auth.models import AbstractUser
from django.db import models


class Role(models.Model):
    STATUS_ACTIVE = 'Active'
    STATUS_INACTIVE = 'Inactive'
    STATUS_CHOICES = [
        (STATUS_ACTIVE, 'Active'),
        (STATUS_INACTIVE, 'Inactive'),
    ]

    NAME_MUNICIPAL_ACCOUNTANT = 'Municipal Accountant'
    NAME_ACCOUNTING_CLERK_I = 'Accounting Clerk I'
    NAME_HEAD = 'Head'
    NAME_JO = 'JO - Job Order'
    NAME_COS = 'COS - Contract of Service'
    PERMANENT_NAMES = (
        'Admin',
        'Property Custodian',
        'Supply Officer',
        'Technician',
        'Employee',
        NAME_HEAD,
        NAME_MUNICIPAL_ACCOUNTANT,
        NAME_ACCOUNTING_CLERK_I,
        NAME_JO,
        NAME_COS,
    )
    PERMISSION_FIELDS = (
        'can_access_site',
        'can_manage_users',
        'can_manage_equipment',
        'can_view_all_equipment',
        'can_manage_borrowing',
        'can_manage_maintenance',
        'can_view_reports',
    )
    DEFAULT_PRESET_BY_NAME = {
        'Admin': 'full',
        'Property Custodian': 'custodian',
        'Supply Officer': 'supply_officer',
        'Technician': 'technician',
        'Employee': 'staff',
        NAME_HEAD: 'staff',
        NAME_MUNICIPAL_ACCOUNTANT: 'accountant',
        NAME_ACCOUNTING_CLERK_I: 'accountant',
        NAME_JO: 'staff',
        NAME_COS: 'staff',
    }

    name = models.CharField(max_length=50, unique=True)
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default=STATUS_ACTIVE,
    )
    can_access_site = models.BooleanField(
        default=True,
        help_text='Allow users with this role to sign in and use the website.',
    )
    can_manage_users = models.BooleanField(
        default=False,
        help_text='User management, role settings, and admin menu.',
    )
    can_manage_equipment = models.BooleanField(
        default=False,
        help_text='Register equipment and manage inventory master data.',
    )
    can_view_all_equipment = models.BooleanField(
        default=False,
        help_text='View the full equipment inventory (not only own items).',
    )
    can_manage_borrowing = models.BooleanField(
        default=False,
        help_text='Approve or reject borrow requests.',
    )
    can_manage_maintenance = models.BooleanField(
        default=False,
        help_text='Update and complete maintenance requests.',
    )
    can_view_reports = models.BooleanField(
        default=False,
        help_text='Reports, COA forms, and audit trail.',
    )
    acts_as_supply_officer = models.BooleanField(
        default=False,
        help_text='Use users with this role as Supply Officer signatories for PAR/ICS forms.',
    )

    def __str__(self):
        return self.name

    @property
    def has_full_access(self):
        return all(getattr(self, field) for field in self.PERMISSION_FIELDS)

    @classmethod
    def preset_for_name(cls, name, fallback=None):
        return cls.DEFAULT_PRESET_BY_NAME.get((name or '').strip(), fallback)

    def apply_preset(self, preset):
        """Apply a named permission preset."""
        full_permissions = {field: True for field in self.PERMISSION_FIELDS}
        presets = {
            'full': {
                **full_permissions,
                'acts_as_supply_officer': False,
            },
            'custodian': {
                **full_permissions,
                'acts_as_supply_officer': True,
            },
            'supply_officer': {
                **full_permissions,
                'acts_as_supply_officer': True,
            },
            'technician': {
                'can_access_site': True,
                'can_manage_users': False,
                'can_manage_equipment': False,
                'can_view_all_equipment': True,
                'can_manage_borrowing': False,
                'can_manage_maintenance': True,
                'can_view_reports': True,
                'acts_as_supply_officer': False,
            },
            'staff': {
                'can_access_site': True,
                'can_manage_users': False,
                'can_manage_equipment': False,
                'can_view_all_equipment': False,
                'can_manage_borrowing': False,
                'can_manage_maintenance': False,
                'can_view_reports': True,
                'acts_as_supply_officer': False,
            },
            'accountant': {
                'can_access_site': True,
                'can_manage_users': False,
                'can_manage_equipment': False,
                'can_view_all_equipment': True,
                'can_manage_borrowing': False,
                'can_manage_maintenance': False,
                'can_view_reports': True,
                'acts_as_supply_officer': False,
            },
            'blocked': {
                **{field: False for field in self.PERMISSION_FIELDS},
                'acts_as_supply_officer': False,
            },
        }
        values = presets.get(preset)
        if not values:
            return
        for field, value in values.items():
            setattr(self, field, value)

    def apply_named_default(self, fallback=None):
        preset = self.preset_for_name(self.name, fallback=fallback)
        if preset:
            self.apply_preset(preset)

    class Meta:
        ordering = ['name']
        verbose_name = 'Role'
        verbose_name_plural = 'Roles'


class User(AbstractUser):
    email = models.EmailField(unique=True)
    role = models.ForeignKey(
        Role, null=True, blank=True,
        on_delete=models.SET_NULL, related_name='users',
    )
    department = models.ForeignKey(
        'equipment.Department', null=True, blank=True,
        on_delete=models.SET_NULL, related_name='members'
    )
    head = models.ForeignKey(
        'self',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='jo_cos_staff',
        help_text='Department head for JO / COS staff.',
    )
    phone = models.CharField(max_length=20, blank=True)
    avatar = models.ImageField(upload_to='avatars/', null=True, blank=True)

    JO_COS_ROLE_NAMES = (Role.NAME_JO, Role.NAME_COS)

    def __str__(self):
        role_name = self.role.name if self.role_id else 'No role'
        return f"{self.get_full_name() or self.username} ({role_name})"

    def _role_active(self):
        return self.role is not None and self.role.status == Role.STATUS_ACTIVE

    def _role_perm(self, field):
        return self._role_active() and getattr(self.role, field, False)

    @property
    def is_jo_or_cos(self):
        return self._role_active() and self.role.name in self.JO_COS_ROLE_NAMES

    @property
    def is_department_head(self):
        return self._role_active() and self.role.name == Role.NAME_HEAD

    @classmethod
    def department_head_for(cls, department):
        """Active user with the Head role in the given department (or department id)."""
        if not department:
            return None
        department_id = department if isinstance(department, int) else department.pk
        return (
            cls.objects.filter(
                is_active=True,
                department_id=department_id,
                role__name=Role.NAME_HEAD,
                role__status=Role.STATUS_ACTIVE,
            )
            .order_by('pk')
            .first()
        )

    def apply_automatic_head(self):
        """Link JO / COS users to the Head role user in their department."""
        if not self.is_jo_or_cos:
            self.head = None
            return
        auto_head = self.department_head_for(self.department_id)
        if auto_head and auto_head.pk != self.pk:
            self.head = auto_head
        elif not auto_head:
            self.head = None

    def link_department_jo_cos(self):
        """When this user is a department Head, attach unlinked JO / COS in the office."""
        if not self.is_department_head or not self.department_id or not self.pk:
            return
        (
            type(self).objects.filter(
                is_active=True,
                department_id=self.department_id,
                role__name__in=self.JO_COS_ROLE_NAMES,
            )
            .exclude(pk=self.pk)
            .update(head_id=self.pk)
        )

    def clean(self):
        from django.core.exceptions import ValidationError

        super().clean()
        if self.head_id:
            if self.head_id == self.pk:
                raise ValidationError({'head': 'A user cannot be their own head.'})
            if not self.is_jo_or_cos:
                raise ValidationError({
                    'head': 'Only JO and COS users can be linked to a head.',
                })
            head = self.head
            if head is not None and head.is_jo_or_cos:
                raise ValidationError({
                    'head': 'Head must be a permanent staff member (not JO or COS).',
                })

    def save(self, *args, **kwargs):
        self.apply_automatic_head()
        super().save(*args, **kwargs)
        self.link_department_jo_cos()

    @property
    def can_access_site(self):
        return self._role_perm('can_access_site')

    @property
    def is_admin(self):
        return self._role_perm('can_manage_users')

    @property
    def is_custodian(self):
        return self._role_perm('can_manage_equipment')

    @property
    def is_supply_officer(self):
        return self._role_active() and getattr(self.role, 'acts_as_supply_officer', False)

    @property
    def is_technician(self):
        return self._role_perm('can_manage_maintenance') and not self._role_perm('can_manage_equipment')

    @property
    def is_municipal_accountant(self):
        return (
            self._role_active()
            and self.role.name == Role.NAME_MUNICIPAL_ACCOUNTANT
        )

    @property
    def is_accounting_clerk(self):
        return (
            self._role_active()
            and self.role.name == Role.NAME_ACCOUNTING_CLERK_I
        )

    @property
    def can_access_ppe_ledger(self):
        """Municipal Accountant and Accounting Clerk I use the PPE ledger card."""
        return self.is_municipal_accountant or self.is_accounting_clerk

    @property
    def can_edit_depreciation_rate(self):
        """Admin, custodian, and municipal accountant set the PPE residual value."""
        return self.is_admin or self.is_custodian or self.is_municipal_accountant

    @property
    def is_employee(self):
        if not self._role_perm('can_access_site'):
            return False
        return not any(
            self._role_perm(field)
            for field in (
                'can_manage_users',
                'can_manage_equipment',
                'can_view_all_equipment',
                'can_manage_borrowing',
                'can_manage_maintenance',
            )
        )

    def can_view_all_equipment(self):
        """Admin, custodian, supply officer, and technician see the full inventory."""
        return self._role_perm('can_view_all_equipment')

    EQUIPMENT_LIST_FULL_ACCESS_ROLES = (
        'Admin', 'Property Custodian', 'Supply Officer', 'Technician',
        Role.NAME_MUNICIPAL_ACCOUNTANT,
        Role.NAME_ACCOUNTING_CLERK_I,
    )
    DASHBOARD_FULL_ACCESS_ROLES = (
        'Admin', 'Property Custodian', 'Supply Officer',
        Role.NAME_MUNICIPAL_ACCOUNTANT,
        Role.NAME_ACCOUNTING_CLERK_I,
    )

    def sees_full_equipment_list(self):
        """Unfiltered equipment list for inventory and accounting roles."""
        if not self._role_active():
            return False
        return self.role.name in self.EQUIPMENT_LIST_FULL_ACCESS_ROLES

    def sees_full_dashboard(self):
        """Admin, custodian, supply officer, and municipal accountant see organization-wide data."""
        if not self._role_active():
            return False
        return self.role.name in self.DASHBOARD_FULL_ACCESS_ROLES

    def sees_department_scope(self):
        """Department Head sees all equipment and staff in their office."""
        return self.is_department_head and bool(self.department_id)

    def department_member_queryset(self):
        """Users assigned to this head's department (for Head dashboards)."""
        if not self.sees_department_scope():
            return type(self).objects.none()
        return (
            type(self).objects.filter(department_id=self.department_id)
            .select_related('role', 'head')
            .order_by('role__name', 'first_name', 'last_name', 'username')
        )

    @property
    def can_view_reports_perm(self):
        return self._role_perm('can_view_reports')

    @property
    def can_access_insights(self):
        """Reports, COA forms, and audit trail in the Insights sidebar."""
        return (
            self.is_admin
            or self.is_custodian
            or self.is_supply_officer
            or self.is_municipal_accountant
            or self.is_accounting_clerk
        )
