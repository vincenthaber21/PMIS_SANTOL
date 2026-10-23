"""Shared helpers for PAR/ICS signature blocks."""
from accounts.models import Role, User

SUPPLY_OFFICER_LABEL = 'Supply Officer'


def par_issued_by_position():
    """Position/office line for PAR “Issued by” — always Supply Officer (Appendix 71)."""
    return SUPPLY_OFFICER_LABEL


def supply_officer_users():
    """Active users whose role is marked as a supply-officer signatory."""
    return (
        User.objects.filter(
            role__status=Role.STATUS_ACTIVE,
            role__acts_as_supply_officer=True,
            is_active=True,
        )
        .select_related('role', 'department')
        .order_by('first_name', 'last_name', 'username')
    )


def default_supply_officer_user():
    """Fallback user for supply-officer signature blocks."""
    return (
        supply_officer_users().first()
        or User.objects.filter(is_active=True).first()
    )


def active_supply_officer_user(*, officer_id=None, user=None):
    """
    Return a user who is an active supply officer in the database.

    Used for PAR/ICS “Issued by” blocks so the printed name always reflects
    role data, not the logged-in user or a stale PAR custodian.
    """
    qs = supply_officer_users()
    if officer_id is not None:
        try:
            return qs.get(pk=int(officer_id))
        except (TypeError, ValueError, User.DoesNotExist):
            pass
    if user is not None and qs.filter(pk=user.pk).exists():
        return user
    return default_supply_officer_user()


def supply_officer_choices():
    """
    Users selectable as the PAR/ICS 'Received from' signatory.

    Falls back to every active user when no role is flagged as a supply
    officer yet, so the download picker is never empty and PAR downloads
    stay available to all users regardless of role setup.
    """
    officers = list(supply_officer_users())
    if officers:
        return officers
    return list(
        User.objects.filter(is_active=True)
        .select_related('role', 'department')
        .order_by('first_name', 'last_name', 'username')
    )


def is_supply_officer(user):
    """True when the user has supply-officer role behavior enabled."""
    return bool(user and getattr(user, 'is_supply_officer', False))


def admin_must_pick_supply_officer(user):
    """Admins choose the issuing supply officer; supply officers use themselves."""
    return bool(user and user.is_authenticated and user.is_admin and not is_supply_officer(user))


def build_par_signatory_overrides(received_by_name, received_by_position, supply_officer):
    """Explicit PAR signature block values from the pre-download form."""
    return {
        'received_by_name': received_by_name,
        'received_by_position': received_by_position,
        'received_from_name': supply_officer.get_full_name() if supply_officer else '',
        'received_from_position': par_issued_by_position(),
    }


def parse_par_export_signature(request, end_user=None, **_kwargs):
    """
    Read PAR signature fields from optional GET params.
    “Received by” defaults to the equipment assignee (end_user), never the
    logged-in user. Returns (overrides, supply_officer).
    """
    received_by_name = (request.GET.get('received_by_name') or '').strip()
    received_by_position = (request.GET.get('received_by_position') or '').strip()

    resolved_end_user = end_user or resolve_par_received_by_user()
    if not received_by_name and resolved_end_user:
        received_by_name = resolved_end_user.get_full_name() or resolved_end_user.username
    if not received_by_position and resolved_end_user:
        received_by_position = end_user_position(resolved_end_user)

    supply_officer = resolve_par_download_supply_officer(
        request.user,
        request.GET.get('supply_officer'),
    )

    overrides = build_par_signatory_overrides(
        received_by_name, received_by_position, supply_officer,
    )
    return overrides, supply_officer


def resolve_supply_officer(custodian=None):
    """Active supply officer from the database (not a stored PAR custodian)."""
    if custodian and supply_officer_users().filter(pk=custodian.pk).exists():
        return custodian
    return default_supply_officer_user()


def resolve_par_download_supply_officer(request_user, officer_id=None):
    """
    Resolve the supply officer for a PAR PDF download.

    Always reads from users with an active supply-officer role in the
    database. An optional officer_id must match that set; the logged-in
    user is never assumed to be the issuer.
    """
    return active_supply_officer_user(officer_id=officer_id)


