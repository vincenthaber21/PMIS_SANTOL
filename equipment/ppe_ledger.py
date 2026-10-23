"""Property, Plant and Equipment Ledger Card (COA Appendix 70).

Depreciation follows the municipal computation sheet:

* Residual value = residual rate × total cost (default 5%; depreciable amount is the rest).
* Annual depreciation = depreciable amount / useful life in years.
* Monthly depreciation = depreciable amount / (useful life × 12).
* A purchase on days 1–15 starts depreciation on the 1st of that month.
* A purchase on day 16 or later starts on the 1st of the next month.
* The first and last calendar years are prorated by month. Full years post on 31 December.
* Rate of Depreciation shown on the card is 100 ÷ useful life.
* Equipment repair records appear as Repair History lines and do not change cost.
"""
import calendar
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from equipment.services.depreciation import (
    accumulated_as_of,
    build_depreciation_schedule,
    depreciation_end_date,
    depreciation_start_date,
)

DASH = ' - '
_CENT = Decimal('0.01')


def iter_depreciation_periods(purchase_date, useful_life_years):
    """Yield ``(period_end, months)`` covering the useful life."""
    start = depreciation_start_date(purchase_date)
    remaining = int(useful_life_years) * 12
    year = start.year
    month = start.month
    while remaining > 0:
        available = 12 - month + 1
        take = min(remaining, available)
        end_month = month + take - 1
        last_day = calendar.monthrange(year, end_month)[1]
        yield date(year, end_month, last_day), take
        remaining -= take
        year += 1
        month = 1


def period_charges(cost, useful_life_years, depreciable_percent, periods, *, rate_percent=None):
    """Return ``(charges, annual, depreciable_base)`` in pesos, rounded to centavos.

    When ``rate_percent`` is omitted, annual depreciation is the depreciable
    amount divided by useful life, and the final period absorbs rounding so
    accumulated depreciation equals the depreciable amount.

    A custom rate uses annual depreciation = depreciable amount × rate.
    Charges still stop at the depreciable amount.
    """
    cost = Decimal(str(cost or 0))
    life = int(useful_life_years or 0)
    percent = Decimal(str(depreciable_percent or 0))
    base = (cost * percent / Decimal('100')).quantize(_CENT, rounding=ROUND_HALF_UP)
    periods = list(periods)
    if life <= 0 or base <= 0 or not periods:
        return [], Decimal('0.00'), base

    custom_rate = rate_percent is not None
    if custom_rate:
        rate = Decimal(str(rate_percent))
        annual = (base * rate / Decimal('100')).quantize(_CENT, rounding=ROUND_HALF_UP)
    else:
        annual = (base / Decimal(life)).quantize(_CENT, rounding=ROUND_HALF_UP)
    charges = []
    accumulated = Decimal('0.00')
    last_index = len(periods) - 1
    for index, (_end, months) in enumerate(periods):
        if index == last_index and not custom_rate:
            charge = (base - accumulated).quantize(_CENT, rounding=ROUND_HALF_UP)
        else:
            charge = (annual * Decimal(months) / Decimal(12)).quantize(_CENT, rounding=ROUND_HALF_UP)
        remaining = base - accumulated
        if charge > remaining:
            charge = remaining
        if charge < 0:
            charge = Decimal('0.00')
        charges.append(charge)
        accumulated += charge
    return charges, annual, base


def months_recognized(purchase_date, useful_life_years, as_of):
    """Months of depreciation elapsed from the start month through ``as_of``."""
    if not purchase_date or not as_of or not useful_life_years:
        return 0
    start = depreciation_start_date(purchase_date)
    if as_of < start:
        return 0
    total = int(useful_life_years) * 12
    elapsed = (as_of.year - start.year) * 12 + (as_of.month - start.month) + 1
    return max(0, min(elapsed, total))


def accumulated_for_months(charges, periods, months, depreciable_base):
    """Accumulated depreciation after ``months`` of the schedule, including a partial period."""
    remaining = int(months or 0)
    total = Decimal('0.00')
    base = Decimal(str(depreciable_base or 0))
    for charge, (_end, period_months) in zip(charges, periods):
        if remaining <= 0:
            break
        if remaining >= period_months:
            total += charge
            remaining -= period_months
        else:
            partial = (charge * Decimal(remaining) / Decimal(period_months)).quantize(
                _CENT, rounding=ROUND_HALF_UP,
            )
            total += partial
            remaining = 0
    if total > base:
        return base
    return total.quantize(_CENT, rounding=ROUND_HALF_UP)


def computed_depreciation_rate(useful_life_years):
    """Straight-line percent, e.g. ``10.00`` for a 10-year life."""
    life = int(useful_life_years or 0)
    if life <= 0:
        return None
    return (Decimal(100) / Decimal(life)).quantize(_CENT, rounding=ROUND_HALF_UP)


