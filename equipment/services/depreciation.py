"""Straight-line depreciation for the PPE ledger card (COA Appendix 70).

Residual value is a percentage of total cost. Depreciation starts on the first
day of the acquisition month when the item is acquired on day 1–15, and on the
first day of the next month when it is acquired on day 16–31. Amounts are
Decimal centavos, rounded half up. The final period absorbs rounding so
accumulated depreciation equals the depreciable amount.
"""
import calendar
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

RESIDUAL_RATE = Decimal('0.05')
_CENT = Decimal('0.01')


def _to_decimal(value):
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def _money(value):
    return _to_decimal(value).quantize(_CENT, rounding=ROUND_HALF_UP)


def depreciation_start_date(acquired):
    """First day of the month depreciation begins."""
    if acquired.day <= 15:
        return date(acquired.year, acquired.month, 1)
    if acquired.month == 12:
        return date(acquired.year + 1, 1, 1)
    return date(acquired.year, acquired.month + 1, 1)


def depreciation_end_date(acquired, useful_life_years):
    """Last day of the final depreciation month."""
    start = depreciation_start_date(acquired)
    months = int(useful_life_years) * 12
    if months <= 0:
        return start
    month_index = start.month - 1 + months
    year = start.year + month_index // 12
    month = month_index % 12 + 1
    return date(year, month, 1) - timedelta(days=1)


def _periods(acquired, useful_life_years):
    """Yield ``(period_end, months)`` from the start month through the useful life."""
    start = depreciation_start_date(acquired)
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


def _depreciable_amount(total_cost, residual_rate):
    """Return ``(depreciable amount, residual value)`` in centavos."""
    total = _money(total_cost)
    rate = _to_decimal(residual_rate)
    residual = _money(total * rate)
    if residual < 0:
        residual = Decimal('0.00')
    if residual > total:
        residual = total
    return total - residual, residual


def build_depreciation_schedule(
    total_cost,
    useful_life_years,
    acquired,
    residual_rate=RESIDUAL_RATE,
):
    """Yearly straight-line rows from acquisition through the end of useful life.

    Each row is ``{"date", "months", "depreciation", "accumulated", "adjusted_cost"}``.
    Postings fall on 31 December, except the final row, which is the last day of
    the closing month. The final depreciation amount is the remaining depreciable
    balance so the total equals the depreciable amount exactly.
    """
    life = int(useful_life_years or 0)
    total = _money(total_cost)
    if acquired is None or life <= 0 or total <= 0:
        return []

    depreciable, _residual = _depreciable_amount(total, residual_rate)
    periods = list(_periods(acquired, life))
    if depreciable <= 0 or not periods:
        return []

    total_months = life * 12
    accumulated = Decimal('0.00')
    last_index = len(periods) - 1
    rows = []
    for index, (period_end, months) in enumerate(periods):
        remaining = depreciable - accumulated
        if index == last_index:
            charge = remaining
        else:
            charge = _money(depreciable * Decimal(months) / Decimal(total_months))
            if charge > remaining:
                charge = remaining
        if charge < 0:
            charge = Decimal('0.00')
        accumulated += charge
        rows.append({
            'date': period_end,
            'months': months,
            'depreciation': charge,
            'accumulated': accumulated,
            'adjusted_cost': _money(total - accumulated),
        })
    return rows


def accumulated_as_of(
    total_cost,
    useful_life_years,
    acquired,
    as_of,
    residual_rate=RESIDUAL_RATE,
):
    """Depreciation accrued through the end of ``as_of``'s month.

    Completed schedule periods keep their posted amounts. Months inside the
    open period accrue at the monthly rate and never pass the depreciable amount.
    """
    life = int(useful_life_years or 0)
    if acquired is None or as_of is None or life <= 0:
        return Decimal('0.00')

    start = depreciation_start_date(acquired)
    last_day = calendar.monthrange(as_of.year, as_of.month)[1]
    month_end = date(as_of.year, as_of.month, last_day)
    if month_end < start:
        return Decimal('0.00')

    schedule = build_depreciation_schedule(
        total_cost, life, acquired, residual_rate=residual_rate,
    )
    if not schedule:
        return Decimal('0.00')

    depreciable = schedule[-1]['accumulated']
    total_months = life * 12
    elapsed = (month_end.year - start.year) * 12 + (month_end.month - start.month) + 1
    elapsed = max(0, min(elapsed, total_months))
    if elapsed >= total_months:
        return depreciable

    for row in schedule:
        if row['date'].year == month_end.year and row['date'].month == month_end.month:
            return row['accumulated']

    completed = Decimal('0.00')
    completed_months = 0
    for row in schedule:
        if row['date'] < month_end:
            completed = row['accumulated']
            completed_months += row['months']
        else:
            break
    open_months = elapsed - completed_months
    if open_months <= 0:
        return completed
    portion = _money(depreciable * Decimal(open_months) / Decimal(total_months))
    total = completed + portion
    if total > depreciable:
        return depreciable
    return total