def supply_officer_position(user, *, include_department=False):
    """Position/office line for supply officer signature blocks."""
    if user and include_department and getattr(user, 'department', None):
        return f'{SUPPLY_OFFICER_LABEL}, {user.department.name}'
    return SUPPLY_OFFICER_LABEL


def end_user_position(user):
    """Position/office line for end-user / received-by signature blocks."""
    if not user:
        return ''
    if is_supply_officer(user):
        return supply_officer_position(user, include_department=True)
    if getattr(user, 'is_department_head', False) and getattr(user, 'department', None):
        return f'Head, {user.department.name}'
    role_name = user.role.name if user.role_id else ''
    if getattr(user, 'is_jo_or_cos', False):
        if role_name and getattr(user, 'department', None):
            return f'{role_name}, {user.department.name}'
        return role_name or (user.department.name if getattr(user, 'department', None) else '')
    if getattr(user, 'department', None):
        return user.department.name
    return role_name


def _users_with_role_name(role_name):
    """Active users whose role name matches (e.g. Accounting Clerk I)."""
    return (
        User.objects.filter(
            is_active=True,
            role__status=Role.STATUS_ACTIVE,
            role__name=role_name,
        )
        .select_related('role', 'department')
        .order_by('first_name', 'last_name', 'username')
    )


def accounting_clerk_users():
    """Active Accounting Clerk I users for PPE ledger “Prepared by”."""
    return _users_with_role_name(Role.NAME_ACCOUNTING_CLERK_I)


def municipal_accountant_users():
    """Active Municipal Accountant users for PPE ledger “Noted by”."""
    return _users_with_role_name(Role.NAME_MUNICIPAL_ACCOUNTANT)


def default_accounting_clerk_user():
    return accounting_clerk_users().first()


def default_municipal_accountant_user():
    return municipal_accountant_users().first()


def _user_display_name(user):
    if not user:
        return ''
    return (user.get_full_name() or user.username or '').strip()


def _user_role_label(user, fallback):
    if user and user.role_id and user.role.name:
        return user.role.name
    return fallback


def _pick_role_user(queryset, user_id=None):
    if user_id is not None:
        try:
            return queryset.get(pk=int(user_id))
        except (TypeError, ValueError, User.DoesNotExist):
            pass
    return queryset.first()


def resolve_ppe_ledger_signatories(
    *,
    site=None,
    prepared_by_id=None,
    noted_by_id=None,
    prepared_by_name=None,
    prepared_by_position=None,
    noted_by_name=None,
    noted_by_position=None,
):
    """
    Prepared by / Noted by for Appendix 70.

    Priority per side:
    1. Explicit manual name (and optional position)
    2. Selected user id from the matching role list
    3. First active role user
    4. Site-settings fallback
    """
    clerks = accounting_clerk_users()
    accountants = municipal_accountant_users()

    manual_prepared = (prepared_by_name or '').strip()
    manual_noted = (noted_by_name or '').strip()

    clerk = None if manual_prepared else _pick_role_user(clerks, prepared_by_id)
    accountant = None if manual_noted else _pick_role_user(accountants, noted_by_id)

    if manual_prepared:
        prepared_name = manual_prepared
        prepared_position = (
            (prepared_by_position or '').strip() or Role.NAME_ACCOUNTING_CLERK_I
        )
    elif clerk:
        prepared_name = _user_display_name(clerk)
        prepared_position = _user_role_label(clerk, Role.NAME_ACCOUNTING_CLERK_I)
    elif site is not None:
        prepared_name = (getattr(site, 'ppe_prepared_by_name', '') or '').strip()
        prepared_position = (
            (getattr(site, 'ppe_prepared_by_position', '') or '').strip()
            or Role.NAME_ACCOUNTING_CLERK_I
        )
    else:
        prepared_name = ''
        prepared_position = Role.NAME_ACCOUNTING_CLERK_I

    if manual_noted:
        noted_name = manual_noted
        noted_position = (
            (noted_by_position or '').strip() or Role.NAME_MUNICIPAL_ACCOUNTANT
        )
    elif accountant:
        noted_name = _user_display_name(accountant)
        noted_position = _user_role_label(accountant, Role.NAME_MUNICIPAL_ACCOUNTANT)
    elif site is not None:
        noted_name = (getattr(site, 'ppe_noted_by_name', '') or '').strip()
        noted_position = (
            (getattr(site, 'ppe_noted_by_position', '') or '').strip()
            or Role.NAME_MUNICIPAL_ACCOUNTANT
        )
    else:
        noted_name = ''
        noted_position = Role.NAME_MUNICIPAL_ACCOUNTANT

    return {
        'prepared_by_name': prepared_name,
        'prepared_by_position': prepared_position,
        'noted_by_name': noted_name,
        'noted_by_position': noted_position,
        'prepared_by_user': clerk,
        'noted_by_user': accountant,
    }


