"""Access decorators for role-gated views."""
from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect


def insights_login_required(view_func):
    """Restrict view to roles that can open Reports, COA forms, and the audit trail."""

    @login_required
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        user = request.user
        if not user.can_access_insights:
            messages.error(
                request,
                'Access denied. Insights are limited to Admin, Property Custodian, '
                'Supply Officer, or Municipal Accountant.',
            )
            return redirect('core:dashboard')
        return view_func(request, *args, **kwargs)

    return wrapper


def reports_login_required(view_func):
    """Restrict view to users with report access."""

    @login_required
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.can_view_reports_perm:
            messages.error(request, 'Access denied. Report access is required.')
            return redirect('core:dashboard')
        return view_func(request, *args, **kwargs)

    return wrapper


def ppe_ledger_required(view_func):
    """Restrict view to Municipal Accountant or Accounting Clerk I."""

    @login_required
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.can_access_ppe_ledger:
            messages.error(
                request,
                'Access denied. PPE Ledger is limited to Municipal Accountant '
                'or Accounting Clerk I.',
            )
            return redirect('core:dashboard')
        return view_func(request, *args, **kwargs)

    return wrapper


# Backward-compatible alias used by older imports / tests.
municipal_accountant_required = ppe_ledger_required
