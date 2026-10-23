"""COA Appendix 70 straight-line depreciation, including the 15th-day start rule."""
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from django.test import SimpleTestCase

from equipment.ppe_ledger import build_ppe_ledger
from equipment.services.depreciation import (
    accumulated_as_of,
    build_depreciation_schedule,
    depreciation_end_date,
    depreciation_start_date,
)

COST = Decimal('2595000.00')
LIFE = 10
DEP = Decimal('246525.00')
RESIDUAL = Decimal('129750.00')
DEPRECIABLE = Decimal('2465250.00')


def _row(rows, on):
    match = [row for row in rows if row['date'] == on]
    assert len(match) == 1, on
    return match[0]


class ScheduleCases(SimpleTestCase):
    def test_a_acquired_on_the_4th(self):
        acquired = date(2025, 9, 4)
        self.assertEqual(depreciation_start_date(acquired), date(2025, 9, 1))
        self.assertEqual(depreciation_end_date(acquired, LIFE), date(2035, 8, 31))

        rows = build_depreciation_schedule(COST, LIFE, acquired)
        first = _row(rows, date(2025, 12, 31))
        self.assertEqual(first['months'], 4)
        self.assertEqual(first['depreciation'], Decimal('82175.00'))
        self.assertEqual(first['accumulated'], Decimal('82175.00'))
        self.assertEqual(first['adjusted_cost'], Decimal('2512825.00'))

        for year in range(2026, 2035):
            row = _row(rows, date(year, 12, 31))
            self.assertEqual(row['months'], 12)
            self.assertEqual(row['depreciation'], DEP)
        self.assertEqual(_row(rows, date(2034, 12, 31))['accumulated'], Decimal('2300900.00'))

        last = _row(rows, date(2035, 8, 31))
        self.assertEqual(last['months'], 8)
        self.assertEqual(last['depreciation'], Decimal('164350.00'))
        self.assertEqual(last['accumulated'], DEPRECIABLE)
        self.assertEqual(last['adjusted_cost'], RESIDUAL)
        self.assertEqual(sum(row['depreciation'] for row in rows), DEPRECIABLE)

    def test_b_day_15_matches_case_a(self):
        early = build_depreciation_schedule(COST, LIFE, date(2025, 9, 4))
        boundary = build_depreciation_schedule(COST, LIFE, date(2025, 9, 15))
        self.assertEqual(depreciation_start_date(date(2025, 9, 15)), date(2025, 9, 1))
        self.assertEqual(depreciation_end_date(date(2025, 9, 15), LIFE), date(2035, 8, 31))
        self.assertEqual(boundary, early)

    def test_c_acquired_on_the_16th(self):
        acquired = date(2025, 9, 16)
        self.assertEqual(depreciation_start_date(acquired), date(2025, 10, 1))
        self.assertEqual(depreciation_end_date(acquired, LIFE), date(2035, 9, 30))

        rows = build_depreciation_schedule(COST, LIFE, acquired)
        first = _row(rows, date(2025, 12, 31))
        self.assertEqual(first['months'], 3)
        self.assertEqual(first['depreciation'], Decimal('61631.25'))
        self.assertEqual(first['accumulated'], Decimal('61631.25'))

        last = _row(rows, date(2035, 9, 30))
        self.assertEqual(last['months'], 9)
        self.assertEqual(last['depreciation'], Decimal('184893.75'))
        self.assertEqual(last['accumulated'], DEPRECIABLE)
        self.assertEqual(last['adjusted_cost'], RESIDUAL)
        self.assertNotIn(date(2025, 9, 30), [row['date'] for row in rows])

    def test_d_december_purchase_starts_next_year(self):
        acquired = date(2025, 12, 20)
        self.assertEqual(depreciation_start_date(acquired), date(2026, 1, 1))
        self.assertEqual(depreciation_end_date(acquired, LIFE), date(2035, 12, 31))

        rows = build_depreciation_schedule(COST, LIFE, acquired)
        self.assertTrue(all(row['date'].year != 2025 for row in rows))
        self.assertEqual(len(rows), 10)
        for row in rows:
            self.assertEqual(row['months'], 12)
            self.assertEqual(row['depreciation'], DEP)
        self.assertEqual(rows[0]['date'], date(2026, 12, 31))
        self.assertEqual(rows[-1]['date'], date(2035, 12, 31))
        self.assertEqual(rows[-1]['accumulated'], DEPRECIABLE)
        self.assertEqual(rows[-1]['adjusted_cost'], RESIDUAL)

    def test_e_five_year_item_rounds_the_closing_centavo(self):
        cost = Decimal('35000.00')
        acquired = date(2024, 2, 15)
        self.assertEqual(depreciation_start_date(acquired), date(2024, 2, 1))
        self.assertEqual(depreciation_end_date(acquired, 5), date(2029, 1, 31))

        rows = build_depreciation_schedule(cost, 5, acquired)
        first = _row(rows, date(2024, 12, 31))
        self.assertEqual(first['months'], 11)
        self.assertEqual(first['depreciation'], Decimal('6095.83'))

        for year in range(2025, 2029):
            row = _row(rows, date(year, 12, 31))
            self.assertEqual(row['depreciation'], Decimal('6650.00'))

        last = _row(rows, date(2029, 1, 31))
        self.assertEqual(last['months'], 1)
        self.assertEqual(last['depreciation'], Decimal('554.17'))
        self.assertEqual(last['accumulated'], Decimal('33250.00'))
        self.assertEqual(last['adjusted_cost'], Decimal('1750.00'))

    def test_f_minor_repair_does_not_change_the_schedule(self):
        acquired = date(2025, 9, 4)
        before = build_depreciation_schedule(COST, LIFE, acquired)
        after = build_depreciation_schedule(COST, LIFE, acquired)
        self.assertEqual(after, before)

        repair_on = date(2025, 12, 16)
        accrued = accumulated_as_of(COST, LIFE, acquired, repair_on)
        self.assertEqual(accrued, Decimal('82175.00'))
        self.assertEqual(COST - accrued, Decimal('2512825.00'))

        ledger = build_ppe_ledger(
            _equipment(repair_on=repair_on),
            as_of=repair_on,
            site=_site(),
        )
        self.assertEqual(ledger['depreciation_start'], date(2025, 9, 1))
        self.assertEqual(ledger['depreciation_end'], date(2035, 8, 31))
        self.assertEqual(ledger['rate_label'], '10%')
        depreciation_rows = [row for row in ledger['rows'] if row['depreciation'] is not None]
        self.assertEqual(
            [(row['date'], row['depreciation'], row['accumulated'], row['adjusted_cost']) for row in depreciation_rows],
            [(row['date'], row['depreciation'], row['accumulated'], row['adjusted_cost']) for row in before],
        )
        repair = ledger['repair_rows'][0]
        self.assertEqual(repair['date'], repair_on)
        self.assertEqual(repair['repair_nature'], 'Minor')
        self.assertEqual(repair['repair_amount'], Decimal('5760.00'))
        self.assertIsNone(repair['depreciation'])
        self.assertEqual(repair['accumulated'], Decimal('82175.00'))
        self.assertEqual(repair['adjusted_cost'], Decimal('2512825.00'))
        self.assertLess(
            ledger['rows'].index(repair),
            ledger['rows'].index(next(row for row in depreciation_rows if row['date'] == date(2025, 12, 31))),
        )