def format_rate_percent(rate):
    """Format a percent for display, dropping trailing zeros."""
    if rate is None:
        return ''
    rate = Decimal(str(rate)).quantize(_CENT, rounding=ROUND_HALF_UP)
    text = format(rate, 'f')
    if '.' in text:
        text = text.rstrip('0').rstrip('.')
    return f'{text}%'


def rate_input_value(rate):
    """Value for a number input, always two decimal places."""
    if rate is None:
        return ''
    return format(Decimal(str(rate)).quantize(_CENT, rounding=ROUND_HALF_UP), 'f')


def depreciation_rate_label(useful_life_years):
    """Straight-line rate label, e.g. ``10%`` for a 10-year life."""
    return format_rate_percent(computed_depreciation_rate(useful_life_years))


def resolve_depreciation_rate(equipment, site=None):
    """Return ``(rate_percent, is_custom)`` for one PPE item.

    The site Rate of Depreciation applies to every item. A blank site rate,
    or a rate equal to 100 ÷ useful life, follows that item’s useful life.
    """
    if site is None:
        from core.models import SiteSettings
        site = SiteSettings.get_solo()
    life = _useful_life(equipment)
    computed = computed_depreciation_rate(life)
    stored = getattr(site, 'ppe_depreciation_rate', None)
    if stored is None:
        return computed, False
    rate = Decimal(str(stored)).quantize(_CENT, rounding=ROUND_HALF_UP)
    if computed is not None and rate == computed:
        return computed, False
    return rate, True


def _money(value):
    return Decimal(str(value or 0)).quantize(_CENT, rounding=ROUND_HALF_UP)


def _province_line(site):
    raw = (getattr(site, 'lgu_province', '') or '').strip()
    if raw.lower().startswith('province of '):
        raw = raw[12:].strip()
    name = raw.title() if raw else 'La Union'
    return f'Province of {name}'


def _municipality_line(site):
    raw = (getattr(site, 'lgu_municipality', '') or '').strip()
    name = raw.upper() if raw else 'SANTOL'
    return f'MUNICIPALITY OF {name}'


def _fund_cluster_label(equipment):
    if getattr(equipment, 'fund_source_id', None) and equipment.fund_source_id:
        source = equipment.fund_source
        code = (source.code or '').strip()
        name = (source.name or '').strip()
        if code and name:
            return f'{code}- {name}'
        return name or code
    return (equipment.fund or '').strip()


def _object_account_code(equipment):
    from reports.inventory_excel import CATEGORY_CODE_TO_PPE, _format_uacs_code

    category = equipment.category if getattr(equipment, 'category_id', None) else None
    if category is not None:
        mapped = CATEGORY_CODE_TO_PPE.get(category.code, '')
        if mapped:
            return mapped
    return _format_uacs_code(getattr(equipment, 'coa_account_code', '') or '')


def _present(value):
    text = (value or '').strip()
    if text.lower() in {'n/a', 'na', 'none', '-', '—'}:
        return ''
    return text


def _description(equipment):
    custom = _present(equipment.description)
    name = equipment.display_name if hasattr(equipment, 'display_name') else (equipment.name or '')
    if custom:
        text = custom
    else:
        parts = []
        if name:
            parts.append(name)
        brand_model = ' '.join(
            part for part in (_present(equipment.brand), _present(equipment.model)) if part
        )
        if brand_model and brand_model.lower() not in name.lower():
            parts.append(brand_model)
        text = '; '.join(parts)
    serial = _present(equipment.serial_number)
    if serial and serial.lower() not in text.lower():
        text = f'{text}; Serial No. {serial}' if text else f'Serial No. {serial}'
    return text


def _remarks(equipment):
    if getattr(equipment, 'property_status_id', None) and equipment.property_status_id:
        name = (equipment.property_status.name or '').strip()
        if name.lower() == 'working':
            return 'In good condition'
        if name:
            return name
    status = (equipment.status or '').strip()
    if status.lower() in ('available', 'working'):
        return 'In good condition'
    return status


def _latest_assignment_entry(equipment):
    """Newest assignment-history row that still names an assignee."""
    related = getattr(equipment, 'assignment_history', None)
    if related is None:
        return None
    for entry in related.all():
        if entry.user_id or (entry.user_name or '').strip():
            notes = (entry.notes or '').strip().lower()
            if notes == 'unassigned' and not entry.user_id:
                continue
            return entry
    return None


def _latest_assignee(equipment):
    """Current assignee from the live field, else the latest assignment history."""
    if getattr(equipment, 'assigned_user_id', None) and equipment.assigned_user_id:
        return equipment.assigned_user
    entry = _latest_assignment_entry(equipment)
    if entry and entry.user_id:
        return entry.user
    return None