def parse_ppe_ledger_signatories(request, *, site=None):
    """Read PPE ledger signatory choices from download query params."""
    prepared_mode = (request.GET.get('prepared_mode') or 'auto').strip().lower()
    noted_mode = (request.GET.get('noted_mode') or 'auto').strip().lower()

    prepared_by_id = None
    prepared_by_name = None
    prepared_by_position = None
    if prepared_mode == 'manual':
        prepared_by_name = (request.GET.get('prepared_by_name') or '').strip()
        prepared_by_position = (request.GET.get('prepared_by_position') or '').strip()
    elif prepared_mode == 'user':
        prepared_by_id = request.GET.get('prepared_by')

    noted_by_id = None
    noted_by_name = None
    noted_by_position = None
    if noted_mode == 'manual':
        noted_by_name = (request.GET.get('noted_by_name') or '').strip()
        noted_by_position = (request.GET.get('noted_by_position') or '').strip()
    elif noted_mode == 'user':
        noted_by_id = request.GET.get('noted_by')

    return resolve_ppe_ledger_signatories(
        site=site,
        prepared_by_id=prepared_by_id,
        noted_by_id=noted_by_id,
        prepared_by_name=prepared_by_name,
        prepared_by_position=prepared_by_position,
        noted_by_name=noted_by_name,
        noted_by_position=noted_by_position,
    )


def resolve_jo_cos_head(user):
    """
    Department Head signatory for a JO/COS assignee.

    Returns the linked head (or the Head role user in their office).
    Returns None when the user is not JO/COS or no head is available.
    """
    if not user or not getattr(user, 'is_jo_or_cos', False):
        return None

    head = None
    if getattr(user, 'head_id', None):
        head = user.head
    if head is None or not head.is_active:
        head = User.department_head_for(getattr(user, 'department_id', None))
    if head and head.is_active and head.pk != user.pk:
        return head
    return None


# Backwards-compatible alias — prefer resolve_jo_cos_head for new call sites.
def resolve_accountability_signatory(user):
    """Return the JO/COS head when applicable; otherwise the user themselves."""
    return resolve_jo_cos_head(user) or user


def resolve_par_received_by_user(
    *,
    end_user=None,
    equipment=None,
    equipment_list=None,
    par=None,
    personnel_id=None,
):
    """Pick the end-user for PAR “Received by” — equipment assignee, not the logged-in user."""
    if par is not None:
        item = (
            par.items
            .select_related(
                'equipment__assigned_user__role',
                'equipment__assigned_user__department',
                'equipment__assigned_user__head',
                'equipment__assigned_user__head__role',
                'equipment__assigned_user__head__department',
            )
            .first()
        )
        if item and item.equipment.assigned_user_id:
            return item.equipment.assigned_user
        if par.end_user_id:
            return par.end_user
    if equipment is not None and equipment.assigned_user_id:
        return equipment.assigned_user
    if personnel_id:
        try:
            return User.objects.select_related(
                'role', 'department', 'head', 'head__role', 'head__department',
            ).get(pk=int(personnel_id), is_active=True)
        except (TypeError, ValueError, User.DoesNotExist):
            pass
    if equipment_list:
        assignees = [
            eq.assigned_user
            for eq in equipment_list
            if getattr(eq, 'assigned_user_id', None)
        ]
        unique_ids = {user.pk for user in assignees}
        if len(unique_ids) == 1:
            return assignees[0]
    if end_user is not None:
        return end_user
    return None