def _site():
    return SimpleNamespace(
        ppe_depreciable_percent=Decimal('95.00'),
        ppe_depreciation_rate=Decimal('50.00'),
        lgu_province='La Union',
        lgu_municipality='Santol',
        ppe_prepared_by_name='',
        ppe_prepared_by_position='',
        ppe_noted_by_name='',
        ppe_noted_by_position='',
    )


class _Repairs:
    def __init__(self, rows):
        self._rows = rows

    def all(self):
        return self._rows


def _equipment(*, repair_on=None):
    repairs = []
    if repair_on is not None:
        repairs.append(SimpleNamespace(
            repair_date=repair_on,
            nature='Minor',
            amount=Decimal('5760.00'),
        ))
    return SimpleNamespace(
        property_number='2025-09-04-001-01',
        name='Service Vehicle',
        description='',
        brand='',
        model='',
        serial_number='',
        purchase_date=date(2025, 9, 4),
        purchase_cost=COST,
        acquisition_cost=COST,
        quantity=1,
        estimated_useful_life=LIFE,
        expected_lifespan_years=LIFE,
        fund='',
        fund_source_id=None,
        category_id=None,
        coa_account_code='',
        property_status_id=None,
        status='Available',
        assigned_user_id=None,
        department_id=None,
        current_location='',
        repairs=_Repairs(repairs),
    )