def _officer_name(equipment):
    user = _latest_assignee(equipment)
    if user:
        return (user.get_full_name() or '').strip() or user.username
    entry = _latest_assignment_entry(equipment)
    if entry:
        return (entry.user_name or '').strip()
    return ''


def _office_name(equipment):
    user = _latest_assignee(equipment)
    if user and getattr(user, 'department_id', None) and user.department_id:
        return (user.department.name or '').strip()
    if getattr(equipment, 'department_id', None) and equipment.department_id:
        return (equipment.department.name or '').strip()
    return (equipment.current_location or '').strip()


def _accountability_date_label(equipment, purchase_date):
    """Date the current assignee assumed accountability (latest assignment)."""
    if getattr(equipment, 'assigned_user_id', None) and equipment.assigned_user_id:
        related = getattr(equipment, 'assignment_history', None)
        if related is not None:
            for entry in related.all():
                if entry.user_id == equipment.assigned_user_id and entry.assigned_at:
                    return entry.assigned_at.strftime('%m/%d/%Y')
    entry = _latest_assignment_entry(equipment)
    if entry and entry.assigned_at:
        return entry.assigned_at.strftime('%m/%d/%Y')
    if purchase_date:
        return purchase_date.strftime('%m/%d/%Y')
    return ''


def _completed_repairs(equipment):
    """Repair-history lines for the ledger: date, nature (Minor/Major), amount."""
    related = getattr(equipment, 'repairs', None)
    if related is None:
        return []
    repairs = []
    for repair in related.all():
        if not repair.repair_date:
            continue
        repairs.append((repair.repair_date, repair.nature, _money(repair.amount)))
    return repairs


def _acquisition_cost(equipment):
    """Unit value stored on the equipment record."""
    cost = equipment.acquisition_cost if equipment.acquisition_cost else equipment.purchase_cost
    return _money(cost)


def _useful_life(equipment):
    return int(equipment.estimated_useful_life or equipment.expected_lifespan_years or 0)


def residual_percent_from_site(site):
    """Residual percent of total cost (95% depreciable → 5.00)."""
    percent = Decimal(str(getattr(site, 'ppe_depreciable_percent', None) or 95))
    residual = (Decimal('100') - percent).quantize(_CENT, rounding=ROUND_HALF_UP)
    if residual < 0:
        return Decimal('0.00')
    if residual > 100:
        return Decimal('100.00')
    return residual


def _residual_rate(site):
    """Residual fraction from the site depreciable percent (95% depreciable → 0.05)."""
    return residual_percent_from_site(site) / Decimal('100')


def _long_date(value):
    if not value:
        return ''
    return f'{value.strftime("%B")} {value.day}, {value.year}'


def _ppe_signatories(site, signatory_overrides=None):
    """Prepared by / Noted by from Accounting Clerk I and Municipal Accountant users."""
    from core.models import SiteSettings

    if signatory_overrides is not None:
        return {
            'prepared_by_name': (signatory_overrides.get('prepared_by_name') or '').strip(),
            'prepared_by_position': (signatory_overrides.get('prepared_by_position') or '').strip(),
            'noted_by_name': (signatory_overrides.get('noted_by_name') or '').strip(),
            'noted_by_position': (signatory_overrides.get('noted_by_position') or '').strip(),
        }

    # Unit tests may pass a SimpleNamespace; only query users for real site settings.
    if not isinstance(site, SiteSettings):
        return {
            'prepared_by_name': (getattr(site, 'ppe_prepared_by_name', '') or '').strip(),
            'prepared_by_position': (getattr(site, 'ppe_prepared_by_position', '') or '').strip(),
            'noted_by_name': (getattr(site, 'ppe_noted_by_name', '') or '').strip(),
            'noted_by_position': (getattr(site, 'ppe_noted_by_position', '') or '').strip(),
        }

    from core.signatories import resolve_ppe_ledger_signatories

    resolved = resolve_ppe_ledger_signatories(site=site)
    return {
        'prepared_by_name': resolved['prepared_by_name'],
        'prepared_by_position': resolved['prepared_by_position'],
        'noted_by_name': resolved['noted_by_name'],
        'noted_by_position': resolved['noted_by_position'],
    }


def build_ppe_ledger(equipment, *, as_of=None, site=None, signatory_overrides=None):
    """Build the Appendix 70 ledger for one PPE item, including the full-life projection."""
    from django.utils import timezone

    if site is None:
        from core.models import SiteSettings
        site = SiteSettings.get_solo()
    if as_of is None:
        as_of = timezone.now().date()

    unit_cost = _acquisition_cost(equipment)
    life = _useful_life(equipment)
    percent = Decimal(str(getattr(site, 'ppe_depreciable_percent', None) or 95))
    residual_rate = _residual_rate(site)
    rate = computed_depreciation_rate(life)
    rate_is_custom = False
    purchase_date = equipment.purchase_date
    qty = int(equipment.quantity or 1) or 1
    total_cost = (unit_cost * Decimal(qty)).quantize(_CENT, rounding=ROUND_HALF_UP)

    schedule = []
    annual = Decimal('0.00')
    start_date = None
    end_date = None
    if purchase_date and total_cost > 0 and life > 0:
        start_date = depreciation_start_date(purchase_date)
        end_date = depreciation_end_date(purchase_date, life)
        schedule = build_depreciation_schedule(
            total_cost, life, purchase_date, residual_rate=residual_rate,
        )
        if schedule:
            annual = (schedule[-1]['accumulated'] / Decimal(life)).quantize(
                _CENT, rounding=ROUND_HALF_UP,
            )

    rows = []
    if purchase_date or total_cost:
        rows.append({
            'date': purchase_date,
            'reference': None,
            'qty': qty,
            'unit_cost': unit_cost,
            'total_cost': total_cost,
            'depreciation': None,
            'accumulated': Decimal('0.00'),
            'impairment': DASH,
            'adjustment': DASH,
            'adjusted_cost': total_cost,
            'repair_nature': None,
            'repair_amount': None,
        })

    events = []
    for entry in schedule:
        events.append((entry['date'], 1, {
            'date': entry['date'],
            'reference': None,
            'qty': None,
            'unit_cost': None,
            'total_cost': None,
            'depreciation': entry['depreciation'],
            'accumulated': entry['accumulated'],
            'impairment': None,
            'adjustment': None,
            'adjusted_cost': entry['adjusted_cost'],
            'repair_nature': None,
            'repair_amount': None,
        }))

    for when, nature, amount in _completed_repairs(equipment):
        if purchase_date and schedule:
            snapshot = accumulated_as_of(
                total_cost, life, purchase_date, when, residual_rate=residual_rate,
            )
            accumulated = snapshot
            adjusted_cost = (total_cost - snapshot).quantize(_CENT, rounding=ROUND_HALF_UP)
        else:
            accumulated = None
            adjusted_cost = None
        events.append((when, 2, {
            'date': when,
            'reference': None,
            'qty': None,
            'unit_cost': None,
            'total_cost': None,
            'depreciation': None,
            'accumulated': accumulated,
            'impairment': None,
            'adjustment': None,
            'adjusted_cost': adjusted_cost,
            'repair_nature': nature,
            'repair_amount': amount,
        }))

    events.sort(key=lambda item: (item[0], item[1]))
    rows.extend(event[2] for event in events)
    repair_rows = [row for row in rows if row.get('repair_nature')]

    posted = Decimal('0.00')
    for entry in schedule:
        if entry['date'] <= as_of:
            posted = entry['accumulated']
    book_value = (total_cost - posted).quantize(_CENT, rounding=ROUND_HALF_UP)

    accountability = _accountability_date_label(equipment, purchase_date)
    ppe_type = ''
    if getattr(equipment, 'category_id', None) and equipment.category_id:
        ppe_type = equipment.category.name

    return {
        'property_number': equipment.property_number,
        'appendix': 'Appendix 70',
        'republic': 'Republic of the Philippines',
        'province': _province_line(site),
        'municipality': _municipality_line(site),
        'title': 'PROPERTY, PLANT AND EQUIPMENT LEDGER CARD',
        'accountable_office': _office_name(equipment),
        'fund_cluster': _fund_cluster_label(equipment),
        'accountable_officer': _officer_name(equipment),
        'accountability_date': accountability,
        'ppe_type': ppe_type,
        'object_code': _object_account_code(equipment),
        'useful_life': life,
        'useful_life_label': f'{life} Years' if life else '',
        'depreciation_start': start_date,
        'depreciation_end': end_date,
        'depreciation_start_label': _long_date(start_date),
        'depreciation_end_label': _long_date(end_date),
        'description': _description(equipment),
        'rate_percent': rate,
        'rate_input': rate_input_value(rate),
        'rate_is_custom': rate_is_custom,
        'rate_label': format_rate_percent(rate),
        'remarks': _remarks(equipment),
        'depreciable_percent': percent,
        'acquisition_cost': total_cost,
        'unit_cost': unit_cost,
        'annual_depreciation': annual,
        'book_value': book_value,
        'rows': rows,
        'repair_rows': repair_rows,
        **_ppe_signatories(site, signatory_overrides=signatory_overrides),
    }
